#!/usr/bin/env python3
"""Modular rule registry for CryptoGuard static cryptographic & secret scanning.

Covers 14 programming languages (Python, JS, TS, Java, Go, Rust, C, C++, C#,
PHP, Ruby, Kotlin, Swift, Dart) plus config/env files across:
  - Hard-coded secrets & credentials
  - Unsafe cipher modes (including Java AES/ECB variants) & legacy ciphers
  - Disabled TLS verification
  - Weak hashes & non-crypto PRNGs (context-classified)
  - JWT security mistakes
  - Fixed / hardcoded IVs and nonces
  - Short / weak cryptographic keys & low KDF iterations
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class RuleSpec:
    rule_id: str
    title: str
    languages: tuple[str, ...]  # ("*",) matches all supported source/config files
    severity: str               # critical | high | medium | low | needs_investigation
    confidence: str             # high | medium | low
    classification: str         # verified_vulnerability | misconfiguration | deprecation | suspected_pattern | quantum_exposure | informational
    verification_status: str    # verified | suspected | needs_investigation
    category: str               # secret | cipher | tls_client | hash | prng | jwt | iv_nonce | key_strength
    algorithm: str
    cwe_ids: tuple[str, ...]
    standards_references: tuple[str, ...]
    why_it_matters: str
    recommended_fix: str
    safer_example: str
    verification_method: str
    pattern: re.Pattern[str]
    scan_comments: bool = False
    context_validator: Callable[[str, list[str], int, re.Match[str]], tuple[bool, str | None]] | None = None


def _not_benign_non_security_context(line: str, lines: list[str], idx: int, _match: re.Match[str]) -> tuple[bool, str | None]:
    """Check surrounding lines/imports to exclude benign contexts, usedforsecurity=False, retry jitter, and Go crypto/rand."""
    lowered_line = line.lower()
    if "usedforsecurity" in lowered_line and re.search(r"usedforsecurity\s*=\s*false", lowered_line):
        return False, None
    matched_tok = _match.group(0).strip()
    if matched_tok.startswith("rand("):
        # Ignore user-defined methods named `rand()` or object method calls `obj.rand()`
        if re.search(r"(?:def\s+|function\s+|\.)rand\s*\(", line):
            return False, None
    if "rand.Read" in line or "rand." in matched_tok:
        full_text = "\n".join(lines)
        if '"crypto/rand"' in full_text and '"math/rand"' not in full_text:
            return False, None
    window = " ".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)]).lower()
    if any(
        k in window
        for k in (
            "etag",
            "cache_key",
            "confetti",
            "color",
            "ui",
            "shuffle",
            "non_security",
            "non-security",
            "checksum_only",
            "jitter",
            "backoff",
            "retry_delay",
            "retry",
        )
    ):
        return False, None
    if any(k in window for k in ("password", "token", "secret", "auth", "session", "sign", "cert", "key", "hmac")):
        return True, "high"
    return True, "needs_investigation"


def _is_not_placeholder_secret(line: str, _lines: list[str], _idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Avoid flagging env lookups, file paths, plain URLs, public keys, or placeholders as hardcoded secrets."""
    val = match.group(match.lastindex or 0) if match.lastindex else match.group(0)
    stripped = val.strip()
    lowered = stripped.lower()
    if lowered.startswith(("[redacted", "os.environ", "os.getenv", "process.env", "system.getenv", "env[", "${", "<", "vault:", "arn:")):
        return False, None
    if lowered in ("", "none", "null", "true", "false", "undefined", "changeme-placeholder", "example", "test"):
        return False, None
    # File paths and public-key refs are not credentials
    if stripped.startswith(("./", "../", "/", "~/")) and "://" not in stripped:
        return False, None
    if re.search(r"\.(?:pem|crt|cer|pub|json|ya?ml|txt)$", lowered) and "private" not in line.lower():
        return False, None
    # Plain HTTP/HTTPS URLs without user:pass@ credentials are endpoints, not secrets
    if re.match(r"^https?://[^:@/\s]+(?::\d+)?(?:/.*)?$", stripped, re.IGNORECASE):
        return False, None
    # Exclude public-key variables (e.g., PUBLIC_KEY_PATH, publicKey)
    if re.search(r"(?i)\bpublic_?key", line) and "private" not in line.lower():
        return False, None
    return True, None


_I18N_GENERIC_VALUES = {
    "password",
    "pass",
    "passwd",
    "token",
    "secret",
    "api key",
    "apikey",
    "access token",
    "refresh token",
    "auth token",
    "session token",
    "client secret",
    "private key",
    "secret key",
    "enter password",
    "username",
    "label",
    "title",
    "placeholder",
}


def _is_valid_json_secret(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Distinguish real JSON credentials from UI translation labels, paths, and endpoints."""
    keep, override = _is_not_placeholder_secret(line, lines, idx, match)
    if not keep:
        return False, None
    val = (match.group(match.lastindex or 0) if match.lastindex else "").strip()
    lowered = val.lower()
    if lowered in _I18N_GENERIC_VALUES:
        return False, None
    # Multi-word natural-language phrases (spaces without token prefixes like Bearer/PEM) are UI labels
    if " " in val and not val.startswith("-----BEGIN") and not lowered.startswith("bearer "):
        return False, None
    return True, override


def _check_fixed_iv_context(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Require IV/nonce/cipher context for generic Buffer.alloc(12|16, 0) or static Python byte literals (N3/N6)."""
    matched = match.group(0).lower()
    if "buffer.alloc" in matched or re.match(r"^(?:iv|nonce)\s*=", line.strip(), re.IGNORECASE):
        window = " ".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)]).lower()
        has_iv_context = any(
            tok in window
            for tok in ("iv", "nonce", "createcipheriv", "createdecipheriv", "aes", "gcm", "cbc", "ctr", "chacha", "encrypt")
        )
        if not has_iv_context:
            return False, None
        # Also ensure a variable named `header = Buffer.alloc(...)` is not misclassified as an IV
        assign_m = re.match(r"^\s*(?:const|let|var)?\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*=", line)
        if assign_m and "iv" not in assign_m.group(1).lower() and "nonce" not in assign_m.group(1).lower():
            if "createcipheriv" not in window and "encrypt" not in window:
                return False, None
    return True, None


def _is_unverified_jwt_decode_or_weak(line: str, lines: list[str], idx: int, _match: re.Match[str]) -> tuple[bool, str | None]:
    """Verify whether JWT decode already sets explicit validation options or requires review."""
    window = " ".join(lines[idx : min(len(lines), idx + 4)])
    if "verify_signature" in window and "False" in window:
        return False, None  # Handled by higher-severity verify_signature=False rule
    if "algorithms=" in window and ("audience=" in window or "issuer=" in window):
        return False, None
    return True, "needs_investigation"


def _check_pbkdf2_iterations(line: str, _lines: list[str], _idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Flag PBKDF2 only when observable iteration literal is < 100000."""
    try:
        iters = int(match.group(1))
    except (IndexError, ValueError):
        return False, None
    return (iters < 100000), None


def _check_short_hmac_literal(line: str, _lines: list[str], _idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    val = match.group(1)
    if val.startswith("[REDACTED"):
        return False, None
    return (len(val) < 16), None


def build_rule_registry() -> tuple[RuleSpec, ...]:
    """Return the complete ordered tuple of modular scanning rules."""
    return (
        # --- A. Hard-coded Secrets ---
        RuleSpec(
            rule_id="cses.secret.pem-private-key",
            title="Hard-coded PEM private key material",
            languages=("*",),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Asymmetric Private Key",
            cwe_ids=("CWE-798", "CWE-321"),
            standards_references=("OWASP Secrets Management", "NIST SP 800-57"),
            why_it_matters="Embedded private keys allow anyone with repository or artifact access to impersonate services or decrypt traffic.",
            recommended_fix="Revoke and rotate the exposed keypair immediately; inject keys via KMS, HSM, or secret manager at runtime.",
            safer_example="Load key reference from KMS/Vault or runtime secret volume mount.",
            verification_method="Confirm private key block is removed from repository history and rotated in target environment.",
            pattern=re.compile(r"-----BEGIN (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----"),
            scan_comments=True,
        ),
        RuleSpec(
            rule_id="cses.secret.db-connection-uri-credentials",
            title="Hard-coded database connection URI with embedded credentials",
            languages=("*",),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Database Credentials",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Embedded usernames and passwords in MongoDB/PostgreSQL/MySQL/Redis URLs expose direct database access.",
            recommended_fix="Move connection strings into environment variables or secret manager and rotate the database password.",
            safer_example='DATABASE_URL = os.environ["DATABASE_URL"]',
            verification_method="Verify credentials are fetched from runtime configuration and rotated.",
            pattern=re.compile(r"(?i)\b(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|mariadb|rediss?|amqps?|mssql)://[^:/@\s'\"`]*:([^@\s'\"`]{3,})@[^\s'\"`]+"),
            scan_comments=True,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.cloud-or-api-token",
            title="Hard-coded cloud credential or service API token",
            languages=("*",),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="API / Cloud Credential",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Hard-coded cloud keys (AWS/GitHub/Slack/Google/Stripe) enable unauthorized API and infrastructure access.",
            recommended_fix="Revoke the exposed token immediately and replace with short-lived IAM/OIDC roles or secret manager injection.",
            safer_example="Use workload identity / OIDC federation instead of static keys.",
            verification_method="Confirm token revocation and zero literal tokens remaining in source.",
            pattern=re.compile(r"\b(?:(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|[sr]k_(?:live|test)_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{35})\b"),
            scan_comments=True,
        ),
        RuleSpec(
            rule_id="cses.secret.hardcoded-credential-assignment",
            title="Hard-coded password, JWT secret, API key, or auth token",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Credential / Symmetric Secret",
            cwe_ids=("CWE-798", "CWE-259"),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Static credentials and signing secrets in source or committed config files allow token forgery and unauthorized access.",
            recommended_fix="Load secrets exclusively from a secrets manager or runtime environment variable and rotate compromised secrets.",
            safer_example='JWT_SECRET = os.environ["JWT_SECRET"]',
            verification_method="Inspect environment injection and confirm old secret values are rotated.",
            pattern=re.compile(
                r"(?i)\b(?:"
                r"DB_PASSWORD|DB_PASS|DATABASE_PASSWORD|DATABASE_PASS|JWT_SECRET|JWT_KEY|SECRET_KEY|API_KEY|APIKEY|"
                r"ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|AWS_SECRET_ACCESS_KEY|"
                r"AWS_ACCESS_KEY_ID|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|SESSION_SECRET|SYNTHETIC_AES_KEY|SYNTHETIC_SECRET|"
                r"[A-Za-z][A-Za-z0-9]*(?:Password|Passwd|Secret|ApiKey|SecretKey|JwtSecret|SigningKey|"
                r"AccessToken|RefreshToken|AuthToken|ClientSecret|PrivateKey|MasterKey|SessionSecret)"
                r")\s*(?::=|[:=]|=>)\s*b?(['\"`])([^'\"`\r\n]{4,})\1"
            ),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.hardcoded-session-secret",
            title="Hard-coded session signing secret",
            languages=("javascript", "typescript", "python", "ruby", "php", "go", "java", "kotlin"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Session Secret",
            cwe_ids=("CWE-798", "CWE-259"),
            standards_references=("OWASP Session Management Cheat Sheet",),
            why_it_matters="Hard-coded Express/web session secrets allow attackers with repository access to forge signed session cookies.",
            recommended_fix="Load session secret from a secure runtime secret manager with high-entropy random bytes.",
            safer_example="session({ secret: process.env.SESSION_SECRET })",
            verification_method="Confirm session middleware secret comes from runtime secrets.",
            pattern=re.compile(r"(?i)\bsession\s*\([^;\n]*?\bsecret\s*[:=]\s*(['\"`])([^'\"`\r\n]{4,})\1"),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.json-hardcoded-credential",
            title="Hard-coded password, token, API key, or secret in JSON configuration",
            languages=("json",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="JSON Config Secret",
            cwe_ids=("CWE-798", "CWE-259"),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Committed JSON configuration files containing plaintext passwords, API keys, or signing secrets expose credentials across build artifacts and source control.",
            recommended_fix="Remove literal credentials from JSON config files and inject them at runtime from a secret manager or environment variables.",
            safer_example='{"dbPassword": "${DB_PASSWORD}"}',
            verification_method="Confirm credential keys in committed JSON config reference secret injection rather than literal values.",
            pattern=re.compile(
                r'(?i)"(?:db[_-]?password|db[_-]?pass|database[_-]?password|password|passwd|jwt[_-]?secret|jwt[_-]?key|'
                r'secret[_-]?key|api[_-]?key|access[_-]?token|refresh[_-]?token|auth[_-]?token|'
                r'client[_-]?secret|private[_-]?key|signing[_-]?key|encryption[_-]?key|master[_-]?key|'
                r'aws[_-]?secret[_-]?access[_-]?key|credentials?)"'
                r'\s*:\s*"([^"\r\n]{4,})"'
            ),
            scan_comments=False,
            context_validator=_is_valid_json_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.env-fallback-literal",
            title="Hard-coded fallback secret literal on environment variable lookup",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Fallback Secret Literal",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Defaulting an unset environment variable to a literal secret allows attackers to forge tokens or decrypt data whenever env configuration is omitted.",
            recommended_fix="Fail fast if the required environment secret is unset instead of supplying a hardcoded fallback.",
            safer_example="const JWT_SECRET = process.env.JWT_SECRET; if (!JWT_SECRET) throw new Error('JWT_SECRET required');",
            verification_method="Confirm application rejects startup when secret env var is absent.",
            pattern=re.compile(
                r"(?i)(?:process\.env(?:\.[A-Z0-9_]*?(?:PASSWORD|PASSWD|PASS|SECRET|API_?KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_KEY)|\s*\[\s*['\"][A-Z0-9_]*?(?:PASSWORD|PASSWD|PASS|SECRET|API_?KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_KEY)['\"]\s*\])|"
                r"os\.(?:getenv|environ\.get)\s*\(\s*['\"][^'\"]*?(?:PASSWORD|PASSWD|PASS|SECRET|API_?KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_KEY)['\"]\s*,)"
                r"\s*(?:\|\||\?\?)?\s*b?(['\"`])([^'\"`\r\n]{4,})\1"
            ),
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.env-unquoted-credential",
            title="Unquoted or YAML-list secret assignment in environment or config file",
            languages=("env", "yaml", "config", "dockerfile", "toml", "gradle", "terraform"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Credential / Symmetric Secret",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Plaintext credentials in configuration, Dockerfile ENV directives, Docker Compose YAML, or .env files expose secrets in source control.",
            recommended_fix="Exclude .env files via .gitignore and inject secrets via deployment secrets store or runtime secret mounts.",
            safer_example="DB_PASSWORD= # Injected by runtime secret manager",
            verification_method="Confirm file is excluded from VCS and secrets rotated.",
            pattern=re.compile(
                r"(?im)^[ \t]*(?:-[ \t]+|export[ \t]+|ENV[ \t]+)?(?:DB_PASSWORD|DB_PASS|DATABASE_PASSWORD|JWT_SECRET|SECRET_KEY|API_KEY|"
                r"ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY)"
                r"\s*[:=]\s*['\"]?([^\s'\"`#<{\[][^\r\n#]*?)['\"]?$"
            ),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.xml.hardcoded-credential",
            title="Hard-coded password or secret in XML configuration",
            languages=("xml",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="XML Config Secret",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Plaintext passwords or secrets stored inside XML config elements expose credentials across build repositories.",
            recommended_fix="Reference environment or vault placeholders (e.g., ${env:DB_PASSWORD}) instead of literal credentials.",
            safer_example="<password>${DB_PASSWORD}</password>",
            verification_method="Confirm XML elements contain injection placeholders only.",
            pattern=re.compile(r"(?i)<(?:password|passwd|db_password|jwt_secret|secret|secretKey|apiKey|clientSecret)>([^<\r\n]{4,})</[^>]+>"),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),

        # --- B. Java & Kotlin JCA AES-ECB + Legacy Ciphers ---
        RuleSpec(
            rule_id="cses.java.aes-ecb-mode",
            title="Insecure AES ECB cipher transformation (Java/Kotlin)",
            languages=("java", "kotlin"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A", "OWASP Cryptographic Failures"),
            why_it_matters="ECB encrypts identical plaintext blocks into identical ciphertext blocks and lacks authentication, leaking data structure and allowing tampering.",
            recommended_fix='Specify "AES/GCM/NoPadding" with a 12-byte SecureRandom IV and 128-bit GCMParameterSpec authentication tag.',
            safer_example='Cipher.getInstance("AES/GCM/NoPadding")',
            verification_method="Confirm transformation uses AES/GCM/NoPadding and test authenticated decryption.",
            pattern=re.compile(r'(?i)Cipher\.getInstance\s*\(\s*"AES(?:/ECB/(?:PKCS5Padding|PKCS7Padding|NoPadding|[A-Za-z0-9_-]+))?"\s*\)'),
        ),
        RuleSpec(
            rule_id="cses.java.aes-ecb-string-var",
            title="AES/ECB transformation literal assigned to variable",
            languages=("java", "kotlin"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="Constructing an AES/ECB transformation string leads to deterministic unauthenticated encryption.",
            recommended_fix='Replace AES/ECB transformation string with "AES/GCM/NoPadding".',
            safer_example='String transformation = "AES/GCM/NoPadding";',
            verification_method="Confirm Cipher.getInstance receives AES/GCM/NoPadding.",
            pattern=re.compile(r'(?i)"AES/ECB/(?:PKCS5Padding|PKCS7Padding|NoPadding|[A-Za-z0-9_-]*)"'),
        ),
        RuleSpec(
            rule_id="cses.java.legacy-des-rc4",
            title="Obsolete symmetric cipher (DES, 3DES, or RC4) in Java/Kotlin",
            languages=("java", "kotlin"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="cipher",
            algorithm="DES/3DES/RC4",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-131A Rev. 2", "RFC 7465"),
            why_it_matters="DES (56-bit), 3DES (Sweet32 64-bit block collisions), and RC4 (stream biases) are broken/disallowed.",
            recommended_fix='Replace with "AES/GCM/NoPadding" using 256-bit keys.',
            safer_example='Cipher.getInstance("AES/GCM/NoPadding")',
            verification_method="Verify legacy cipher usage is removed and tests pass with AES-GCM.",
            pattern=re.compile(r'(?i)Cipher\.getInstance\s*\(\s*"(?:DES|DESede|RC4|Blowfish)(?:/[^"]*)?"\s*\)'),
        ),

        # --- C. Python / JS / TS / Go / Rust / C / C++ / C# / PHP / Ruby / Swift / Dart Ciphers ---
        RuleSpec(
            rule_id="cses.python.ecb-mode",
            title="Insecure AES-ECB cipher mode (Python)",
            languages=("python",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AES-ECB is deterministic and unauthenticated, leaking plaintext patterns across blocks.",
            recommended_fix="Migrate to cryptography.hazmat.primitives.ciphers.aead.AESGCM with unique 96-bit secrets.token_bytes(12) nonces.",
            safer_example="AESGCM(key).encrypt(secrets.token_bytes(12), plaintext, aad)",
            verification_method="Verify AESGCM encryption and tag validation via unit tests.",
            pattern=re.compile(r"(?:AES\.MODE_ECB|modes\.ECB\s*\(\s*\))"),
        ),
        RuleSpec(
            rule_id="cses.js.deprecated-or-ecb-cipher",
            title="Deprecated createCipher(), ECB mode, or legacy DES/3DES/RC4 cipher (JS/TS)",
            languages=("javascript", "typescript"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB / 3DES / RC4 / Legacy Cipher",
            cwe_ids=("CWE-327",),
            standards_references=("Node.js Crypto Security Docs", "NIST SP 800-38D", "NIST SP 800-131A"),
            why_it_matters="crypto.createCipher() derives keys weakly without salt/IV, ECB leaks plaintext patterns, and 3DES/DES/RC4 are deprecated/broken.",
            recommended_fix="Use crypto.createCipheriv('aes-256-gcm', key32, crypto.randomBytes(12)) with getAuthTag().",
            safer_example="crypto.createCipheriv('aes-256-gcm', key32, crypto.randomBytes(12))",
            verification_method="Verify AEAD encryption/decryption and auth-tag enforcement.",
            pattern=re.compile(r"(?i)(?:crypto\.createCipher\s*\(|createCipher(?:iv)?\s*\(\s*['\"](?:aes-(?:128|192|256)-ecb|des-ede3(?:-cbc|-ecb)?|des(?:x)?(?:-cbc|-ecb)?|rc4|bf-cbc)['\"])"),
        ),
        RuleSpec(
            rule_id="cses.go.legacy-cipher",
            title="Legacy DES or RC4 cipher usage (Go)",
            languages=("go",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="cipher",
            algorithm="DES/RC4",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-131A", "RFC 7465"),
            why_it_matters="crypto/des and crypto/rc4 provide broken classical security.",
            recommended_fix="Use crypto/aes with cipher.NewGCM or golang.org/x/crypto/chacha20poly1305.",
            safer_example="aead, err := cipher.NewGCM(block)",
            verification_method="Run go test on updated AEAD implementation.",
            pattern=re.compile(r"\b(?:des\.NewCipher|des\.NewTripleDESCipher|rc4\.NewCipher)\s*\("),
        ),
        RuleSpec(
            rule_id="cses.rust.ecb-or-des",
            title="Insecure ECB or DES cipher crate usage (Rust)",
            languages=("rust",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="ECB/DES",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="ECB mode and DES/3DES fail modern confidentiality and authenticity guarantees.",
            recommended_fix="Use aes_gcm::Aes256Gcm or chacha20poly1305::ChaCha20Poly1305 with OsRng.",
            safer_example="Aes256Gcm::new(&key)",
            verification_method="Run cargo test verifying AEAD round-trip and tamper rejection.",
            pattern=re.compile(r"\b(?:ecb::Encryptor|ecb::Decryptor|des::Des|des::TdesEde3)\b"),
        ),
        RuleSpec(
            rule_id="cses.c.openssl-ecb-or-des",
            title="Insecure OpenSSL ECB or legacy DES/RC4 cipher (C/C++)",
            languages=("c", "cpp"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES/RC4",
            cwe_ids=("CWE-327",),
            standards_references=("OpenSSL EVP Docs", "NIST SP 800-38D"),
            why_it_matters="OpenSSL ECB/DES/3DES/RC4 lack AEAD authentication or use broken primitives.",
            recommended_fix="Use EVP_aes_256_gcm() or EVP_chacha20_poly1305() with RAND_bytes() 96-bit IVs.",
            safer_example="EVP_EncryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, key, iv);",
            verification_method="Verify EVP_CTRL_GCM_GET_TAG and tag check on decrypt.",
            pattern=re.compile(r"\b(?:EVP_aes_(?:128|192|256)_ecb|EVP_des_(?:ecb|cbc|ede3_cbc)|EVP_rc4)\s*\("),
        ),
        RuleSpec(
            rule_id="cses.csharp.ecb-or-des",
            title="Insecure ECB mode or legacy DES/3DES (.NET C#)",
            languages=("csharp",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES/3DES",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="CipherMode.ECB, EncryptEcb, DES, and TripleDES fail modern AEAD confidentiality and integrity guarantees.",
            recommended_fix="Use System.Security.Cryptography.AesGcm or ChaCha20Poly1305.",
            safer_example="using var aes = new AesGcm(key, AesGcm.TagByteSizes.MaxSize);",
            verification_method="Verify AesGcm encryption/decryption tests pass.",
            pattern=re.compile(r"(?:\bCipherMode\.ECB\b|\.EncryptEcb\s*\(|\b(?:DES|TripleDES|RC2)\.Create\s*\()"),
        ),
        RuleSpec(
            rule_id="cses.php.ecb-mode",
            title="Insecure AES-ECB mode in openssl_encrypt/decrypt (PHP)",
            languages=("php",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AES-ECB leaks plaintext block patterns and omits integrity protection.",
            recommended_fix="Use sodium_crypto_aead_xchacha20poly1305_ietf_encrypt() or aes-256-gcm with random_bytes(12).",
            safer_example="sodium_crypto_aead_xchacha20poly1305_ietf_encrypt($msg, $aad, $nonce, $key);",
            verification_method="Confirm AEAD round-trip and tag verification.",
            pattern=re.compile(r"(?i)openssl_(?:encrypt|decrypt)\s*\([^,]+,\s*['\"]aes-(?:128|192|256)-ecb['\"]"),
        ),
        RuleSpec(
            rule_id="cses.ruby.ecb-cipher",
            title="Insecure AES-ECB OpenSSL::Cipher mode (Ruby)",
            languages=("ruby",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AES-ECB is deterministic and unauthenticated.",
            recommended_fix="Use OpenSSL::Cipher.new('aes-256-gcm') with random 12-byte IV and auth_tag.",
            safer_example="cipher = OpenSSL::Cipher.new('aes-256-gcm')",
            verification_method="Verify GCM auth_tag verification in unit tests.",
            pattern=re.compile(r"(?i)OpenSSL::Cipher\.new\s*\(\s*['\"]aes-(?:128|192|256)-ecb['\"]\s*\)"),
        ),
        RuleSpec(
            rule_id="cses.swift.commoncrypto-ecb-or-des",
            title="Insecure CommonCrypto ECB mode or DES/3DES (Swift)",
            languages=("swift",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES/3DES",
            cwe_ids=("CWE-327",),
            standards_references=("Apple CryptoKit Docs", "NIST SP 800-38A"),
            why_it_matters="kCCOptionECBMode and kCCAlgorithmDES/3DES expose plaintext structure or weak key sizes without authentication.",
            recommended_fix="Use Apple CryptoKit AES.GCM.seal(_:using:) or ChaChaPoly.seal(_:using:).",
            safer_example="let sealed = try AES.GCM.seal(plaintext, using: symmetricKey)",
            verification_method="Verify CryptoKit AES.GCM sealing and opening unit tests.",
            pattern=re.compile(r"\b(?:kCCOptionECBMode|kCCAlgorithmDES|kCCAlgorithm3DES|kCCAlgorithmRC4)\b"),
        ),
        RuleSpec(
            rule_id="cses.dart.ecb-mode",
            title="Insecure AES-ECB or DES mode (Dart / Flutter)",
            languages=("dart",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AESMode.ecb, ECBBlockCipher, and DESEngine provide unauthenticated/broken encryption.",
            recommended_fix="Use AESMode.gcm (with random 12-byte IV) or PointyCastle GCMBlockCipher / cryptography AesGcm.",
            safer_example="Encrypter(AES(key, mode: AESMode.gcm))",
            verification_method="Run dart test confirming GCM authenticated decryption.",
            pattern=re.compile(r"(?i)(?:AESMode\.ecb|\bECBBlockCipher\b|BlockCipher\s*\(\s*['\"]AES/ECB['\"]\s*\)|\bDESEngine\b)"),
        ),

        # --- D. Disabled TLS Verification & Deprecated Configs ---
        RuleSpec(
            rule_id="cses.tls.verification-disabled",
            title="TLS certificate or hostname verification disabled in client code",
            languages=("python", "javascript", "typescript", "go", "rust", "c", "cpp", "csharp", "php", "ruby", "java", "kotlin", "swift", "dart"),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="tls_client",
            algorithm="TLS X.509 Validation",
            cwe_ids=("CWE-295",),
            standards_references=("RFC 5280", "RFC 9525", "OWASP TLS Cheat Sheet"),
            why_it_matters="Disabling TLS certificate/hostname verification allows trivial active MitM interception and credential theft.",
            recommended_fix="Enable strict peer & hostname verification; pass an explicit private CA trust store for internal endpoints.",
            safer_example="Keep default TLS verification enabled and configure explicit RootCAs / CA bundle.",
            verification_method="Confirm invalid/self-signed certificates are rejected by integration tests.",
            pattern=re.compile(
                r"(?:verify\s*=\s*False|ssl\._create_unverified_context|rejectUnauthorized\s*:\s*false|"
                r"InsecureSkipVerify\s*:\s*true|danger_accept_invalid_certs\s*\(\s*true\s*\)|"
                r"SSL_VERIFY_NONE|ServerCertificateCustomValidationCallback\s*=\s*[^;\n]*=>\s*true|"
                r"CURLOPT_SSL_VERIFYPEER\s*(?:=>|,)\s*(?:false|0)|OpenSSL::SSL::VERIFY_NONE|"
                r"badCertificateCallback\s*=\s*[^;\n]*=>\s*true|"
                r"HostnameVerifier\s*\{[^}]*return\s+true|"
                r"NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0['\"]?|"
                r"URLCredential\s*\(\s*trust\s*:\s*challenge\.protectionSpace\.serverTrust)"
            ),
        ),
        RuleSpec(
            rule_id="cses.common.tls-deprecated-protocol",
            title="Deprecated SSL/TLS protocol (SSLv2/SSLv3/TLS 1.0/TLS 1.1) configured",
            languages=("config", "yaml", "go", "javascript", "typescript", "terraform"),
            severity="high",
            confidence="high",
            classification="deprecation",
            verification_status="verified",
            category="tls_client",
            algorithm="TLS 1.0/1.1",
            cwe_ids=("CWE-326",),
            standards_references=("IETF RFC 8996", "IETF RFC 9325"),
            why_it_matters="SSLv3 and TLS 1.0/1.1 are deprecated (RFC 8996) and vulnerable to padding/downgrade attacks.",
            recommended_fix="Enforce TLS 1.2 (AEAD + ECDHE) and TLS 1.3 minimum.",
            safer_example="minVersion: 'TLSv1.2'  // or ssl_protocols TLSv1.2 TLSv1.3;",
            verification_method="Verify live endpoint rejects TLS 1.0/1.1 via authorized TLS probe.",
            pattern=re.compile(
                r"(?i)(?:(?:ssl_protocols|min_tls_version|minVersion|TLSVersion|SSLProtocol)\s*[:=]?\s*[^\r\n;#]*?(?<![-!])\b(?:SSLv2|SSLv3|TLSv1\.0|TLSv1\.1|TLS1_0|TLS1_1|TLSv1(?![.][23_]))\b|secureProtocol\s*:\s*['\"](?:SSLv[23]|TLSv1(?:_1)?)[A-Za-z_]*['\"]|tls\.VersionTLS1[01]\b)"
            ),
        ),
        RuleSpec(
            rule_id="cses.ssh.weak-kex-or-cipher",
            title="Weak SSH key exchange, cipher, or MAC algorithm configured",
            languages=("config", "yaml"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="tls_client",
            algorithm="SSH KEX / Cipher",
            cwe_ids=("CWE-327", "CWE-326"),
            standards_references=("IETF RFC 9142", "Mozilla OpenSSH Guidelines"),
            why_it_matters="Legacy SHA-1 SSH key exchange (diffie-hellman-group1-sha1, diffie-hellman-group14-sha1), CBC/3DES ciphers, and SHA-1 MACs weaken SSH transport security.",
            recommended_fix="Use curve25519-sha256, sntrup761x25519-sha512, chacha20-poly1305@openssh.com, and aes256-gcm@openssh.com.",
            safer_example="KexAlgorithms sntrup761x25519-sha512@openssh.com,curve25519-sha256,diffie-hellman-group-exchange-sha256",
            verification_method="Inspect sshd_config / ssh -Q kex and verify negotiated algorithms.",
            pattern=re.compile(
                r"(?im)^[ \t]*(?:KexAlgorithms|Ciphers|MACs)\s+[^\r\n#]*?(?<![!-])\b(?:diffie-hellman-group1-sha1|diffie-hellman-group14-sha1|diffie-hellman-group-exchange-sha1|3des-cbc|arcfour(?:128|256)?|aes128-cbc|aes256-cbc|hmac-md5|hmac-sha1)\b"
            ),
        ),
        RuleSpec(
            rule_id="cses.terraform.unencrypted-or-weak-tls",
            title="Disabled encryption or weak TLS setting in Terraform configuration",
            languages=("terraform",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="tls_client",
            algorithm="Cloud Storage / Transit Encryption",
            cwe_ids=("CWE-311", "CWE-326"),
            standards_references=("NIST SP 800-111", "CIS Benchmarks"),
            why_it_matters="Disabling storage encryption or TLS enforcement in Terraform provisions unencrypted resources.",
            recommended_fix="Set encrypted = true / storage_encrypted = true and enforce TLS 1.2+.",
            safer_example='storage_encrypted = true\nmin_tls_version = "TLS1_2"',
            verification_method="Verify Terraform plan sets encryption and TLS 1.2+ flags to true.",
            pattern=re.compile(r"(?i)\b(?:storage_encrypted|encrypted|ssl_enforcement_enabled|https_only)\s*=\s*false\b"),
        ),
        RuleSpec(
            rule_id="cses.common.tls-weak-cipher-string",
            title="Weak TLS cipher suite (RC4/3DES/EXPORT/NULL) configured",
            languages=("config", "yaml"),
            severity="high",
            confidence="medium",
            classification="misconfiguration",
            verification_status="verified",
            category="tls_client",
            algorithm="Legacy TLS Cipher",
            cwe_ids=("CWE-327",),
            standards_references=("IETF RFC 9325", "NIST SP 800-52 Rev. 2"),
            why_it_matters="RC4, 3DES, EXPORT, and NULL ciphers degrade transport confidentiality.",
            recommended_fix="Restrict cipher string exclusively to ECDHE AEAD suites.",
            safer_example="ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;",
            verification_method="Verify server rejects weak suites via authorized TLS probe.",
            pattern=re.compile(r"(?i)(?:ssl_ciphers|SSLCipherSuite|cipher_suites|ciphers)\s*[:=]?\s*[^\r\n;#]*?(?<![!-])\b(?:RC4|3DES|DES-CBC3|EXPORT|NULL)\b"),
        ),

        # --- E. JWT Security Mistakes ---
        RuleSpec(
            rule_id="cses.jwt.alg-none-or-disabled-verify",
            title="JWT accepts 'alg: none' or disables signature verification",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "csharp", "php", "ruby", "swift", "dart"),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="jwt",
            algorithm="JWT",
            cwe_ids=("CWE-347",),
            standards_references=("RFC 8725 (JWT Best Current Practices)",),
            why_it_matters="Accepting alg=none, unsigned parseClaimsJwt(), or verify_signature=False allows attackers to forge arbitrary JWT claims without knowing any key.",
            recommended_fix="Require explicit asymmetric/HMAC algorithm allowlists (e.g. RS256, ES256, EdDSA, HS256) and enforce signature verification.",
            safer_example='jwt.decode(token, key, algorithms=["HS256"], options={"verify_signature": True})',
            verification_method="Unit-test forged unsigned and alg=none tokens and confirm rejection.",
            pattern=re.compile(
                r"(?i)(?:verify_signature['\"]?\s*:\s*False|verify\s*=\s*False\b.*jwt|"
                r"algorithms\s*[:=]\s*\[[^\]\n]*['\"]none['\"][^\]\n]*\]|"
                r"Algorithm\.none\s*\(\s*\)|\.parseClaimsJwt\s*\(|JWT\.decode\s*\(|"
                r"['\"]alg['\"]\s*:\s*['\"]none['\"]|ignoreSignature\s*:\s*true)"
            ),
        ),
        RuleSpec(
            rule_id="cses.jwt.weak-hmac-secret-literal",
            title="JWT signed/verified with short or weak literal HMAC secret",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "dart", "swift"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="jwt",
            algorithm="HMAC-JWT",
            cwe_ids=("CWE-798", "CWE-326"),
            standards_references=("RFC 7518 §3.2", "RFC 8725"),
            why_it_matters="Short literal HMAC JWT secrets can be brute-forced offline and expose forging capability in source code.",
            recommended_fix="Use an asymmetric algorithm (ES256/EdDSA) or a >= 256-bit CSPRNG secret injected at runtime.",
            safer_example="jwt.encode(claims, os.environ['JWT_SIGNING_KEY'], algorithm='HS256')",
            verification_method="Verify key length >= 32 bytes and secret is loaded from secret store.",
            pattern=re.compile(r"(?i)jwt\.(?:encode|sign)\s*\(\s*(?:\{[^{}\n]*\}|[^,\n]+)\s*,\s*['\"]([^'\"]{1,64})['\"]"),
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.jwt.missing-claims-validation-review",
            title="JWT decode call without explicit exp/iss/aud options (manual review)",
            languages=("python", "javascript", "typescript"),
            severity="needs_investigation",
            confidence="low",
            classification="suspected_pattern",
            verification_status="needs_investigation",
            category="jwt",
            algorithm="JWT",
            cwe_ids=("CWE-613", "CWE-287"),
            standards_references=("RFC 8725 §3.11",),
            why_it_matters="JWT verification without issuer/audience/expiration enforcement can allow cross-service token replay depending on application context.",
            recommended_fix="Confirm exp, aud, and iss claims are enforced if tokens cross trust boundaries.",
            safer_example='jwt.decode(tok, key, algorithms=["RS256"], audience="api", issuer="auth")',
            verification_method="Inspect caller context and test expired/wrong-audience token rejection.",
            pattern=re.compile(r"\bjwt\.decode\s*\([^)\n]+\)"),
            context_validator=_is_unverified_jwt_decode_or_weak,
        ),

        # --- F. Fixed Initialization Vectors (IVs) & Nonces ---
        RuleSpec(
            rule_id="cses.crypto.fixed-iv-or-nonce",
            title="Hard-coded or fixed initialization vector (IV) / nonce",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "csharp", "php", "ruby", "swift", "dart"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="iv_nonce",
            algorithm="IV / Nonce",
            cwe_ids=("CWE-329", "CWE-323"),
            standards_references=("NIST SP 800-38A", "NIST SP 800-38D §8"),
            why_it_matters="Fixed or zero IVs break IND-CPA security in CBC and catastrophically break confidentiality and GHASH authentication in AES-GCM.",
            recommended_fix="Generate a fresh unpredictable CSPRNG IV/nonce for every encryption call (12 bytes for GCM, 16 bytes for CBC).",
            safer_example="nonce = secrets.token_bytes(12)  # Python; SecureRandom / IV.fromSecureRandom(12) in Dart",
            verification_method="Verify two encryptions of identical plaintext produce distinct nonces/ciphertexts.",
            pattern=re.compile(
                r"(?i)(?:"
                r"IvParameterSpec\s*\(\s*(?:['\"][^'\"]+['\"]\.getBytes|new\s+byte\s*\[|byteArrayOf\s*\()"
                r"|GCMParameterSpec\s*\(\s*\d+\s*,\s*(?:['\"][^'\"]+['\"]\.getBytes|new\s+byte\s*\[|byteArrayOf\s*\()"
                r"|AESGCM\s*\([^)]+\)\.encrypt\s*\(\s*b?['\"][^'\"]{4,}['\"]"
                r"|AES\.new\s*\([^,]+,\s*AES\.MODE_(?:CBC|GCM|CTR)\s*,\s*(?:iv|nonce)?\s*=?\s*b?['\"][^'\"]{4,}['\"]"
                r"|createCipheriv\s*\(\s*['\"][^'\"]+['\"]\s*,\s*[^,\n]+\s*,\s*(?:['\"][^'\"]{4,}['\"]|Buffer\.from\s*\(\s*['\"][^'\"]{4,}['\"])"
                r"|IV\.from(?:Utf8|Base64|Base16)\s*\(\s*['\"][^'\"]+['\"]\s*\)"
                r"|IV\.fromLength\s*\(\s*\d+\s*\)"
                r"|IV\.fromAllZerosOfLength\s*\("
                r"|Buffer\.alloc\s*\(\s*(?:12|16)\s*,\s*0\s*\)"
                r"|(?:iv|nonce)\s*=\s*Buffer\.alloc\s*\(\s*(?:12|16)\s*\)"
                r"|AES\.GCM\.Nonce\s*\(\s*data\s*:\s*Data\s*\(\s*\["
                r"|cipher\.NewCBCEncrypter\s*\([^,]+,\s*\[\]byte\s*\(\s*['\"][^'\"]+['\"]\s*\)"
                r"|(?:static_iv|fixed_iv|iv|nonce)\s*=\s*b['\"][^'\"]{8,}['\"]"
                r")"
            ),
            context_validator=_check_fixed_iv_context,
        ),

        # --- G. Short or Weak Cryptographic Keys & Weak KDF Parameters ---
        RuleSpec(
            rule_id="cses.crypto.short-rsa-key",
            title="Weak RSA key size (< 2048 bits)",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "rust", "c", "cpp", "csharp", "php", "ruby", "swift", "dart"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="key_strength",
            algorithm="RSA-<2048",
            cwe_ids=("CWE-326",),
            standards_references=("NIST SP 800-131A Rev. 2", "NIST FIPS 186-5"),
            why_it_matters="RSA keys below 2048 bits (such as 512/1024-bit) can be factored with practical computational resources.",
            recommended_fix="Generate >= 2048-bit (prefer 3072-bit) RSA keys or ECDSA P-256/Ed25519 while planning FIPS 203/204 PQC migration.",
            safer_example="rsa.generate_private_key(public_exponent=65537, key_size=3072)",
            verification_method="Verify generated key modulus >= 2048 (prefer 3072) bits.",
            pattern=re.compile(
                r"(?i)(?:key_size\s*=\s*(?:512|768|1024)\b|RSA\.generate\s*\(\s*(?:512|768|1024)\b|"
                r"rsa\.GenerateKey\s*\([^,]+,\s*(?:512|768|1024)\b|"
                r"modulusLength\s*:\s*(?:512|768|1024)\b|"
                r"initialize\s*\(\s*(?:512|768|1024)\b|"
                r"RSA\.Create\s*\(\s*(?:512|768|1024)\b|"
                r"RSAKeyGeneratorParameters\s*\([^,]+,\s*[^,]+,\s*(?:512|768|1024)\b)"
            ),
        ),
        RuleSpec(
            rule_id="cses.crypto.weak-ecc-curve",
            title="Weak elliptic curve (< 224 bits)",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="key_strength",
            algorithm="Weak ECC",
            cwe_ids=("CWE-326",),
            standards_references=("NIST SP 800-131A Rev. 2",),
            why_it_matters="Elliptic curves below 224 bits provide < 112-bit classical security and are disallowed.",
            recommended_fix="Use P-256 (secp256r1), P-384, or X25519/Ed25519.",
            safer_example="ec.generate_private_key(ec.SECP256R1())",
            verification_method="Inspect generated curve OID/name.",
            pattern=re.compile(r"(?i)\b(?:SECP192R1|prime192v1|SECP160R1|secp128r1|P192|P-192)\b"),
        ),
        RuleSpec(
            rule_id="cses.crypto.weak-pbkdf2-iterations",
            title="Low PBKDF2 iteration count (< 100,000)",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="key_strength",
            algorithm="PBKDF2",
            cwe_ids=("CWE-916",),
            standards_references=("OWASP Password Storage Cheat Sheet", "NIST SP 800-132"),
            why_it_matters="Low PBKDF2 iteration counts permit rapid offline GPU brute-force attacks against user passwords.",
            recommended_fix="Use Argon2id (RFC 9106) or increase PBKDF2-HMAC-SHA256 iterations to >= 600,000.",
            safer_example="hashlib.pbkdf2_hmac('sha256', pwd, salt, 600000)",
            verification_method="Verify iteration parameter >= 600,000 or Argon2id hash output.",
            pattern=re.compile(r"(?i)(?:pbkdf2|Rfc2898DeriveBytes|PBKDF2WithHmac)[A-Za-z0-9_]*\s*\([^)\n]*?\b(?:iterations\s*=\s*)?(\d{1,5})\b"),
            context_validator=_check_pbkdf2_iterations,
        ),
        RuleSpec(
            rule_id="cses.crypto.weak-bcrypt-cost",
            title="Insufficient bcrypt work factor (< 10 rounds)",
            languages=("javascript", "typescript", "python", "java", "kotlin", "php", "ruby"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="key_strength",
            algorithm="bcrypt",
            cwe_ids=("CWE-916",),
            standards_references=("OWASP Password Storage Cheat Sheet",),
            why_it_matters="Bcrypt work factors below 10 (such as 4) greatly lower offline password-cracking cost.",
            recommended_fix="Use Argon2id or increase bcrypt cost factor to >= 10 (12 recommended where latency permits).",
            safer_example="bcrypt.hashSync(password, 12)",
            verification_method="Verify bcrypt cost parameter is >= 10.",
            pattern=re.compile(r"(?i)\bbcrypt\.(?:(?:hashSync|hash)\s*\([^)\n]*,\s*([1-9])\s*\)|genSalt(?:Sync)?\s*\(\s*([1-9])\s*(?:,|\)))"),
        ),
        RuleSpec(
            rule_id="cses.crypto.short-literal-hmac-key",
            title="Short literal HMAC key (< 16 bytes)",
            languages=("python", "javascript", "typescript", "go"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="key_strength",
            algorithm="HMAC",
            cwe_ids=("CWE-326",),
            standards_references=("NIST SP 800-107",),
            why_it_matters="Short hardcoded HMAC keys weaken tag security and expose signing keys in source code.",
            recommended_fix="Inject a >= 32-byte CSPRNG key from a secrets manager.",
            safer_example="hmac.new(os.environ['HMAC_KEY'].encode(), msg, hashlib.sha256)",
            verification_method="Confirm HMAC key length >= 32 bytes loaded from runtime secrets.",
            pattern=re.compile(r"(?i)hmac\.(?:new|createHmac)\s*\([^,\n]*?b?['\"]([^'\"]{1,15})['\"]"),
            context_validator=_check_short_hmac_literal,
        ),

        # --- H. Context-Aware Legacy Hashing & Insecure PRNGs ---
        RuleSpec(
            rule_id="cses.hash.legacy-md5-sha1",
            title="Legacy MD5 or SHA-1 hash call (context-evaluated)",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "rust", "c", "cpp", "csharp", "php", "ruby", "swift", "dart"),
            severity="medium",
            confidence="medium",
            classification="suspected_pattern",
            verification_status="needs_investigation",
            category="hash",
            algorithm="MD5/SHA-1",
            cwe_ids=("CWE-328",),
            standards_references=("NIST SP 800-131A Rev. 2", "RFC 6151"),
            why_it_matters="MD5 and SHA-1 are collision-broken and unsafe for passwords, digital signatures, and security integrity checks.",
            recommended_fix="Use SHA-256/SHA-384 for integrity, HMAC-SHA256 for MACs, or Argon2id for passwords.",
            safer_example="hashlib.sha256(data).hexdigest()",
            verification_method="Verify whether the digest guards a security boundary or benign cache key.",
            pattern=re.compile(
                r"(?i)(?:hashlib\.(?:md5|sha1)\s*\(|crypto\.createHash\s*\(\s*['\"](?:md5|sha1)['\"]\s*\)|"
                r"MessageDigest\.getInstance\s*\(\s*['\"](?:MD5|SHA-?1)['\"]\s*\)|"
                r"\b(?:md5|sha1)\.(?:Sum|New)\s*\(|\b(?:Md5|Sha1)::new\s*\(|EVP_(?:md5|sha1)\s*\(|"
                r"\b(?:MD5|SHA1)\.Create\s*\(|\b(?:md5|sha1)\s*\(|Digest::(?:MD5|SHA1)|"
                r"Insecure\.(?:MD5|SHA1)|(?:md5|sha1)\.convert\s*\()"
            ),
            context_validator=_not_benign_non_security_context,
        ),
        RuleSpec(
            rule_id="cses.hash.fast-hash-for-password",
            title="Fast cryptographic hash (SHA-256) used on password input",
            languages=("python", "javascript", "typescript", "java", "go", "php", "ruby"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="hash",
            algorithm="SHA-256 (Password Storage)",
            cwe_ids=("CWE-916",),
            standards_references=("OWASP Password Storage Cheat Sheet", "IETF RFC 9106"),
            why_it_matters="Unsalted/fast SHA-256 digests allow billions of offline password guesses per second on GPUs; use a memory-hard password KDF.",
            recommended_fix="Use Argon2id (argon2-cffi / argon2) or scrypt/bcrypt with cost >= 10.",
            safer_example="PasswordHasher().hash(password)",
            verification_method="Confirm stored password hashes use Argon2id/scrypt/bcrypt.",
            pattern=re.compile(
                r"(?i)(?:hashlib\.sha256\s*\([^)\n]*?(?:password|passwd|pwd)|"
                r"crypto\.createHash\s*\(\s*['\"]sha256['\"]\s*\)\.update\s*\([^)\n]*?(?:password|passwd|pwd))"
            ),
        ),
        RuleSpec(
            rule_id="cses.prng.non-crypto-random",
            title="Non-cryptographic PRNG call (context-evaluated)",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "c", "cpp", "csharp", "php", "ruby"),
            severity="needs_investigation",
            confidence="low",
            classification="suspected_pattern",
            verification_status="needs_investigation",
            category="prng",
            algorithm="Non-Crypto PRNG",
            cwe_ids=("CWE-338",),
            standards_references=("NIST SP 800-90A",),
            why_it_matters="Predictable PRNGs (random, Math.random, java.util.Random, math/rand, rand()) must not generate keys, tokens, IVs, or salts.",
            recommended_fix="Use OS CSPRNG APIs (secrets, crypto.randomBytes, SecureRandom, crypto/rand, OsRng, RAND_bytes, Random.secure).",
            safer_example="secrets.token_bytes(32)",
            verification_method="Verify PRNG is not used for security-sensitive values.",
            pattern=re.compile(
                r"(?:\brandom\.(?:randint|choice|randbytes|getrandbits|random|randrange)\s*\(|Math\.random\s*\(|"
                r"new\s+(?:java\.util\.)?Random\s*\(|\brand\.(?:Int|Intn|Int63|Float64|Read)\s*\(|"
                r"\b(?:std::)?rand\s*\(\s*\)|\bnew\s+Random\s*\(\s*\)|\bmt_rand\s*\(\s*\)|Random\.rand)"
            ),
            context_validator=_not_benign_non_security_context,
        ),
    )

#!/usr/bin/env python3
# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""
pqc_scan.py - read-only inventory of quantum-vulnerable and legacy cryptography.

Part of the `quantum-safe` agent skill. Python 3.9+, standard library only.

What it does
  Walks a source tree and reports candidate uses of RSA, ECDH/X25519/DH, ECDSA/EdDSA/DSA,
  legacy ciphers/hashes/TLS versions, pre-standard post-quantum names, TLS/SSH settings that
  pin classical-only groups, crypto dependencies, and key material present in the repo.
  It also reports post-quantum algorithms that are already in use (info).

What it never does
  Modify files, make network calls, print private-key contents, or print secret values.
  Matched lines are redacted (long base64/hex runs and key=value secrets) and truncated.

Findings are candidates for human/agent review, not verdicts.
Files containing the marker "pqc-scan: ignore-file" are skipped (this file has it).

Usage
  python3 pqc_scan.py [PATH] [--format markdown|json|text] [--include-tests] [--include-docs]
                      [--include-vendor] [--fail-on critical|high|medium|low|never]
                      [--max-per-rule N] [--ignore-file FILE]

Exit codes
  0  no finding at or above --fail-on (default: never fail)
  1  at least one finding at or above --fail-on
  2  usage error
"""

import argparse
import fnmatch
import json
import os
import re
import sys
from typing import Dict, Iterable, List, Optional, Pattern, Tuple

__version__ = "1.0.0"

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}

# --------------------------------------------------------------------------------------
# File classification
# --------------------------------------------------------------------------------------

CODE_EXT = {
    ".py", ".pyi", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".mts", ".cts", ".go",
    ".java", ".kt", ".kts", ".scala", ".groovy", ".clj", ".cs", ".fs", ".vb", ".rs", ".rb",
    ".php", ".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".m", ".mm", ".swift",
    ".dart", ".ex", ".exs", ".erl", ".lua", ".pl", ".pm", ".sh", ".bash", ".zsh", ".ps1",
    ".vue", ".svelte", ".astro", ".sol", ".zig", ".nim", ".r", ".jl",
}
CONFIG_EXT = {
    ".conf", ".cfg", ".cnf", ".ini", ".yaml", ".yml", ".toml", ".json", ".xml",
    ".properties", ".tf", ".hcl", ".tfvars", ".env.example", ".j2", ".tpl", ".service",
    ".gradle", ".plist", ".config",
}
CONFIG_NAMES = {
    "dockerfile", "containerfile", "nginx.conf", "httpd.conf", "apache2.conf", "ssl.conf",
    "haproxy.cfg", "caddyfile", "sshd_config", "ssh_config", "openssl.cnf", "makefile",
    "procfile", "jenkinsfile", "vagrantfile", "docker-compose.yml", "docker-compose.yaml",
}
DOC_EXT = {".md", ".mdx", ".rst", ".txt", ".adoc"}

KEY_EXT = {".pem", ".key", ".crt", ".cer", ".der", ".p8", ".p12", ".pfx", ".jks",
           ".keystore", ".ppk", ".pub", ".csr", ".asc", ".gpg"}
PRIVATE_KEY_NAMES = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "id_ecdsa_sk", "id_ed25519_sk"}

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "jspm_packages", "dist",
    "build", "out", "target", ".next", ".nuxt", ".svelte-kit", ".output", "coverage",
    ".nyc_output", "__pycache__", ".venv", "venv", "env", ".env", ".tox", ".nox",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".gradle", ".idea", ".vscode",
    ".terraform", "Pods", "DerivedData", ".cache", ".parcel-cache", ".turbo", ".yarn",
    "site-packages", ".dart_tool", ".pub-cache", "obj",
}
VENDOR_DIRS = {"vendor", "third_party", "third-party", "thirdparty", "external", "deps", "Godeps"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "test-data",
             "fixtures", "__fixtures__", "mocks", "__mocks__", "testing", "e2e"}
TEST_FILE_RE = re.compile(
    r"(_test\.go|\.test\.[cm]?[jt]sx?|\.spec\.[cm]?[jt]sx?|^test_.*\.py|_test\.py|Tests?\.java|"
    r"Tests?\.kt|Tests?\.cs|_spec\.rb|Test\.php|_test\.rs)$"
)
SKIP_FILES = {
    "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb",
    "poetry.lock", "pipfile.lock", "uv.lock", "pdm.lock", "cargo.lock", "go.sum",
    "composer.lock", "gemfile.lock", "packages.lock.json", "podfile.lock", "pubspec.lock",
    "mix.lock", "flake.lock", "quantum_safe.md", "claude.md", "agents.md", ".pqcignore",
}
SKIP_FILE_RE = re.compile(r"(\.min\.(js|css)|\.map|\.snap|\.svg|\.lock)$", re.IGNORECASE)
ENV_FILE_RE = re.compile(r"^\.env(\..+)?$|^.+\.env$", re.IGNORECASE)
ENV_SAFE_RE = re.compile(r"\.(example|sample|template|dist|defaults)$", re.IGNORECASE)

MAX_FILE_BYTES = 1_500_000

# --------------------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------------------

PQ_LINE = re.compile(r"(?i)ml-?kem|mlkem|sntrup761|x-?wing|ml-?dsa|mldsa|slh-?dsa|slhdsa")
SECURITY_CONTEXT = re.compile(
    r"(?i)sign|verif|passw|passwd|pwd|hmac|token|secret|auth|cert|credential|integrity|"
    r"digest_?auth|salt|nonce|session|csrf|otp|api_?key|private"
)
RANDOM_CONTEXT = re.compile(
    r"(?i)token|secret|key|nonce|salt|passw|otp|session|csrf|\biv\b|uuid|reset|invite"
)
# TLS 1.2 cipher-suite strings (ECDHE-RSA-AES128-GCM-SHA256, TLS_ECDHE_..._WITH_...) are not key usage.
CIPHER_LINE = re.compile(
    r"(?i)ssl_?ciphers|ciphersuites?|cipher_?suites?|cipherString|-AES\d|_WITH_|:!|"
    r"-CHACHA20|\bkx_groups\b"
)
PQ_OR_CIPHER = re.compile(PQ_LINE.pattern + "|" + CIPHER_LINE.pattern[4:], re.IGNORECASE)
IGNORE_FILE_MARKER = "pqc-scan: ignore-file"


class Rule:
    def __init__(
        self,
        rule_id: str,
        severity: str,
        category: str,
        title: str,
        pattern: str,
        advice: str,
        applies_to: Tuple[str, ...] = ("code", "config"),
        flags: int = 0,
        suppress_if: Optional[Pattern] = None,
        escalate_if: Optional[Pattern] = None,
        escalate_to: Optional[str] = None,
        require_context: Optional[Pattern] = None,
        redact_match: bool = False,
        negation_aware: bool = False,
    ):
        self.id = rule_id
        self.severity = severity
        self.category = category
        self.title = title
        self.regex = re.compile(pattern, flags)
        # Whole-file prefilter (MULTILINE so "^" anchors still work) lets most rules skip most files.
        self.prefilter = re.compile(pattern, flags | re.MULTILINE)
        self.hints: Tuple[str, ...] = ()
        self.advice = advice
        self.applies_to = applies_to
        self.suppress_if = suppress_if
        self.escalate_if = escalate_if
        self.escalate_to = escalate_to
        self.require_context = require_context
        self.redact_match = redact_match
        self.negation_aware = negation_aware


I = re.IGNORECASE

RULES: List[Rule] = [
    # ---------------- critical: broken today ----------------
    Rule("prestandard-pq", "critical", "pq-prestandard",
         "Pre-standard post-quantum name (Kyber/Dilithium/SPHINCS+/Falcon draft)",
         r"\b(?:x25519kyber768\w*|kyber(?:512|768|1024)?|dilithium[235]?|sphincs(?:\+|plus)?)\b",
         "Pre-standard versions are not interoperable with FIPS 203/204/205. Replace with "
         "ML-KEM / ML-DSA / SLH-DSA and plan dual-read for data made with the draft.",
         ("code", "config", "manifest"), I),
    Rule("jwt-alg-none", "critical", "signature",
         "JWT 'none' algorithm accepted or used",
         r"""\balg(?:orithms?)?["']?\s*(?:[:=]|===?|!==?|==)\s*\[?\s*["']none["']|["']none["']\s*(?:===?|==)\s*\w*\.?alg\b""",
         "Remove 'none'. Verifiers must use an explicit allow-list per key.", ("code", "config"), I),
    Rule("legacy-tls", "critical", "protocol",
         "Legacy TLS/SSL version enabled or referenced (SSLv2/3, TLS 1.0/1.1)",
         r"\b(?:SSLv[23]|TLSv1(?:\.[01])?(?![.\d_])|TLSv1_1|VersionTLS1[01]|PROTOCOL_TLSv1(?:_1)?\b|"
         r"PROTOCOL_SSLv[23]\b|SslProtocols\.(?:Tls|Tls11|Ssl3|Ssl2)\b|TLS1_VERSION|TLS1_1_VERSION|"
         r"SSL3_VERSION)",
         "Require TLS 1.2+ (TLS 1.3 needed for hybrid ML-KEM groups).", ("code", "config"),
         negation_aware=True),
    Rule("weak-cipher-des", "critical", "symmetric",
         "DES / 3DES",
         r"(?:\b3des\b|\btriple_?des\b|\bdes-?ede3?\b|\bdesede\b|\bdes-(?:cbc|ecb|cfb|ofb)\b|"
         r"\bEVP_des_|crypto/des\b|\bDES\.Create\b|\bTripleDES\b|[\"']DES/|\bDES3\b|"
         r"Cipher\s+import\s+DES\b|\bDESCryptoServiceProvider\b)",
         "Replace with AES-256-GCM or ChaCha20-Poly1305; keep a decrypt-only legacy path for old data.",
         ("code", "config"), I),
    Rule("weak-cipher-rc4", "critical", "symmetric", "RC4 / ARC4",
         r"\b(?:rc4|arc4|arcfour)\b|\bEVP_rc4\b",
         "Replace with AES-256-GCM or ChaCha20-Poly1305.", ("code", "config"), I),
    Rule("ecb-mode", "critical", "symmetric", "ECB mode (or Java 'AES' default = ECB)",
         r"(?:\bMODE_ECB\b|\bmodes\.ECB\(|/ECB/|\bCipherMode\.ECB\b|\baes-\d{3}-ecb\b|\bEVP_aes_\d+_ecb\b|"
         r"\bNewECB\w*|Cipher\.getInstance\(\s*\"AES\"\s*\))",
         "Use an AEAD mode: AES-256-GCM (or GCM-SIV) / ChaCha20-Poly1305.", ("code", "config"), I),
    Rule("ssh-dss", "critical", "signature", "ssh-dss (DSA) SSH keys/algorithms",
         r"\bssh-dss\b", "Remove DSA SSH keys and algorithms.", ("code", "config", "keyfile"), I),
    Rule("weak-hash-md5", "low", "hash", "MD5 (critical if used for security)",
         r"(?<![A-Za-z0-9_])md5(?![0-9a-z])|\bEVP_md5\b",
         "Fine for cache keys/ETags/checksums. For signatures, passwords, MACs or integrity "
         "against attackers: use SHA-384/SHA-512/SHA3 (HMAC-SHA-256 for MACs, argon2id for passwords).",
         ("code", "config"), I, escalate_if=SECURITY_CONTEXT, escalate_to="critical"),
    Rule("weak-hash-sha1", "low", "hash", "SHA-1 (critical if used for security)",
         r"(?<![A-Za-z0-9_])sha[-_]?1(?![0-9])|hmac[-_]?sha1(?![0-9])|\bEVP_sha1\b",
         "Fine for git object IDs and non-security checksums. For signatures, certificates, "
         "passwords or new MACs: use SHA-384+ (HMAC-SHA-256+).",
         ("code", "config"), I, escalate_if=SECURITY_CONTEXT, escalate_to="critical"),

    # ---------------- high: harvest-now-decrypt-later exposure ----------------
    Rule("rsa-encryption", "high", "key-transport",
         "RSA encryption / key wrapping (quantum-vulnerable confidentiality)",
         r"(?:publicEncrypt|privateDecrypt|EncryptOAEP|DecryptOAEP|EncryptPKCS1v15|DecryptPKCS1v15|"
         r"padding\.OAEP|PKCS1_OAEP|PKCS1_v1_5|\bRSA-OAEP(?:-\d+)?\b|\bRSA1_5\b|RSA/ECB/|RSA/NONE/|"
         r"RSAEncryptionPadding|RSA_public_encrypt|RSA_private_decrypt|openssl_public_encrypt|"
         r"openssl_private_decrypt|\bOaep::new|Pkcs1v15Encrypt|\bpublic_encrypt\b|\bprivate_decrypt\b|"
         r"RSAES_OAEP_SHA_(?:1|256)|RSA_DECRYPT_OAEP\w*|RSA_OAEP_\d+)",
         "Harvest-now-decrypt-later risk. Move to hybrid ML-KEM-768 (+X25519) + AES-256-GCM, or "
         "symmetric KMS envelope encryption. Keep RSA decrypt for old data until re-encrypted.",
         ("code", "config"), I),
    Rule("ecdh-dh", "high", "key-exchange",
         "ECDH / X25519 / DH / ECIES / sealed boxes (quantum-vulnerable key agreement)",
         r"(?:(?-i:\bECDHE?\b)|ECDH-ES|createECDH|ECDiffieHellman|KeyAgreement\.getInstance|"
         r"\bX25519\b|\bX448\b|x25519_dalek|\bcurve25519\b|crypto_box(?:_seal|_easy|_open)?\b|"
         r"crypto_scalarmult|\bSealedBox\b|sealed_?box|nacl\.public|nacl/box|"
         r"\bdiffieHellman\b|createDiffieHellman|(?-i:\bDHE\b)|ecdh\.(?:P256|P384|P521|X25519)|"
         r"ring::agreement|\bECIES\b|\bXDH\b|EVP_PKEY_X25519|EVP_PKEY_DH\b|ECDH_compute_key|"
         r"DH_compute_key|X25519PrivateKey|X25519PublicKey|ec\.ECDH|DHKEM|tweetnacl.*\bbox\b|"
         r"\bnacl\.box\b|sodium_crypto_box|RbNaCl::Box|KEY_AGREEMENT)",
         "Harvest-now-decrypt-later risk. Use hybrid ML-KEM (X25519MLKEM768 in TLS; library hybrid "
         "KEM / HPKE PQ suite / X-Wing for app-level encryption).",
         ("code", "config"), I, suppress_if=PQ_OR_CIPHER),
    Rule("tls-groups-pinned", "high", "tls-config",
         "TLS curve/group list set without a hybrid ML-KEM group",
         r"(?:ssl_ecdh_curve|\becdhCurve\b|\becdh_curves?\b|set_ecdh_curve|CurvePreferences|"
         r"curvePreferences|jdk\.tls\.namedGroups|setNamedGroups|SSL_CTX_set1_(?:curves|groups)(?:_list)?|"
         r"ssl-default-(?:bind|server)-curves|SSLOpenSSLConfCmd\s+(?:Groups|Curves)|\bkx_groups\b|"
         r"ssl-ecdh-curve|\bset_groups\b|DEFAULT_ECDH_CURVE|\bssl_groups\b|"
         r"(?-i:^\s*Groups\s*=\s*[\w:-]*(?:X25519|X448|P-\d{3}|secp|prime|ffdhe)))",
         "Put X25519MLKEM768 first (keep X25519 fallback), or remove the override so the PQ-capable "
         "library default applies.",
         ("code", "config"), I, suppress_if=re.compile(r"(?i)mlkem|\bauto\b")),
    Rule("ssh-kex-pinned", "high", "ssh-config",
         "SSH KexAlgorithms pinned without a post-quantum hybrid",
         r"\bKexAlgorithms\b|\bkex_algorithms\b",
         "Delete the pin (OpenSSH 10+ defaults to mlkem768x25519-sha256) or put "
         "mlkem768x25519-sha256,sntrup761x25519-sha512 first.",
         ("code", "config"), I, suppress_if=re.compile(r"(?i)mlkem|sntrup")),
    Rule("godebug-pq-off", "high", "tls-config", "Go GODEBUG disables post-quantum TLS",
         r"tls(?:secp)?mlkem\s*=\s*0|tlskyber\s*=\s*0",
         "Remove it so Go's default hybrid ML-KEM key exchange applies.", ("code", "config")),
    Rule("pgp-encrypt", "high", "key-transport", "PGP/GPG public-key encryption",
         r"(?:\bgpg2?\s+[^\n]*(?:--encrypt\b|\s-e\b|--recipient\b)|openpgp\.encrypt\b|"
         r"\bpgp\.encrypt\b|gpg\.encrypt\b|encrypt_file\()",
         "Archives/backups encrypted to RSA/ECC PGP keys are harvest-now targets. Use symmetric KMS "
         "keys or an OpenPGP implementation with ML-KEM composite encryption.",
         ("code", "config"), I),
    Rule("private-key-inline", "high", "secret",
         "Private key material embedded in a file (value not shown)",
         r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED |PGP )?PRIVATE KEY(?: BLOCK)?-----",
         "Do not read or print it. Tell the user: move it to a secret manager and rotate it.",
         ("code", "config", "doc"), 0, redact_match=True),

    # ---------------- medium: signatures / authentication ----------------
    Rule("rsa-keys-signatures", "medium", "signature",
         "RSA keys / signatures (high if the key is used for encryption)",
         r"(?:generateKeyPair(?:Sync)?\(\s*[\"']rsa|rsa\.GenerateKey|rsa\.generate_private_key|"
         r"\bRSA\.generate\b|\bRSA\.Create\b|RSACryptoServiceProvider|"
         r"KeyPairGenerator\.getInstance\(\s*\"RSA\"|SignPKCS1v15|SignPSS|\bSHA\d+with(?:RSA|RSAandMGF1)\b|"
         r"\bRSASSA|\bRS(?:256|384|512)\b|\bPS(?:256|384|512)\b|\brsa-sha2-\d+\b|\bRSA_sign\b|"
         r"EVP_PKEY_RSA\b|OPENSSL_KEYTYPE_RSA|RsaPrivateKey|from\s+Crypto\.PublicKey\s+import\s+RSA|"
         r"OpenSSL::PKey::RSA|new\s+NodeRSA|RSASignaturePadding|ring::signature::RSA|"
         r"SecurityAlgorithms\.Rsa|JWSAlgorithm\.(?:RS|PS)\d+|SignatureAlgorithm\.(?:RS|PS)\d+|"
         r"\bssh-rsa\b|openssl\s+genrsa|\bRSA_\d{4}\b|-newkey\s+rsa)",
         "Signatures: plan ML-DSA-65 behind an algorithm ID (verify both, then sign new). "
         "If this key encrypts/wraps data, treat it as high (harvest-now risk).",
         ("code", "config", "keyfile"), I, suppress_if=PQ_OR_CIPHER),
    Rule("ec-signatures", "medium", "signature",
         "ECDSA / EdDSA / named curves (quantum-vulnerable signatures)",
         r"(?:\bECDSA\b|\becdsa\.|\bES(?:256|384|512)K?\b|\bEdDSA\b|\bEd25519\b|\bEd448\b|ed25519_dalek|"
         r"Ed25519PrivateKey|ec\.generate_private_key|generateKeyPair(?:Sync)?\(\s*[\"'](?:ec|ed25519|ed448)[\"']|"
         r"KeyPairGenerator\.getInstance\(\s*\"(?:EC|Ed25519|Ed448|EdDSA)\"|\bSHA\d+withECDSA\b|"
         r"ECDsa\.Create|\bsecp256k1\b|\bsecp256r1\b|\bprime256v1\b|\bsecp384r1\b|\bsecp521r1\b|"
         r"\bP-(?:256|384|521)\b|\bcrypto_sign(?:_detached|_keypair)?\b|nacl\.signing|"
         r"require\(\s*[\"']elliptic[\"']\s*\)|from\s+[\"']elliptic[\"']|SecurityAlgorithms\.Ecdsa|"
         r"JWSAlgorithm\.(?:ES\d+|EdDSA)|SignatureAlgorithm\.ES\d+|\becdsa-sha2-nistp\d+\b|"
         r"\bssh-ed25519\b|EVP_PKEY_EC\b|OPENSSL_KEYTYPE_EC|\bECC_NIST_P\d+\b|\bECC_SECG_P256K1\b|"
         r"openssl\s+ecparam)",
         "Plan ML-DSA-65 (SLH-DSA for long-lived roots) behind an algorithm ID; verify both, sign new. "
         "Short-lived auth signatures are lower priority than key exchange.",
         ("code", "config", "keyfile"), I, suppress_if=PQ_OR_CIPHER),
    Rule("dsa", "medium", "signature", "DSA signatures (deprecated)",
         r"(?<![-_A-Za-z0-9])DSA(?![-_A-Za-z0-9])|crypto/dsa\b|\bdsa\.GenerateKey|\bSHA\d*withDSA\b|"
         r"dsa\.generate_private_key",
         "DSA is deprecated (FIPS 186-5). Move to ML-DSA (or Ed25519/ECDSA as an interim behind an algorithm ID).",
         ("code", "config"), 0, suppress_if=re.compile(r"(?i)(?:ml|slh|ec|ed|fn)-?dsa")),
    Rule("cert-or-key-generation", "medium", "pki",
         "Certificate / key generation commands or APIs",
         r"(?:x509\.CreateCertificate|X509v3CertificateBuilder|x509\.CertificateBuilder\(|"
         r"openssl\s+req\s|ssh-keygen\s+[^\n]*-t\s*(?:rsa|ecdsa|ed25519|dsa)\b|"
         r"CertificateRequest\(|cfssl\s+gencert|step\s+certificate\s+create)",
         "Check the key algorithm. Internal PKI you control can move to ML-DSA (root first); public "
         "WebPKI certs stay RSA/ECDSA for now (TODO(pqc)).",
         ("code", "config"), I, suppress_if=PQ_LINE),
    Rule("kms-asymmetric-spec", "medium", "kms",
         "Cloud KMS asymmetric key spec (high if used for ENCRYPT_DECRYPT / KEY_AGREEMENT)",
         r"(?:customer_master_key_spec|key_spec|KeySpec|keySpec|algorithm)\s*[=:]\s*[\"']?"
         r"(?:RSA_\d+|ECC_\w+|RSA_DECRYPT_\w+|RSA_SIGN_\w+|EC_SIGN_\w+)",
         "Use symmetric KMS keys for data encryption; ML-DSA key specs for signing where the KMS offers them.",
         ("code", "config"), I),
    Rule("pq-prototype-lib", "medium", "library",
         "liboqs / oqs-provider (research/prototyping library)",
         r"(?:\bliboqs\w*|oqs-?provider|open-quantum-safe|^\s*import\s+oqs\b|^\s*from\s+oqs\b)",
         "liboqs states it is not recommended for production. Use OpenSSL 3.5+, BoringSSL/AWS-LC, "
         "or your language's standard library for production.",
         ("code", "config", "manifest"), I),
    Rule("insecure-random", "medium", "randomness",
         "Non-cryptographic RNG used near security-sensitive values",
         r"(?:Math\.random\(\)|\brandom\.(?:random|randint|choice|choices|getrandbits|randrange)\(|"
         r"new\s+Random\(|java\.util\.Random\b|\brand\.(?:Intn|Int|Read|Seed)\(|\"math/rand(?:/v2)?\"|"
         r"\bmt_rand\(|\brand\(\)|\bsrand\(|\bRandom\.new\b|System\.Random\b)",
         "Use the OS CSPRNG (crypto/rand, secrets, crypto.randomBytes/getRandomValues, SecureRandom, "
         "RandomNumberGenerator).",
         ("code",), 0, require_context=RANDOM_CONTEXT),

    # ---------------- low ----------------
    Rule("cbc-unauthenticated", "low", "symmetric",
         "CBC mode (no built-in integrity; padding-oracle risk unless MAC'd)",
         r"(?:\baes-\d{3}-cbc\b|/CBC/|\bMODE_CBC\b|\bmodes\.CBC\(|\bCipherMode\.CBC\b|\bEVP_aes_\d+_cbc\b|NewCBC(?:En|De)crypter)",
         "Not a quantum issue. Use an AEAD (AES-256-GCM / ChaCha20-Poly1305) for new data; keep a "
         "decrypt-only path for old records.", ("code", "config"), I, suppress_if=CIPHER_LINE),
    Rule("aes-128", "low", "symmetric", "AES-128 (fine today; AES-256 for new/long-lived data, CNSA 2.0)",
         r"(?:\baes-?128\w*|\bAES_128\w*|\bAes128\w*|EVP_aes_128_\w+|bit_length\s*=\s*128|"
         r"keySize\s*[:=]\s*128\b|key_size\s*=\s*128\b|\bA128(?:GCM|CBC-HS256|KW)\b)",
         "Not broken by quantum computers in practice. Use AES-256 for new code and long-lived data.",
         ("code", "config"), I, suppress_if=CIPHER_LINE),

    # ---------------- info: post-quantum already present ----------------
    Rule("pq-present", "info", "pq",
         "Post-quantum algorithm already referenced",
         r"(?:\bml-?kem(?:-?(?:512|768|1024))?\b|\bmlkem\w*|\bml-?dsa(?:-?(?:44|65|87))?\b|\bmldsa\w*|"
         r"\bslh-?dsa[\w-]*|\bx-?wing\b|sntrup761\w*|X25519MLKEM768|SecP256r1MLKEM768|SecP384r1MLKEM1024)",
         "Good. Confirm the library is vetted and that classical fallback/dual-read is intentional.",
         ("code", "config", "manifest"), I),
]

# Literal keywords (lowercase). Every possible match of a rule contains at least one of its hints,
# so a line/file without any hint can skip that rule's (slow, case-insensitive) regex entirely.
# tests/test_pqc_scan.py verifies that hints never change results.
RULE_HINTS = {
    "prestandard-pq": ("kyber", "dilithium", "sphincs"),
    "jwt-alg-none": ("none",),
    "legacy-tls": ("sslv", "tlsv1", "versiontls1", "protocol_", "sslprotocols", "tls1_", "ssl3_"),
    "weak-cipher-des": ("3des", "triple", "des-", "desede", "evp_des", "crypto/des", "des.create",
                        "des/", "des3", "import des", "descryptoserviceprovider"),
    "weak-cipher-rc4": ("rc4", "arcfour"),
    "ecb-mode": ("ecb", "getinstance("),
    "ssh-dss": ("ssh-dss",),
    "weak-hash-md5": ("md5",),
    "weak-hash-sha1": ("sha1", "sha-1", "sha_1"),
    "rsa-encryption": ("encrypt", "decrypt", "oaep", "pkcs1", "rsa"),
    "ecdh-dh": ("ecdh", "x25519", "x448", "curve25519", "crypto_box", "scalarmult", "sealed", "nacl",
                "diffie", "dhe", "agreement", "ecies", "xdh", "evp_pkey_dh", "dh_compute", "dhkem", "box"),
    "tls-groups-pinned": ("curve", "groups"),
    "ssh-kex-pinned": ("kex",),
    "godebug-pq-off": ("tlsmlkem", "tlssecpmlkem", "tlskyber"),
    "pgp-encrypt": ("gpg", "pgp", "encrypt_file"),
    "private-key-inline": ("private key",),
    "rsa-keys-signatures": ("rsa", "signpkcs1", "signpss", "rs256", "rs384", "rs512", "ps256", "ps384", "ps512"),
    "ec-signatures": ("ecdsa", "es256", "es384", "es512", "eddsa", "ed25519", "ed448", "ec.generate", "'ec'",
                      '"ec"', "secp", "prime256", "p-256", "p-384", "p-521", "crypto_sign", "nacl.signing",
                      "elliptic", "nistp", "evp_pkey_ec", "keytype_ec", "ecc_", "ecparam"),
    "dsa": ("dsa",),
    "cert-or-key-generation": ("x509", "certificate", "openssl", "ssh-keygen", "cfssl"),
    "kms-asymmetric-spec": ("rsa_", "ecc_", "ec_sign"),
    "pq-prototype-lib": ("oqs", "open-quantum-safe"),
    "insecure-random": ("random", "rand.", "math/rand", "mt_rand", "rand(", "srand("),
    "aes-128": ("128",),
    "cbc-unauthenticated": ("cbc",),
    "pq-present": ("kem", "dsa", "wing", "sntrup"),
}
for _r in RULES:
    _r.hints = RULE_HINTS.get(_r.id, ())

# Dependencies: (ecosystem manifests, regex for package name, severity, note)
DEP_MANIFESTS = {
    "npm": {"package.json"},
    "python": {"requirements.txt", "requirements-dev.txt", "requirements.in", "pyproject.toml",
               "pipfile", "setup.py", "setup.cfg", "environment.yml"},
    "go": {"go.mod"},
    "rust": {"cargo.toml"},
    "java": {"pom.xml", "build.gradle", "build.gradle.kts", "libs.versions.toml"},
    "ruby": {"gemfile", "*.gemspec"},
    "php": {"composer.json"},
    "dotnet": {"*.csproj", "*.fsproj", "*.vbproj", "packages.config", "directory.packages.props"},
}

DEPENDENCIES = {
    "npm": [
        ("node-rsa", "medium", "Classical RSA only; move RSA use behind the crypto module, plan ML-KEM/ML-DSA."),
        ("ursa", "medium", "Unmaintained RSA library; replace with node:crypto."),
        ("elliptic", "medium", "Classical ECC; has had signature-malleability CVEs; prefer node:crypto."),
        ("eccrypto", "high", "ECIES encryption (harvest-now risk); move to hybrid ML-KEM."),
        ("tweetnacl", "medium", "X25519/Ed25519 only; box() is harvest-now exposed."),
        ("libsodium-wrappers", "medium", "crypto_box / sealed boxes are harvest-now exposed; no ML-KEM."),
        ("crypto-js", "low", "Discontinued; passphrase AES uses an MD5-based KDF. Use node:crypto/WebCrypto."),
        ("node-forge", "low", "Pure-JS crypto; prefer native node:crypto for new code."),
        ("jsonwebtoken", "info", "Check alg (RS/ES/PS = classical); no ML-DSA support known."),
        ("jose", "info", "Check alg values and whether the installed version supports ML-DSA (RFC 9964)."),
        ("openpgp", "info", "Check whether v6 + PQC (ML-KEM composite) encryption is available/used."),
        ("crystals-kyber", "critical", "Pre-standard Kyber; not FIPS 203 ML-KEM."),
        ("pqc-kyber", "critical", "Pre-standard Kyber; not FIPS 203 ML-KEM."),
        ("@noble/post-quantum", "info", "Pure-JS PQ; review audit status for the algorithms used; pin versions."),
        ("@noble/curves", "info", "Classical ECC (secp256k1/P-256/ed25519/x25519); check uses."),
        ("@noble/ed25519", "info", "Ed25519 signatures (classical)."),
    ],
    "python": [
        ("pycrypto", "critical", "Dead project with known vulnerabilities; use pyca/cryptography."),
        ("pycryptodome", "info", "Check RSA/ECC/ECB/DES uses; no ML-KEM/ML-DSA."),
        ("pycryptodomex", "info", "Check RSA/ECC/ECB/DES uses; no ML-KEM/ML-DSA."),
        ("rsa", "medium", "Pure-Python RSA; replace with pyca/cryptography; plan ML-KEM/ML-DSA."),
        ("ecdsa", "medium", "Pure-Python ECDSA (timing side channels per its README); use pyca/cryptography."),
        ("pynacl", "medium", "X25519/Ed25519; Box/SealedBox are harvest-now exposed."),
        ("cryptography", "info", "ML-KEM/ML-DSA need >=48 with OpenSSL 3.5+ (>=47 on AWS-LC/BoringSSL)."),
        ("pyopenssl", "info", "Check TLS context options and key types."),
        ("pyjwt", "info", "Check algorithms; RS/ES/PS/EdDSA are classical."),
        ("python-jose", "info", "Check algorithms; consider maintained alternatives (joserfc, authlib)."),
        ("paramiko", "info", "Check KEX support for mlkem768x25519-sha256 / sntrup761."),
        ("m2crypto", "info", "Check algorithms; consider pyca/cryptography."),
        ("liboqs-python", "medium", "Prototype-only library (liboqs)."),
        ("kyber-py", "critical", "Educational pure-Python Kyber/ML-KEM; not for production."),
        ("dilithium-py", "critical", "Educational pure-Python Dilithium/ML-DSA; not for production."),
        ("pqcrypto", "medium", "Check provenance and maintenance; prefer pyca/cryptography >=48."),
    ],
    "go": [
        ("golang.org/x/crypto", "info", "Check ssh, nacl/box, curve25519, ed25519 uses."),
        ("github.com/golang-jwt/jwt", "info", "Check SigningMethod (RS/ES/PS/EdDSA are classical)."),
        ("github.com/cloudflare/circl", "info", "Has PQ (ML-KEM/ML-DSA/X-Wing); prefer stdlib crypto/mlkem, crypto/mldsa where available."),
        ("github.com/open-quantum-safe/liboqs-go", "medium", "Prototype-only library (liboqs)."),
    ],
    "rust": [
        ("rsa", "medium", "Classical RSA (and had the Marvin timing issue); plan ML-KEM/ML-DSA."),
        ("x25519-dalek", "high", "X25519 key agreement (harvest-now risk); hybrid with ML-KEM."),
        ("ed25519-dalek", "medium", "Ed25519 signatures (classical)."),
        ("p256", "medium", "Classical P-256."),
        ("p384", "medium", "Classical P-384."),
        ("k256", "medium", "Classical secp256k1."),
        ("ring", "info", "ring has no ML-KEM; rustls PQ needs the aws-lc-rs provider."),
        ("aws-lc-rs", "info", "Provides ML-KEM (and ML-DSA in recent versions)."),
        ("jsonwebtoken", "info", "Check algorithms; RS/ES/PS/EdDSA are classical."),
        ("crypto_box", "high", "X25519 box encryption (harvest-now risk)."),
        ("pqcrypto", "medium", "Check provenance/maintenance; prefer aws-lc-rs."),
        ("oqs", "medium", "Prototype-only library (liboqs)."),
    ],
    "java": [
        (r"bcprov[\w.-]*", "info", "Bouncy Castle: has ML-KEM/ML-DSA/SLH-DSA in recent versions; check version and uses."),
        (r"bcpkix[\w.-]*", "info", "Bouncy Castle PKIX: check certificate key algorithms."),
        (r"jjwt[\w.-]*", "info", "Check SignatureAlgorithm (RS/ES/PS = classical)."),
        (r"nimbus-jose-jwt", "info", "Check JWSAlgorithm; check ML-DSA support in installed version."),
        (r"java-jwt", "info", "Check Algorithm (RSA/ECDSA = classical)."),
        (r"jsch", "info", "Check KEX support for PQ hybrids."),
        (r"liboqs-java", "medium", "Prototype-only library (liboqs)."),
    ],
    "ruby": [
        ("rbnacl", "medium", "X25519/Ed25519; Box is harvest-now exposed."),
        ("jwt", "info", "Check algorithms (RS/ES/PS/EdDSA are classical)."),
        ("ed25519", "medium", "Ed25519 signatures (classical)."),
        ("net-ssh", "info", "Check KEX support for PQ hybrids."),
    ],
    "php": [
        ("phpseclib/phpseclib", "info", "Check RSA/EC uses."),
        ("firebase/php-jwt", "info", "Check algorithms (RS/ES = classical)."),
        ("lcobucci/jwt", "info", "Check signers (RSA/ECDSA = classical)."),
        ("paragonie/sodium_compat", "medium", "crypto_box / sealed boxes are harvest-now exposed."),
    ],
    "dotnet": [
        ("BouncyCastle.Cryptography", "info", "Check version for ML-KEM/ML-DSA; check uses."),
        ("Portable.BouncyCastle", "low", "Old BC fork; move to BouncyCastle.Cryptography."),
        ("System.IdentityModel.Tokens.Jwt", "info", "Check SecurityAlgorithms (Rsa*/Ecdsa* = classical)."),
        ("jose-jwt", "info", "Check algorithms."),
        ("SSH.NET", "info", "Check KEX support for PQ hybrids."),
    ],
}

# --------------------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------------------

_SECRET_KV = re.compile(
    r"(?i)\b([\w.-]*(?:secret|passw(?:or)?d|pwd|token|api[_-]?key|private[_-]?key|access[_-]?key|"
    r"client[_-]?secret|credential|auth[_-]?key|signing[_-]?key|encryption[_-]?key)[\w.-]*)"
    r"(\s*[:=]\s*|\"\s*:\s*)([\"']?)([^\"'\s,;}]+)"
)
_LONG_BLOB = re.compile(r"[A-Za-z0-9+/_=-]{40,}")
_HEX_BLOB = re.compile(r"\b[0-9a-fA-F]{32,}\b")


def _redact_kv(m) -> str:
    quote, value = m.group(3), m.group(4)
    # Unquoted short words are code ("token = new Foo()"), not secrets; quoted or long values are redacted.
    if not quote and (len(value) < 8 or "(" in value or value.lower() in {"none", "null", "true", "false", "undefined"}):
        return m.group(0)
    return m.group(1) + m.group(2) + quote + "[REDACTED]"


def redact(line: str, max_len: int = 180) -> str:
    out = _SECRET_KV.sub(_redact_kv, line)
    out = _LONG_BLOB.sub("[REDACTED]", out)
    out = _HEX_BLOB.sub("[REDACTED]", out)
    out = out.strip()
    if len(out) > max_len:
        out = out[: max_len - 1] + "…"
    return out


# --------------------------------------------------------------------------------------
# Scanning
# --------------------------------------------------------------------------------------


class Finding:
    __slots__ = ("rule", "severity", "category", "title", "path", "line", "snippet", "advice")

    def __init__(self, rule, severity, category, title, path, line, snippet, advice):
        self.rule = rule
        self.severity = severity
        self.category = category
        self.title = title
        self.path = path
        self.line = line
        self.snippet = snippet
        self.advice = advice

    def as_dict(self) -> Dict:
        return {k: getattr(self, k) for k in self.__slots__}


def load_ignore(root: str, ignore_file: Optional[str]) -> List[Tuple[str, Optional[int]]]:
    path = ignore_file or os.path.join(root, ".pqcignore")
    entries: List[Tuple[str, Optional[int]]] = []
    if not os.path.isfile(path):
        return entries
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            item = raw.split("#", 1)[0].strip()
            if not item:
                continue
            m = re.match(r"^(.*?):(\d+)$", item)
            if m:
                entries.append((m.group(1), int(m.group(2))))
            else:
                entries.append((item, None))
    return entries


def is_ignored(rel: str, line: Optional[int], ignores: List[Tuple[str, Optional[int]]]) -> bool:
    for pattern, pline in ignores:
        if fnmatch.fnmatch(rel, pattern) or rel == pattern or rel.startswith(pattern.rstrip("/") + "/"):
            if pline is None or pline == line:
                return True
    return False


def classify(name: str) -> Optional[str]:
    lower = name.lower()
    if lower in SKIP_FILES or SKIP_FILE_RE.search(lower):
        return None
    if ENV_FILE_RE.match(name):
        # .env.example / .env.sample etc. are committed templates (no real values): scan as config.
        return "config" if ENV_SAFE_RE.search(name) else "envfile"
    if lower in PRIVATE_KEY_NAMES:
        return "keyfile"
    _, ext = os.path.splitext(lower)
    if ext in KEY_EXT:
        return "keyfile"
    for eco, names in DEP_MANIFESTS.items():
        for n in names:
            if fnmatch.fnmatch(lower, n):
                return "manifest:" + eco
    if lower.startswith("requirements") and lower.endswith(".txt"):
        return "manifest:python"
    if ext in CODE_EXT:
        return "code"
    if lower in CONFIG_NAMES or ext in CONFIG_EXT or lower.startswith("dockerfile") \
            or lower.endswith("_config") or lower.startswith("nginx") and ext in {".conf", ""}:
        return "config"
    if ext in DOC_EXT:
        return "doc"
    return None


def iter_files(root: str, include_tests: bool, include_vendor: bool, include_docs: bool,
               stats: Dict[str, int]) -> Iterable[Tuple[str, str, str]]:
    for dirpath, dirnames, filenames in os.walk(root):
        keep = []
        for d in dirnames:
            if d in SKIP_DIRS or (d.startswith(".") and d not in {".github", ".gitlab", ".circleci", ".devcontainer", ".ssh", ".config"}):
                continue
            if not include_vendor and d in VENDOR_DIRS:
                stats["skipped_vendor_dirs"] += 1
                continue
            if not include_tests and d.lower() in TEST_DIRS:
                stats["skipped_test_dirs"] += 1
                continue
            keep.append(d)
        dirnames[:] = sorted(keep)
        for fn in sorted(filenames):
            kind = classify(fn)
            if kind is None:
                continue
            if kind == "doc" and not include_docs:
                continue
            if not include_tests and TEST_FILE_RE.search(fn):
                stats["skipped_test_files"] += 1
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            yield full, rel, kind


def read_text(path: str) -> Optional[str]:
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return None
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def pem_label(path: str) -> Optional[str]:
    """Return only the PEM/SSH type label from the first line. Never returns key material."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(120)
    except OSError:
        return None
    text = head.decode("ascii", errors="replace")
    m = re.search(r"-----BEGIN ([A-Z0-9 ]{3,40})-----", text)
    if m:
        return m.group(1)
    m = re.match(r"(ssh-(?:rsa|dss|ed25519)|ecdsa-sha2-nistp\d+|sk-[\w@.-]+)\s", text)
    if m:
        return m.group(1)
    return None


def scan_keyfile(full: str, rel: str) -> List[Finding]:
    name = os.path.basename(rel).lower()
    _, ext = os.path.splitext(name)
    label = pem_label(full) if ext not in {".p12", ".pfx", ".jks", ".keystore", ".der", ".gpg"} else None
    if name in PRIVATE_KEY_NAMES or (label and "PRIVATE KEY" in label) or ext in {".ppk", ".p8"}:
        return [Finding("private-key-file", "high", "secret", "Private key file in the repository (not read)",
                        rel, None, label or ext or name,
                        "Do not open or print it. Tell the user: remove from the repo, move to a secret "
                        "manager, rotate the key, and purge it from git history if it was committed.")]
    if ext in {".p12", ".pfx", ".jks", ".keystore"}:
        return [Finding("keystore-file", "high", "secret", "Keystore file in the repository (not read)",
                        rel, None, ext,
                        "May contain private keys. Do not open it. Tell the user to move it to a secret "
                        "manager and rotate if it is real.")]
    if label:
        sev = "critical" if label == "ssh-dss" else "info"
        return [Finding("key-material-file", sev, "pki", "Certificate / public key file",
                        rel, None, label,
                        "Check its algorithm (e.g. `openssl x509 -noout -text -in FILE | grep 'Public Key Algorithm'`). "
                        "Public WebPKI certs stay RSA/ECDSA for now; internal PKI can plan ML-DSA.")]
    return []


# Per-ecosystem line templates; {n} is the (escaped or regex) package name.
DEP_TEMPLATES = {
    "npm": r"\"{n}\"\s*:",
    "python": r"(?:^|[\s\"'\[,(])(?:{n})\s*(?:\[|[<>=!~;@]|[\"',\])]|$)",
    "go": r"(?:^|\s)(?:{n})(?:/v\d+)?(?:\s|$)",
    "rust": r"^\s*(?:\[[\w.-]*dependencies\.)?\"?(?:{n})\"?\s*[=\]]",
    "java": r"<artifactId>\s*(?:{n})\s*</artifactId>|[\"'][\w.-]+:(?:{n})(?::|[\"'])",
    "ruby": r"^\s*(?:gem|spec\.add_(?:runtime_|development_)?dependency)\s*\(?\s*[\"'](?:{n})[\"']",
    "php": r"\"(?:{n})\"\s*:",
    "dotnet": r"(?:Include|id)\s*=\s*\"(?:{n})\"",
}

# When a rule on the left matches a line, the rules on the right are not reported for that line.
SUPERSEDES = {
    "private-key-inline": {"*"},
    "tls-groups-pinned": {"ecdh-dh", "ec-signatures"},
    "ssh-kex-pinned": {"ecdh-dh", "ec-signatures"},
    "kms-asymmetric-spec": {"rsa-keys-signatures", "ec-signatures"},
    "rsa-encryption": {"rsa-keys-signatures", "weak-hash-sha1"},  # OAEP's hash is part of the RSA finding
    "ecdh-dh": {"ec-signatures"},  # a curve name on a key-agreement line is not a signature
    "prestandard-pq": {"pq-present"},
}


def scan_manifest(text: str, rel: str, eco: str) -> List[Finding]:
    found: List[Finding] = []
    lines = text.splitlines()
    template = DEP_TEMPLATES[eco]
    for name, sev, note in DEPENDENCIES.get(eco, []):
        is_regex = any(ch in name for ch in "\\[]*+")
        body = name if is_regex else re.escape(name)
        rx = re.compile(template.replace("{n}", body), re.IGNORECASE)
        for i, line in enumerate(lines, 1):
            if rx.search(line):
                found.append(Finding("dependency", sev, "dependency", "Crypto dependency: " + name.replace("\\", ""),
                                     rel, i, redact(line), note))
                break
    return found


def _first_match(rule: Rule, line: str):
    if not rule.negation_aware:
        return rule.regex.search(line)
    for m in rule.regex.finditer(line):
        before = line[max(0, m.start() - 3):m.start()]
        if before.endswith(("-", "!", "NO_", "no_", "No_")):
            continue  # e.g. "-TLSv1", "!SSLv3", "OP_NO_TLSv1" disable the protocol
        return m
    return None


def scan_text(text: str, rel: str, kind: str) -> List[Finding]:
    findings: List[Finding] = []
    if IGNORE_FILE_MARKER in text:
        return findings
    lines = text.splitlines()
    if kind == "doc":  # opt-in (--include-docs): apply code/config rules to prose and snippets
        applicable = [r for r in RULES if {"code", "config", "doc"} & set(r.applies_to)]
    else:
        applicable = [r for r in RULES if kind in r.applies_to]
    lower = text.lower()
    applicable = [r for r in applicable if not r.hints or any(h in lower for h in r.hints)]
    # Rules without hints fall back to a whole-file regex check.
    applicable = [r for r in applicable if r.hints or r.prefilter.search(text)]
    if not applicable:
        return findings
    for i, line in enumerate(lines, 1):
        if len(line) > 4000:
            line = line[:4000]
        hits: List[Finding] = []
        low = line.lower()
        for rule in applicable:
            if rule.hints and not any(h in low for h in rule.hints):
                continue
            m = _first_match(rule, line)
            if not m:
                continue
            if rule.suppress_if is not None and rule.suppress_if.search(line):
                continue
            if rule.require_context is not None:
                window = "\n".join(lines[max(0, i - 3):i])  # this line + 2 above (e.g. the function name)
                if not rule.require_context.search(window):
                    continue
            sev = rule.severity
            if rule.escalate_if is not None and rule.escalate_to and rule.escalate_if.search(line):
                sev = rule.escalate_to
            snippet = m.group(0) if rule.redact_match else redact(line)
            hits.append(Finding(rule.id, sev, rule.category, rule.title, rel, i, snippet, rule.advice))
        if len(hits) > 1:
            ids = {h.rule for h in hits}
            dropped = set()
            for winner, losers in SUPERSEDES.items():
                if winner in ids:
                    dropped |= (ids - {winner}) if "*" in losers else losers
            hits = [h for h in hits if h.rule not in dropped]
        findings.extend(hits)
    return findings


def scan(root: str, include_tests: bool = False, include_vendor: bool = False,
         include_docs: bool = False, ignore_file: Optional[str] = None) -> Tuple[List[Finding], Dict[str, int]]:
    root = os.path.abspath(root)
    stats = {"files_scanned": 0, "skipped_test_dirs": 0, "skipped_test_files": 0,
             "skipped_vendor_dirs": 0, "skipped_large_or_binary": 0, "env_files_not_read": 0}
    ignores = load_ignore(root, ignore_file)
    findings: List[Finding] = []
    for full, rel, kind in iter_files(root, include_tests, include_vendor, include_docs, stats):
        if is_ignored(rel, None, [(p, l) for p, l in ignores if l is None]):
            continue
        if kind == "envfile":
            stats["env_files_not_read"] += 1
            findings.append(Finding("env-file", "info", "secret", "Environment file present (not read)",
                                    rel, None, os.path.basename(rel),
                                    "Not scanned to avoid exposing secrets. Check by hand which keys/algorithms "
                                    "it configures, without printing values."))
            continue
        if kind == "keyfile":
            stats["files_scanned"] += 1
            findings.extend(scan_keyfile(full, rel))
            continue
        text = read_text(full)
        if text is None:
            stats["skipped_large_or_binary"] += 1
            continue
        stats["files_scanned"] += 1
        if kind.startswith("manifest:"):
            eco = kind.split(":", 1)[1]
            deps = scan_manifest(text, rel, eco)
            dep_lines = {f.line for f in deps}
            findings.extend(deps)
            findings.extend(f for f in scan_text(text, rel, "manifest") if f.line not in dep_lines)
        else:
            findings.extend(scan_text(text, rel, kind))
    findings = [f for f in findings if not is_ignored(f.path, f.line, ignores)]
    findings.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.rule, f.path, f.line or 0))
    return findings, stats


# --------------------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------------------


def summarize(findings: List[Finding]) -> Dict[str, int]:
    counts = {s: 0 for s in SEVERITY_ORDER}
    for f in findings:
        counts[f.severity] += 1
    return counts


def _md_escape(s: str) -> str:
    return s.replace("|", "\\|").replace("`", "'")


def render_markdown(findings: List[Finding], stats: Dict[str, int], root: str, max_per_rule: int) -> str:
    counts = summarize(findings)
    out = ["# Post-quantum crypto inventory (pqc_scan {})".format(__version__), ""]
    out.append("Root: `{}` · files scanned: {}".format(os.path.abspath(root), stats["files_scanned"]))
    out.append("")
    out.append("| critical | high | medium | low | info |")
    out.append("|---|---|---|---|---|")
    out.append("| {critical} | {high} | {medium} | {low} | {info} |".format(**counts))
    out.append("")
    skipped = []
    if stats["skipped_test_dirs"] or stats["skipped_test_files"]:
        skipped.append("{} test dirs / {} test files (use --include-tests)".format(
            stats["skipped_test_dirs"], stats["skipped_test_files"]))
    if stats["skipped_vendor_dirs"]:
        skipped.append("{} vendor dirs (use --include-vendor)".format(stats["skipped_vendor_dirs"]))
    if stats["skipped_large_or_binary"]:
        skipped.append("{} large/binary files".format(stats["skipped_large_or_binary"]))
    if skipped:
        out.append("Skipped: " + "; ".join(skipped) + ".")
        out.append("")
    out.append("Findings are candidates. Open each location and confirm before changing anything.")
    out.append("")
    if not findings:
        out.append("_No findings._")
        return "\n".join(out) + "\n"

    by_rule: Dict[Tuple[str, str], List[Finding]] = {}
    order: List[Tuple[str, str]] = []
    for f in findings:
        key = (f.severity, f.rule if f.rule != "dependency" else "dependency")
        if key not in by_rule:
            by_rule[key] = []
            order.append(key)
        by_rule[key].append(f)

    current_sev = None
    for key in order:
        sev, rule = key
        items = by_rule[key]
        if sev != current_sev:
            out.append("## {}".format(sev.upper()))
            out.append("")
            current_sev = sev
        title = items[0].title if rule != "dependency" else "Crypto dependencies"
        out.append("### {} — `{}` ({})".format(_md_escape(title), rule, len(items)))
        out.append("")
        if rule != "dependency":
            out.append("> " + _md_escape(items[0].advice))
            out.append("")
        out.append("| Location | Match |" + (" Note |" if rule == "dependency" else ""))
        out.append("|---|---|" + ("---|" if rule == "dependency" else ""))
        for f in items[:max_per_rule]:
            loc = "{}:{}".format(f.path, f.line) if f.line else f.path
            row = "| `{}` | `{}` |".format(_md_escape(loc), _md_escape(f.snippet))
            if rule == "dependency":
                row += " {} |".format(_md_escape(f.title.replace("Crypto dependency: ", "") + " — " + f.advice))
            out.append(row)
        if len(items) > max_per_rule:
            out.append("")
            out.append("_…and {} more (use --format json for all)._".format(len(items) - max_per_rule))
        out.append("")
    return "\n".join(out) + "\n"


def render_text(findings: List[Finding], stats: Dict[str, int], max_per_rule: int) -> str:
    counts = summarize(findings)
    lines = ["pqc_scan {}: {} files; critical={critical} high={high} medium={medium} low={low} info={info}".format(
        __version__, stats["files_scanned"], **counts)]
    per_rule: Dict[str, int] = {}
    for f in findings:
        per_rule[f.rule] = per_rule.get(f.rule, 0) + 1
        if per_rule[f.rule] > max_per_rule:
            continue
        loc = "{}:{}".format(f.path, f.line) if f.line else f.path
        lines.append("[{}] {} {} :: {}".format(f.severity.upper(), f.rule, loc, f.snippet))
    return "\n".join(lines) + "\n"


def _positive_int(value: str) -> int:
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer")
    if n < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return n


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Read-only inventory of quantum-vulnerable and legacy cryptography.")
    p.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    p.add_argument("--format", choices=["markdown", "json", "text"], default="markdown")
    p.add_argument("--include-tests", action="store_true", help="also scan test dirs/files")
    p.add_argument("--include-vendor", action="store_true", help="also scan vendor/third_party dirs")
    p.add_argument("--include-docs", action="store_true", help="also scan .md/.rst/.txt docs")
    p.add_argument("--fail-on", choices=["critical", "high", "medium", "low", "never"], default="never",
                   help="exit 1 if any finding at or above this severity (default: never)")
    p.add_argument("--max-per-rule", type=_positive_int, default=40,
                   help="rows per rule in markdown/text output (>= 1)")
    p.add_argument("--ignore-file", help="path to ignore file (default: <root>/.pqcignore)")
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)

    if not os.path.isdir(args.path):
        print("error: not a directory: {}".format(args.path), file=sys.stderr)
        return 2

    findings, stats = scan(args.path, args.include_tests, args.include_vendor, args.include_docs, args.ignore_file)

    if args.format == "json":
        json.dump({"version": __version__, "root": os.path.abspath(args.path), "stats": stats,
                   "summary": summarize(findings), "findings": [f.as_dict() for f in findings]},
                  sys.stdout, indent=2)
        sys.stdout.write("\n")
    elif args.format == "text":
        sys.stdout.write(render_text(findings, stats, args.max_per_rule))
    else:
        sys.stdout.write(render_markdown(findings, stats, args.path, args.max_per_rule))

    if args.fail_on != "never":
        threshold = SEVERITY_ORDER[args.fail_on]
        if any(SEVERITY_ORDER[f.severity] >= threshold and f.severity != "info" for f in findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

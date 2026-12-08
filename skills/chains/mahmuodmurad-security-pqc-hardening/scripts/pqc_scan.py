#!/usr/bin/env python3
# pqc-scan: ignore-file
"""
pqc_scan.py - read-only cryptographic inventory for the security-pqc-hardening skill.

Python 3.9+, standard library only. It walks a source tree and reports *candidate* uses of:
  - quantum-vulnerable public-key crypto (RSA, (EC)DH, X25519, ECIES, sealed boxes, ECDSA, EdDSA, DSA),
  - crypto that is broken today (MD5/SHA-1 in security contexts, DES/3DES, RC4, ECB, SSLv3/TLS 1.0/1.1,
    JWT "none", ssh-dss),
  - TLS / SSH settings that pin classical-only groups and so block hybrid ML-KEM,
  - pre-standard post-quantum names (Kyber, Dilithium, SPHINCS+), prototype-only PQ libraries,
  - crypto-relevant dependencies, key material committed to the repo, and PQ algorithms already in use.

Every finding names the skill rule IDs it relates to (see references/00-master-checklist.md).
Findings are candidates for review, not verdicts: open the file and confirm each one.

It never modifies files, never uses the network, never prints private-key contents, and redacts
long base64/hex runs and key=value secrets in the lines it shows. Files containing the marker
"pqc-scan: ignore-file" are skipped.

Usage:
  python3 pqc_scan.py [PATH] [--format markdown|json|text] [--fail-on critical|high|medium|low|never]
                      [--include-tests] [--include-vendor] [--include-docs]
                      [--ignore-file FILE] [--max-per-rule N]

Ignore file (default <PATH>/.pqcignore): one entry per line, `path`, `glob` or `path:line`,
optionally followed by `# reason`. Every accepted exception should carry a reason.

Exit codes: 0 = nothing at or above --fail-on, 1 = findings at or above --fail-on, 2 = usage error.
"""

import argparse
import fnmatch
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from typing import Dict, Iterator, List, Optional, Pattern, Sequence, Tuple

__version__ = "1.2.0"

SEVERITIES = ("critical", "high", "medium", "low", "info")
SEV_RANK = {s: len(SEVERITIES) - i for i, s in enumerate(SEVERITIES)}  # critical=5 ... info=1
IGNORE_MARKER = "pqc-scan: ignore-file"
MAX_BYTES = 1_500_000

# ----------------------------------------------------------------------------- file classes

CODE_EXT = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".mts", ".cts", ".go", ".java", ".kt",
    ".kts", ".scala", ".groovy", ".cs", ".fs", ".vb", ".rs", ".rb", ".php", ".c", ".h", ".cc",
    ".cpp", ".cxx", ".hpp", ".m", ".mm", ".swift", ".dart", ".ex", ".exs", ".erl", ".lua", ".pl",
    ".sh", ".bash", ".zsh", ".ps1", ".vue", ".svelte", ".astro", ".zig",
}
CONFIG_EXT = {
    ".conf", ".cfg", ".cnf", ".ini", ".yaml", ".yml", ".toml", ".json", ".xml", ".properties",
    ".tf", ".hcl", ".tfvars", ".j2", ".tpl", ".service", ".gradle", ".plist", ".config", ".env.example",
}
CONFIG_NAMES = {
    "dockerfile", "containerfile", "caddyfile", "sshd_config", "ssh_config", "openssl.cnf",
    "makefile", "jenkinsfile", "procfile",
}
DOC_EXT = {".md", ".mdx", ".rst", ".txt", ".adoc"}
KEY_EXT = {".pem", ".key", ".crt", ".cer", ".der", ".p8", ".p12", ".pfx", ".jks", ".keystore",
           ".ppk", ".pub", ".csr", ".asc", ".gpg"}
PRIVATE_KEY_NAMES = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "id_ecdsa_sk", "id_ed25519_sk"}
MANIFESTS = {
    "package.json": "npm", "requirements.txt": "python", "requirements-dev.txt": "python",
    "pyproject.toml": "python", "pipfile": "python", "setup.cfg": "python", "go.mod": "go",
    "cargo.toml": "rust", "pom.xml": "java", "build.gradle": "java", "build.gradle.kts": "java",
    "libs.versions.toml": "java", "gemfile": "ruby", "composer.json": "php", "pubspec.yaml": "dart",
}
SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "dist", "build", "out", "target",
    ".next", ".nuxt", ".svelte-kit", ".output", "coverage", "__pycache__", ".venv", "venv", ".tox",
    ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".gradle", ".idea", ".vscode",
    ".terraform", "Pods", "DerivedData", ".cache", ".turbo", ".yarn", "site-packages",
    ".dart_tool", ".pub-cache", "obj", ".expo",
}
VENDOR_DIRS = {"vendor", "third_party", "third-party", "thirdparty", "external", "deps"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "fixtures", "__fixtures__",
             "mocks", "__mocks__", "e2e"}
TEST_FILE_RE = re.compile(
    r"(_test\.(go|py|rs)|\.(test|spec)\.[cm]?[jt]sx?|^test_.*\.py|Tests?\.(java|kt|cs)|_spec\.rb|Test\.php)$")
LOCK_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "pipfile.lock",
              "uv.lock", "cargo.lock", "go.sum", "composer.lock", "gemfile.lock", "pubspec.lock",
              "podfile.lock", ".pqcignore"}
ENV_FILE_RE = re.compile(r"^\.env(\..+)?$", re.IGNORECASE)
ENV_SAFE_RE = re.compile(r"\.(example|sample|template|dist|defaults)$", re.IGNORECASE)

# ----------------------------------------------------------------------------- rules

I = re.IGNORECASE
PQ_WORDS = r"ml-?kem|mlkem|ml-?dsa|mldsa|slh-?dsa|slhdsa|x-?wing|sntrup761"
PQ_RE = re.compile(PQ_WORDS, I)
# TLS 1.2 cipher-suite strings (ECDHE-RSA-AES256-GCM-SHA384, TLS_ECDHE_..._WITH_...) are not key usage.
CIPHER_LIST_RE = re.compile(r"ssl_?ciphers|cipher_?suites?|ciphersuites|cipherstring|_WITH_|-AES\d|:!|-CHACHA20", I)
PQ_OR_CIPHER = re.compile(PQ_WORDS + r"|ssl_?ciphers|cipher_?suites?|ciphersuites|cipherstring|_WITH_|-AES\d|:!|-CHACHA20", I)
SECURITY_CTX = re.compile(r"sign|verif|passw|pwd|hmac|token|secret|auth|cert|credential|integrity|salt|"
                          r"nonce|session|csrf|otp|api_?key|private", I)
# Group / KEX pin lines are reported once, by tls-groups-pinned or ssh-kex-pinned.
GROUP_PIN = (r"kexalgorithms|kex_algorithms|curvepreferences|ecdhcurve|ecdh_curves?|ssl_ecdh_curve|set_ecdh_curve|"
             r"namedgroups|set1_(?:curves|groups)|ssl_groups|set_groups|kx_groups|-curves\b|opensslconfcmd")
NOT_KEY_USAGE = re.compile(PQ_OR_CIPHER.pattern + "|" + GROUP_PIN, I)
# Lines that name a curve only to choose a key-exchange group are reported by ecdh-dh / tls-groups-pinned instead.
NOT_A_SIGNATURE = re.compile(PQ_OR_CIPHER.pattern + "|" + GROUP_PIN + r"|ecdh|curve|groups|keyshare|key_share", I)
RANDOM_CTX = re.compile(r"token|secret|\bkey|nonce|salt|passw|otp|session|csrf|\biv\b|reset|invite|code", I)


@dataclass
class Rule:
    id: str
    severity: str
    category: str
    title: str
    pattern: str
    advice: str
    skill_rules: Tuple[str, ...]
    kinds: Tuple[str, ...] = ("code", "config")
    flags: int = I
    suppress: Optional[Pattern] = None
    escalate_ctx: Optional[Pattern] = None
    escalate_to: Optional[str] = None
    require_ctx: Optional[Pattern] = None
    show_line: bool = True
    regex: Pattern = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.regex = re.compile(self.pattern, self.flags)


RULES: List[Rule] = [
    # --- broken today -------------------------------------------------------------------
    Rule("prestandard-pq", "critical", "pq-prestandard",
         "Pre-standard PQ name (Kyber / Dilithium / SPHINCS+ / X25519Kyber768Draft00)",
         r"\b(?:x25519kyber768\w*|kyber(?:512|768|1024)?|dilithium[235]?|sphincs(?:\+|plus)?)\b",
         "Not interoperable with FIPS 203/204/205. Move to ML-KEM / ML-DSA / SLH-DSA; dual-read and "
         "re-encrypt or re-sign anything produced with the draft.",
         ("PQC-HYB-04",), ("code", "config", "manifest")),
    Rule("jwt-alg-none", "critical", "signature", "JWT 'none' algorithm accepted or produced",
         r"""\balg(?:orithms?)?["']?\s*(?:[:=]|===?|==)\s*\[?\s*["']none["']""",
         "Remove it. Verify with an explicit algorithm allowlist per key.", ("API-JWT-01",)),
    Rule("legacy-tls", "critical", "protocol", "SSLv2/SSLv3/TLS 1.0/TLS 1.1 enabled or referenced",
         r"\b(?:SSLv[23]|TLSv1(?:\.[01])?(?![.\d_])|TLSv1_1|VersionTLS1[01]\b|PROTOCOL_TLSv1(?:_1)?\b|"
         r"PROTOCOL_SSLv[23]\b|SslProtocols\.(?:Tls|Tls11|Ssl3|Ssl2)\b|TLS1_(?:1_)?VERSION\b|SSL3_VERSION\b)",
         "Require TLS 1.2+ (hybrid ML-KEM groups need TLS 1.3). Ignore lines that only disable these.",
         ("XC-CRY-04", "SRV-TLS-01"), suppress=re.compile(r"-TLSv1(?:\.[01])?\b.*\+TLSv1\.[23]|!SSLv|-SSLv|no_?tlsv1|disable", I)),
    Rule("des-3des", "critical", "symmetric", "DES / 3DES",
         r"\b(?:3des|triple_?des|des-?ede3?|desede|des-(?:cbc|ecb|cfb|ofb)|DES3|TripleDES|"
         r"DESCryptoServiceProvider)\b|\bEVP_des_|crypto/des\b|[\"']DES/",
         "Use AES-256-GCM or ChaCha20-Poly1305; keep a decrypt-only path for old data.",
         ("XC-CRY-04", "API-CRY-01")),
    Rule("rc4", "critical", "symmetric", "RC4 / ARC4", r"\b(?:rc4|arc4|arcfour)\b|\bEVP_rc4\b",
         "Use AES-256-GCM or ChaCha20-Poly1305.", ("XC-CRY-04", "API-CRY-01")),
    Rule("ecb-mode", "critical", "symmetric", "ECB mode (Java \"AES\" alone defaults to ECB)",
         r"\bMODE_ECB\b|\bmodes\.ECB\(|/ECB/|\bCipherMode\.ECB\b|\baes-\d{3}-ecb\b|\bEVP_aes_\d+_ecb\b|"
         r"Cipher\.getInstance\(\s*\"AES\"\s*\)",
         "Use an AEAD (AES-256-GCM / ChaCha20-Poly1305).", ("XC-CRY-04", "API-CRY-01")),
    Rule("ssh-dss", "critical", "signature", "ssh-dss (DSA) SSH keys or algorithms", r"\bssh-dss\b",
         "Remove DSA SSH keys and algorithms.", ("XC-CRY-04", "SRV-SSH-04"), ("code", "config", "keyfile")),
    Rule("md5", "low", "hash", "MD5 (critical when used for security)",
         r"(?<![A-Za-z0-9_])md5(?![0-9a-z])|\bEVP_md5\b",
         "Fine for cache keys, ETags and corruption checksums. For signatures, MACs, passwords or "
         "integrity against attackers use SHA-384/512 or SHA3 (HMAC-SHA-256+, Argon2id).",
         ("XC-CRY-04",), escalate_ctx=SECURITY_CTX, escalate_to="critical"),
    Rule("sha1", "low", "hash", "SHA-1 (critical when used for security)",
         r"(?<![A-Za-z0-9_])sha[-_]?1(?![0-9])|hmac[-_]?sha1(?![0-9])|\bEVP_sha1\b",
         "Fine for git object IDs and non-security checksums. For signatures, certificates, passwords "
         "or new MACs use SHA-384+ (HMAC-SHA-256+).",
         ("XC-CRY-04",), escalate_ctx=SECURITY_CTX, escalate_to="critical"),

    # --- harvest-now-decrypt-later (confidentiality) -----------------------------------
    Rule("rsa-encryption", "high", "key-transport", "RSA encryption / key wrapping (incl. JWE RSA-OAEP, RSA1_5)",
         r"publicEncrypt|privateDecrypt|EncryptOAEP|DecryptOAEP|EncryptPKCS1v15|DecryptPKCS1v15|"
         r"padding\.OAEP|PKCS1_OAEP|\bRSA-OAEP(?:-\d+)?\b|\bRSA1_5\b|RSA/ECB/|RSA/NONE/|RSAEncryptionPadding|"
         r"RSA_public_encrypt|RSA_private_decrypt|openssl_public_encrypt|openssl_private_decrypt|"
         r"\bOaep::new|Pkcs1v15Encrypt|RSAES_OAEP_SHA_(?:1|256)|\bRSA_DECRYPT_OAEP\w*",
         "Harvest-now-decrypt-later exposure. Move to a hybrid KEM (ML-KEM-768 + X25519) + AES-256-GCM, "
         "or symmetric KMS envelope encryption. Keep RSA decrypt-only for old data until re-encrypted.",
         ("PQC-APP-01", "PQC-APP-04")),
    Rule("ecdh-dh", "high", "key-exchange",
         "(EC)DH / X25519 / ECIES / sealed boxes / JWE ECDH-ES (quantum-vulnerable key agreement)",
         r"(?-i:\bECDHE?\b)|ECDH-ES|createECDH|ECDiffieHellman|KeyAgreement\.getInstance|\bX25519\b|\bX448\b|"
         r"x25519_dalek|\bcurve25519\b|crypto_box(?:_seal|_easy|_open)?\b|crypto_scalarmult|\bSealedBox\b|"
         r"nacl\.public|nacl/box|createDiffieHellman|ecdh\.(?:P256|P384|P521|X25519)|ring::agreement|"
         r"\bECIES\b|\bXDH\b|EVP_PKEY_X25519|EVP_PKEY_DH\b|ECDH_compute_key|DH_compute_key|"
         r"X25519PrivateKey|X25519PublicKey|\bec\.ECDH\b|sodium_crypto_box|RbNaCl::Box",
         "Harvest-now-decrypt-later exposure. TLS: hybrid X25519MLKEM768. App-level: a library hybrid "
         "KEM (HPKE ML-KEM hybrid / X-Wing) wrapping AES-256-GCM in a versioned envelope.",
         ("PQC-APP-01", "PQC-APP-04", "PQC-HYB-01"), suppress=NOT_KEY_USAGE),
    Rule("tls-groups-pinned", "high", "tls-config", "TLS curve/group list set without a hybrid ML-KEM group",
         r"ssl_ecdh_curve|\becdhCurve\b|\becdh_curves?\b|set_ecdh_curve|CurvePreferences|curvePreferences|"
         r"jdk\.tls\.namedGroups|setNamedGroups|SSL_CTX_set1_(?:curves|groups)(?:_list)?|"
         r"ssl-default-(?:bind|server)-curves|SSLOpenSSLConfCmd\s+(?:Groups|Curves)|\bkx_groups\b|"
         r"ssl-ecdh-curve|\bset_groups\b|DEFAULT_ECDH_CURVE|\bssl_groups\b|ecdh_curves\s*:",
         "Put X25519MLKEM768 first and keep X25519 as fallback, or remove the override so the "
         "PQ-capable library default applies.",
         ("PQC-TLS-01", "PQC-TLS-03"), suppress=re.compile(r"mlkem|\bauto\b", I)),
    Rule("ssh-kex-pinned", "high", "ssh-config", "SSH KexAlgorithms pinned without a PQ hybrid",
         r"\bKexAlgorithms\b|\bkex_algorithms\b",
         "Delete the pin (OpenSSH 10.0+ defaults to mlkem768x25519-sha256) or list "
         "mlkem768x25519-sha256,sntrup761x25519-sha512 first, keeping curve25519-sha256 as fallback.",
         ("PQC-SSH-01", "SRV-SSH-03"), suppress=re.compile(r"mlkem|sntrup", I)),
    Rule("go-pq-disabled", "high", "tls-config", "Go GODEBUG turns off hybrid ML-KEM TLS",
         r"tls(?:secp)?mlkem\s*=\s*0|tlskyber\s*=\s*0",
         "Remove it so Go's default hybrid key exchange applies.", ("PQC-BE-03",), flags=0),
    Rule("pgp-encryption", "high", "key-transport", "PGP/GPG public-key encryption (backups, archives, exports)",
         r"\bgpg2?\s+[^\n]*(?:--encrypt\b|\s-e\b|--recipient\b)|openpgp\.encrypt\b|\bpgp\.encrypt\b|gpg\.encrypt\b",
         "Archives encrypted to RSA/ECC PGP keys are harvest-now targets. Use symmetric KMS keys or an "
         "OpenPGP implementation with ML-KEM composite encryption once verified.", ("PQC-APP-04",)),
    Rule("private-key-inline", "high", "secret", "Private key material inside a file (contents not shown)",
         r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED |PGP )?PRIVATE KEY(?: BLOCK)?-----",
         "Don't read or print it. Move it to a secret manager and rotate it (XC-SEC-06).",
         ("XC-SEC-01", "XC-SEC-06"), ("code", "config", "doc"), flags=0, show_line=False),

    # --- signatures / authentication ---------------------------------------------------
    Rule("rsa-signatures", "medium", "signature", "RSA keys or signatures (high if the key encrypts data)",
         r"generateKeyPair(?:Sync)?\(\s*[\"']rsa|rsa\.GenerateKey|rsa\.generate_private_key|\bRSA\.Create\b|"
         r"RSACryptoServiceProvider|KeyPairGenerator\.getInstance\(\s*\"RSA\"|SignPKCS1v15|SignPSS|"
         r"\bSHA\d+with(?:RSA|RSAandMGF1)\b|\bRS(?:256|384|512)\b|\bPS(?:256|384|512)\b|\bRSA_sign\b|"
         r"EVP_PKEY_RSA\b|OPENSSL_KEYTYPE_RSA|RsaPrivateKey|from\s+Crypto\.PublicKey\s+import\s+RSA|"
         r"OpenSSL::PKey::RSA|new\s+NodeRSA|RSASignaturePadding|\bssh-rsa\b|openssl\s+genrsa|-newkey\s+rsa",
         "Plan ML-DSA-65 behind an algorithm ID and kid (verify both, then sign new). Long-lived "
         "signatures (roots, firmware, archives) first.",
         ("PQC-SIG-01", "PQC-SIG-02", "PQC-SIG-05"), ("code", "config", "keyfile"), suppress=PQ_OR_CIPHER),
    Rule("ec-signatures", "medium", "signature", "ECDSA / EdDSA / named curves (quantum-vulnerable signatures)",
         r"\bECDSA\b|\becdsa\.|\bES(?:256|384|512)K?\b|\bEdDSA\b|\bEd25519\b|\bEd448\b|ed25519_dalek|"
         r"Ed25519PrivateKey|ec\.generate_private_key|generateKeyPair(?:Sync)?\(\s*[\"'](?:ec|ed25519|ed448)[\"']|"
         r"KeyPairGenerator\.getInstance\(\s*\"(?:EC|Ed25519|EdDSA)\"|\bSHA\d+withECDSA\b|ECDsa\.Create|"
         r"\bsecp256k1\b|\bsecp256r1\b|\bprime256v1\b|\bsecp384r1\b|\bsecp521r1\b|\bcrypto_sign(?:_detached)?\b|"
         r"nacl\.signing|\becdsa-sha2-nistp\d+\b|\bssh-ed25519\b|EVP_PKEY_EC\b|\bECC_NIST_P\d+\b|openssl\s+ecparam",
         "Plan ML-DSA-65 (SLH-DSA for long-lived roots) behind an algorithm ID. 256-bit curves rank "
         "before P-384/P-521 (NIST IR 8547 deprecates 112-bit strength after 2030).",
         ("PQC-SIG-01", "PQC-SIG-02", "PQC-INV-03"), ("code", "config", "keyfile"), suppress=NOT_A_SIGNATURE),
    Rule("dsa", "medium", "signature", "DSA signatures (deprecated by FIPS 186-5)",
         r"(?<![-_A-Za-z0-9])DSA(?![-_A-Za-z0-9])|crypto/dsa\b|\bdsa\.GenerateKey|\bSHA\d*withDSA\b|dsa\.generate_private_key",
         "Move to ML-DSA (or Ed25519/ECDSA as an interim, behind an algorithm ID).",
         ("XC-CRY-04", "PQC-SIG-02"), flags=0, suppress=re.compile(r"(?:ml|slh|ec|ed|fn)-?dsa", I)),
    Rule("kms-asymmetric", "medium", "kms", "Cloud KMS asymmetric key spec (high if used to encrypt or agree keys)",
         r"(?:customer_master_key_spec|key_spec|KeySpec|keySpec)\s*[=:]\s*[\"']?(?:RSA_\d+|ECC_\w+)",
         "Use symmetric KMS keys for data encryption; ML-DSA key specs for signing where offered.",
         ("PQC-APP-02", "PQC-KMS-01")),
    Rule("pq-prototype-lib", "medium", "library", "liboqs / oqs-provider (prototype-only library)",
         r"\bliboqs\w*|oqs-?provider|open-quantum-safe|^\s*import\s+oqs\b|^\s*from\s+oqs\b",
         "Testing only. Use OpenSSL 3.5+, BoringSSL/AWS-LC or the language standard library in production.",
         ("PQC-SRV-03",), ("code", "config", "manifest"), flags=I | re.MULTILINE),
    Rule("insecure-random", "medium", "randomness", "Non-cryptographic RNG near a security-sensitive value",
         r"Math\.random\(\)|\brandom\.(?:random|randint|choice|choices|getrandbits|randrange)\(|new\s+Random\(|"
         r"java\.util\.Random\b|\brand\.(?:Intn|Int|Read|Seed)\(|\"math/rand(?:/v2)?\"|\bmt_rand\(|\bsrand\(|System\.Random\b",
         "Use the OS CSPRNG (secrets, crypto.randomBytes / getRandomValues, crypto/rand, SecureRandom, "
         "RandomNumberGenerator).", ("XC-CRY-03",), ("code",), flags=0, require_ctx=RANDOM_CTX),

    # --- below target --------------------------------------------------------------------
    Rule("cbc-mode", "low", "symmetric", "CBC mode (no integrity; padding-oracle risk unless MAC'd)",
         r"\baes-\d{3}-cbc\b|/CBC/|\bMODE_CBC\b|\bmodes\.CBC\(|\bCipherMode\.CBC\b|\bEVP_aes_\d+_cbc\b|NewCBC(?:En|De)crypter",
         "Not a quantum issue. Use an AEAD for new data; keep decrypt-only for old records.",
         ("API-CRY-01",), suppress=CIPHER_LIST_RE),
    Rule("aes-128", "low", "symmetric", "AES-128 (fine today; AES-256 for long-lived data and CNSA 2.0)",
         r"\baes-?128\w*|\bAES_128\w*|\bAes128\w*|EVP_aes_128_\w+|bit_length\s*=\s*128\b|\bA128(?:GCM|KW)\b",
         "No emergency. Use AES-256 for new code and long-lived data.", ("PQC-SYM-01",), suppress=CIPHER_LIST_RE),

    # --- good news ------------------------------------------------------------------------
    Rule("pq-present", "info", "pq", "Post-quantum algorithm already referenced",
         r"\bml-?kem(?:-?(?:512|768|1024))?\b|\bmlkem\w*|\bml-?dsa(?:-?(?:44|65|87))?\b|\bmldsa\w*|"
         r"\bslh-?dsa[\w-]*|\bx-?wing\b|sntrup761\w*",
         "Confirm the library is vetted, the classical fallback / dual-read is intentional, and the "
         "algorithm ID is recorded (PQC-AGI-02).", ("PQC-INV-01",), ("code", "config", "manifest")),
]

# (ecosystem, package regex, severity, note, skill rule IDs)
DEPENDENCIES: List[Tuple[str, str, str, str, Tuple[str, ...]]] = [
    ("npm", r"crystals-kyber|pqc-kyber", "critical", "Pre-standard Kyber, not FIPS 203 ML-KEM.", ("PQC-HYB-04",)),
    ("npm", r"node-rsa|ursa", "medium", "Classical RSA library; use node:crypto behind the crypto module.", ("XC-CRY-02",)),
    ("npm", r"elliptic|eccrypto", "medium", "Classical ECC (ECIES is harvest-now exposed); prefer node:crypto.", ("PQC-APP-01",)),
    ("npm", r"tweetnacl|libsodium-wrappers", "medium", "X25519 box / sealed boxes are harvest-now exposed.", ("PQC-APP-01",)),
    ("npm", r"crypto-js", "low", "Discontinued; passphrase AES uses an MD5-based KDF.", ("XC-CRY-04",)),
    ("npm", r"jsonwebtoken|jose|fast-jwt", "info", "Check alg values and ML-DSA (RFC 9964) support.", ("PQC-SIG-02",)),
    ("npm", r"@noble/post-quantum", "info", "Pure-JS PQ; review audit status and pin the version.", ("PQC-WEB-02",)),
    ("python", r"pycrypto", "critical", "Dead project with known vulnerabilities; use pyca/cryptography.", ("XC-SUP-02",)),
    ("python", r"kyber-py|dilithium-py", "critical", "Educational pure-Python PQ; not for production.", ("PQC-HYB-04",)),
    ("python", r"rsa|ecdsa", "medium", "Pure-Python classical crypto; use pyca/cryptography.", ("XC-CRY-01",)),
    ("python", r"pynacl", "medium", "Box / SealedBox are harvest-now exposed.", ("PQC-APP-01",)),
    ("python", r"liboqs-python|oqs", "medium", "Prototype-only library (liboqs).", ("PQC-SRV-03",)),
    ("python", r"cryptography", "info", "ML-KEM/ML-DSA need >= 48.0.0 (OpenSSL 3.5+ or the official wheels).", ("PQC-BE-02",)),
    ("python", r"pyjwt|python-jose|authlib|joserfc", "info", "Check algorithms; RS/ES/PS/EdDSA are classical.", ("PQC-SIG-02",)),
    ("python", r"paramiko|asyncssh", "info", "Check KEX support for mlkem768x25519-sha256.", ("PQC-SSH-01",)),
    ("go", r"github\.com/golang-jwt/jwt\S*", "info", "Check SigningMethod (RS/ES/PS/EdDSA are classical).", ("PQC-SIG-02",)),
    ("go", r"github\.com/open-quantum-safe/\S+", "medium", "Prototype-only library (liboqs).", ("PQC-SRV-03",)),
    ("rust", r"x25519-dalek|crypto_box", "high", "X25519 key agreement / box (harvest-now exposed).", ("PQC-APP-01",)),
    ("rust", r"ring", "info", "ring has no ML-KEM; rustls PQ needs the aws-lc-rs provider.", ("PQC-BE-06",)),
    ("rust", r"oqs|pqcrypto", "medium", "Check provenance; prefer aws-lc-rs.", ("PQC-SRV-03",)),
    ("java", r"liboqs-java", "medium", "Prototype-only library (liboqs).", ("PQC-SRV-03",)),
    ("java", r"bcprov[\w.-]*|bcpkix[\w.-]*", "info", "Bouncy Castle: check version (ML-KEM/ML-DSA in 1.79+).", ("PQC-BE-04",)),
    ("php", r"paragonie/sodium_compat", "medium", "crypto_box / sealed boxes are harvest-now exposed.", ("PQC-APP-01",)),
    ("ruby", r"rbnacl", "medium", "Box is harvest-now exposed.", ("PQC-APP-01",)),
    ("dart", r"pointycastle|cryptography|fast_rsa", "info", "Check RSA/ECC uses; prefer platform crypto for PQ.", ("PQC-MOB-03",)),
]

# ----------------------------------------------------------------------------- helpers

_SECRET_KV = re.compile(r"""(?i)((?:secret|passw(?:or)?d|pwd|token|api_?key|private_?key|client_?secret|"""
                        r"""access_?key)\w*["']?\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s"',;()]{6,})""")
_LONG_B64 = re.compile(r"[A-Za-z0-9+/_=-]{40,}")
_LONG_HEX = re.compile(r"\b[0-9a-fA-F]{32,}\b")


def redact(line: str, max_len: int = 180) -> str:
    """Mask secret-looking values and long blobs, then truncate."""
    s = _SECRET_KV.sub(lambda m: f"{m.group(1)}<redacted>", line.strip())
    s = _LONG_B64.sub("<blob>", s)
    s = _LONG_HEX.sub("<hex>", s)
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


@dataclass
class Finding:
    rule: str
    severity: str
    category: str
    title: str
    path: str
    line: Optional[int]
    snippet: str
    advice: str
    skill_rules: List[str]


def load_ignores(root: str, ignore_file: Optional[str]) -> List[Tuple[str, Optional[int]]]:
    path = ignore_file or os.path.join(root, ".pqcignore")
    out: List[Tuple[str, Optional[int]]] = []
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            entry = raw.split("#", 1)[0].strip()
            if not entry:
                continue
            m = re.match(r"^(.*):(\d+)$", entry)
            out.append((m.group(1), int(m.group(2))) if m else (entry, None))
    return out


def is_ignored(rel: str, line: Optional[int], ignores: Sequence[Tuple[str, Optional[int]]]) -> bool:
    for pat, ln in ignores:
        pat = pat.replace("\\", "/")
        if pat.startswith("./"):
            pat = pat[2:]
        if ln is not None and ln != line:
            continue
        if rel == pat or fnmatch.fnmatch(rel, pat) or rel.startswith(pat.rstrip("/") + "/"):
            return True
    return False


def classify(name: str) -> Optional[str]:
    low = name.lower()
    if low in LOCK_FILES:
        return None
    if low in MANIFESTS or low.endswith((".csproj", ".gemspec")):
        return "manifest"
    if ENV_FILE_RE.match(name) and not ENV_SAFE_RE.search(name):
        return "env"
    _, ext = os.path.splitext(low)
    if low in PRIVATE_KEY_NAMES or ext in KEY_EXT:
        return "keyfile"
    if low in CONFIG_NAMES or low.startswith(("dockerfile", "nginx", "httpd", "haproxy")) or ext in CONFIG_EXT:
        return "config"
    if ext in CODE_EXT:
        return "code"
    if ext in DOC_EXT:
        return "doc"
    return None


def iter_files(root: str, include_tests: bool, include_vendor: bool, include_docs: bool) -> Iterator[Tuple[str, str, str]]:
    for dirpath, dirnames, filenames in os.walk(root):
        keep = []
        for d in dirnames:
            if d in SKIP_DIRS or (d.startswith(".") and d not in {".github", ".gitlab", ".circleci", ".claude-plugin"}):
                continue
            if not include_vendor and d in VENDOR_DIRS:
                continue
            if not include_tests and d.lower() in TEST_DIRS:
                continue
            keep.append(d)
        dirnames[:] = sorted(keep)
        for name in sorted(filenames):
            kind = classify(name)
            if kind is None or (kind == "doc" and not include_docs):
                continue
            if not include_tests and TEST_FILE_RE.search(name):
                continue
            full = os.path.join(dirpath, name)
            yield full, os.path.relpath(full, root).replace(os.sep, "/"), kind


def read_text(path: str) -> Optional[str]:
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    if b"\x00" in data[:4096]:
        return None
    return data.decode("utf-8", errors="replace")


def pem_label(text: str) -> Optional[str]:
    m = re.search(r"-----BEGIN ([A-Z0-9 ]+)-----", text)
    return m.group(1) if m else None


def scan_keyfile(full: str, rel: str) -> List[Finding]:
    text = read_text(full) or ""
    label = pem_label(text) or ""
    name = os.path.basename(rel).lower()
    if "PRIVATE KEY" in label or name in PRIVATE_KEY_NAMES or name.endswith((".p12", ".pfx", ".jks", ".keystore", ".ppk")):
        what = f"PEM label '{label}'" if label else "key store / private key file"
        return [Finding("key-file", "high", "secret", "Private key or key store committed to the repo", rel, None,
                        f"{what} (contents not read or shown)",
                        "Remove it from the repo and history, move it to a secret manager, rotate it.",
                        ["XC-SEC-01", "XC-SEC-06"])]
    findings: List[Finding] = []
    if "CERTIFICATE" in label or name.endswith((".crt", ".cer", ".pem", ".der")):
        findings.append(Finding("certificate-file", "info", "pki", "Certificate in the repo", rel, None,
                                f"PEM label '{label or 'unknown'}'",
                                "Record its key algorithm and expiry in the CBOM; public WebPKI certs stay "
                                "classical for now.", ["PQC-INV-01", "PQC-PKI-01"]))
    if name.endswith(".pub") and text.startswith(("ssh-dss", "ssh-rsa")):
        findings.append(Finding("ssh-public-key", "medium", "signature", "Classical SSH public key in the repo", rel, 1,
                                text.split(" ", 1)[0], "Record it in the CBOM; add PQ keys alongside when both ends "
                                "support them (PQC-SSH-02).", ["PQC-SSH-02"]))
    return findings


# How a dependency appears on one manifest line, per ecosystem. "{pkg}" is replaced by the package regex.
DEP_LINE = {
    "npm": r"""["'](?P<n>{pkg})["']\s*:""",
    "php": r"""["'](?P<n>{pkg})["']\s*:""",
    "python": r"""^\s*["']?(?P<n>{pkg})(?:\[[^\]]*\])?\s*(?:[=<>~!;,"']|$)""",
    "rust": r"""^\s*(?P<n>{pkg})\s*=|^\[(?:dev-|build-)?dependencies\.(?P<n2>{pkg})\]""",
    "go": r"""(?:^|\s)(?P<n>{pkg})(?:/v\d+)?\s+v\d""",
    "java": r"""<artifactId>(?P<n>{pkg})</artifactId>|["':](?P<n2>{pkg})[:"']""",
    "ruby": r"""^\s*gem\s+["'](?P<n>{pkg})["']""",
    "dart": r"""^\s+(?P<n>{pkg})\s*:""",
}


def scan_manifest(text: str, rel: str) -> List[Finding]:
    name = os.path.basename(rel).lower()
    eco = MANIFESTS.get(name) or ("ruby" if name.endswith(".gemspec") else "")
    if eco not in DEP_LINE:
        return []
    out: List[Finding] = []
    lines = text.splitlines()
    for d_eco, pkg, sev, note, ids in DEPENDENCIES:
        if d_eco != eco:
            continue
        rx = re.compile(DEP_LINE[eco].replace("{pkg}", "(?:" + pkg + ")"), re.IGNORECASE)
        for i, line in enumerate(lines, 1):
            m = rx.search(line)
            if m:
                found = next(v for v in m.groupdict().values() if v)
                out.append(Finding("dependency", sev, "dependency", f"Dependency '{found}'", rel, i,
                                   redact(line), note, list(ids)))
                break
    return out


def scan_text(text: str, rel: str, kind: str) -> List[Finding]:
    out: List[Finding] = []
    lines = text.splitlines()
    for rule in RULES:
        if kind not in rule.kinds and kind != "doc":  # --include-docs applies every rule to docs
            continue
        if not rule.regex.search(text) and not (rule.flags & re.MULTILINE):
            continue
        for i, line in enumerate(lines, 1):
            m = rule.regex.search(line)
            if not m:
                continue
            if rule.suppress is not None and rule.suppress.search(line):
                continue
            if rule.require_ctx is not None and not rule.require_ctx.search(line):
                continue
            sev = rule.severity
            if rule.escalate_ctx is not None and rule.escalate_ctx.search(line):
                sev = rule.escalate_to or sev
            snippet = redact(line) if rule.show_line else "(line not shown)"
            out.append(Finding(rule.id, sev, rule.category, rule.title, rel, i, snippet, rule.advice,
                               list(rule.skill_rules)))
    return out


def scan(root: str, include_tests: bool = False, include_vendor: bool = False, include_docs: bool = False,
         ignore_file: Optional[str] = None) -> Tuple[List[Finding], Dict[str, int]]:
    root = os.path.abspath(root)
    ignores = load_ignores(root, ignore_file)
    findings: List[Finding] = []
    files = 0
    for full, rel, kind in iter_files(root, include_tests, include_vendor, include_docs):
        if is_ignored(rel, None, ignores):
            continue
        files += 1
        if kind == "keyfile":
            found = scan_keyfile(full, rel)
        elif kind == "env":
            found = [Finding("env-file", "medium", "secret", "Environment file committed (values not read)", rel, None,
                             "(contents not read)", "Keep real .env files out of the repo; commit .env.example only.",
                             ["XC-SEC-01"])]
        else:
            text = read_text(full)
            if text is None or IGNORE_MARKER in text:
                continue
            found = scan_text(text, rel, kind)
            if kind == "manifest":
                found += scan_manifest(text, rel)
        findings.extend(f for f in found if not is_ignored(f.path, f.line, ignores))
    findings.sort(key=lambda f: (-SEV_RANK[f.severity], f.rule, f.path, f.line or 0))
    stats = {s: sum(1 for f in findings if f.severity == s) for s in SEVERITIES}
    stats["files_scanned"] = files
    return findings, stats


# ----------------------------------------------------------------------------- output

def _md(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def render_markdown(findings: List[Finding], stats: Dict[str, int], max_per_rule: int) -> str:
    out = ["# Cryptographic inventory (pqc_scan.py)", "",
           f"Files scanned: {stats['files_scanned']} · " + " · ".join(f"{s}: {stats[s]}" for s in SEVERITIES), "",
           "Findings are candidates. Confirm each one, then record it in `security/cbom.*` and the coverage matrix.", ""]
    if not findings:
        out.append("No findings.")
        return "\n".join(out) + "\n"
    groups: Dict[str, List[Finding]] = {}
    for f in findings:
        groups.setdefault(f"{f.severity}|{f.rule}", []).append(f)
    for key, items in groups.items():
        sev, _ = key.split("|", 1)
        head = items[0]
        out += [f"## [{sev.upper()}] {head.title}", "",
                f"Skill rules: {', '.join(f'`{r}`' for r in head.skill_rules)} · {head.advice}", "",
                "| Location | Snippet |", "|---|---|"]
        for f in items[:max_per_rule]:
            loc = f"{f.path}:{f.line}" if f.line else f.path
            out.append(f"| `{_md(loc)}` | `{_md(f.snippet)}` |")
        if len(items) > max_per_rule:
            out.append(f"| … | {len(items) - max_per_rule} more (use --format json for all) |")
        out.append("")
    return "\n".join(out)


def render_text(findings: List[Finding], stats: Dict[str, int], max_per_rule: int) -> str:
    counts: Dict[str, int] = {}
    out = []
    for f in findings:
        counts[f.rule] = counts.get(f.rule, 0) + 1
        if counts[f.rule] > max_per_rule:
            continue
        loc = f"{f.path}:{f.line}" if f.line else f.path
        out.append(f"{f.severity.upper():8} {f.rule:20} {loc}  {f.snippet}  [{', '.join(f.skill_rules)}]")
    out.append(f"files={stats['files_scanned']} " + " ".join(f"{s}={stats[s]}" for s in SEVERITIES))
    return "\n".join(out) + "\n"


def _positive(v: str) -> int:
    n = int(v)
    if n < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return n


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Read-only inventory of quantum-vulnerable and legacy cryptography.")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--format", choices=("markdown", "json", "text"), default="markdown")
    p.add_argument("--fail-on", choices=("critical", "high", "medium", "low", "never"), default="never")
    p.add_argument("--include-tests", action="store_true")
    p.add_argument("--include-vendor", action="store_true")
    p.add_argument("--include-docs", action="store_true")
    p.add_argument("--ignore-file")
    p.add_argument("--max-per-rule", type=_positive, default=40)
    p.add_argument("--version", action="version", version=__version__)
    a = p.parse_args(argv)
    if not os.path.isdir(a.path):
        p.error(f"not a directory: {a.path}")
    findings, stats = scan(a.path, a.include_tests, a.include_vendor, a.include_docs, a.ignore_file)
    if a.format == "json":
        doc = {"tool": "pqc_scan.py", "version": __version__, "stats": stats, "findings": [asdict(f) for f in findings]}
        sys.stdout.write(json.dumps(doc, indent=2) + "\n")
    elif a.format == "text":
        sys.stdout.write(render_text(findings, stats, a.max_per_rule))
    else:
        sys.stdout.write(render_markdown(findings, stats, a.max_per_rule))
    if a.fail_on != "never" and any(SEV_RANK[f.severity] >= SEV_RANK[a.fail_on] for f in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

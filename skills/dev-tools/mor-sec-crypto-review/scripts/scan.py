#!/usr/bin/env python3
"""crypto-review deterministic scanner (stdlib only).

Sweeps a repository for cryptographic assets: crypto API usage across Java/Kotlin, Go, Rust, Python, JS/TS, C/C++,
.NET (+ generic patterns for other languages), protocol/server configs, IaC/cloud crypto, certificates, keys and
keystores, crypto dependencies and runtime versions. Writes scan.json that emit.py renders and Claude triages.

Usage:
  python scan.py <repo_path> [--out scan.json] [--diff-base REF] [--include-vendored]

--diff-base REF : PR/MR gate mode. Only report findings on lines added since REF (git diff REF), and exit 1 if any
                  new quantum-vulnerable / classically-broken crypto or committed private key is introduced.
Secrets: private-key material is NEVER written to output; snippets on secret lines are redacted.
"""
import argparse, base64, bisect, datetime, fnmatch, hashlib, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cryptodb import (ALGORITHMS, OIDS, CURVE_OIDS, CURVE_TO_SUFFIX, WEAK_SIG_HASH_OIDS, classify, rsa_name)

SCANNER_VERSION = "1.0.0"
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", "target", ".gradle",
             ".idea", ".vscode", ".tox", ".mypy_cache", ".pytest_cache", "bower_components", ".next", ".nuxt",
             ".terraform", ".cache", "coverage", ".dart_tool", "Pods", "DerivedData", "bin", "obj"}
VENDOR_DIRS = {"vendor", "third_party", "third-party", "thirdparty", "external", "deps", "extern"}
MAX_BYTES = 2 * 1024 * 1024
GATE_MAX_BYTES = 32 * MAX_BYTES  # gate mode reads changed files up to this size; larger ones fail the gate
BINARY_CRYPTO_EXT = {".der", ".cer", ".crt", ".p12", ".pfx", ".jks", ".keystore", ".bks", ".p7b", ".p7c", ".pkcs12"}

LANG_BY_EXT = {
    ".java": "java", ".kt": "java", ".kts": "java", ".scala": "java", ".groovy": "java",
    ".go": "go", ".rs": "rust", ".py": "python",
    ".js": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".tsx": "js", ".jsx": "js",
    ".c": "c", ".h": "c", ".cc": "c", ".cpp": "c", ".cxx": "c", ".hpp": "c", ".hh": "c", ".m": "c", ".mm": "c",
    ".cs": "dotnet", ".vb": "dotnet", ".fs": "dotnet",
    ".rb": "other", ".php": "other", ".swift": "other", ".dart": "other", ".ex": "other", ".exs": "other",
    ".tf": "iac", ".hcl": "iac", ".bicep": "iac",
    ".yaml": "config", ".yml": "config", ".json": "config", ".conf": "config", ".cnf": "config", ".cfg": "config",
    ".ini": "config", ".properties": "config", ".toml": "config", ".xml": "config", ".env": "config",
    ".sh": "config", ".bash": "config", ".zsh": "config", ".ksh": "config", ".ps1": "config", ".bat": "config",
    ".cmd": "config", ".mk": "config", ".tpl": "config", ".tmpl": "config", ".j2": "config",
    ".pem": "pem", ".key": "pem", ".crt": "pem", ".cer": "pem", ".pub": "config", ".csr": "pem",
}
CODE_LANGS = {"java", "go", "rust", "python", "js", "c", "dotnet", "other"}
NAME_LANG = {"dockerfile": "config", "containerfile": "config", "sshd_config": "config", "ssh_config": "config",
             "authorized_keys": "config", "known_hosts": "config", "java.security": "config", "jenkinsfile": "config",
             "codeowners": "config", "makefile": "config", "go.mod": "config", "go.sum": "skip",
             "cargo.lock": "config", "packages.config": "config", ".nvmrc": "config", ".node-version": "config",
             ".python-version": "config", "rust-toolchain": "config", ".tool-versions": "config", "pipfile": "config",
             "requirements.txt": "config", "runtime.txt": "config", "global.json": "config",
             "meson.build": "config", "meson_options.txt": "config", "meson.options": "config", "cmakelists.txt": "config",
             "configure.ac": "config", "configure.in": "config", "caddyfile": "config"}
for _e in (".csproj", ".fsproj", ".vbproj", ".props", ".gradle", ".lock", ".sln"):
    LANG_BY_EXT.setdefault(_e, "config")


def L(*xs):
    return set(xs)


ANY_CODE = CODE_LANGS
CFG = L("config", "iac")
ALL = CODE_LANGS | CFG

# ---------------------------------------------------------------------------------------------------------------
# Algorithm resolvers: turn a captured token into a canonical cryptodb name.
# ---------------------------------------------------------------------------------------------------------------
TOKEN_MAP = {
    "rsa": "RSA", "rsa-pss": "RSASSA-PSS", "rsassa-pss": "RSASSA-PSS", "rsa-oaep": "RSA-OAEP",
    "rsassa-pkcs1-v1_5": "RSASSA-PKCS1v15", "ec": "EC", "ecdsa": "ECDSA", "ecdh": "ECDH", "dsa": "DSA", "dss": "DSA",
    "dh": "DH", "diffiehellman": "DH", "dhe": "DH", "ed25519": "Ed25519", "ed448": "Ed448", "eddsa": "Ed25519",
    "x25519": "X25519", "x448": "X448", "xdh": "X25519", "curve25519": "X25519",
    "aes": "AES", "des": "DES", "desede": "3DES", "tripledes": "3DES", "3des": "3DES", "des3": "3DES",
    "des-ede3": "3DES", "rc4": "RC4", "arcfour": "RC4", "arc4": "RC4", "blowfish": "Blowfish", "bf": "Blowfish",
    "md5": "MD5", "sha1": "SHA-1", "sha-1": "SHA-1", "sha256": "SHA-256", "sha-256": "SHA-256",
    "sha384": "SHA-384", "sha-384": "SHA-384", "sha512": "SHA-512", "sha-512": "SHA-512",
    "chacha20": "ChaCha20-Poly1305", "chacha20-poly1305": "ChaCha20-Poly1305",
    "kyber": "Kyber (pre-standard)", "dilithium": "Dilithium (pre-standard)", "falcon": "FN-DSA",
    "sphincs": "SLH-DSA", "sphincs+": "SLH-DSA", "slh-dsa": "SLH-DSA", "ml-kem": "ML-KEM", "ml-dsa": "ML-DSA",
    "mlkem": "ML-KEM", "mldsa": "ML-DSA", "lms": "LMS", "xmss": "XMSS",
    "x25519mlkem768": "X25519MLKEM768", "secp256r1mlkem768": "SecP256r1MLKEM768",
    "secp384r1mlkem1024": "SecP384r1MLKEM1024", "x25519kyber768draft00": "Kyber (pre-standard)",
    "mlkem768x25519-sha256": "mlkem768x25519-sha256", "sntrup761x25519-sha512": "sntrup761x25519-sha512",
    "sntrup761x25519-sha512@openssh.com": "sntrup761x25519-sha512",
    "mlkem768nistp256-sha256": "mlkem768nistp256-sha256", "mlkem1024nistp384-sha384": "mlkem1024nistp384-sha384",
    "mlkem768": "ML-KEM-768", "mlkem1024": "ML-KEM-1024", "mlkem512": "ML-KEM-512",
}
CURVE_ALIASES = {"p256": "P256", "p-256": "P256", "prime256v1": "P256", "secp256r1": "P256", "nistp256": "P256",
                 "x9_62_prime256v1": "P256", "p384": "P384", "p-384": "P384", "secp384r1": "P384", "nistp384": "P384",
                 "p521": "P521", "p-521": "P521", "secp521r1": "P521", "nistp521": "P521",
                 "secp256k1": "secp256k1", "k256": "secp256k1", "p224": "P256", "secp224r1": "P256"}


def norm(tok):
    """Map a raw token to a canonical algorithm name (best effort)."""
    if tok is None:
        return None
    t = tok.strip().strip("'\"").lower().replace("_", "-")
    m = re.match(r"^(ml-?kem)-?(512|768|1024)$", t)
    if m:
        return f"ML-KEM-{m.group(2)}"
    m = re.match(r"^(ml-?dsa)-?(44|65|87)$", t)
    if m:
        return f"ML-DSA-{m.group(2)}"
    if t.startswith("slh-dsa") or t.startswith("sphincs"):
        return "SLH-DSA"
    m = re.match(r"^aes-?(128|192|256)(?:-(\w+))?$", t)
    if m:
        return "AES-ECB" if (m.group(2) or "") == "ecb" else f"AES-{m.group(1)}"
    m = re.match(r"^(?:sha\d+|md5)with(rsa|ecdsa|dsa)", t.replace("-", ""))
    if m:
        return {"rsa": "RSASSA-PKCS1v15", "ecdsa": "ECDSA", "dsa": "DSA"}[m.group(1)]
    if t in CURVE_ALIASES:
        return f"EC-{CURVE_ALIASES[t]}"
    return TOKEN_MAP.get(t, TOKEN_MAP.get(t.replace("-", ""), None))


def curve_alg(curve, kind="ECDSA"):
    c = CURVE_ALIASES.get((curve or "").strip("'\" ").lower().replace("_", "-").replace("nid-", "")) or \
        CURVE_ALIASES.get((curve or "").strip("'\" ").lower().replace("nid_", ""))
    if not c:
        return kind
    return f"{kind}-{c}" if f"{kind}-{c}" in ALGORITHMS else kind


def resolve_ec_token(name, kind):
    """norm() returns 'EC-P256' for bare curve names; turn it into ECDSA-/ECDH- names."""
    if name and name.startswith("EC-"):
        return f"{kind}-{name[3:]}" if f"{kind}-{name[3:]}" in ALGORITHMS else kind
    return name


# ---------------------------------------------------------------------------------------------------------------
# Rules: (id, langs, regex, algorithm resolver, cryptoFunction, category)
# resolver: str (fixed alg) | int (capture group to norm()) | callable(match)->alg
# ---------------------------------------------------------------------------------------------------------------
def g(n, kind=None):
    def f(m):
        a = norm(m.group(n))
        return resolve_ec_token(a, kind) if kind else (a.replace("EC-", "ECDSA-") if a and a.startswith("EC-") else a)
    return f


def rsa_bits(n):
    return lambda m: rsa_name(int(m.group(n))) if m.group(n) and m.group(n).isdigit() else "RSA"


def java_cipher(m):
    base, mode = m.group(1).lower(), (m.group(2) or "").upper()
    if base == "aes":
        return "AES-ECB" if mode in ("", "ECB") else "AES"
    return norm(base) or "RSA"


def js_cipher(m):
    t = m.group(1).lower()
    if t.startswith("aes"):
        return norm(re.sub(r"^(aes-?\d+).*?(ecb)?$", lambda x: x.group(1) + ("-ecb" if x.group(2) else ""), t)) or "AES"
    if t.startswith("des-ede3") or t.startswith("des3"):
        return "3DES"
    if t.startswith("des"):
        return "DES"
    if t.startswith("bf"):
        return "Blowfish"
    if t.startswith("rc4"):
        return "RC4"
    if t.startswith("chacha20"):
        return "ChaCha20-Poly1305"
    return None


def jwt_alg(m):
    t = m.group(1).upper()
    if t.startswith("RS"):
        return "RSASSA-PKCS1v15"
    if t.startswith("PS"):
        return "RSASSA-PSS"
    if t.startswith("ES"):
        return {"ES256": "ECDSA-P256", "ES384": "ECDSA-P384", "ES512": "ECDSA-P521", "ES256K": "ECDSA-secp256k1"}.get(t, "ECDSA")
    if t == "EDDSA":
        return "Ed25519"
    if t.startswith("HS"):
        return "HMAC-SHA256"
    return None


def java_mac(m):
    t = m.group(1).lower()
    return "MD5" if "md5" in t else "SHA-1" if "sha1" in t else "HMAC-SHA256" if t.startswith("hmac") else norm(t)


def cli_rsa(m):
    """openssl genrsa / ssh-keygen / keytool: algorithm in group 1 (optional), key size anywhere in the command."""
    alg = norm(m.group(1)) if m.re.groups and m.group(1) else "RSA"
    if alg == "RSA":
        bits = re.findall(r"(?<![\w.])(1024|2048|3072|4096|7680|8192)(?![\w.])", m.group(0))
        return rsa_name(int(bits[-1])) if bits else "RSA"
    return resolve_ec_token(alg, "ECDSA") if alg else None


def kms_spec(m):
    t = (m.group(1) or "").upper()
    if t.startswith("RSA_"):
        return rsa_name(int(re.sub(r"\D", "", t) or 0))
    if "P256K1" in t or "SECP256K1" in t:
        return "ECDSA-secp256k1"
    for c in ("256", "384", "521"):
        if f"P{c}" in t or f"P-{c}" in t or f"NIST_P{c}" in t or t.endswith(c):
            if t.startswith(("ECC", "EC_", "EC")):
                return f"ECDSA-P{c}"
    if t.startswith("ML_DSA") or t.startswith("PQ_SIGN_ML_DSA"):
        return norm(re.sub(r".*ML_DSA_?", "ml-dsa-", t))
    if t.startswith("ML_KEM"):
        return norm(re.sub(r".*ML_KEM_?", "ml-kem-", t))
    if t.startswith("PQ_SIGN_SLH_DSA") or "SLH_DSA" in t:
        return "SLH-DSA"
    if t in ("SYMMETRIC_DEFAULT", "GOOGLE_SYMMETRIC_ENCRYPTION", "AES_256_GCM"):
        return "AES-256"
    if t.startswith("HMAC"):
        return "HMAC-SHA256"
    return None


def tls_ver(m):
    t = re.sub(r"[^0-9a-z.]", "", m.group(1).lower().replace("_", "."))
    if "ssl" in t or t in ("ssl3", "sslv3", "ssl3.version"):
        return "SSLv3"
    for v, name in (("1.3", "TLSv1.3"), ("13", "TLSv1.3"), ("1.2", "TLSv1.2"), ("12", "TLSv1.2"),
                    ("1.1", "TLSv1.1"), ("11", "TLSv1.1"), ("1.0", "TLSv1.0"), ("10", "TLSv1.0")):
        if t.endswith(v) or f"{v}." in t or f"v{v}" in t:
            return name
    if t in ("tls", "tlsv1", "tls1", "tls1.version", "tlsv1method"):
        return "TLSv1.0"
    return None


R = []


def rule(rid, langs, rx, alg, fn="unknown", cat="code", flags=re.M):
    R.append((rid, langs, re.compile(rx, flags), alg, fn, cat))


# ---------- Java / Kotlin (JCA/JCE, BouncyCastle) ----------
rule("java-secretkeyspec", L("java"), r'SecretKeySpec\([^;\n]*?,\s*"([\w-]+)"\s*\)', java_mac, "encrypt")
rule("java-mac", L("java"), r'Mac\.getInstance\(\s*"([\w-]+)"', java_mac, "digest")
rule("java-keypairgen", L("java"), r'KeyPairGenerator\.getInstance\(\s*"([\w+-]+)"', g(1), "keygen")
rule("java-keyagreement", L("java"), r'KeyAgreement\.getInstance\(\s*"([\w-]+)"', g(1, "ECDH"), "keyderive")
rule("java-signature", L("java"), r'Signature\.getInstance\(\s*"([\w/+-]+)"', lambda m: norm(m.group(1)) or norm(m.group(1).split("with")[-1].split("/")[0]) or "RSASSA-PKCS1v15", "sign")
rule("java-cipher", L("java"), r'Cipher\.getInstance\(\s*"(RSA|AES|DES|DESede|TripleDES|RC4|ARCFOUR|Blowfish|ChaCha20[\w-]*)(?:/(\w*)/[\w-]*)?"', java_cipher, "encrypt")
rule("java-cipher-aes-size", L("java"), r'Cipher\.getInstance\(\s*"(AES_(?:128|256))/(\w+)', lambda m: "AES-ECB" if m.group(2).upper() == "ECB" else norm(m.group(1)), "encrypt")
rule("java-digest", L("java"), r'MessageDigest\.getInstance\(\s*"([\w-]+)"', g(1), "digest")
rule("java-kem", L("java"), r'KEM\.getInstance\(\s*"([\w-]+)"', lambda m: norm(m.group(1)) or "ML-KEM", "encapsulate")
rule("java-sslcontext", L("java"), r'SSLContext\.getInstance\(\s*"(TLS(?:v1(?:\.[0-3])?)?|SSL(?:v3)?)"', lambda m: tls_ver(m) if m.group(1) not in ("TLS", "SSL") else ("TLSv1.2" if m.group(1) == "TLS" else "SSLv3"), "other", "protocol")
rule("java-ecgenspec", L("java"), r'ECGenParameterSpec\(\s*"([\w-]+)"', lambda m: curve_alg(m.group(1), "EC") if curve_alg(m.group(1), "ECDSA") == "ECDSA" else curve_alg(m.group(1), "ECDSA"), "keygen")
rule("java-rsa-spec", L("java"), r'RSAKeyGenParameterSpec\(\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("java-kpg-init", L("java"), r'\.initialize\(\s*(1024|2048|3072|4096|8192)\b', rsa_bits(1), "keygen")
rule("java-bc", L("java"), r'new\s+(RSAKeyPairGenerator|RSAEngine|ECKeyPairGenerator|ECDSASigner|ECDHBasicAgreement|Ed25519Signer|Ed25519KeyPairGenerator|X25519Agreement|DSASigner|DHBasicAgreement|MLKEMKeyPairGenerator|MLKEMGenerator|MLDSASigner|MLDSAKeyPairGenerator|SLHDSASigner|KyberKeyPairGenerator|DilithiumSigner|LMSSigner|XMSSSigner)\b',
     lambda m: {"RSAKeyPairGenerator": "RSA", "RSAEngine": "RSA", "ECKeyPairGenerator": "EC", "ECDSASigner": "ECDSA",
                "ECDHBasicAgreement": "ECDH", "Ed25519Signer": "Ed25519", "Ed25519KeyPairGenerator": "Ed25519",
                "X25519Agreement": "X25519", "DSASigner": "DSA", "DHBasicAgreement": "DH", "MLKEMKeyPairGenerator": "ML-KEM",
                "MLKEMGenerator": "ML-KEM", "MLDSASigner": "ML-DSA", "MLDSAKeyPairGenerator": "ML-DSA", "SLHDSASigner": "SLH-DSA",
                "KyberKeyPairGenerator": "Kyber (pre-standard)", "DilithiumSigner": "Dilithium (pre-standard)",
                "LMSSigner": "LMS", "XMSSSigner": "XMSS"}[m.group(1)], "other")
rule("java-namedgroups", L("java"), r'jdk\.tls\.namedGroups"?\s*[,=]\s*"([^"]+)"', "TLSv1.3", "other", "protocol")

# ---------- Go ----------
rule("go-rsa-gen", L("go"), r'rsa\.GenerateKey\([^,()]+,\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("go-rsa-op", L("go"), r'rsa\.(SignPKCS1v15|SignPSS|VerifyPKCS1v15|VerifyPSS|EncryptOAEP|DecryptOAEP|EncryptPKCS1v15|DecryptPKCS1v15)\b',
     lambda m: {"SignPKCS1v15": "RSASSA-PKCS1v15", "VerifyPKCS1v15": "RSASSA-PKCS1v15", "SignPSS": "RSASSA-PSS", "VerifyPSS": "RSASSA-PSS",
                "EncryptOAEP": "RSA-OAEP", "DecryptOAEP": "RSA-OAEP"}.get(m.group(1), "RSA-PKCS1v15-ENC"),
     "sign")
rule("go-ecdsa", L("go"), r'ecdsa\.(GenerateKey|Sign|SignASN1|Verify|VerifyASN1)\((?:[^()]*elliptic\.(P\d+)\(\))?', lambda m: curve_alg(m.group(2), "ECDSA"), "sign")
rule("go-ecdh", L("go"), r'ecdh\.(P256|P384|P521|X25519)\(\)', lambda m: "X25519" if m.group(1) == "X25519" else curve_alg(m.group(1), "ECDH"), "keyderive")
rule("go-ed25519", L("go"), r'ed25519\.(GenerateKey|Sign|Verify|NewKeyFromSeed)\b', "Ed25519", "sign")
rule("go-curve25519", L("go"), r'curve25519\.(X25519|ScalarMult|ScalarBaseMult)\b', "X25519", "keyderive")
rule("go-weak-import", L("go"), r'"crypto/(dsa|des|rc4|md5|sha1)"', lambda m: {"dsa": "DSA", "des": "DES", "rc4": "RC4", "md5": "MD5", "sha1": "SHA-1"}[m.group(1)], "other")
rule("go-mlkem", L("go"), r'mlkem\.(GenerateKey(768|1024)|NewEncapsulationKey(768|1024)|NewDecapsulationKey(768|1024))', lambda m: "ML-KEM-" + (m.group(2) or m.group(3) or m.group(4)), "encapsulate")
rule("go-mlkem-import", L("go"), r'"(?:crypto/mlkem|filippo\.io/mlkem768|github\.com/cloudflare/circl/kem/[\w/]+)"', "ML-KEM", "other")
rule("go-mldsa", L("go"), r'"(?:crypto/mldsa|github\.com/cloudflare/circl/sign/(?:mldsa|dilithium)[\w/]*)"', "ML-DSA", "other")
rule("go-tls-pq-group", L("go"), r'tls\.(X25519MLKEM768|SecP256r1MLKEM768|SecP384r1MLKEM1024|X25519Kyber768Draft00)\b', g(1), "other", "protocol")
rule("go-curve-prefs", L("go"), r'CurvePreferences\s*:\s*\[\]tls\.CurveID\{([^}]*)\}', lambda m: "X25519MLKEM768" if "MLKEM" in m.group(1) else "ECDH", "keyderive", "protocol")
rule("go-tls-version", L("go"), r'(Min|Max)Version\s*:\s*tls\.(VersionTLS1[0-3]|VersionSSL30)', lambda m: tls_ver(re.match(r"(.*)", m.group(2))), "other", "protocol")
rule("go-aes", L("go"), r'aes\.NewCipher\(', "AES", "encrypt")
rule("go-ssh-kex", L("go"), r'KeyExchanges\s*:\s*\[\]string\{([^}]*)\}', lambda m: "mlkem768x25519-sha256" if "mlkem" in m.group(1).lower() else "SSH", "other", "protocol")

# ---------- Rust ----------
rule("rs-rsa", L("rust"), r'RsaPrivateKey::new\([^,()]+,\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("rs-rsa-use", L("rust"), r'\buse\s+rsa::|\brsa::(?:Pkcs1v15|Oaep|Pss)', "RSA", "other")
rule("rs-ec", L("rust"), r'\b(p256|p384|p521|k256)::(?:ecdsa|ecdh|SecretKey|PublicKey)', lambda m: curve_alg(m.group(1), "ECDSA") if True else None, "other")
rule("rs-dalek", L("rust"), r'\b(ed25519_dalek|x25519_dalek)\b', lambda m: "Ed25519" if m.group(1).startswith("ed") else "X25519", "other")
rule("rs-ring-sig", L("rust"), r'ring::signature::(RSA_\w+|ECDSA_P256\w*|ECDSA_P384\w*|ED25519)', lambda m: "RSASSA-PKCS1v15" if m.group(1).startswith("RSA_PKCS1") else "RSASSA-PSS" if m.group(1).startswith("RSA_PSS") else "ECDSA-P256" if "P256" in m.group(1) else "ECDSA-P384" if "P384" in m.group(1) else "Ed25519", "sign")
rule("rs-ring-agree", L("rust"), r'agreement::(X25519|ECDH_P256|ECDH_P384)', lambda m: "X25519" if m.group(1) == "X25519" else curve_alg(m.group(1)[-4:], "ECDH"), "keyderive")
rule("rs-rustls-kx", L("rust"), r'kx_group::(X25519MLKEM768|MLKEM768|SECP256R1MLKEM768|X25519|SECP256R1|SECP384R1)\b', lambda m: {"X25519MLKEM768": "X25519MLKEM768", "MLKEM768": "ML-KEM-768", "SECP256R1MLKEM768": "SecP256r1MLKEM768", "X25519": "X25519", "SECP256R1": "ECDH-P256", "SECP384R1": "ECDH-P384"}[m.group(1)], "keyderive", "protocol")
rule("rs-rustls-provider", L("rust"), r'rustls::crypto::(ring|aws_lc_rs)::default_provider', lambda m: "X25519" if m.group(1) == "ring" else "X25519MLKEM768", "keyderive", "protocol")
rule("rs-tls12-only", L("rust"), r'with_protocol_versions\(\s*&\[\s*&?(?:rustls::version::)?TLS12\s*\]', "TLSv1.2", "other", "protocol")
rule("rs-pqc", L("rust"), r'\b(ml_kem|ml_dsa|slh_dsa|pqcrypto_\w+|oqs)::', lambda m: {"ml_kem": "ML-KEM", "ml_dsa": "ML-DSA", "slh_dsa": "SLH-DSA"}.get(m.group(1), "ML-KEM"), "other")

# ---------- Python ----------
rule("py-rsa-gen", L("python"), r'rsa\.generate_private_key\([^)]*?key_size\s*=\s*(\d{3,5})', rsa_bits(1), "keygen", flags=re.M | re.S)
rule("py-rsa-gen2", L("python"), r'rsa\.generate_private_key\(\s*(?:public_exponent\s*=\s*)?\d+\s*,\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("py-ec-gen", L("python"), r'ec\.generate_private_key\(\s*(?:curve\s*=\s*)?ec\.(SECP\w+)\(', lambda m: curve_alg(m.group(1), "ECDSA"), "keygen")
rule("py-ecdh", L("python"), r'ec\.ECDH\(\)', "ECDH", "keyderive")
rule("py-ecdsa-sign", L("python"), r'ec\.ECDSA\(', "ECDSA", "sign")
rule("py-edx", L("python"), r'\b(Ed25519|Ed448|X25519|X448)Private(?:Key)?\.generate\(', g(1), "keygen")
rule("py-dsa-dh", L("python"), r'\b(dsa)\.generate_private_key\(|\b(dh)\.generate_parameters\(', lambda m: "DSA" if m.group(1) else "DH", "keygen")
rule("py-padding", L("python"), r'padding\.(PKCS1v15|OAEP|PSS)\(', lambda m: {"PKCS1v15": "RSASSA-PKCS1v15", "OAEP": "RSA-OAEP", "PSS": "RSASSA-PSS"}[m.group(1)], "sign")
rule("py-sym", L("python"), r'algorithms\.(AES(?:128|256)?|TripleDES|Blowfish|ARC4|CAST5|IDEA|ChaCha20|Camellia)\(', lambda m: {"TripleDES": "3DES", "ARC4": "RC4", "Blowfish": "Blowfish", "ChaCha20": "ChaCha20-Poly1305", "AES128": "AES-128", "AES256": "AES-256"}.get(m.group(1), "AES" if m.group(1) == "AES" else "3DES"), "encrypt")
rule("py-ecb", L("python"), r'modes\.ECB\(', "AES-ECB", "encrypt")
rule("py-aead", L("python"), r'\b(AESGCM|AESCCM|ChaCha20Poly1305|AESSIV|AESOCB3)\(', lambda m: "ChaCha20-Poly1305" if m.group(1).startswith("ChaCha") else "AES", "encrypt")
rule("py-hashlib", L("python"), r'hashlib\.(md5|sha1|sha256|sha384|sha512)\(|hashlib\.new\(\s*[\'"](md5|sha1)[\'"]', lambda m: norm(m.group(1) or m.group(2)), "digest")
rule("py-hashes", L("python"), r'hashes\.(MD5|SHA1|SHA256|SHA384|SHA512)\(', g(1), "digest")
rule("py-pycryptodome", L("python"), r'from\s+Crypto(?:dome)?\.(?:PublicKey|Cipher|Signature|Hash)\s+import\s+([\w, ]+)', lambda m: next((a for a in (norm({"ECC": "ec", "DES3": "3des", "PKCS1_OAEP": "rsa-oaep", "PKCS1_v1_5": "rsa", "pss": "rsassa-pss", "DSS": "ecdsa", "ARC4": "rc4"}.get(x.strip(), x.strip())) for x in m.group(1).split(",")) if a), None), "other")
rule("py-pycryptodome-gen", L("python"), r'\bRSA\.generate\(\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("py-pycryptodome-ecc", L("python"), r'\bECC\.generate\(\s*curve\s*=\s*[\'"]([\w-]+)[\'"]', lambda m: "Ed25519" if "25519" in m.group(1) else curve_alg(m.group(1), "ECDSA"), "keygen")
rule("py-ssl-proto", L("python"), r'ssl\.PROTOCOL_(TLSv1_[12]|TLSv1|SSLv3|SSLv23)\b', lambda m: tls_ver(re.match(r"(.*)", m.group(1).replace("_", "."))) if m.group(1) != "SSLv23" else "TLSv1.0", "other", "protocol")
rule("py-ssl-minmax", L("python"), r'(minimum|maximum)_version\s*=\s*ssl\.TLSVersion\.(TLSv1(?:_[123])?|SSLv3)', lambda m: tls_ver(re.match(r"(.*)", m.group(2).replace("_", "."))), "other", "protocol")
rule("py-ecdh-curve", L("python"), r'set_ecdh_curve\(\s*[\'"]([\w-]+)[\'"]', lambda m: curve_alg(m.group(1), "ECDH"), "keyderive", "protocol")
rule("py-paramiko", L("python"), r'\b(RSAKey|ECDSAKey|Ed25519Key|DSSKey)\.(generate|from_private_key(?:_file)?)\(', lambda m: {"RSAKey": "RSA", "ECDSAKey": "ECDSA", "Ed25519Key": "Ed25519", "DSSKey": "DSA"}[m.group(1)], "keygen")
rule("py-oqs", L("python"), r'oqs\.(KeyEncapsulation|Signature)\(\s*[\'"]([\w-]+)[\'"]', lambda m: norm(m.group(2)) or ("ML-KEM" if m.group(1) == "KeyEncapsulation" else "ML-DSA"), "other")

# ---------- JavaScript / TypeScript ----------
rule("js-genkeypair", L("js"), r'generateKeyPair(?:Sync)?\(\s*[\'"]([\w-]+)[\'"]', lambda m: resolve_ec_token(norm(m.group(1)), "ECDSA") or "RSA", "keygen")
rule("js-modulus", L("js"), r'modulusLength\s*:\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("js-namedcurve", L("js"), r'namedCurve\s*:\s*[\'"]([\w-]+)[\'"]', lambda m: "X25519" if "25519" in m.group(1) else curve_alg(m.group(1), "ECDSA"), "keygen")
rule("js-createecdh", L("js"), r'createECDH\(\s*[\'"]([\w-]+)[\'"]', lambda m: curve_alg(m.group(1), "ECDH"), "keyderive")
rule("js-dh", L("js"), r'createDiffieHellman(?:Group)?\(', "DH", "keyderive")
rule("js-rsa-op", L("js"), r'crypto\.(publicEncrypt|privateDecrypt|privateEncrypt|publicDecrypt)\(', "RSA-PKCS1v15-ENC", "encrypt")
rule("js-createsign", L("js"), r'create(?:Sign|Verify)\(\s*[\'"]([\w-]+)[\'"]', lambda m: "RSASSA-PKCS1v15" if "rsa" in m.group(1).lower() else ("SHA-1" if m.group(1).lower() in ("sha1", "rsa-sha1") else "RSASSA-PKCS1v15"), "sign")
rule("js-cipheriv", L("js"), r'create(?:Cipher|Decipher)(?:iv)?\(\s*[\'"]([\w-]+)[\'"]', js_cipher, "encrypt")
rule("js-hash", L("js"), r'createHash\(\s*[\'"](md5|sha1|sha256|sha384|sha512)[\'"]', g(1), "digest")
rule("js-webcrypto", L("js"), r'name\s*:\s*[\'"](RSA-OAEP|RSA-PSS|RSASSA-PKCS1-v1_5|ECDSA|ECDH|Ed25519|X25519|AES-GCM|AES-CBC|AES-CTR|AES-KW|ML-KEM-\d+|ML-DSA-\d+)[\'"]', lambda m: norm(m.group(1)) or ("AES" if m.group(1).startswith("AES") else None), "other")
rule("js-tls-version", L("js"), r'(min|max)Version\s*:\s*[\'"](TLSv1(?:\.[0-3])?)[\'"]', lambda m: tls_ver(re.match(r"(.*)", m.group(2))), "other", "protocol")
rule("js-secureproto", L("js"), r'secureProtocol\s*:\s*[\'"](\w+)[\'"]', lambda m: tls_ver(re.match(r"(.*)", m.group(1).replace("_method", ""))) or "TLSv1.2", "other", "protocol")
rule("js-ecdhcurve", L("js"), r'ecdhCurve\s*:\s*[\'"]([^\'"]+)[\'"]', lambda m: "X25519MLKEM768" if "MLKEM" in m.group(1).upper() else "ECDH", "keyderive", "protocol")
rule("js-forge", L("js"), r'forge\.pki\.rsa\.generateKeyPair\(\s*(?:\{\s*bits\s*:\s*)?(\d{3,5})', rsa_bits(1), "keygen")
rule("js-forge-weak", L("js"), r'forge\.(md\.md5|md\.sha1|cipher\.createCipher\(\s*[\'"](?:DES|3DES|DES-EDE3|AES-ECB)[\'"])', lambda m: "MD5" if "md5" in m.group(1) else "SHA-1" if "sha1" in m.group(1) else "3DES", "other")
rule("js-node-rsa", L("js"), r'new\s+NodeRSA\(\s*\{\s*b\s*:\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("js-elliptic", L("js"), r'new\s+(?:EC|elliptic\.ec|EdDSA|elliptic\.eddsa)\(\s*[\'"](\w+)[\'"]', lambda m: "Ed25519" if "25519" in m.group(1) else curve_alg(m.group(1), "ECDSA"), "sign")
rule("js-cryptojs", L("js"), r'CryptoJS\.(MD5|SHA1|DES|TripleDES|RC4|Rabbit|AES)\b', lambda m: {"MD5": "MD5", "SHA1": "SHA-1", "DES": "DES", "TripleDES": "3DES", "RC4": "RC4", "Rabbit": "RC4", "AES": "AES"}[m.group(1)], "other")
rule("js-noble-pq", L("js"), r'[\'"]@noble/post-quantum(?:/(ml-kem|ml-dsa|slh-dsa))?', lambda m: norm(m.group(1)) if m.group(1) else "ML-KEM", "other")

# ---------- C / C++ (OpenSSL, BoringSSL, wolfSSL, mbedTLS, libsodium, liboqs) ----------
rule("c-rsa", L("c"), r'\bRSA_(new|generate_key(?:_ex)?|public_encrypt|private_decrypt|sign|verify)\b', "RSA", "other")
rule("c-rsa-bits", L("c"), r'EVP_PKEY_CTX_set_rsa_keygen_bits\([^,]+,\s*(\d{3,5})', rsa_bits(1), "keygen")
rule("c-evp-pkey", L("c"), r'\bEVP_PKEY_(RSA_PSS|RSA|EC|DH|DSA|ED25519|ED448|X25519|X448)\b', lambda m: {"RSA_PSS": "RSASSA-PSS", "RSA": "RSA", "EC": "EC", "DH": "DH", "DSA": "DSA", "ED25519": "Ed25519", "ED448": "Ed448", "X25519": "X25519", "X448": "X448"}[m.group(1)], "other")
rule("c-q-keygen", L("c"), r'EVP_PKEY_Q_keygen\([^,]+,[^,]+,\s*"([\w-]+)"(?:\s*,\s*(?:\(size_t\))?\s*(\d{3,5}|"[\w-]+"))?', lambda m: rsa_name(int(m.group(2))) if m.group(1).upper() == "RSA" and m.group(2) and m.group(2).isdigit() else (curve_alg(m.group(2).strip('"'), "ECDSA") if m.group(1).upper() == "EC" and m.group(2) else norm(m.group(1))), "keygen")
rule("c-ec-curve", L("c"), r'EC_KEY_new_by_curve_name\(\s*NID_(\w+)', lambda m: curve_alg(m.group(1), "ECDSA"), "keygen")
rule("c-dh-dsa", L("c"), r'\b(DH|DSA)_(new|generate_key|compute_key|sign|generate_parameters_ex)\b', lambda m: m.group(1), "other")
rule("c-ecdsa-ecdh", L("c"), r'\b(ECDSA_(?:do_)?(?:sign|verify)|ECDH_compute_key)\b', lambda m: "ECDSA" if m.group(1).startswith("ECDSA") else "ECDH", "other")
rule("c-evp-sym", L("c"), r'\bEVP_(aes_(?:128|192|256)_\w+|des_\w+|des_ede3\w*|rc4\w*|bf_\w+|chacha20_poly1305)\(', lambda m: (("AES-ECB" if m.group(1).endswith("ecb") else norm("aes-" + m.group(1).split("_")[1])) if m.group(1).startswith("aes") else "3DES" if "ede3" in m.group(1) else "DES" if m.group(1).startswith("des") else "RC4" if m.group(1).startswith("rc4") else "Blowfish" if m.group(1).startswith("bf") else "ChaCha20-Poly1305"), "encrypt")
rule("c-hash", L("c"), r'\b(MD5|SHA1)(?:_Init|_Update|_Final)?\s*\(|\bEVP_(md5|sha1|sha256|sha384|sha512)\(\)', lambda m: norm(m.group(1) or m.group(2)), "digest")
rule("c-groups", L("c"), r'SSL_(?:CTX_)?set1_(?:groups|curves)(?:_list)?\([^,]+,\s*"([^"]+)"', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else "ECDH", "keyderive", "protocol")
rule("c-proto-ver", L("c"), r'SSL_(?:CTX_)?set_(?:min|max)_proto_version\([^,]+,\s*(TLS1_[0-3]_VERSION|SSL3_VERSION)', lambda m: "SSLv3" if m.group(1).startswith("SSL3") else tls_ver(re.match(r"(.*)", m.group(1)[3:6].replace("_", "."))), "other", "protocol")
rule("c-old-method", L("c"), r'\b(TLSv1_method|TLSv1_1_method|SSLv3_method|SSLv23_method)\b', lambda m: {"TLSv1_method": "TLSv1.0", "TLSv1_1_method": "TLSv1.1", "SSLv3_method": "SSLv3", "SSLv23_method": "TLSv1.0"}[m.group(1)], "other", "protocol")
rule("c-liboqs", L("c"), r'\bOQS_(KEM|SIG)_(?:new|alg_\w+|\w+)', lambda m: "ML-KEM" if m.group(1) == "KEM" else "ML-DSA", "other")
rule("c-sodium", L("c"), r'\bcrypto_(box|sign|kx|scalarmult)(?:_\w+)?\(', lambda m: "Ed25519" if m.group(1) == "sign" else "X25519", "other")
rule("c-wolf", L("c"), r'\bwc_(MakeRsaKey|ecc_make_key\w*|ed25519_make_key|curve25519_make_key|MlKemKey_\w+|KyberKey_\w+|dilithium_\w+|MlDsa\w*)\(', lambda m: {"MakeRsaKey": "RSA", "ed25519_make_key": "Ed25519", "curve25519_make_key": "X25519"}.get(m.group(1), "ECDSA" if m.group(1).startswith("ecc") else "ML-KEM" if ("Kem" in m.group(1) or "Kyber" in m.group(1)) else "ML-DSA"), "keygen")
rule("c-mbedtls", L("c"), r'\bmbedtls_(rsa|ecdsa|ecdh|dhm)_\w+\(', lambda m: {"rsa": "RSA", "ecdsa": "ECDSA", "ecdh": "ECDH", "dhm": "DH"}[m.group(1)], "other")

# ---------- C: other crypto libraries, PKCS#11, kernel crypto API, disk-encryption cipher specs ----------
SYM = {"aes": "AES", "serpent": "Serpent", "twofish": "Twofish", "camellia": "Camellia", "sm4": "SM4",
       "des3_ede": "3DES", "3des": "3DES", "des": "DES", "blowfish": "Blowfish", "arcfour": "RC4"}


def sym_spec(cipher, mode=""):
    """Cipher (+ mode) from a gcrypt/kernel/dm-crypt token -> canonical name."""
    c, md = cipher.lower(), (mode or "").lower()
    m = re.match(r"(aes|camellia|serpent|twofish)(128|192|256)?$", c)
    if m and m.group(1) == "aes":
        if md == "ecb":
            return "AES-ECB"
        if md == "xts":
            return "AES-XTS"
        return f"AES-{m.group(2)}" if m.group(2) else "AES"
    if m:
        return SYM[m.group(1)]
    return SYM.get(c)


def kdf_name(tok):
    t = tok.lower()
    return "Argon2i" if t in ("argon2i", "argon2_i") else "Argon2id" if t.startswith("argon2") else \
           "PBKDF2" if "pbkdf2" in t else "scrypt" if "scrypt" in t else "bcrypt" if t == "bcrypt" else None


def default_spec(tok):
    """A compile-time / build-option default: dm-crypt spec, KDF or hash token."""
    m = re.match(r"(\w+?)-(xts|cbc|ecb|ctr|lrw|pcbc)-", tok, re.I)
    return (sym_spec(m.group(1), m.group(2)) if m else None) or kdf_name(tok) or norm(tok) or \
        {"rmd160": "RIPEMD-160", "ripemd160": "RIPEMD-160", "whirlpool": "Whirlpool", "crc32c": "CRC32C"}.get(tok.lower())


rule("c-gcrypt-cipher", L("c"), r'\bGCRY_CIPHER_(AES(?:128|192|256)?|3DES|DES|BLOWFISH|TWOFISH|SERPENT(?:128|192|256)|CAMELLIA(?:128|192|256)|ARCFOUR|SM4)\b',
     lambda m: sym_spec(m.group(1).replace("SERPENT", "serpent").replace("CAMELLIA", "camellia")), "encrypt")
rule("c-gcrypt-md", L("c"), r'\bGCRY_(?:MD|MAC_HMAC)_(MD5|SHA1|SHA256|SHA384|SHA512|SHA3_256|SHA3_384|SHA3_512|RMD160|WHIRLPOOL)\b',
     lambda m: {"RMD160": "RIPEMD-160", "WHIRLPOOL": "Whirlpool"}.get(m.group(1)) or norm(m.group(1)) or m.group(1).replace("SHA3_", "SHA3-"), "digest")
rule("c-gcrypt-sexp", L("c"), r'\((?:genkey|public-key|private-key)\s*\(\s*(rsa|ecc|ecdsa|dsa|elg|kyber|mlkem)\b',
     lambda m: {"rsa": "RSA", "ecc": "EC", "ecdsa": "ECDSA", "dsa": "DSA", "elg": "DH", "kyber": "ML-KEM", "mlkem": "ML-KEM"}[m.group(1)], "keygen")
rule("c-gcrypt-kdf", L("c"), r'\bGCRY_KDF_(PBKDF2|ARGON2|SCRYPT)\b', lambda m: kdf_name(m.group(1)), "keyderive")
rule("c-nettle-sym", L("c"), r'\b(?:nettle_)?(aes(?:128|192|256)|des3|des|arcfour|blowfish|twofish|serpent|camellia(?:128|192|256))_(?:set_(?:en|de)crypt_key|encrypt|decrypt)\s*\(',
     lambda m: sym_spec(re.sub(r"\d+$", "", m.group(1)) if not m.group(1).startswith("aes") else m.group(1)), "encrypt")
rule("c-nettle-pk", L("c"), r'\b(rsa_(?:sha\d+_|pss_sha\d+_)?(?:sign|verify|encrypt|decrypt)(?:_tr|_digest)?|ecdsa_(?:sign|verify)|ed25519_sha512_(?:sign|verify)|curve25519_mul)\s*\(',
     lambda m: "RSA" if m.group(1).startswith("rsa") else "ECDSA" if m.group(1).startswith("ecdsa") else "Ed25519" if m.group(1).startswith("ed25519") else "X25519", "other")
rule("pkcs11-mech", ANY_CODE, r'\bCKM_(AES_ECB|AES_\w+|DES3_\w+|DES_\w+|RSA_PKCS_KEY_PAIR_GEN|RSA_\w+|SHA\d*_RSA_\w+|ECDSA\w*|ECDH1?_\w+|EC_KEY_PAIR_GEN|EC_EDWARDS_KEY_PAIR_GEN|EDDSA|ML_KEM\w*|ML_DSA\w*|SLH_DSA\w*|SHA_1|SHA1\w*|MD5\w*)\b',
     lambda m: (lambda t: "AES-ECB" if t == "AES_ECB" else "AES" if t.startswith("AES") else "3DES" if t.startswith("DES3") else "DES" if t.startswith("DES_")
                else "RSASSA-PKCS1v15" if re.match(r"SHA\d*_RSA_PKCS$", t) else "RSA" if "RSA" in t else "ECDSA" if t.startswith(("ECDSA", "EC_KEY")) else "ECDH" if t.startswith("ECDH")
                else "Ed25519" if t.startswith(("EC_EDWARDS", "EDDSA")) else "ML-KEM" if t.startswith("ML_KEM") else "ML-DSA" if t.startswith("ML_DSA")
                else "SLH-DSA" if t.startswith("SLH") else "SHA-1" if t.startswith(("SHA_1", "SHA1")) else "MD5")(m.group(1)), "other")
rule("kernel-crypto-api", ALL, r'["\'](xts|cbc|ecb|ctr|gcm|ccm|lrw|pcbc|cts)\((aes|serpent|twofish|camellia|sm4|des3_ede|des|blowfish)\)["\']',
     lambda m: sym_spec(m.group(2), m.group(1)), "encrypt")
rule("dmcrypt-spec", ALL, r'["\'](aes|serpent|twofish|camellia|sm4|des3_ede|blowfish)-(xts|cbc|ecb|ctr|lrw|pcbc)-(plain64be|plain64|plain|essiv:\w+|benbi|null|lmk|tcw|eboiv|elephant:\w+)["\']',
     lambda m: "MD5" if m.group(3) == "lmk" else sym_spec(m.group(1), m.group(2)), "encrypt")
rule("kdf", ALL, r'(?i)["\'](argon2id|argon2i|pbkdf2|scrypt)["\']|\bKDF_(?:NAME_)?(ARGON2(?:ID|I)?|PBKDF2|SCRYPT)\b|\b(PKCS5_PBKDF2_HMAC|pbkdf2_hmac|PBKDF2WithHmac|Rfc2898DeriveBytes|argon2id_hash_raw|argon2i_hash_raw|argon2\.IDKey|pbkdf2\.Key|scrypt\.Key|hashlib\.scrypt)\w*',
     lambda m: kdf_name(m.group(1) or m.group(2) or m.group(3).replace("Rfc2898DeriveBytes", "pbkdf2").replace("argon2.IDKey", "argon2id")), "keyderive")
rule("kdf-bcrypt", ANY_CODE, r'\bbcrypt\.(?:hashpw|gensalt|hash|compare|GenerateFromPassword|CompareHashAndPassword)\b', "bcrypt", "keyderive")
rule("c-libssh-kex", L("c"), r'ssh_options_set\([^,]+,\s*SSH_OPTIONS_(?:KEY_EXCHANGE|HOSTKEYS|CIPHERS_C_S|HMAC_C_S)\s*,\s*"([^"]+)"',
     lambda m: ssh_alg("kexalgorithms", m.group(1)), "keyderive", "protocol")
rule("c-libssh-session", L("c"), r'\b(ssh_connect|ssh_bind_listen|libssh2_session_handshake)\s*\(', "SSH", "keyderive", "protocol")
rule("build-default-define", L("c"), r'#\s*define\s+DEFAULT_\w*(?:HASH|CIPHER|PBKDF|KDF|MODE)\w*\s+"([\w:.-]+)"', lambda m: default_spec(m.group(1)), "other", "config")
rule("build-default-option", CFG, r"option\(\s*'default-[\w-]*(?:hash|cipher|pbkdf|kdf)[\w-]*'[^\n]*?value\s*:\s*'([\w:.-]+)'", lambda m: default_spec(m.group(1)), "other", "config")
rule("caddy-curves", CFG, r'(?m)^\s*curves\s+([^\n#}]+)', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else "ECDH", "keyderive", "protocol")
rule("caddy-protocols", CFG, r'(?m)^\s*protocols\s+tls1\.([0-3])\b', lambda m: f"TLSv1.{m.group(1)}", "other", "protocol")

# ---------- .NET ----------
rule("cs-rsa", L("dotnet"), r'\b(?:RSA\.Create|new\s+RSACryptoServiceProvider|new\s+RSACng|RSAOpenSsl)\(\s*(\d{3,5})?', rsa_bits(1), "keygen")
rule("cs-ecdsa", L("dotnet"), r'\bECDsa(?:Cng)?\.Create\(\s*(?:ECCurve\.NamedCurves\.)?(nistP256|nistP384|nistP521)?', lambda m: curve_alg((m.group(1) or "").replace("nist", ""), "ECDSA"), "keygen")
rule("cs-ecdh", L("dotnet"), r'\bECDiffieHellman(?:Cng)?\.Create\(\s*(?:ECCurve\.NamedCurves\.)?(nistP256|nistP384|nistP521)?', lambda m: curve_alg((m.group(1) or "").replace("nist", ""), "ECDH"), "keyderive")
rule("cs-dsa", L("dotnet"), r'\b(?:DSA\.Create|new\s+DSACryptoServiceProvider)\(', "DSA", "keygen")
rule("cs-hash", L("dotnet"), r'\b(MD5|SHA1)\.(?:Create|HashData)\(|new\s+(MD5|SHA1)(?:CryptoServiceProvider|Managed)\(|HashAlgorithmName\.(MD5|SHA1)\b', lambda m: norm(m.group(1) or m.group(2) or m.group(3)), "digest")
rule("cs-sym", L("dotnet"), r'\b(TripleDES|DES|RC2)(?:CryptoServiceProvider)?\.?(?:Create)?\(', lambda m: {"TripleDES": "3DES", "DES": "DES", "RC2": "RC4"}[m.group(1)], "encrypt")
rule("cs-aes", L("dotnet"), r'\b(Aes\.Create|new\s+AesGcm|new\s+AesCcm|new\s+AesManaged)\(', "AES", "encrypt")
rule("cs-ecb", L("dotnet"), r'CipherMode\.ECB\b', "AES-ECB", "encrypt")
rule("cs-sslproto", L("dotnet"), r'SslProtocols\.(Ssl3|Tls13|Tls12|Tls11|Tls)\b', lambda m: {"Ssl3": "SSLv3", "Tls": "TLSv1.0", "Tls11": "TLSv1.1", "Tls12": "TLSv1.2", "Tls13": "TLSv1.3"}[m.group(1)], "other", "protocol")
rule("cs-pqc", L("dotnet"), r'\b(MLKem|MLDsa|SlhDsa|CompositeMLDsa)\.(?:GenerateKey|Import\w+)\(\s*(?:MLKemAlgorithm\.MLKem(\d+)|MLDsaAlgorithm\.MLDsa(\d+))?', lambda m: ("ML-KEM-" + m.group(2)) if m.group(2) else ("ML-DSA-" + m.group(3)) if m.group(3) else {"MLKem": "ML-KEM", "MLDsa": "ML-DSA", "SlhDsa": "SLH-DSA", "CompositeMLDsa": "ML-DSA"}[m.group(1)], "keygen")
rule("cs-padding", L("dotnet"), r'RSA(?:Signature|Encryption)Padding\.(Pkcs1|Pss|Oaep\w*)', lambda m: {"Pkcs1": "RSASSA-PKCS1v15", "Pss": "RSASSA-PSS"}.get(m.group(1), "RSA-OAEP"), "sign")

# ---------- Generic (any code language) ----------
rule("gen-jwt-alg", ANY_CODE | L("config"), r'[\'"](RS256|RS384|RS512|PS256|PS384|PS512|ES256K?|ES384|ES512|EdDSA)[\'"]', jwt_alg, "sign")
rule("gen-jwt-method", ANY_CODE, r'SigningMethod(RS|ES|PS)(256|384|512)\b|SignatureAlgorithm\.(RS|ES|PS)(256|384|512)\b|JWSAlgorithm\.(RS|ES|PS)(256|384|512)\b', lambda m: jwt_alg(re.match(r"(.*)", "".join(x for x in m.groups() if x))), "sign")
rule("gen-pq-hybrid", ALL, r'\b(X25519MLKEM768|SecP256r1MLKEM768|SecP384r1MLKEM1024|X25519Kyber768Draft00|mlkem768x25519-sha256|mlkem768nistp256-sha256|mlkem1024nistp384-sha384|sntrup761x25519-sha512(?:@openssh\.com)?)\b', g(1), "other", "protocol")
rule("gen-pq-alg", ALL, r'\b(ML[-_]?KEM[-_]?(?:512|768|1024)|ML[-_]?DSA[-_]?(?:44|65|87)|SLH[-_]DSA[\w-]*|SPHINCS\+?)\b', g(1), "other")
rule("gen-tls-strings", ANY_CODE, r'[\'"](SSLv3|TLSv1|TLSv1\.1)[\'"]', lambda m: tls_ver(m), "other", "protocol")

# ---------- Protocol & server configs ----------
rule("nginx-protocols", CFG, r'^\s*ssl_protocols\s+([^;]+);', lambda m: worst_tls(m.group(1)), "other", "protocol")
rule("nginx-curves", CFG, r'^\s*ssl_ecdh_curve\s+([^;]+);', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else "ECDH", "keyderive", "protocol")
rule("nginx-confcmd-groups", CFG, r'^\s*ssl_conf_command\s+(?:Groups|Curves)\s+([^;]+);', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else "ECDH", "keyderive", "protocol")
rule("nginx-ciphers", CFG, r'^\s*ssl_ciphers\s+[\'"]?([^;\'"]+)', lambda m: cipher_string_worst(m.group(1)), "other", "protocol")
rule("apache-protocol", CFG, r'^\s*SSLProtocol\s+(.+)$', lambda m: worst_tls(m.group(1), apache=True), "other", "protocol")
rule("apache-ciphers", CFG, r'^\s*SSLCipherSuite\s+(.+)$', lambda m: cipher_string_worst(m.group(1)), "other", "protocol")
rule("apache-curves", CFG, r'^\s*SSLOpenSSLConfCmd\s+(?:Curves|Groups)\s+(.+)$', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else "ECDH", "keyderive", "protocol")
rule("haproxy-ssl", CFG, r'^\s*(?:ssl-default-(?:bind|server)-(?:options|ciphers|ciphersuites|curves)|ssl-min-ver|curves)\s+(\S.*)$', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else (worst_tls(m.group(1)) or cipher_string_worst(m.group(1)) or "TLSv1.2"), "other", "protocol")
rule("envoy-tls", CFG, r'tls_(?:minimum|maximum)_protocol_version\s*:\s*[\'"]?(TLSv1_[0-3]|TLS_AUTO)', lambda m: tls_ver(re.match(r"(.*)", m.group(1).replace("_", "."))) or "TLSv1.2", "other", "protocol")
rule("envoy-curves", CFG, r'ecdh_curves\s*:\s*\[?([^\]\n]+)', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else "ECDH", "keyderive", "protocol")
rule("openssl-cnf", CFG, r'^\s*(Groups|Curves|MinProtocol|MaxProtocol|CipherString)\s*=\s*(.+)$', lambda m: ("X25519MLKEM768" if "mlkem" in m.group(2).lower() else "ECDH") if m.group(1) in ("Groups", "Curves") else (worst_tls(m.group(2)) if "Protocol" in m.group(1) else cipher_string_worst(m.group(2))), "other", "protocol")
rule("ssh-config", CFG, r'^\s*(KexAlgorithms|HostKeyAlgorithms|PubkeyAcceptedAlgorithms|PubkeyAcceptedKeyTypes|Ciphers|MACs)\s+(.+)$', lambda m: ssh_alg(m.group(1), m.group(2)), "other", "protocol", flags=re.M | re.I)
rule("ssh-hostkey", CFG, r'^\s*HostKey\s+\S*ssh_host_(rsa|ecdsa|ed25519|dsa)_key', lambda m: {"rsa": "RSA", "ecdsa": "ECDSA-P256", "ed25519": "Ed25519", "dsa": "DSA"}[m.group(1)], "sign", "protocol")
rule("java-security", CFG, r'^\s*(jdk\.tls\.(?:disabledAlgorithms|namedGroups|client\.protocols|server\.protocols)|https\.protocols)\s*[=:]\s*(.+)$', lambda m: "X25519MLKEM768" if "mlkem" in m.group(2).lower() else (worst_tls(m.group(2)) if "protocols" in m.group(1) else "TLSv1.3"), "other", "protocol")
rule("spring-ssl", CFG, r'(?:server\.ssl\.|^\s+)(enabled-protocols|protocol|ciphers)\s*[:=]\s*(.+)$', lambda m: worst_tls(m.group(2)) if "protocol" in m.group(1) else cipher_string_worst(m.group(2)), "other", "protocol")
rule("ipsec", CFG, r'^\s*(ike|esp|proposals)\s*=\s*([\w,!+-]+)$', lambda m: "IPsec/IKE" if "mlkem" not in m.group(2).lower() and "ke1_" not in m.group(2).lower() else "ML-KEM", "keyderive", "protocol")
rule("gen-jwt-hmac", ANY_CODE | L("config"), r'[\'"](HS(?:256|384|512))[\'"]|SigningMethod(HS)(?:256|384|512)\b|(?:SignatureAlgorithm|JWSAlgorithm)\.(HS)(?:256|384|512)\b',
     "HMAC-SHA256", "sign")
# ---------- command lines in shell scripts, Dockerfiles, Makefiles, CI ----------
rule("cli-openssl-genrsa", CFG, r'\bopenssl\s+genrsa\b[^\n|;&]*', lambda m: cli_rsa(m), "keygen")
rule("cli-openssl-newkey", CFG, r'-newkey\s+([A-Za-z][\w-]*)(?::\d+)?', cli_rsa, "keygen")
rule("cli-openssl-genpkey", CFG, r'\bopenssl\s+genpkey\b[^\n|;&]*?-algorithm\s+([\w-]+)[^\n|;&]*', cli_rsa, "keygen")
rule("cli-openssl-ecparam", CFG, r'\bopenssl\s+ecparam\b[^\n|;&]*?-name\s+([\w-]+)', lambda m: curve_alg(m.group(1), "ECDSA"), "keygen")
rule("cli-openssl-dhparam", CFG, r'\bopenssl\s+dhparam\b', "DH", "keygen")
rule("cli-openssl-digest", CFG, r'\bopenssl\s+(?:dgst|req|x509|ca|cms|smime)\b[^\n|;&]*?\s-(md5|sha1)\b', g(1), "digest")
rule("cli-openssl-enc", CFG, r'\bopenssl\s+enc\b[^\n|;&]*?\s-(des3|des-ede3[\w-]*|des[\w-]*|rc4[\w-]*|bf[\w-]*|aes-\d+-ecb)\b', js_cipher, "encrypt")
rule("cli-ssh-keygen", CFG, r'\bssh-keygen\b[^\n|;&]*?-t\s+(rsa|dsa|ecdsa|ed25519)\b[^\n|;&]*', cli_rsa, "keygen")
rule("cli-keytool", CFG, r'\bkeytool\b[^\n|;&]*?-keyalg\s+(\w+)[^\n|;&]*', cli_rsa, "keygen")
rule("wireguard", CFG, r'^\s*\[Interface\]', "WireGuard", "keyderive", "protocol")
rule("k8s-ingress-tls", CFG, r'(?:nginx\.ingress\.kubernetes\.io/ssl-(?:protocols|ciphers)|ssl-ecdh-curve)\s*:\s*[\'"]?([^\'"\n]+)', lambda m: "X25519MLKEM768" if "mlkem" in m.group(1).lower() else worst_tls(m.group(1)) or cipher_string_worst(m.group(1)) or "ECDH", "other", "protocol")
rule("traefik-tls", CFG, r'minVersion\s*[:=]\s*[\'"]?(VersionTLS1[0-3])', lambda m: tls_ver(re.match(r"(.*)", m.group(1))), "other", "protocol")
rule("ssh-pubkey", CFG | L("pem"), r'^\s*(?:[^\s#]+\s+)?(ssh-rsa|ssh-dss|ecdsa-sha2-nistp(?:256|384|521)|ssh-ed25519|sk-ssh-ed25519@openssh\.com)\s+(AAAA[\w+/=]+)', lambda m: ssh_pub_alg(m.group(1), m.group(2)), "verify", "related")

# ---------- IaC / cloud crypto ----------
rule("iac-kms-spec", CFG, r'(?:customer_master_key_spec|key_spec|KeySpec|keySpec)\s*[:=]\s*(?:KeySpec\.)?[\'"]?([A-Z0-9_]+)', kms_spec, "other", "iac")
rule("iac-acm-alg", CFG, r'key_algorithm\s*[:=]\s*[\'"]?(RSA_\d+|EC_prime256v1|EC_secp384r1|EC_secp521r1)', lambda m: rsa_name(int(m.group(1)[4:])) if m.group(1).startswith("RSA") else curve_alg(m.group(1)[3:], "ECDSA"), "sign", "iac")
rule("iac-lb-policy", CFG, r'(?:ssl_policy|SslPolicy|sslPolicy)\s*[:=]\s*(?:elbv2\.SslPolicy\.)?[\'"]?([\w.-]+)', lambda m: "X25519MLKEM768" if "PQ" in m.group(1).upper() else ("TLSv1.3" if "TLS13" in m.group(1).upper() else ("TLSv1.0" if re.search(r"2016-08|2015|TLS-1-0|TLS10|-1-0-", m.group(1)) else "TLSv1.2")), "other", "iac")
rule("iac-cf-minproto", CFG, r'(?:minimum_protocol_version|MinimumProtocolVersion|minimumProtocolVersion)\s*[:=]\s*(?:SecurityPolicyProtocol\.)?[\'"]?([\w.]+)', lambda m: tls_ver(re.match(r"(.*)", m.group(1).split("_")[0])) or "TLSv1.2", "other", "iac")
rule("iac-min-tls", CFG, r'(?:min_tls_version|minimum_tls_version|security_policy|minTlsVersion|MinimumTlsVersion)\s*[:=]\s*[\'"]?(TLS_?1_[0-3]|TLS1_[0-3]|1\.[0-3])', lambda m: tls_ver(re.match(r"(.*)", m.group(1).replace("_", "."))), "other", "iac")
rule("iac-gcp-kms", CFG, r'algorithm\s*[:=]\s*[\'"]((?:RSA|EC)_SIGN_\w+|RSA_DECRYPT_\w+|PQ_SIGN_\w+|ML_KEM_\w+|GOOGLE_SYMMETRIC_ENCRYPTION)', lambda m: kms_spec(re.match(r"(.*)", m.group(1).replace("EC_SIGN_P", "ECC_NIST_P").split("_SHA")[0])) or "RSA", "other", "iac")
rule("iac-azure-key", CFG, r'key_type\s*[:=]\s*[\'"](RSA|RSA-HSM|EC|EC-HSM|rsa|ec|ed25519)[\'"]', lambda m: {"rsa": "RSA", "rsa-hsm": "RSA", "ec": "EC", "ec-hsm": "EC", "ed25519": "Ed25519"}[m.group(1).lower()], "other", "iac")
rule("iac-key-bits", CFG, r'(?:key_size|key_bits|rsa_bits|keySize)\s*[:=]\s*[\'"]?(1024|2048|3072|4096|8192)\b', rsa_bits(1), "keygen", "iac")
rule("iac-tls-pk", CFG, r'algorithm\s*[:=]\s*[\'"]?(RSA|ECDSA|ED25519|Ed25519)\b[\'"]?', lambda m: {"RSA": "RSA", "ECDSA": "ECDSA", "ED25519": "Ed25519", "Ed25519": "Ed25519"}[m.group(1)], "keygen", "iac")
rule("iac-ecdsa-curve", CFG, r'(?:ecdsa_curve|curve)\s*[:=]\s*[\'"](P-?256|P-?384|P-?521|P224)[\'"]', lambda m: curve_alg(m.group(1), "ECDSA"), "keygen", "iac")
rule("iac-vault-pki", CFG, r'key_type\s*[:=]\s*[\'"](rsa|ec|ed25519)[\'"]', lambda m: {"rsa": "RSA", "ec": "EC", "ed25519": "Ed25519"}[m.group(1)], "keygen", "iac")


# Why-it-matters notes attached to findings: the non-obvious PQC consequences Claude should surface.
RULE_NOTES = {
    "c-libssh-session": "libssh/libssh2 session with library-default KEX unless SSH_OPTIONS_KEY_EXCHANGE is set; PQ KEX (mlkem768x25519-sha256 / mlkem1024nistp384-sha384) needs libssh >= 0.12 (0.12.1 fixes ML-KEM bugs); libssh2 has none. Data carried over it is HNDL-exposed.",
    "dmcrypt-spec": "dm-crypt/LUKS cipher spec. XTS splits the key in two: a 512-bit XTS key is AES-256, a 256-bit one is AES-128. 'lmk' IV generator is MD5-based (loop-AES compatibility).",
    "kernel-crypto-api": "Linux kernel crypto API algorithm string; check the key length passed alongside it (XTS keys are double length).",
    "kdf": "Password KDF: symmetric, so not Shor-exposed. FIPS 140-3 / CNSA only approve PBKDF2 (SP 800-132); Argon2/scrypt/bcrypt block validation.",
    "pkcs11-mech": "PKCS#11 mechanism (HSM/token). PQC needs PKCS#11 3.2 mechanisms (CKM_ML_KEM, CKM_ML_DSA) and HSM firmware support: a vendor question.",
    "build-default-define": "Compile-time crypto default; ships in every build unless overridden, so treat it as the effective production setting.",
    "build-default-option": "Build-option crypto default; ships in every build unless overridden at configure time.",
    "caddy-curves": "An explicit Caddy 'curves' list replaces the defaults (x25519mlkem768 first); omit it or keep x25519mlkem768 in the list.",
    "caddy-protocols": "TLS 1.2 clients can never negotiate hybrid PQ key exchange; move to 'protocols tls1.3' once TLS 1.2 traffic is measured as negligible.",
    "go-curve-prefs": "Explicit CurvePreferences overrides Go 1.24+'s default X25519MLKEM768; add tls.X25519MLKEM768 first or remove the field. The go.mod 'go' line must also be >= 1.24, or GODEBUG tlsmlkem=0 stays in force whatever the toolchain.",
    "go-tls-version": "MaxVersion TLS 1.2 blocks hybrid PQ key exchange entirely (hybrid groups are TLS 1.3 only).",
    "rs-rustls-provider": "rustls 'ring' provider has no ML-KEM; switch to aws-lc-rs provider (X25519MLKEM768 default in recent rustls 0.23).",
    "rs-tls12-only": "TLS 1.2-only rustls config blocks hybrid PQ key exchange.",
    "java-cipher": "Bare \"AES\" in JCE means AES/ECB/PKCS5Padding: classically broken mode, fix now regardless of PQC.",
    "nginx-curves": "Pins classical groups; with OpenSSL 3.5+ use e.g. 'ssl_ecdh_curve X25519MLKEM768:X25519:prime256v1;'.",
    "nginx-confcmd-groups": "Group list decides hybrid PQ support; must include X25519MLKEM768 (OpenSSL 3.5+).",
    "nginx-protocols": "Any TLS < 1.3 path negotiates classical-only key exchange; hybrid PQ needs TLS 1.3.",
    "apache-protocol": "Hybrid PQ key exchange requires TLS 1.3 enabled.",
    "openssl-cnf": "System-wide OpenSSL Groups/MinProtocol settings affect every linked service.",
    "ssh-config": "OpenSSH 10.0 defaults to mlkem768x25519-sha256 and 10.1 warns on non-PQ kex; a pinned KexAlgorithms list silently disables it.",
    "iac-lb-policy": "AWS ALB/NLB PQ policies exist (e.g. ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09); note CLI/CloudFormation default is still ELBSecurityPolicy-2016-08 (allows TLS 1.0).",
    "iac-kms-spec": "KMS key spec is fixed at creation: PQ migration means a new key (e.g. ML_DSA_*), not an in-place change.",
    "iac-acm-alg": "Managed certificate algorithm; public PQ certificates are not yet issuable, plan for shorter lifetimes + automation.",
    "wireguard": "WireGuard is X25519-only; add a PQ-derived PSK (e.g. Rosenpass) for HNDL protection.",
    "gen-jwt-hmac": "HMAC-signed JWT: quantum-safe, but the secret is shared, so every verifier can also mint tokens.",
    "gen-jwt-alg": "JWT/JOSE signature; PQ JOSE (ML-DSA) is still emerging; keep token lifetimes short and centralise signing.",
    "java-sslcontext": "SSLContext \"TLS\" negotiates the JDK default; hybrid PQ groups depend on JDK version/provider.",
    "cs-sslproto": "Pinning SslProtocols prevents OS defaults; hybrid PQ needs TLS 1.3 and (on Windows) Schannel hybrid ML-KEM is opt-in; on Linux it follows OpenSSL >= 3.5.",
    "py-ssl-minmax": "maximum_version TLS 1.2 blocks hybrid PQ key exchange.",
    "js-tls-version": "maxVersion TLSv1.2 blocks hybrid PQ key exchange.",
    "c-groups": "Explicit group list must include X25519MLKEM768 for hybrid PQ (OpenSSL 3.5+/BoringSSL/AWS-LC).",
}


def worst_tls(s, apache=False):
    """Return the oldest TLS version enabled in a protocol list (what an attacker can force)."""
    low = s.lower()
    if apache and re.search(r"\ball\b", low) and "-tlsv1 " not in low + " " and "-tlsv1.1" not in low:
        return "TLSv1.0"
    for pat, v in ((r"sslv3", "SSLv3"), (r"tlsv1(?![.\d_])|tls1\.0|tlsv1\.0|tls1_0|\btls1\b", "TLSv1.0"),
                   (r"tlsv1\.1|tls1\.1|tlsv1_1|tls1_1", "TLSv1.1"), (r"tlsv1\.2|tls1\.2|tlsv1_2|tls1_2", "TLSv1.2"),
                   (r"tlsv1\.3|tls1\.3|tlsv1_3|tls1_3", "TLSv1.3")):
        for mm in re.finditer(pat, low):
            if low[max(0, mm.start() - 1):mm.start()] not in ("-", "!"):
                return v
    return None


def cipher_string_worst(s):
    low = s.lower()
    for tok, alg in (("rc4", "RC4"), ("3des", "3DES"), ("des-cbc3", "3DES"), ("des-ede3", "3DES"), ("des-cbc", "DES"), ("md5", "MD5"), ("null", "TLSv1.0")):
        if re.search(r"(?<![!-])\b" + re.escape(tok), low):
            return alg
    if re.search(r"(?<![!-])\b(dhe-|edh-)", low):
        return "DH"
    if "ecdhe" in low or "ecdh" in low:
        return "ECDH"
    return "TLSv1.2"


def ssh_alg(kind, val):
    low = val.lower()
    k = kind.lower()
    if k == "kexalgorithms":
        if "mlkem1024nistp384" in low:
            return "mlkem1024nistp384-sha384"
        if "mlkem768x25519" in low or "mlkem768nistp256" in low:
            return "mlkem768x25519-sha256"
        if "sntrup761" in low:
            return "sntrup761x25519-sha512"
        if "diffie-hellman-group1" in low or "group-exchange-sha1" in low or "group14-sha1" in low:
            return "DH"
        return "X25519" if "curve25519" in low else "ECDH"
    if k in ("hostkeyalgorithms", "pubkeyacceptedalgorithms", "pubkeyacceptedkeytypes"):
        if "ssh-dss" in low:
            return "DSA"
        if "ssh-rsa" in low and "rsa-sha2" not in low:
            return "RSASSA-PKCS1v15"
        return "Ed25519" if "ed25519" in low else "ECDSA"
    if k == "ciphers":
        return "3DES" if "3des" in low else ("AES-128" if "aes128" in low and "aes256" not in low else "AES-256")
    if k == "macs":
        return "MD5" if "md5" in low else ("SHA-1" if re.search(r"hmac-sha1(?!-)|hmac-sha1-", low) else "HMAC-SHA256")
    return "SSH"


def ssh_pub_alg(kind, b64):
    if kind == "ssh-rsa":
        try:
            raw = base64.b64decode(b64 + "==")
            parts, i = [], 0
            while i < len(raw) and len(parts) < 3:
                n = int.from_bytes(raw[i:i + 4], "big"); i += 4
                parts.append(raw[i:i + n]); i += n
            return rsa_name(int.from_bytes(parts[2], "big").bit_length())
        except Exception:
            return "RSA"
    return {"ssh-dss": "DSA", "ssh-ed25519": "Ed25519", "sk-ssh-ed25519@openssh.com": "Ed25519"}.get(kind) or curve_alg(kind[-3:] and "p" + kind[-3:], "ECDSA")


# ---------------------------------------------------------------------------------------------------------------
# Minimal DER / X.509 parsing (enough for algorithm, key size, curve, validity, subject CN, CA flag).
# ---------------------------------------------------------------------------------------------------------------
def der_tlv(d, i):
    tag = d[i]; i += 1
    ln = d[i]; i += 1
    if ln & 0x80:
        n = ln & 0x7F
        ln = int.from_bytes(d[i:i + n], "big"); i += n
    return tag, i, ln  # content starts at i


def der_children(d, start, ln):
    i, end, out = start, start + ln, []
    while i < end:
        tag, cs, cl = der_tlv(d, i)
        out.append((tag, cs, cl))
        i = cs + cl
    return out


def oid_str(b):
    vals, v = [], 0
    for x in b:
        v = (v << 7) | (x & 0x7F)
        if not x & 0x80:
            vals.append(v); v = 0
    first = vals[0]
    return ".".join(map(str, [min(first // 40, 2), first - 40 * min(first // 40, 2)] + vals[1:]))


def der_time(d, tag, s, l):
    t = d[s:s + l].decode("ascii", "replace").rstrip("Z")
    try:
        if tag == 0x17:
            yy = int(t[:2]); t = ("19" if yy >= 50 else "20") + t
        return datetime.datetime.strptime(t[:14], "%Y%m%d%H%M%S").strftime("%Y-%m-%d")
    except Exception:
        return None


def parse_spki(d, s, l):
    """SubjectPublicKeyInfo -> (alg_name, key_bits, curve)"""
    alg_seq, bitstr = der_children(d, s, l)[:2]
    parts = der_children(d, alg_seq[1], alg_seq[2])
    oid = oid_str(d[parts[0][1]:parts[0][1] + parts[0][2]])
    name, bits, curve = OIDS.get(oid, f"OID:{oid}"), None, None
    if name == "RSA":
        try:
            seq = der_children(d, bitstr[1] + 1, bitstr[2] - 1)[0]
            mod = der_children(d, seq[1], seq[2])[0]
            bits = int.from_bytes(d[mod[1]:mod[1] + mod[2]], "big").bit_length()
            name = rsa_name(bits)
        except Exception:
            pass
    elif name == "EC" and len(parts) > 1 and parts[1][0] == 0x06:
        curve = CURVE_OIDS.get(oid_str(d[parts[1][1]:parts[1][1] + parts[1][2]]))
        name = curve_alg(curve, "ECDSA") if curve else "ECDSA"
    return name, bits, curve


def parse_cert(der):
    top = der_children(der, *der_tlv(der, 0)[1:])
    tbs, sigalg = top[0], top[1]
    sig_oid = oid_str(der[der_children(der, sigalg[1], sigalg[2])[0][1]:][:der_children(der, sigalg[1], sigalg[2])[0][2]])
    f = der_children(der, tbs[1], tbs[2])
    if f[0][0] == 0xA0:
        f = f[1:]
    issuer, validity, subject, spki = f[2], f[3], f[4], f[5]
    nb, na = [der_time(der, t, s, l) for t, s, l in der_children(der, validity[1], validity[2])[:2]]
    key_alg, bits, curve = parse_spki(der, spki[1], spki[2])
    subj_bytes = der[subject[1]:subject[1] + subject[2]]
    cn = None
    k = subj_bytes.find(bytes([0x06, 0x03, 0x55, 0x04, 0x03]))
    if k >= 0:
        _, cs, cl = der_tlv(subj_bytes, k + 5)
        cn = subj_bytes[cs:cs + cl].decode("utf-8", "replace")
    tbs_bytes = der[tbs[1]:tbs[1] + tbs[2]]
    # shortcut: CA flag found by byte search for basicConstraints OID followed by cA=TRUE; good enough for inventory.
    bc = tbs_bytes.find(bytes([0x06, 0x03, 0x55, 0x1D, 0x13]))
    is_ca = bc >= 0 and bytes([0x01, 0x01, 0xFF]) in tbs_bytes[bc:bc + 20]
    return dict(subject_cn=cn, not_before=nb, not_after=na, key_algorithm=key_alg, key_bits=bits, curve=curve,
                signature_algorithm=OIDS.get(sig_oid, f"OID:{sig_oid}"), signature_oid=sig_oid,
                weak_signature_hash=WEAK_SIG_HASH_OIDS.get(sig_oid),
                self_signed=der[issuer[1]:issuer[1] + issuer[2]] == subj_bytes, is_ca=is_ca,
                sha256_fingerprint=hashlib.sha256(der).hexdigest())


PEM_RX = re.compile(r"-----BEGIN ([A-Z0-9 ]+)-----\s*(.*?)-----END \1-----", re.S)


def pem_blocks(text):
    for m in PEM_RX.finditer(text):
        body = re.sub(r"^[\w-]+:.*$", "", m.group(2), flags=re.M)  # drop Proc-Type headers
        yield m.group(1), text.count("\n", 0, m.start()) + 1, re.sub(r"\s+", "", body)


def private_key_alg(label, b64):
    """Algorithm of a private key from its public header only; never returns key material."""
    if label.startswith("RSA"):
        return "RSA"
    if label.startswith("EC"):
        return "EC"
    if label.startswith("DSA"):
        return "DSA"
    if label.startswith("ENCRYPTED"):
        return "unknown (encrypted)"
    try:
        der = base64.b64decode(b64)
        if label.startswith("OPENSSH"):
            i = der.index(b"\x00\x00\x00", 15)
            n = int.from_bytes(der[i:i + 4], "big")
            # skip ciphername, kdfname, kdfopts, nkeys, then read pubkey blob's first string (key type)
            j = 15
            for _ in range(3):
                ln = int.from_bytes(der[j:j + 4], "big"); j += 4 + ln
            j += 4  # nkeys
            j += 4  # pubkey blob length
            ln = int.from_bytes(der[j:j + 4], "big")
            kt = der[j + 4:j + 4 + ln].decode()
            return {"ssh-rsa": "RSA", "ssh-ed25519": "Ed25519", "ssh-dss": "DSA"}.get(kt, "ECDSA" if kt.startswith("ecdsa") else kt)
        # PKCS#8: SEQ { INT version, SEQ { OID, params }, OCTET STRING key }
        top = der_children(der, *der_tlv(der, 0)[1:])
        alg = der_children(der, top[1][1], top[1][2])
        oid = oid_str(der[alg[0][1]:alg[0][1] + alg[0][2]])
        name = OIDS.get(oid, f"OID:{oid}")
        if name == "EC" and len(alg) > 1 and alg[1][0] == 0x06:
            return curve_alg(CURVE_OIDS.get(oid_str(der[alg[1][1]:alg[1][1] + alg[1][2]])), "ECDSA")
        return name
    except Exception:
        return "unknown"


# ---------------------------------------------------------------------------------------------------------------
# Dependencies & runtimes
# ---------------------------------------------------------------------------------------------------------------
# (ecosystem, name regex, display, pqc_from or None (=no PQC support), note)
# shortcut: pqc_from versions are curated knowledge as of 2026-12; refresh references/library-matrix.md when stale.
LIBS = [
    ("npm", r"node-forge", "node-forge", None, "No PQC; RSA/legacy-heavy. Replace with node:crypto (Node 24+) or @noble/post-quantum."),
    ("npm", r"jsrsasign", "jsrsasign", None, "No PQC. Plan replacement."),
    ("npm", r"node-rsa", "node-rsa", None, "RSA only. Replace."),
    ("npm", r"elliptic", "elliptic", None, "Classical ECC only."),
    ("npm", r"jsonwebtoken", "jsonwebtoken", None, "RS/ES/PS algorithms only; no ML-DSA JOSE."),
    ("npm", r"jose", "jose (panva)", None, "Check release notes for ML-DSA JOSE (draft-ietf-cose-dilithium)."),
    ("npm", r"@noble/post-quantum", "@noble/post-quantum", "0.1.0", "Pure-JS ML-KEM/ML-DSA/SLH-DSA (not FIPS validated)."),
    ("npm", r"crypto-js", "crypto-js", None, "Unmaintained; legacy ciphers. Replace with WebCrypto/node:crypto."),
    ("npm", r"tweetnacl", "tweetnacl", None, "X25519/Ed25519 only."),
    ("pypi", r"cryptography", "cryptography (pyca)", "49.0.0", "ML-KEM/ML-DSA with OpenSSL>=3.5 from 49.0 (47.0 only for AWS-LC/BoringSSL builds); ML-DSA X.509 in 49; no SLH-DSA yet."),
    ("pypi", r"pyopenssl", "pyOpenSSL", None, "Follows cryptography/OpenSSL; TLS groups depend on linked OpenSSL."),
    ("pypi", r"pycryptodomex?", "PyCryptodome", None, "No PQC. Plan replacement for asymmetric use."),
    ("pypi", r"pyjwt", "PyJWT", None, "RS/ES/PS/EdDSA only."),
    ("pypi", r"python-jose", "python-jose", None, "Unmaintained; no PQC."),
    ("pypi", r"paramiko", "paramiko", None, "No PQC KEX; prefer OpenSSH 10+ for transport."),
    ("pypi", r"m2crypto", "M2Crypto", None, "Legacy OpenSSL wrapper."),
    ("pypi", r"liboqs-python|oqs", "liboqs-python", "0.10.0", "PQC via liboqs (research-grade, not FIPS)."),
    ("pypi", r"pynacl", "PyNaCl", None, "X25519/Ed25519 only."),
    ("pypi", r"ecdsa", "python-ecdsa", None, "Pure-Python ECDSA; side-channel prone; no PQC."),
    ("pypi", r"rsa", "python-rsa", None, "Pure-Python RSA; replace."),
    ("go", r"golang\.org/x/crypto", "golang.org/x/crypto", None, "Check x/crypto/ssh for mlkem768x25519-sha256 support in your version (UNVERIFIED first version); TLS PQ comes from the Go toolchain (>=1.24)."),
    ("go", r"github\.com/cloudflare/circl", "cloudflare/circl", "1.3.7", "ML-KEM/ML-DSA/hybrids (not FIPS)."),
    ("go", r"github\.com/golang-jwt/jwt(?:/v\d)?", "golang-jwt", None, "RS/ES/PS/EdDSA only."),
    ("go", r"github\.com/caddyserver/certmagic|github\.com/mholt/acmez(?:/v\d)?|github\.com/go-acme/lego(?:/v\d)?", "ACME client (certmagic/acmez/lego)", None, "Obtains classical ECDSA P-256 / RSA certificates; PQ public certs depend on CAs (Merkle Tree Certificates / ML-DSA), so plan-and-prepare."),
    ("go", r"github\.com/smallstep/certificates|go\.step\.sm/crypto", "smallstep CA", None, "Private CA: check ML-DSA issuance support; root CA lifetime drives urgency."),
    ("go", r"github\.com/open-quantum-safe/liboqs-go", "liboqs-go", "0.9.0", "PQC via liboqs."),
    ("maven", r"org\.bouncycastle:bcprov-[\w-]+|bcprov-jdk\w+", "BouncyCastle bcprov", "1.79", "ML-KEM/ML-DSA/SLH-DSA final names from 1.79; TLS hybrids in bctls (verify)."),
    ("maven", r"org\.bouncycastle:bctls-[\w-]+|bctls-jdk\w+", "BouncyCastle bctls", None, "Hybrid TLS group support UNVERIFIED; JDK 27 (or JDK 25 Oct-2026 CPU) provides hybrid TLS natively."),
    ("maven", r"org\.bouncycastle:bc-fips|bc-fips", "BC-FIPS", None, "No CMVP certificate confirmed to cover PQC (BC-FJA 2.1.1 #4943 does not); BC-FJA 2.2.0 has PQC; check validation status."),
    ("maven", r"com\.nimbusds:nimbus-jose-jwt|nimbus-jose-jwt", "Nimbus JOSE+JWT", None, "No ML-DSA JOSE yet (verify)."),
    ("maven", r"(?:io\.jsonwebtoken:)?jjwt[\w-]*", "JJWT", None, "RS/ES/PS/EdDSA only."),
    ("maven", r"com\.google\.crypto\.tink:tink|tink", "Google Tink", None, "Check for ML-KEM/ML-DSA primitives."),
    ("cargo", r"rustls", "rustls", "0.23.27", "0.23.27+: X25519MLKEM768 preferred by default with aws-lc-rs provider; ML-DSA certs default from 0.23.44. ring provider has no PQ."),
    ("cargo", r"aws-lc-rs", "aws-lc-rs", "1.10.0", "ML-KEM; FIPS feature available."),
    ("cargo", r"ring", "ring", None, "No PQC. Switch rustls provider to aws-lc-rs."),
    ("cargo", r"openssl", "openssl crate", None, "PQC depends on linked OpenSSL >= 3.5."),
    ("cargo", r"rsa", "rsa crate", None, "RSA only."),
    ("cargo", r"ml-kem", "ml-kem (RustCrypto)", "0.2.0", "Pure-Rust ML-KEM (not FIPS)."),
    ("cargo", r"ml-dsa", "ml-dsa (RustCrypto)", "0.0.4", "Pure-Rust ML-DSA (not FIPS)."),
    ("cargo", r"ed25519-dalek|x25519-dalek|p256|p384|k256", "RustCrypto ECC", None, "Classical ECC only."),
    ("nuget", r"BouncyCastle\.Cryptography", "BouncyCastle.Cryptography (.NET)", "2.5.0", "NIST PQC algorithms added in 2.5.x (exact version UNVERIFIED)."),
    ("nuget", r"Portable\.BouncyCastle|BouncyCastle(?!\.)", "Portable.BouncyCastle (legacy)", None, "Unmaintained; migrate to BouncyCastle.Cryptography."),
    ("nuget", r"System\.IdentityModel\.Tokens\.Jwt|Microsoft\.IdentityModel\.\w+", "Microsoft.IdentityModel", None, "RS/ES/PS only."),
    ("system", r"openssl", "OpenSSL", "3.5.0", "3.5 LTS: ML-KEM/ML-DSA/SLH-DSA, X25519MLKEM768 default keyshare."),
    ("system", r"libssl3|libssl-dev|openssl-libs", "OpenSSL (distro pkg)", "3.5.0", "Distro OpenSSL version decides TLS hybrid support."),
    ("system", r"wolfssl", "wolfSSL", "5.6.6", "ML-KEM/ML-DSA available (verify build flags)."),
    ("system", r"liboqs", "liboqs", "0.15.0", "Research-grade, non-FIPS; 0.15 removed Kyber/Dilithium names, 0.16 removed SPHINCS+."),
    ("system", r"aws-lc", "AWS-LC", "1.30.0", "AWS-LC FIPS 3.0 (CMVP #5314) is the first FIPS 140-3 module with ML-KEM."),
    ("system", r"boringssl", "BoringSSL", "0", "X25519MLKEM768 supported in current BoringSSL."),
    ("system", r"mbedtls", "Mbed TLS", None, "No PQC KEX in TLS (verify 4.x)."),
    ("system", r"gnutls", "GnuTLS", None, "Hybrid ML-KEM support depends on build (UNVERIFIED); prefer OpenSSL 3.5+/AWS-LC paths."),
    ("system", r"libsodium", "libsodium", None, "X25519/Ed25519 only."),
    ("system", r"libssh", "libssh", "0.12.1", "mlkem768x25519-sha256 / mlkem1024nistp384-sha384 KEX from 0.12 (0.12.1 fixes ML-KEM bugs); not FIPS-approved in RHEL builds."),
    ("system", r"libssh2", "libssh2", None, "No PQ key exchange (verify latest)."),
    ("system", r"libgcrypt|gcrypt", "libgcrypt", "1.11.0", "ML-KEM (Kyber) API from 1.11 (verify); no TLS of its own."),
    ("system", r"nettle", "Nettle", None, "PQC support UNVERIFIED; GnuTLS hybrid support depends on it."),
    ("system", r"nss", "NSS", None, "Firefox negotiates X25519MLKEM768 via NSS; check the NSS version you link (UNVERIFIED first version)."),
]

RUNTIME_PQC = {  # runtime -> (first version with native PQC TLS by default, note). Source: research 2026-12-05.
    "go": ("1.24", "Go 1.24+: crypto/mlkem + X25519MLKEM768 default in crypto/tls; 1.26 adds SecP256r1MLKEM768/SecP384r1MLKEM1024 by default; 1.27 adds crypto/mldsa and ML-DSA in TLS/x509. Explicit CurvePreferences overrides the defaults."),
    "java": ("27", "JDK 24+: ML-KEM (JEP 496) & ML-DSA (JEP 497) APIs. Hybrid TLS 1.3 (JEP 527, X25519MLKEM768 preferred) in JDK 27; JDK 25 LTS gets parity in the Oct-2026 CPU. JDK 26 has none."),
    "node": ("24.7", "Node 24.7+: WebCrypto/node:crypto ML-KEM & ML-DSA (needs bundled OpenSSL 3.5); TLS hybrid follows the linked OpenSSL."),
    "python": (None, "ssl module uses the linked OpenSSL: hybrid TLS needs OpenSSL >= 3.5 at runtime; pyca/cryptography >= 49 for ML-KEM/ML-DSA with OpenSSL."),
    "dotnet": ("10.0", ".NET 10: MLKem (GA), MLDsa/SlhDsa/CompositeMLDsa (experimental); needs OpenSSL >= 3.5 on Linux or Win11/Server 2025 CNG; no macOS. Schannel hybrid TLS is opt-in."),
    "rust": (None, "Depends on rustls provider: aws-lc-rs (rustls >= 0.23.27 prefers X25519MLKEM768); ring has no PQ."),
}

BASE_IMAGE_OPENSSL = [  # (regex on FROM image, openssl series, pqc-ready)
    (r"debian:(bookworm|12)|bookworm", "3.0", False), (r"debian:(trixie|13)|trixie", "3.5", True),
    (r"debian:(bullseye|11)|bullseye", "1.1.1", False), (r"ubuntu:(20\.04|focal)", "1.1.1", False),
    (r"ubuntu:(22\.04|jammy)", "3.0", False), (r"ubuntu:(24\.04|noble)", "3.0", False),
    (r"ubuntu:(25\.10|questing|26\.04)", "3.5", True), (r"alpine:3\.(1\d|2[01])\b", "3.x<3.5", False),
    (r"alpine:3\.(2[2-9])\b", "3.5", True), (r"(?:ubi|rhel)9", "3.x (RHEL 9.6+ ships PQC preview)", None),
    (r"(?:ubi|rhel)10", "3.5", True), (r"amazonlinux:2023", "3.x (verify)", None), (r"amazonlinux:2\b", "1.0.2/1.1.1", False),
    (r"distroless", "depends on base (verify)", None),
]


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4]) or (0,)


def parse_deps(rel, text, findings_add):
    name = os.path.basename(rel).lower()
    eco = None
    pairs = []  # (dep_name, version, line)

    def ln(pos):
        return text.count("\n", 0, pos) + 1

    if name == "package.json":
        eco = "npm"
        try:
            j = json.loads(text)
            for sect in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                for k, v in (j.get(sect) or {}).items():
                    p = text.find(f'"{k}"')
                    pairs.append((k, str(v), ln(max(p, 0))))
            node = (j.get("engines") or {}).get("node")
            if node:
                findings_add("runtime", dict(runtime="node", version=node, file=rel, line=ln(text.find('"node"'))))
        except Exception:
            pass
    elif re.match(r"(requirements.*\.txt|constraints.*\.txt|pipfile|pyproject\.toml|setup\.cfg|setup\.py|poetry\.lock|uv\.lock)$", name):
        eco = "pypi"
        for m in re.finditer(r'(?im)^\s*["\']?([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?\s*(?:[=<>~!]=?\s*|=\s*["\']|\s*version\s*=\s*["\'])["\']?v?([0-9][\w.\-]*)?', text):
            pairs.append((m.group(1), m.group(2) or "", ln(m.start())))
    elif name == "go.mod":
        eco = "go"
        for m in re.finditer(r"(?m)^\s*(?:require\s+)?([\w.\-]+\.[\w.\-/]+)\s+v([\w.\-+]+)", text):
            pairs.append((m.group(1), m.group(2), ln(m.start())))
        for m in re.finditer(r"(?m)^(go|toolchain)\s+(?:go)?([\d.]+)", text):
            findings_add("runtime", dict(runtime="go", version=m.group(2), file=rel, line=ln(m.start())))
    elif name in ("cargo.toml", "cargo.lock"):
        eco = "cargo"
        for m in re.finditer(r'(?m)^\s*([\w\-]+)\s*=\s*(?:"([^"]+)"|\{[^}]*?version\s*=\s*"([^"]+)")', text):
            pairs.append((m.group(1), m.group(2) or m.group(3), ln(m.start())))
        for m in re.finditer(r'(?m)^name\s*=\s*"([\w\-]+)"\s*\nversion\s*=\s*"([^"]+)"', text):
            pairs.append((m.group(1), m.group(2), ln(m.start())))
    elif name == "pom.xml" or name.endswith(".gradle") or name.endswith(".gradle.kts") or name == "libs.versions.toml":
        eco = "maven"
        for m in re.finditer(r"<artifactId>([\w.\-]+)</artifactId>\s*(?:<version>([^<]+)</version>)?", text):
            pairs.append((m.group(1), m.group(2) or "", ln(m.start())))
        for m in re.finditer(r'["\']([\w.\-]+):([\w.\-]+):([\w.\-]+)["\']', text):
            pairs.append((f"{m.group(1)}:{m.group(2)}", m.group(3), ln(m.start())))
        for m in re.finditer(r"<(?:maven\.compiler\.(?:release|source)|java\.version|release)>(\d+)<|languageVersion(?:\.set\(|\s*=\s*)JavaLanguageVersion\.of\((\d+)\)|JavaVersion\.VERSION_(\d+)|jvmTarget\s*=\s*['\"](\d+)", text):
            findings_add("runtime", dict(runtime="java", version=next(x for x in m.groups() if x), file=rel, line=ln(m.start())))
    elif name.endswith((".csproj", ".fsproj", ".vbproj")) or name in ("packages.config", "directory.packages.props"):
        eco = "nuget"
        for m in re.finditer(r'<Package(?:Reference|Version)\s+Include="([^"]+)"\s+Version="([^"]+)"|<package\s+id="([^"]+)"\s+version="([^"]+)"', text):
            pairs.append((m.group(1) or m.group(3), m.group(2) or m.group(4), ln(m.start())))
        for m in re.finditer(r"<TargetFrameworks?>([^<]+)<", text):
            findings_add("runtime", dict(runtime="dotnet", version=m.group(1), file=rel, line=ln(m.start())))
    elif name in ("dockerfile", "containerfile") or name.endswith(".dockerfile"):
        eco = "system"
        for m in re.finditer(r"(?im)^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", text):
            img = m.group(1)
            series, ready = next(((s, r) for rx, s, r in BASE_IMAGE_OPENSSL if re.search(rx, img)), (None, None))
            findings_add("base_image", dict(image=img, openssl=series, pqc_ready=ready, file=rel, line=ln(m.start())))
            rt = re.match(r"(?:.*/)?(golang|node|python|eclipse-temurin|openjdk|amazoncorretto|mcr\.microsoft\.com/dotnet/\w+|rust):?([\w.\-]*)", img)
            if rt:
                r = {"golang": "go", "eclipse-temurin": "java", "openjdk": "java", "amazoncorretto": "java"}.get(rt.group(1), rt.group(1))
                r = "dotnet" if "dotnet" in r else r
                findings_add("runtime", dict(runtime=r, version=rt.group(2), file=rel, line=ln(m.start())))
        for m in re.finditer(r"(?i)(?:apk add|apt-get install|yum install|dnf install|microdnf install)[^\n]*?\b(openssl|libssl3|libssl-dev|openssl-libs|libsodium|gnutls|wolfssl|liboqs)(?:[=-]([\d.]+\w*))?", text):
            pairs.append((m.group(1), m.group(2) or "", ln(m.start())))
    elif name in ("vcpkg.json", "conanfile.txt", "conanfile.py", "cmakelists.txt", "meson.build", "configure.ac"):
        eco = "system"
        for m in re.finditer(r'(?i)\b(openssl|boringssl|aws-lc|wolfssl|liboqs|mbedtls|gnutls|libsodium|libssh2|libssh|libgcrypt|gcrypt|nettle|nss)\b["/ ]*(?:version\W*)?([\d.]+)?', text):
            pairs.append((m.group(1), m.group(2) or "", ln(m.start())))
    elif name in (".nvmrc", ".node-version"):
        findings_add("runtime", dict(runtime="node", version=text.strip()[:20], file=rel, line=1))
    elif name in (".python-version", "runtime.txt"):
        findings_add("runtime", dict(runtime="python", version=text.strip()[:20], file=rel, line=1))
    elif name in ("rust-toolchain", "rust-toolchain.toml"):
        findings_add("runtime", dict(runtime="rust", version=text.strip()[:40], file=rel, line=1))
    elif name == "global.json":
        m = re.search(r'"version"\s*:\s*"([^"]+)"', text)
        if m:
            findings_add("runtime", dict(runtime="dotnet", version=m.group(1), file=rel, line=ln(m.start())))
    elif name == ".tool-versions":
        for m in re.finditer(r"(?m)^(nodejs|golang|python|java|rust|dotnet)\s+(\S+)", text):
            findings_add("runtime", dict(runtime={"nodejs": "node", "golang": "go"}.get(m.group(1), m.group(1)), version=m.group(2), file=rel, line=ln(m.start())))
    if not eco:
        return
    seen = set()
    for dep, ver, line in pairs:
        for leco, rx, disp, pqc_from, note in LIBS:
            if leco != eco or not re.fullmatch(rx, dep, re.I):
                continue
            key = (disp, rel)
            if key in seen:
                continue
            seen.add(key)
            clean = re.sub(r"^[\^~>=<v ]+", "", ver or "")
            ready = None if pqc_from is None and False else (False if pqc_from is None else (vtuple(clean) >= vtuple(pqc_from) if clean and clean[0].isdigit() else None))
            findings_add("library", dict(ecosystem=eco, name=disp, package=dep, version=clean or "unpinned",
                                         pqc_from=pqc_from, pqc_ready=ready, note=note, file=rel, line=line))


# ---------------------------------------------------------------------------------------------------------------
# Context, owners, misc signals
# ---------------------------------------------------------------------------------------------------------------
NOT_TEST_DIRS = {"latest", "contest", "protest", "attest", "detest", "greatest", "fastest", "shortest", "smartest", "hottest", "brightest", "lightest", "manifest", "interest", "harvest"}


def path_context(rel):
    p = "/" + rel.lower()
    base = os.path.basename(p)
    if any(f"/{d}/" in p for d in VENDOR_DIRS):
        return "vendored"
    if any(d.endswith(("test", "tests")) and len(d) > 5 and d not in NOT_TEST_DIRS for d in p.split("/")[:-1]) or \
            re.search(r"/(tests?|__tests__|spec|specs|testdata|test-data|fixtures?|mocks?|testing|tests?[_-]\w+|\w+[_-]tests?)/", p) or \
            re.search(r"(_test\.go|test_[^/]*\.py|_test\.py|\.(spec|test)\.[jt]sx?|tests?\.(java|kt|cs)|spec\.rb)$", base):
        return "test"
    if re.search(r"/(examples?|samples?|demos?|tutorials?)/", p):
        return "example"
    if re.search(r"/(docs?|documentation)/", p) or base.endswith((".md", ".rst", ".adoc")):
        return "docs"
    if re.search(r"/(\.github|\.gitlab|\.circleci|ci)/|\.gitlab-ci\.yml$|jenkinsfile$", p):
        return "ci"
    return "prod"


def load_codeowners(root):
    for c in ("CODEOWNERS", ".github/CODEOWNERS", ".gitlab/CODEOWNERS", "docs/CODEOWNERS"):
        p = os.path.join(root, c)
        if os.path.isfile(p):
            rules = []
            for line in open(p, encoding="utf-8", errors="replace"):
                line = line.split("#")[0].strip()
                if not line or line.startswith("["):  # GitLab section headers
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    rules.append((parts[0], parts[1:]))
            return c, rules
    return None, []


def owner_for(rel, rules):
    # shortcut: gitignore-style matching approximated with fnmatch; last matching rule wins as in GitHub/GitLab.
    owners = None
    for pat, who in rules:
        p = pat.lstrip("/")
        if p.endswith("/"):
            hit = rel.startswith(p) or f"/{p}" in f"/{rel}"
        elif "/" not in p:
            hit = fnmatch.fnmatch(os.path.basename(rel), p) or any(fnmatch.fnmatch(seg, p) for seg in rel.split("/")[:-1])
        else:
            hit = fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, p + "/*") or rel.startswith(p.rstrip("*") if p.endswith("/**") else p + "/")
        if pat == "*" or hit:
            owners = who
    return owners


FIPS_RX = re.compile(r"(?i)\bfips[-_ ]?(?:140|mode|enabled|provider|module)|GODEBUG=fips140|GOFIPS140?|GOEXPERIMENT=boringcrypto|\bbc-?fips\b|aws-lc-fips|OPENSSL_FIPS|fips\s*=\s*(?:yes|1|true)|FedRAMP|\bIL[245]\b|\bFIPS\b")
SENSITIVE_RX = re.compile(r"(?i)\b(ssn|social_security|date_of_birth|passport|credit_?card|card_?number|cvv|iban|account_number|routing_number|diagnos\w*|patient|medical_record|phi\b|hipaa|pci|gdpr|biometric|tax_id|national_id|health_record|genom\w*|classified|secret_clearance|trade_secret)\b")
RETENTION_RX = re.compile(r"(?i)\b(retention|retain_for|archiv\w+|glacier|cold_storage|legal_hold|backup|long[-_]term|years?_to_keep)\b")
JWK_RX = re.compile(r'\{[^{}]*"kty"\s*:\s*"(RSA|EC|OKP|oct)"[^{}]*\}')
WG_KEY_RX = re.compile(r"^\s*(PrivateKey|PresharedKey)\s*=\s*[A-Za-z0-9+/]{42,}=", re.M)
SECRET_LINE_RX = re.compile(r"(?i)(PrivateKey\s*=|PresharedKey\s*=|\"[dk]\"\s*:\s*\"[\w-]{20,}\"|private[_-]?key\s*[:=]\s*['\"][A-Za-z0-9+/=]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY)")


KEY_CTX_RX = re.compile(r"(?i)secret|passw|token|psk|preshared|private|api[_-]?key|\.sign\(|signWith|SecretKeySpec|Buffer\.from|getBytes|hmac|fromhex|unhexlify|b64decode|\bkey\b|\biv\b")
LITERAL_RX = re.compile(r"""(["'`])([A-Za-z0-9+/=_\-.:@]{12,})\1""")
ALG_SHAPE_RX = re.compile(r"(?:[A-Za-z]{1,16}\d{0,6}[A-Za-z]{0,10}\d{0,6}|\d{1,6})(?:[-_/.:@+](?:[A-Za-z]{1,16}\d{0,6}[A-Za-z]{0,10}\d{0,6}|\d{1,6}))*")
ALG_WORD_RX = re.compile(r"(?i)aes|sha\d|rsa|ecd|dsa|tls|ssl|ssh|gcm|cbc|ctr|pkcs|padding|25519|448|kem|kyber|policy|with|curve|sec[pt]\d|prime\d|nist|chacha|poly1305|cipher|x509|argon|pbkdf|scrypt|bcrypt|des|rc4|md5|blake")
ASSIGN_RX = re.compile(r"""(?i)(\w*(?:secret|passw(?:or)?d|passwd|token|psk|presharedkey|api[_-]?key)["']?\s*[:=]\s*["'`]?)([^\s"'`,;]{8,})""")
REF_VALUE_RX = re.compile(r"^(?:\$|\{|[A-Za-z_][\w.]*[(\[]|var\.|process\.env|os\.environ)")


def redact(s):
    """Blank out anything on a snippet line that could be key material. Errs towards redacting: the finding keeps
    file:line and the algorithm, so a lost literal costs little and a leaked key costs a lot."""
    if SECRET_LINE_RX.search(s):
        return "[redacted: secret material on this line]"
    s = ASSIGN_RX.sub(lambda m: m.group(0) if REF_VALUE_RX.match(m.group(2)) else m.group(1) + "[redacted]", s)
    ctx = KEY_CTX_RX.search(s)

    def lit(m):
        v = m.group(2)
        alg_like = norm(v) or (ALG_SHAPE_RX.fullmatch(v) and ALG_WORD_RX.search(v))
        if not alg_like and (re.fullmatch(r"[0-9a-fA-F]{16,}", v) or ctx or (len(v) >= 24 and not ALG_SHAPE_RX.fullmatch(v))):
            return f"{m.group(1)}[redacted]{m.group(1)}"
        return m.group(0)
    return LITERAL_RX.sub(lit, s)


def git(root, *args):
    try:
        return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return ""


def added_lines(root, base):
    # fail closed: a gate that cannot see the base must not pass
    ok = not base.startswith("-") and subprocess.run(["git", "-C", root, "rev-parse", "--verify", "--quiet", base + "^{commit}"],
                                                     capture_output=True).returncode == 0
    if not ok:
        raise SystemExit(f"GATE ERROR: base ref {base!r} not found in {root}. Fetch it first (fetch-depth: 0 / git fetch origin <branch>).")
    d = subprocess.run(["git", "-C", root, "-c", "core.quotePath=false", "diff", "-U0", "--no-color", "--no-ext-diff", base], capture_output=True, text=True, timeout=300)
    if d.returncode:
        raise SystemExit(f"GATE ERROR: git diff against {base!r} failed: {d.stderr.strip()[:200]}")
    out = d.stdout
    added, cur = {}, None
    for line in out.splitlines():
        if line.startswith("+++ "):
            cur = line[6:].rstrip("\t") if line.startswith("+++ b/") else None
            if cur:
                added.setdefault(cur, set())
        elif line.startswith("@@") and cur:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            start, cnt = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            added[cur].update(range(start, start + cnt))
    def names(*a):  # -z gives exact names; a path the hunk parser got wrong (git quotes odd names) falls back to "everything is new"
        return [f for f in git(root, "-c", "core.quotePath=false", *a, "-z").split("\0") if f]
    for f in names("diff", "--name-only", "--diff-filter=d", base):
        added.setdefault(f, None)  # changed but no text hunks (binary keystore/cert): everything is new
    for f in names("ls-files", "--others", "--exclude-standard"):
        added[f] = None  # untracked file: everything is new
    return added


# ---------------------------------------------------------------------------------------------------------------
# Main scan
# ---------------------------------------------------------------------------------------------------------------
PER_FILE_CAP = 5


def scan(root, include_vendored=False, diff_base=None):
    root = os.path.abspath(root)
    findings, assets, extras = [], {}, {"runtime": [], "base_image": [], "library": []}
    lang_counts, fips_hits, sens_counts, ret_hits, skipped = {}, [], {}, 0, []
    co_file, co_rules = load_codeowners(root)
    files_scanned = 0
    capped, suppressed = {}, [0]
    diff = added_lines(root, diff_base) if diff_base else None

    def add_extra(kind, d):
        extras[kind].append(d)

    def add_asset(aid, **kw):
        a = assets.setdefault(aid, dict(id=aid, occurrences=[], **kw))
        return a

    def add_finding(rel, line, rule_id, alg_name, fn, cat, snippet, context, extra=None):
        if not alg_name:
            return
        # shortcut: keep the first PER_FILE_CAP hits per (file, rule, algorithm); more add no decision value, only noise
        if (rel, line, alg_name) in capped:  # same algorithm on the same line from two rules: keep the first
            return
        capped[(rel, line, alg_name)] = 1
        k = (rel, rule_id, alg_name)
        capped[k] = capped.get(k, 0) + 1
        # no cap in gate mode: old repeats must not use up the cap and hide a newly added line
        if diff is None and capped[k] > PER_FILE_CAP and cat not in ("secret", "certificate"):
            suppressed[0] += 1
            return
        c = classify(alg_name)
        if cat == "protocol" or (cat == "iac" and c["family"] in ("TLS", "Hybrid-KEM")):
            ptype = "ssh" if "ssh" in rule_id or c["family"] == "SSH" else \
                "ike" if rule_id == "ipsec" else "wireguard" if rule_id == "wireguard" else "tls"
            aid = f"proto:{ptype}:{rel}"
            asset_type = "protocol"
        else:
            aid = f"alg:{alg_name}"
            asset_type = "algorithm"
        fid = f"F{len(findings) + 1:04d}"
        f = dict(id=fid, rule_id=rule_id, file=rel, line=line, algorithm=alg_name, family=c["family"],
                 primitive=c["primitive"], quantum_status=c["qs"], crypto_function=fn, category=cat,
                 context=context, snippet=snippet, asset_id=aid)
        if rule_id in RULE_NOTES:
            f["note"] = RULE_NOTES[rule_id]
        if co_rules:
            f["owners"] = owner_for(rel, co_rules)
        if extra:
            f.update(extra)
        if f.get("note") is None:
            f.pop("note", None)
        findings.append(f)
        a = add_asset(aid, asset_type=asset_type, name=alg_name if asset_type == "algorithm" else f"{ptype.upper()} config: {rel}",
                      algorithm=alg_name, family=c["family"], primitive=c["primitive"], quantum_status=c["qs"],
                      nist_quantum_security_level=c["qsl"], classical_security_bits=c["cbits"], oid=c["oid"])
        if asset_type == "protocol":
            a.setdefault("observed", set()).add(alg_name)
            # protocol asset status = worst observed member
            order = {"broken": 0, "vulnerable": 1, "unknown": 2, "weakened": 3, "safe": 4}
            worst = min(a["observed"], key=lambda x: order[classify(x)["qs"]])
            safe_present = any(classify(x)["family"] == "Hybrid-KEM" or classify(x)["family"] == "ML-KEM" for x in a["observed"])
            a["quantum_status"] = "safe" if safe_present and classify(worst)["qs"] not in ("broken",) else classify(worst)["qs"]
            a["pq_hybrid_enabled"] = safe_present
        a["occurrences"].append(fid)

    def add_secret(rel, ln_, alg, what, context):
        aid, c, fid = f"key:{rel}:{ln_}", classify(alg), f"F{len(findings) + 1:04d}"
        findings.append(dict(id=fid, rule_id="private-key-committed", file=rel, line=ln_, algorithm=alg, family=c["family"],
                             primitive="other", quantum_status=c["qs"], crypto_function="other", category="secret",
                             context=context, snippet=f"[redacted {what}]", asset_id=aid,
                             owners=owner_for(rel, co_rules) if co_rules else None))
        add_asset(aid, asset_type="related-crypto-material", material_type="private-key", name=f"{what} ({alg}) {rel}:{ln_}",
                  algorithm=alg, quantum_status=c["qs"], secret=True)["occurrences"].append(fid)

    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        # gate mode walks everything: a changed file must not escape by living in build/ or node_modules/
        dirnames[:] = [d for d in dirnames if d != ".git" and (diff is not None or (d not in SKIP_DIRS and (include_vendored or d != "node_modules")))]
        for fn in filenames:
            path = os.path.join(dirpath, fn)
            rel = os.path.normpath(os.path.join(rel_dir, fn)).replace(os.sep, "/")
            ext = os.path.splitext(fn)[1].lower()
            lang = NAME_LANG.get(fn.lower()) or LANG_BY_EXT.get(ext)
            if fn.lower().startswith(("dockerfile", "containerfile")) or fn.lower().endswith(".dockerfile"):
                lang = "config"
            if lang is None and re.search(r"(nginx|apache|httpd|haproxy|sshd?_config|ipsec|swanctl|wg\d*)", fn.lower()):
                lang = "config"
            if diff is not None and rel not in diff:
                continue
            if os.path.islink(path):  # never read through a link: it can point outside the repo
                skipped.append(dict(file=rel, reason="symlink"))
                continue
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            if size > (MAX_BYTES if diff is None else GATE_MAX_BYTES):
                skipped.append(dict(file=rel, reason="too large"))
                continue
            context = path_context(rel)
            if ext in BINARY_CRYPTO_EXT:
                data = open(path, "rb").read()
                if ext in (".p12", ".pfx", ".jks", ".keystore", ".bks", ".pkcs12"):
                    aid = f"key:{rel}"
                    fid = f"F{len(findings) + 1:04d}"
                    findings.append(dict(id=fid, rule_id="keystore-file", file=rel, line=1, algorithm="unknown (keystore)",
                                         family="keystore", primitive="other", quantum_status="unknown", crypto_function="other",
                                         category="secret", context=context, snippet="[binary keystore - may contain private keys]",
                                         asset_id=aid, owners=owner_for(rel, co_rules) if co_rules else None))
                    add_asset(aid, asset_type="related-crypto-material", material_type="keystore", name=f"Keystore {rel}",
                              algorithm="unknown", quantum_status="unknown", secret=True)["occurrences"].append(fid)
                    continue
                if not data.startswith(b"-----") and data[:1] == b"\x30":
                    try:
                        info = parse_cert(data)
                        _cert_asset(info, rel, 1, context, findings, assets, co_rules)
                    except Exception:
                        skipped.append(dict(file=rel, reason="unparsed DER"))
                    continue
            if lang is None and ext not in (".txt",):
                continue
            try:
                raw = open(path, "rb").read()
            except OSError:
                continue
            if b"\x00" in raw[:4096] and diff is None:  # gate mode scans it anyway: a NUL byte must not hide a changed file
                continue
            text = raw.decode("utf-8", "replace")
            files_scanned += 1
            if lang in CODE_LANGS:
                lang_counts[lang] = lang_counts.get(lang, 0) + 1
            line_starts = [0] + [i + 1 for i, ch in enumerate(text) if ch == "\n"]

            def lineno(pos):
                return bisect.bisect_right(line_starts, pos)

            def snip(ln_):
                s = text[line_starts[ln_ - 1]:line_starts[ln_] - 1 if ln_ < len(line_starts) else len(text)].strip()[:200]
                return redact(s)

            # PEM material
            if "-----BEGIN" in text:
                for label, ln_, b64 in pem_blocks(text):
                    if "PRIVATE KEY" in label:
                        alg = private_key_alg(label, b64)
                        aid = f"key:{rel}:{ln_}"
                        fid = f"F{len(findings) + 1:04d}"
                        findings.append(dict(id=fid, rule_id="private-key-committed", file=rel, line=ln_, algorithm=alg,
                                             family=classify(alg)["family"], primitive="other",
                                             quantum_status=classify(alg)["qs"], crypto_function="other", category="secret",
                                             context=context, snippet=f"[redacted {label}]", asset_id=aid,
                                             owners=owner_for(rel, co_rules) if co_rules else None))
                        add_asset(aid, asset_type="related-crypto-material", material_type="private-key",
                                  name=f"Private key ({alg}) {rel}:{ln_}", algorithm=alg,
                                  quantum_status=classify(alg)["qs"], secret=True)["occurrences"].append(fid)
                    elif label in ("CERTIFICATE", "TRUSTED CERTIFICATE", "X509 CERTIFICATE"):
                        try:
                            _cert_asset(parse_cert(base64.b64decode(b64)), rel, ln_, context, findings, assets, co_rules)
                        except Exception:
                            skipped.append(dict(file=rel, reason=f"unparsed certificate at line {ln_}"))
                    elif label == "PUBLIC KEY":
                        try:
                            der = base64.b64decode(b64)
                            alg, bits, curve = parse_spki(der, *der_tlv(der, 0)[1:])
                            add_finding(rel, ln_, "public-key-pem", alg, "verify", "related", f"[{label}]", context, dict(key_bits=bits))
                        except Exception:
                            pass
                    elif label == "RSA PUBLIC KEY":
                        add_finding(rel, ln_, "public-key-pem", "RSA", "verify", "related", f"[{label}]", context)
                    elif label == "PGP PRIVATE KEY BLOCK":
                        aid = f"key:{rel}:{ln_}"
                        fid = f"F{len(findings) + 1:04d}"
                        findings.append(dict(id=fid, rule_id="private-key-committed", file=rel, line=ln_, algorithm="unknown (PGP)",
                                             family="PGP", primitive="other", quantum_status="vulnerable", crypto_function="other",
                                             category="secret", context=context, snippet="[redacted PGP PRIVATE KEY BLOCK]", asset_id=aid))
                        add_asset(aid, asset_type="related-crypto-material", material_type="private-key", name=f"PGP private key {rel}",
                                  algorithm="unknown", quantum_status="vulnerable", secret=True)["occurrences"].append(fid)
                if lang == "pem":
                    continue
            if lang == "pem":
                continue

            if '"kty"' in text:  # JWK with private or symmetric key members
                for m in JWK_RX.finditer(text):
                    obj, kty = m.group(0), m.group(1)
                    if re.search(r'"%s"\s*:\s*"[\w-]{20,}"' % ("k" if kty == "oct" else "d"), obj):
                        crv = re.search(r'"crv"\s*:\s*"([\w-]+)"', obj)
                        alg = {"RSA": "RSA", "oct": "HMAC-SHA256"}.get(kty) or (curve_alg(crv.group(1), "ECDSA") if kty == "EC" and crv else
                                                                                 norm(crv.group(1)) if crv else None) or "ECDSA"
                        add_secret(rel, lineno(m.start()), alg, "JWK private key", context)
            if lang in CFG and "Key" in text:
                for m in WG_KEY_RX.finditer(text):
                    add_secret(rel, lineno(m.start(1)), "X25519" if m.group(1) == "PrivateKey" else "ChaCha20-Poly1305",
                               f"WireGuard {m.group(1)}", context)

            for rid, langs, rx, alg, fnc, cat in R:
                if lang not in langs:
                    continue
                for m in rx.finditer(text):
                    try:
                        a = alg if isinstance(alg, str) else (norm(m.group(alg)) if isinstance(alg, int) else alg(m))
                    except Exception:
                        a = None
                    if a and a.startswith("EC-"):
                        a = resolve_ec_token(a, "ECDSA")
                    ln_ = lineno(m.start())
                    extra = None
                    if rid == "wireguard":
                        extra = {"note": "WireGuard Noise IK uses X25519 only; PrivateKey values are redacted"}
                    elif rid in ("go-tls-version", "js-tls-version", "py-ssl-minmax"):
                        # only a *maximum* of TLS <= 1.2 blocks hybrid KEX; a minimum of 1.2 or a max of 1.3 does not
                        bound = m.group(1).lower()[:3]
                        extra = {"tls_bound": bound}
                        if bound == "min" or a == "TLSv1.3":
                            extra["note"] = None
                    add_finding(rel, ln_, rid, a, fnc, cat, snip(ln_), context, extra)

            # deps / runtimes / signals
            parse_deps(rel, text, add_extra)
            for m in FIPS_RX.finditer(text):
                if len(fips_hits) < 25:
                    fips_hits.append(dict(file=rel, line=lineno(m.start()), match=m.group(0)))
            if context in ("prod", "ci") and lang in CODE_LANGS | CFG:
                for m in SENSITIVE_RX.finditer(text):
                    k = m.group(1).lower()
                    sens_counts.setdefault(k, set()).add(rel)
                ret_hits += len(RETENTION_RX.findall(text))

    # libraries become assets too
    for lib in extras["library"]:
        aid = f"lib:{lib['ecosystem']}:{lib['name']}"
        fid = f"F{len(findings) + 1:04d}"
        qs = "safe" if lib["pqc_ready"] else ("vulnerable" if lib["pqc_ready"] is False else "unknown")
        findings.append(dict(id=fid, rule_id="crypto-library", file=lib["file"], line=lib["line"], algorithm=None,
                             family="library", primitive="other", quantum_status=qs, crypto_function="other",
                             category="dependency", context=path_context(lib["file"]),
                             snippet=f"{lib['package']} {lib['version']}", asset_id=aid,
                             owners=owner_for(lib["file"], co_rules) if co_rules else None))
        a = add_asset(aid, asset_type="library", name=lib["name"], **{k: lib[k] for k in ("ecosystem", "package", "version", "pqc_from", "pqc_ready", "note")})
        a["quantum_status"] = qs
        a["occurrences"].append(fid)

    # drop generic findings (RSA, EC, ECDSA...) when a specific variant (RSA-2048, ECDSA-P256) sits within 3 lines
    generic = {"RSA", "EC", "ECDSA", "ECDH", "AES"}
    spec = {(f["file"], f["family"]): [] for f in findings}
    for f in findings:
        if f["algorithm"] and f["algorithm"] not in generic:
            spec[(f["file"], f["family"])].append(f["line"])
    fam_of = {"EC": ("ECDSA", "ECDH", "EC")}
    drop = set()
    for f in findings:
        if f["algorithm"] in generic and f["category"] not in ("secret", "certificate"):
            fams = fam_of.get(f["algorithm"], (f["family"],))
            if any(abs(ln_ - f["line"]) <= 3 for fam in fams for ln_ in spec.get((f["file"], fam), [])):
                drop.add(f["id"])
    findings = [f for f in findings if f["id"] not in drop]
    # stable ids: sort by location so re-scans of unchanged code yield the same ids (delta mode relies on asset ids)
    findings.sort(key=lambda f: (f["file"], f["line"], f["rule_id"]))
    # ids are content hashes (file, rule, algorithm, snippet, nth identical hit), not positions: unrelated edits and
    # line shifts don't renumber them, so a reviewed triage.json keeps pointing at the same findings.
    remap, nth = {}, {}
    for f in findings:
        key = "|".join((f["file"], f["rule_id"], str(f["algorithm"]), f["snippet"]))
        nth[key] = nth.get(key, 0) + 1
        remap[f["id"]] = "F" + hashlib.sha1(f"{key}|{nth[key]}".encode()).hexdigest()[:8]
        f["id"] = remap[f["id"]]
    if diff is not None:  # gate mode: keep only added lines; done after ids so they match a full scan's ids
        findings = [f for f in findings if diff.get(f["file"], set()) is None or f["line"] in diff.get(f["file"], set())]
        remap = {k: v for k, v in remap.items() if v in {f["id"] for f in findings}}
    for aid in list(assets):
        occ = [remap[o] for o in assets[aid]["occurrences"] if o in remap]
        if not occ:
            del assets[aid]
        else:
            assets[aid]["occurrences"] = sorted(occ)

    for a in assets.values():
        if isinstance(a.get("observed"), set):
            a["observed"] = sorted(a["observed"])
        ctxs = {f["context"] for f in findings if f["asset_id"] == a["id"]}
        a["contexts"] = sorted(ctxs)

    remote = git(root, "config", "--get", "remote.origin.url").strip()
    remote = re.sub(r"//[^@/]+@", "//", remote)  # strip credentials from URL
    return dict(
        scanner=dict(name="crypto-review/scan.py", version=SCANNER_VERSION, rules=len(R)),
        repo=dict(path=root, remote=remote or None, commit=git(root, "rev-parse", "HEAD").strip() or None,
                  branch=git(root, "rev-parse", "--abbrev-ref", "HEAD").strip() or None),
        scanned_at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        mode="diff" if diff_base else "full", diff_base=diff_base,
        stats=dict(files_scanned=files_scanned, languages=lang_counts, findings=len(findings), assets=len(assets),
                   skipped=len(skipped), repeats_suppressed=suppressed[0]),
        signals=dict(fips=fips_hits, sensitive_data={k: sorted(v)[:5] for k, v in sorted(sens_counts.items(), key=lambda kv: -len(kv[1]))[:12]},
                     retention_mentions=ret_hits, codeowners=co_file),
        runtimes=_dedupe(extras["runtime"]), base_images=extras["base_image"],
        runtime_pqc_notes={k: v[1] for k, v in RUNTIME_PQC.items() if any(r["runtime"] == k for r in extras["runtime"]) or lang_counts.get({"node": "js"}.get(k, k))},
        assets=sorted(assets.values(), key=lambda a: a["id"]), findings=findings, skipped=skipped[:200],
    )


def _dedupe(rows):
    seen, out = set(), []
    for r in rows:
        k = (r["runtime"], r["version"], r["file"])
        if k not in seen:
            seen.add(k); out.append(r)
    return out


def _cert_asset(info, rel, line, context, findings, assets, co_rules):
    aid = f"cert:{info['sha256_fingerprint'][:16]}"
    alg = info["key_algorithm"]
    c = classify(alg)
    fid = f"F{len(findings) + 1:04d}"
    qs = "broken" if info.get("weak_signature_hash") or c["qs"] == "broken" else c["qs"]
    findings.append(dict(id=fid, rule_id="certificate", file=rel, line=line, algorithm=alg, family=c["family"],
                         primitive="signature", quantum_status=qs, crypto_function="verify", category="certificate",
                         context=context, snippet=f"CN={info.get('subject_cn')} expires {info.get('not_after')}", asset_id=aid,
                         owners=owner_for(rel, co_rules) if co_rules else None))
    a = assets.setdefault(aid, dict(id=aid, asset_type="certificate", name=f"Certificate CN={info.get('subject_cn')}",
                                    algorithm=alg, quantum_status=qs, occurrences=[], **info))
    a["occurrences"].append(fid)


def selfcheck():
    r = redact('c = crypto.createCipheriv("aes-128-ecb", Buffer.from("0123456789abcdef0123456789abcdef","hex"), null);')
    assert "0123456789abcdef" not in r and "aes-128-ecb" in r, r
    r = redact('t = jwt.sign(p, "hunter2-super-secret-hmac-key-000111", {algorithm:"HS256"});')
    assert "hunter2" not in r and "HS256" in r, r
    assert "SuperSecret" not in redact('new SecretKeySpec("SuperSecretHardcodedKey1234567890".getBytes(), "AES")')
    assert "cHNr" not in redact("PresharedKey = cHNrcHNrcHNrcHNrcHNrcHNrcHNrcHNrcHNrcHNrcHM=")
    assert "hunter22" not in redact("db_password: hunter22") and "hunter22" not in redact('"password": "hunter22"')
    assert "Zm9v" not in redact('k = "Zm9vYmFyYmF6cXV4Zm9vYmFyYmF6cXV4Zm9vYmFy"')  # long non-algorithm literal, no key context
    for keep in ('Cipher.getInstance("AES/CBC/PKCS5Padding")', "ssl_ecdh_curve X25519MLKEM768:X25519;",
                 'Signature.getInstance("SHA256withRSA")', 'ssl_policy = "ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09"',
                 'jwt_secret = os.environ["JWT_SECRET"]', 'import "golang.org/x/crypto/chacha20poly1305"',
                 'ssl_ciphers "ECDHE-RSA-AES256-GCM-SHA384:ECDHE-RSA-CHACHA20-POLY1305";'):
        assert redact(keep) == keep, (keep, redact(keep))
    import shutil, tempfile
    with tempfile.TemporaryDirectory() as d:
        def w(rel, text, mode="w"):
            with open(os.path.join(d, rel), mode) as fh:
                fh.write(text)
        rsa = "k = rsa.generate_private_key(public_exponent=65537, key_size=2048)\n"
        w("a.py", "import hashlib\n" + rsa * 7)
        w("gen.sh", "openssl genrsa -out k.pem 2048\nssh-keygen -t ecdsa -f id\nopenssl req -x509 -newkey rsa:4096 -sha1 -nodes\n")
        w("jwk.json", '{"kty":"EC","crv":"P-256","x":"abc","d":"%s"}\n' % ("Qx7" * 15))
        w("wg0.conf", "[Interface]\nPrivateKey = %s=\n[Peer]\nPresharedKey = %s=\n" % ("Qx7+" * 11, "Zy8/" * 11))
        w("T.java", 'class T { Object k = new SecretKeySpec(raw, "HmacSHA256"); Object m = Mac.getInstance("HmacSHA1"); String a = "HS256"; }\n')
        w("tls.go", "var a = &tls.Config{MinVersion: tls.VersionTLS12}\nvar b = &tls.Config{MaxVersion: tls.VersionTLS12}\nvar c = &tls.Config{MaxVersion: tls.VersionTLS13}\n")
        os.symlink("/etc/hostname", os.path.join(d, "link.conf"))
        res = scan(d)
        got = {(f["file"], f["algorithm"]) for f in res["findings"]}
        for want in (("gen.sh", "RSA-2048"), ("gen.sh", "ECDSA"), ("gen.sh", "RSA-4096"), ("gen.sh", "SHA-1"), ("T.java", "HMAC-SHA256"),
                     ("T.java", "SHA-1"), ("jwk.json", "ECDSA-P256"), ("wg0.conf", "X25519"), ("wg0.conf", "ChaCha20-Poly1305")):
            assert want in got, (want, sorted(got))
        assert sum(f["category"] == "secret" for f in res["findings"]) == 3
        tls = {f["line"]: (f.get("tls_bound"), "note" in f) for f in res["findings"] if f["file"] == "tls.go"}
        assert tls == {1: ("min", False), 2: ("max", True), 3: ("max", False)}, tls  # the "blocks hybrid" note only on a real cap
        assert "Qx7" not in json.dumps(res, default=list) and "Zy8" not in json.dumps(res, default=list)
        assert {"file": "link.conf", "reason": "symlink"} in res["skipped"]
        assert sum(f["file"] == "a.py" for f in res["findings"]) == PER_FILE_CAP and res["stats"]["repeats_suppressed"] == 2
        ids = {f["id"] for f in res["findings"]}
        assert len(ids) == len(res["findings"])
        w("a.py", "# moved down\nimport hashlib\n" + rsa * 7)
        w("new.py", "import hashlib\nh = hashlib.md5(b'x')\n")
        assert ids <= {f["id"] for f in scan(d)["findings"]}, "ids must survive line shifts and unrelated new findings"
        if shutil.which("git"):
            def run(*a):
                subprocess.run(["git", "-C", d, "-c", "user.email=t@t", "-c", "user.name=t", *a], capture_output=True, check=True)
            run("init", "-q"); run("add", "-A"); run("commit", "-qm", "init")
            assert scan(d, diff_base="HEAD")["findings"] == []
            w("a.py", rsa + "h = hashlib.sha1(b'x')\n", "a")
            full = {f["id"]: f for f in scan(d)["findings"]}
            new = scan(d, diff_base="HEAD")["findings"]
            assert sorted(f["algorithm"] for f in new) == ["RSA-2048", "SHA-1"], new  # the 8th RSA line is not hidden by the cap
            assert any(f["id"] in full for f in new), "gate ids must match full-scan ids"
            os.mkdir(os.path.join(d, "build"))
            for odd in ("build/gen.py", "sp ace \u00e9.py", 'q"uote.py'):
                w(odd, rsa)
            w("nul.py", "# \0\n" + rsa)
            run("add", "-A")
            gate = {f["file"] for f in scan(d, diff_base="HEAD")["findings"]}
            assert {"build/gen.py", "sp ace \u00e9.py", 'q"uote.py', "nul.py"} <= gate, gate  # skip dirs, odd names and NUL bytes don't hide changes
            try:
                scan(d, diff_base="origin/missing")
                raise AssertionError("missing base ref must fail the gate")
            except SystemExit:
                pass
    print("scan selfcheck ok")


def main():
    if sys.argv[1:] == ["--selfcheck"]:
        return selfcheck()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("--out", default="scan.json")
    ap.add_argument("--diff-base", help="git ref for PR/MR gate mode")
    ap.add_argument("--triage", help="gate mode: reviewed triage.json whose `dismiss` ids are waived (never waives committed keys)")
    ap.add_argument("--include-vendored", action="store_true", help="also scan node_modules")
    args = ap.parse_args()
    res = scan(args.repo, args.include_vendored, args.diff_base)
    with open(args.out, "w") as fh:
        json.dump(res, fh, indent=1, default=list)
    s = res["stats"]
    by = {}
    for a in res["assets"]:
        by[a["quantum_status"]] = by.get(a["quantum_status"], 0) + 1
    print(f"scanned {s['files_scanned']} files, {s['findings']} findings, {s['assets']} assets {by} -> {args.out}")
    if args.diff_base:
        bad = [f for f in res["findings"] if f["category"] == "secret" or f["quantum_status"] in ("vulnerable", "broken")]
        bad = [f for f in bad if f["category"] == "secret" or f["context"] != "docs"]  # a committed key fails the gate wherever it is
        unscanned = [s["file"] for s in res["skipped"] if s["reason"] == "too large"]
        for u in unscanned:
            print(f"GATE: {u} is too large to scan; split it or review it by hand")
        waive = (json.load(open(args.triage)).get("dismiss") or {}) if args.triage else {}
        waived = [f for f in bad if f["id"] in waive and f["category"] != "secret"]
        bad = [f for f in bad if f not in waived]
        if waived:
            print(f"GATE: {len(waived)} finding(s) waived by {args.triage}")
        for f in bad[:50]:
            print(f"GATE: {f['id']} {f['file']}:{f['line']} {f['algorithm'] or f['snippet']} ({f['quantum_status']}, {f['rule_id']})")
        if bad or unscanned:
            print(f"GATE FAILED: {len(bad)} new quantum-vulnerable/broken crypto or secrets introduced since {args.diff_base}")
            sys.exit(1)
        print("GATE PASSED")


if __name__ == "__main__":
    main()

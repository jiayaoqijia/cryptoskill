#!/usr/bin/env python3
"""pqscan - read-only cryptography inventory for quantum readiness.

Walks a repository, finds cryptography use, and writes three files to an
output directory OUTSIDE the repo (default: $TMPDIR/pqe-<repo>):

  cbom.json      CycloneDX 1.6 Cryptographic Bill of Materials
  findings.json  every usage site with its classification and recommendation
  gaps.md        human-readable gap report and migration plan

It never modifies the scanned repo and never prints secret values: private
keys and hard-coded secrets are reported by location and type only.
Python 3.8+ standard library only.

usage: pqscan.py REPO [--out DIR] [--baseline OLD_findings.json] [--quiet]
"""
import argparse, datetime, hashlib, json, os, re, subprocess, sys, tempfile, uuid

VERSION = "0.1.0"
MAX_BYTES = 1_500_000
SKIP_DIRS = {".git", "node_modules", "vendor", "target", "dist", "build", ".venv", "venv",
             "__pycache__", ".tox", ".next", ".gradle", ".idea", ".terraform", "third_party",
             "bower_components", ".mypy_cache", ".pytest_cache", "Pods", ".pqe", ".agent-grid",
             ".open-next", ".wrangler", ".svelte-kit", ".nuxt", "coverage"}

# ---------------------------------------------------------------- languages
LANG = {".py": "python", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
        ".ts": "javascript", ".tsx": "javascript", ".jsx": "javascript", ".go": "go",
        ".rs": "rust", ".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".cs": "csharp",
        ".sh": "shell", ".bash": "shell", ".zsh": "shell", ".ps1": "shell",
        ".rb": "ruby", ".php": "php", ".swift": "swift", ".scala": "scala", ".c": "c/c++",
        ".h": "c/c++", ".cc": "c/c++", ".cpp": "c/c++", ".hpp": "c/c++", ".m": "objc",
        ".ex": "elixir", ".exs": "elixir", ".erl": "erlang", ".dart": "dart", ".lua": "lua",
        ".pl": "perl", ".clj": "clojure", ".hs": "haskell", ".fs": "fsharp", ".vb": "vb",
        ".zig": "zig", ".nim": "nim", ".r": "r", ".jl": "julia"}
FULL = {"python", "javascript", "go", "rust", "java", "kotlin", "csharp", "shell", "swift"}
CODE = set(LANG.values())
# generic patterns (hash/cipher names, PEM blocks, PQ names, pinning) still run on PARTIAL langs


def file_kind(path):
    """Return a coarse kind used to select rules: a language, or a config kind."""
    base = os.path.basename(path).lower()
    ext = os.path.splitext(base)[1]
    if base in ("sshd_config", "ssh_config") or "/ssh/" in path.replace("\\", "/") and base.endswith("config"):
        return "sshconf"
    if base == "dockerfile" or base.startswith("dockerfile.") or ext == ".dockerfile" or base == "containerfile":
        return "docker"
    if base == "caddyfile" or ext == ".caddyfile":
        return "caddy"
    if base in ("cargo.toml",):
        return "cargo"
    if base in ("cargo.lock", "go.sum", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock"):
        return "lock"
    if base == "go.mod":
        return "gomod"
    if base == "package.json":
        return "pkgjson"
    if base == "java.security" or ext == ".properties":
        return "javaprops"
    if ext == ".cnf" or base == "openssl.cfg":
        return "opensslcnf"
    if "haproxy" in base and ext in (".cfg", ".conf"):
        return "haproxy"
    if ext == ".conf" or base == "nginx.conf":
        return "nginx"
    if ext in (".yaml", ".yml"):
        return "yaml"
    if ext in (".tf", ".hcl"):
        return "terraform"
    if ext in (".toml", ".ini", ".cfg", ".json", ".jsonc", ".xml", ".gradle", ".txt", ".env.example"):
        return "manifest"
    if ext in (".pem", ".crt", ".cer", ".der", ".key", ".p12", ".pfx", ".jks", ".keystore", ".pub") or \
            base in ("id_rsa", "id_ecdsa", "id_ed25519", "id_dsa"):
        return "keyfile"
    return LANG.get(ext)


# ---------------------------------------------------------------- rule table
# q  (quantum):   vulnerable = broken by Shor; grover-ok = symmetric/hash, no change needed;
#                 pq = already post-quantum or hybrid; n/a
# c  (classical): ok | weak | broken
# act:            auto | approval | report | none
# choice:         key into CHOICES (the selection matrix)
R = []


def rule(id, kinds, pat, cat, alg, prim, q, c, act, choice, msg, fix=None, flags=re.M, check=None, note=None):
    R.append(dict(id=id, kinds=kinds, rx=re.compile(pat, flags), cat=cat, alg=alg, prim=prim, q=q,
                  c=c, act=act, choice=choice, msg=msg, fix=fix, check=check, note=note))


ALL_CODE = CODE | {"docker", "yaml", "terraform", "manifest", "nginx", "javaprops", "sshconf", "caddy",
                   "haproxy", "opensslcnf"}
JS, PY, GO, RS, JV, CS, SH = {"javascript"}, {"python"}, {"go"}, {"rust"}, {"java", "kotlin"}, {"csharp"}, {"shell", "docker", "yaml"}
PQ_NAMES = r"(?i)(mlkem|ml-kem|ml_kem|mldsa|ml-dsa|ml_dsa|slh-?dsa|kyber|dilithium|sphincs|falcon|x-?wing|sntrup761)"


def no_pq(m):
    return not re.search(PQ_NAMES, m.group(0))


def cnsa_only(m):  # pin that only lists P-384/P-521 suggests a compliance intent
    g = m.group(1).lower()
    return bool(re.search(r"384|521", g)) and not re.search(r"x25519|256|prime256|auto", g)


# --- TLS key exchange pins (the HNDL-relevant, most often fixable item)
rule("go-tls-curves", GO, r"CurvePreferences\s*:\s*\[\]tls\.CurveID\s*\{([^}]*)\}", "tls-kex", "ECDH", "key-agree",
     "vulnerable", "ok", "auto", "tls-hybrid", "Go tls.Config pins classical-only key exchange groups",
     fix="go-curves", flags=re.M | re.S, check=no_pq)
rule("node-ecdh-curve", JS, r"ecdhCurve\s*:\s*(['\"`])([^'\"`]*)\1", "tls-kex", "ECDH", "key-agree", "vulnerable",
     "ok", "auto", "tls-hybrid", "Node TLS ecdhCurve pins classical-only groups", fix="node-ecdh",
     check=lambda m: no_pq(m) and m.group(2).lower() != "auto")
rule("py-ecdh-curve", PY, r"\.set_ecdh_curve\(\s*['\"]([^'\"]+)['\"]", "tls-kex", "ECDH", "key-agree", "vulnerable",
     "ok", "approval", "tls-hybrid", "Python ssl pins a single classical ECDH curve (blocks the hybrid group)")
rule("nginx-ecdh-curve", {"nginx"}, r"^\s*ssl_ecdh_curve\s+([^;]+);", "tls-kex", "ECDH", "key-agree", "vulnerable",
     "ok", "auto", "tls-hybrid", "nginx pins classical-only key exchange groups", fix="nginx-curve",
     check=lambda m: no_pq(m) and m.group(1).strip() != "auto")
rule("openssl-groups", {"opensslcnf"}, r"^\s*(?:Groups|Curves)\s*=\s*(.+)$", "tls-kex", "ECDH", "key-agree",
     "vulnerable", "ok", "auto", "tls-hybrid", "OpenSSL config pins classical-only groups", fix="comment-line", check=no_pq)
rule("haproxy-curves", {"haproxy"}, r"^\s*(?:ssl-default-bind-curves|ssl-default-server-curves|.*\bcurves)\s+(\S+)",
     "tls-kex", "ECDH", "key-agree", "vulnerable", "ok", "auto", "tls-hybrid",
     "HAProxy pins classical-only curves", fix="comment-line", check=no_pq)
rule("caddy-curves", {"caddy"}, r"^\s*curves\s+(.+)$", "tls-kex", "ECDH", "key-agree", "vulnerable", "ok", "auto",
     "tls-hybrid", "Caddy pins classical-only curves", fix="comment-line", check=no_pq)
rule("envoy-curves", {"yaml"}, r"ecdh_curves\s*:\s*(.+)$", "tls-kex", "ECDH", "key-agree", "vulnerable", "ok",
     "approval", "tls-hybrid", "Envoy pins classical-only ecdh_curves", check=no_pq)
rule("java-named-groups", JV | {"javaprops", "shell", "docker", "yaml"}, r"jdk\.tls\.namedGroups\s*[=,]\s*\"?([^\"\n)]*)",
     "tls-kex", "ECDH", "key-agree", "vulnerable", "ok", "approval", "tls-hybrid",
     "JDK jdk.tls.namedGroups pins classical-only groups", check=no_pq)
rule("rustls-kx-groups", RS, r"kx_groups\s*[:=]\s*vec!\[([^\]]*)\]", "tls-kex", "ECDH", "key-agree", "vulnerable",
     "ok", "approval", "tls-hybrid", "rustls provider kx_groups list without X25519MLKEM768", flags=re.M | re.S, check=no_pq)
rule("rustls-ring", RS, r"rustls::crypto::ring::default_provider|crypto::ring::default_provider|builder_with_provider\([^)]*ring",
     "tls-kex", "ECDH", "key-agree", "vulnerable", "ok", "approval", "rustls-aws-lc",
     "rustls uses the *ring* provider, which has no ML-KEM (no hybrid key exchange possible)")
rule("cargo-rustls-ring", {"cargo"}, r"^\s*rustls\s*=\s*\{[^}\n]*features\s*=\s*\[[^\]]*\"ring\"[^\]]*\]",
     "tls-kex", "ECDH", "key-agree", "vulnerable", "ok", "approval", "rustls-aws-lc",
     "rustls built with the *ring* feature: no ML-KEM hybrid available",
     check=lambda m: "aws" not in m.group(0))
rule("cargo-tls-ring-feature", {"cargo"}, r"^\s*[\w-]+\s*=\s*\{[^}\n]*features\s*=\s*\[[^\]]*\"(?:tls-rustls-ring|rustls-ring|ring-tls|__rustls-ring)\"",
     "tls-kex", "ECDH", "key-agree", "vulnerable", "ok", "approval", "rustls-aws-lc",
     "Crate feature selects rustls with *ring* (no ML-KEM); the aws-lc-rs variant gets hybrid key exchange by default",
     fix="cargo-tls-ring")
# --- TLS version limits (hybrid groups exist only in TLS 1.3)
rule("go-tls-max12", GO, r"MaxVersion\s*:\s*tls\.VersionTLS1[0-2]\b", "tls-version", "TLS", "other", "vulnerable",
     "ok", "approval", "tls13", "TLS capped below 1.3; hybrid key exchange needs TLS 1.3")
rule("node-tls-max12", JS, r"maxVersion\s*:\s*['\"]TLSv1(?:\.[0-2])?['\"]|secureProtocol\s*:\s*['\"]TLSv1(?:_[12])?_method",
     "tls-version", "TLS", "other", "vulnerable", "ok", "approval", "tls13", "TLS capped below 1.3")
rule("py-tls-max12", PY, r"maximum_version\s*=\s*ssl\.TLSVersion\.TLSv1(?:_[0-2])?\b|PROTOCOL_TLSv1_2\b",
     "tls-version", "TLS", "other", "vulnerable", "ok", "approval", "tls13", "TLS capped below 1.3")
rule("nginx-no-tls13", {"nginx"}, r"^\s*ssl_protocols\s+([^;]+);", "tls-version", "TLS", "other", "vulnerable", "ok",
     "approval", "tls13", "nginx ssl_protocols without TLSv1.3", check=lambda m: "1.3" not in m.group(1))
rule("tls-legacy", ALL_CODE, r"\b(?:VersionTLS1[01]|TLSv1_1?_method|PROTOCOL_TLSv1(?:_1)?\b|TLSv1\.1?['\"]|SSLv3|TLSv1(?!\.[23])(?:\s|;|['\"]))",
     "tls-version", "TLS<=1.1", "other", "vulnerable", "broken", "approval", "tls13",
     "TLS 1.0/1.1 or SSLv3 enabled (classical weakness)")
# --- SSH
rule("ssh-kex-pin", {"sshconf"}, r"(?i)^\s*KexAlgorithms\s+(\S+)", "ssh-kex", "ECDH/DH", "key-agree", "vulnerable",
     "ok", "auto", "ssh-kex-hybrid", "SSH KexAlgorithms pins classical-only key exchange", fix="comment-line",
     check=lambda m: no_pq(m) and not m.group(1).startswith(("+", "^")))
rule("ssh-weak-algs", {"sshconf"}, r"(?i)^\s*(?:Ciphers|MACs|KexAlgorithms|HostKeyAlgorithms)\s+\S*(3des|arcfour|blowfish|-cbc|hmac-md5|hmac-sha1\b|group1-sha1|group14-sha1|ssh-dss)",
     "ssh-config", "SSH legacy algorithm", "other", "n/a", "broken", "approval", "sym-fix", "SSH config enables a legacy algorithm")
rule("ssh-keygen", SH | {"manifest"}, r"ssh-keygen\b[^\n]*-t\s+(rsa|dsa|ecdsa|ed25519)\b", "ssh-auth", "SSH key", "signature",
     "vulnerable", "ok", "report", "ssh-sig-hybrid", "SSH key generation with a classical signature algorithm")
# --- app-level public-key encryption / key agreement (HNDL-relevant)
rule("rsa-encrypt", ALL_CODE, r"(?:publicEncrypt\(|rsa\.EncryptOAEP|rsa\.EncryptPKCS1v15|PKCS1_OAEP\.new|\.encrypt\([^\n]*padding\.(?:OAEP|PKCS1v15)|getInstance\(\s*\"RSA/|RSA_PKCS1_OAEP_PADDING|\.Encrypt\([^\n]*RSAEncryptionPadding|RsaPublicKey::encrypt|Oaep::new)",
     "pke", "RSA", "pke", "vulnerable", "ok", "approval", "app-kem-hybrid", "RSA public-key encryption of data (harvest-now-decrypt-later exposure)")
rule("ecdh-app", ALL_CODE, r"(?:createECDH\(|ecdh\.P(?:256|384|521)\(\)|ecdh\.X25519\(\)|ec\.ECDH\(\)|X25519PrivateKey|KeyAgreement\.getInstance\(\s*\"(?:ECDH|DH|X25519|XDH)\"|ECDiffieHellman\.Create|x25519_dalek|EphemeralSecret::|crypto_box|nacl\.box|sodium\.crypto_box|createDiffieHellman\(|name\s*:\s*['\"](?:ECDH|X25519)['\"])",
     "key-agree", "ECDH/X25519/DH", "key-agree", "vulnerable", "ok", "approval", "app-kem-hybrid",
     "Application-level key agreement (harvest-now-decrypt-later exposure)")
# --- Apple CryptoKit / Security (Swift)
rule("swift-ecdh", {"swift"}, r"(?:Curve25519|P256|P384|P521)\.KeyAgreement\.PrivateKey\(\s*\)|sharedSecretFromKeyAgreement\(",
     "key-agree", "X25519/ECDH (CryptoKit)", "key-agree", "vulnerable", "ok", "approval", "app-kem-hybrid",
     "Application-level key agreement (harvest-now-decrypt-later exposure)",
     note="CryptoKit on iOS/macOS 26 has XWingMLKEM768X25519 and HPKE .XWingMLKEM768X25519_SHA256_AES_GCM_256")
rule("swift-sign", {"swift"}, r"(?:Curve25519|P256|P384|P521)\.Signing\.PrivateKey\(|kSecAttrKeyTypeRSA|kSecAttrKeyTypeECSECPrimeRandom",
     "signature", "Ed25519/ECDSA/RSA (Apple)", "signature", "vulnerable", "ok", "report", "sig-long-lived", "Classical signing key")
rule("swift-sym", {"swift"}, r"(?:AES\.GCM\.seal|ChaChaPoly\.seal|AES\.GCM\.open|ChaChaPoly\.open)", "symmetric", "AES-GCM/ChaChaPoly",
     "ae", "grover-ok", "ok", "none", "sym-ok", "Modern symmetric encryption (no PQ change needed)")
rule("swift-hash", {"swift"}, r"(?:\bSHA(?:256|384|512)\(\)|SHA(?:256|384|512)\.hash\(|HMAC<SHA\d+>|hkdfDerivedSymmetricKey|HKDF<)", "hash",
     "SHA-2/HKDF (CryptoKit)", "hash", "grover-ok", "ok", "none", "sym-ok", "Modern hash/KDF (no PQ change needed)")
rule("swift-weak", {"swift"}, r"Insecure\.(?:MD5|SHA1)", "hash", "MD5/SHA-1 (Insecure.*)", "hash", "grover-ok", "broken",
     "approval", "hash-fix", "Insecure hash")
# --- signatures and key generation
rule("jwt-asym", ALL_CODE, r"(?:algorithms?\s*[:=]\s*\[?\s*['\"]|SigningMethod|SignatureAlgorithm\.|Algorithm::|SecurityAlgorithms\.|Algorithm\.)(RS|PS|ES)(256|384|512)\b|(?:['\"]|Algorithm::|SigningMethod)EdDSA\b",
     "jwt", "JWT asymmetric signature", "signature", "vulnerable", "ok", "report", "sig-short-lived",
     "JWT/JWS signed with RSA/ECDSA/EdDSA")
rule("jwt-none", ALL_CODE, r"(?i)algorithms?\s*[:=]\s*\[?\s*['\"]none['\"]", "jwt", "JWT alg=none", "signature", "n/a",
     "broken", "approval", "sig-short-lived", "JWT 'none' algorithm accepted (classical: unauthenticated tokens)")
rule("rsa-keygen", ALL_CODE, r"(?:rsa\.generate_private_key|rsa\.GenerateKey\(|generateKeyPair(?:Sync)?\(\s*['\"]rsa|KeyPairGenerator\.getInstance\(\s*\"RSA\"|RSA\.Create\(|RsaPrivateKey::new|RSA\.generate\(|RSAKey\.generate|genrsa\b|-newkey\s+rsa|algorithm\s*=\s*\"RSA\"|name\s*:\s*['\"]RSA(?:-OAEP|-PSS|SSA-PKCS1-v1_5)['\"])",
     "signature", "RSA", "signature", "vulnerable", "ok", "report", "sig-long-lived", "RSA key generation")
rule("ec-keygen", ALL_CODE, r"(?:ec\.generate_private_key|ecdsa\.GenerateKey\(|generateKeyPair(?:Sync)?\(\s*['\"]ec['\"]|KeyPairGenerator\.getInstance\(\s*\"EC\"|ECDsa\.Create\(|SigningKey::random|ecparam\b[^\n]*-genkey|-newkey\s+ec|algorithm\s*=\s*\"ECDSA\"|name\s*:\s*['\"]ECDSA['\"]|PKCS_ECDSA_P(?:256|384)_SHA(?:256|384))",
     "signature", "ECDSA", "signature", "vulnerable", "ok", "report", "sig-long-lived", "ECDSA key generation")
rule("ed25519", ALL_CODE, r"(?:Ed25519PrivateKey|ed25519\.GenerateKey|generateKeyPair(?:Sync)?\(\s*['\"]ed25519|ed25519_dalek|SigningKey::generate|getInstance\(\s*\"Ed25519\"|nacl\.sign|PKCS_ED25519|name\s*:\s*['\"]Ed25519['\"])",
     "signature", "Ed25519", "signature", "vulnerable", "ok", "report", "sig-long-lived", "Ed25519 signing")
rule("sign-api", ALL_CODE, r"(?:createSign\(|Signature\.getInstance\(\s*\"(?:SHA\d+with(?:RSA|ECDSA)|RSASSA-PSS)|rsa\.SignPKCS1v15|rsa\.SignPSS|ecdsa\.Sign(?:ASN1)?\(|\.SignData\(|\.sign\([^\n]*padding\.(?:PSS|PKCS1v15))",
     "signature", "RSA/ECDSA signature", "signature", "vulnerable", "ok", "report", "sig-long-lived", "Classical signature operation")
rule("selfsigned-cert", ALL_CODE, r"(?:generate_simple_self_signed|rcgen::|x509\.CreateCertificate\(|CertificateBuilder\(\)|openssl\s+req\b[^\n]*-x509|CertificateRequest\(|selfsigned\.generate|mkcert\b)",
     "certificate", "X.509 certificate issuance", "signature", "vulnerable", "ok", "approval", "cert-private",
     "Code issues X.509 certificates (classical signature unless configured)")
rule("cert-pinning", ALL_CODE, r"(?:sha256/[A-Za-z0-9+/]{43}=|CertificatePinner|pin-sha256|Public-Key-Pins|pinnedCertificates|ServerCertificateCustomValidationCallback)",
     "pinning", "Certificate/SPKI pin", "other", "vulnerable", "ok", "report", "pinning",
     "Certificate or public-key pinning (will break when the peer rotates to a PQ certificate)")
rule("webrtc-dtls", ALL_CODE, r"(?:RTCPeerConnection|webrtc::|pion/webrtc|\bDTLSTransport|\bdtls\b|libwebrtc|webrtc-rs|str0m)",
     "dtls", "DTLS (WebRTC)", "key-agree", "vulnerable", "ok", "report", "dtls",
     "WebRTC/DTLS transport: no deployable PQ key exchange in browsers' DTLS yet")
rule("kms-classical", ALL_CODE, r"(?:customer_master_key_spec|KeySpec|key_spec|CustomerMasterKeySpec)\s*[=:]\s*['\"]?(RSA_\d+|ECC_\w+)|algorithm\s*[=:]\s*['\"]?(EC_SIGN_P\d+_SHA\d+|RSA_SIGN_\w+|RSA_DECRYPT_\w+)",
     "kms", "KMS asymmetric key", "signature", "vulnerable", "ok", "approval", "kms-pq", "Cloud KMS asymmetric key with a classical spec")
rule("artifact-signing", ALL_CODE, r"(?:cosign\s+sign|gpg\s+[^\n]*--(?:detach-)?sign|signtool\s+sign|minisign\s+-S|jarsigner\b|codesign\s+-s|apksigner\s+sign)",
     "artifact-signing", "Artifact signature", "signature", "vulnerable", "ok", "report", "sig-artifact",
     "Release/artifact signing with a classical key")
rule("dsa", ALL_CODE, r"(?:getInstance\(\s*\"DSA\"|dsa\.GenerateParameters|DSA\.generate|generateKeyPair(?:Sync)?\(\s*['\"]dsa|ssh-dss)",
     "signature", "DSA", "signature", "vulnerable", "broken", "approval", "sig-long-lived", "DSA (classically deprecated)")
# --- symmetric, hashes, passwords
rule("cipher-broken", ALL_CODE, r"(?i)(?:\bdes-ede3|\bdes-cbc|\bdes-ecb|\btripledes|\bdes3\b|NewTripleDESCipher|des\.NewCipher|\brc4\b|\barc4\b|\bblowfish\b|algorithms\.(?:TripleDES|ARC4|Blowfish|CAST5|IDEA)|\bRC2\b|DESede|TripleDES\.Create|DES\.Create)",
     "symmetric", "DES/3DES/RC4/Blowfish", "block-cipher", "n/a", "broken", "approval", "sym-fix", "Broken or legacy cipher")
rule("cipher-ecb", ALL_CODE, r"(?i)(?:MODE_ECB|modes\.ECB|aes-\d{3}-ecb|AES/ECB|CipherMode\.ECB|\becb\b\s*\()",
     "symmetric", "AES-ECB", "block-cipher", "grover-ok", "broken", "approval", "sym-fix", "ECB mode (leaks plaintext structure)")
rule("aes-ok", ALL_CODE, r"(?i)(?:aes-(?:128|192|256)-(?:gcm|ccm|ctr|cbc|ocb)|AES/GCM|AESGCM|aes_gcm|aes-gcm|AesGcm|cipher\.NewGCM|chacha20-?poly1305|ChaCha20Poly1305|XChaCha20)",
     "symmetric", "AES/ChaCha20", "ae", "grover-ok", "ok", "none", "sym-ok", "Modern symmetric encryption (no PQ change needed)")
rule("hash-md5", ALL_CODE, r"(?:hashlib\.md5|createHash\(\s*['\"]md5|getInstance\(\s*\"MD5\"|crypto/md5|md5\.(?:New|Sum)\(|MD5\.Create|Digest::MD5|\bmd5\s*\(|md5::compute|DigestUtils\.md5|\bMd5::)",
     "hash", "MD5", "hash", "grover-ok", "broken", "approval", "hash-fix", "MD5 (classically broken)")
rule("hash-sha1", ALL_CODE, r"(?:hashlib\.sha1|createHash\(\s*['\"]sha1|getInstance\(\s*\"SHA-?1\"|crypto/sha1|sha1\.(?:New|Sum)\(|SHA1\.Create|Digest::SHA1|\bsha1\s*\(|Sha1::|SHA1withRSA)",
     "hash", "SHA-1", "hash", "grover-ok", "broken", "approval", "hash-fix", "SHA-1 (classically broken for collisions)")
rule("password-ok", ALL_CODE, r"(?i)(?:\bargon2|\bbcrypt|\bscrypt\b|pbkdf2)", "password", "Argon2/bcrypt/scrypt/PBKDF2", "kdf",
     "grover-ok", "ok", "none", "password-ok", "Password hashing with a slow KDF (no PQ change needed)")
rule("hash-sha2", ALL_CODE, r"(?:createHash\(\s*['\"]sha-?(?:256|384|512)|hashlib\.(?:sha256|sha384|sha512|sha3_\w+|blake2\w)|sha256\.(?:New|Sum256)|sha512\.|getInstance\(\s*\"SHA-(?:256|384|512)|SHA256\.Create|Sha256::|digest\(\s*['\"]SHA-(?:256|384|512)['\"])",
     "hash", "SHA-2/SHA-3", "hash", "grover-ok", "ok", "none", "sym-ok", "Modern hash (no PQ change needed)")
rule("hmac", ALL_CODE, r"(?:createHmac\(|hmac\.new\(|hmac\.New\(|Mac\.getInstance\(\s*\"Hmac|HMACSHA\d+|Hmac<|name\s*:\s*['\"]HMAC['\"])",
     "mac", "HMAC", "mac", "grover-ok", "ok", "none", "sym-ok", "HMAC (no PQ change needed with a 256-bit key)")
rule("csprng", ALL_CODE, r"(?:randomBytes\(|randomUUID\(|getRandomValues\(|secrets\.token_\w+\(|os\.urandom\(|crypto/rand|SecureRandom\b|RandomNumberGenerator\.)",
     "random", "CSPRNG", "drbg", "grover-ok", "ok", "none", "sym-ok", "Cryptographic random number generator")
rule("tls-no-verify", ALL_CODE, r"(?:rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true|verify\s*=\s*False|CERT_NONE|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0|danger_accept_invalid_certs\(true\)|dangerous\(\)\.set_certificate_verifier)",
     "tls-verify", "TLS without certificate verification", "other", "n/a", "weak", "approval", "tls-verify",
     "TLS certificate verification disabled (classical: active MITM possible today)")
rule("db-tls", ALL_CODE, r"(?:searchParams\.get\(\s*['\"]sslmode|sslmode=(?:require|verify-full|verify-ca|prefer)|\bsslmode\s*[:=]\s*['\"]|ssl_mode\s*[:=]|PGSSLMODE|useSSL=true|sslrootcert)",
     "tls-client", "TLS to database/peer", "key-agree", "vulnerable", "ok", "report", "peer-dependent",
     "Outbound TLS whose key exchange depends on the remote server")
# --- secrets (location only, value never recorded)
rule("pem-private-key", ALL_CODE | {"keyfile"}, r"-----BEGIN (?:(RSA|EC|DSA|OPENSSH|ENCRYPTED) )?PRIVATE KEY-----",
     "secret", "Private key material", "other", "n/a", "ok", "report", "secret-hygiene",
     "Private key committed to the repo (value not shown)")
rule("hardcoded-secret", ALL_CODE, r"(?i)\b(?:jwt_?secret|secret_?key|signing_?key|hmac_?key|api_?secret)\b\s*[:=]\s*['\"][^'\"]{1,}['\"]",
     "secret", "Hard-coded secret", "mac", "grover-ok", "weak", "report", "secret-hygiene",
     "Hard-coded secret/HMAC key (value not shown)")
# --- already post-quantum
rule("pq-present", ALL_CODE | {"cargo", "pkgjson"}, r"(?:X25519MLKEM768|SecP256r1MLKEM768|SecP384r1MLKEM1024|mlkem768x25519|sntrup761x25519|ML-?KEM-?(?:512|768|1024)|MLKEM(?:512|768|1024)|ML-?DSA-?(?:44|65|87)|MLDSA(?:44|65|87)|SLH-?DSA|crypto/mlkem|mldsa44-ed25519|\bml-kem\b|\bml-dsa\b|\boqs\b|liboqs)",
     "pq", "Post-quantum algorithm", "kem", "pq", "ok", "none", "pq-ok", "Post-quantum or hybrid algorithm already in use")

# dependency manifests: crypto libraries in the dependency graph (inventory only)
DEP_RX = re.compile(r"""(?mx)^\s*["']?(rsa|p256|p384|ecdsa|ed25519-dalek|x25519-dalek|ring|aws-lc-rs|md5|sha1|des|rc4|
    rcgen|openssl|rustls|jsonwebtoken|webrtc|pyjwt|cryptography|pycryptodome|pycryptodomex|paramiko|node-forge|jose|
    jsonwebtoken|bcrypt|argon2|bouncycastle|bcprov-jdk18on|nimbus-jose-jwt|jjwt|golang-jwt/jwt|liboqs|oqs|ml-kem|ml-dsa)["']?\s*[=:<>~^@ "]""")


# ---------------------------------------------------------------- selection matrix
CHOICES = {
 "tls-hybrid": ("X25519MLKEM768 first, X25519 kept as fallback (SecP384r1MLKEM1024 for CNSA)",
                "Protects today's traffic from harvest-now-decrypt-later; already the default in current OpenSSL, Go, rustls, Node, OpenSSH. Usually the fix is to remove a classical-only pin.",
                "+1.1 KB ClientHello, +1.1 KB ServerHello; CPU about the same as X25519"),
 "tls13": ("Allow TLS 1.3", "Hybrid groups exist only in TLS 1.3.", "none (TLS 1.3 saves a round trip)"),
 "runtime-upgrade": ("Upgrade the TLS runtime to a hybrid-by-default version", "Most PQ gains come from the runtime, not code.", "none"),
 "rustls-aws-lc": ("rustls >= 0.23.27 with the aws-lc-rs provider", "*ring* has no ML-KEM; aws-lc-rs prefers X25519MLKEM768 by default.", "+1.1 KB per direction; aws-lc-rs needs a C toolchain at build time"),
 "ssh-kex-hybrid": ("mlkem768x25519-sha256 (sntrup761x25519-sha512 fallback)", "Default in OpenSSH 10.0+; removing a classical pin restores it.", "about +2 KB once per connection"),
 "ssh-sig-hybrid": ("Keep Ed25519 now; mldsa44-ed25519 once every peer runs OpenSSH >= 10.6", "SSH authentication is only forgeable once a quantum computer exists; hosted git services do not accept PQ keys yet.", "signature 64 B -> about 2.5 KB"),
 "app-kem-hybrid": ("Hybrid KEM: X25519 + ML-KEM-768 -> HKDF -> AES-256-GCM (HPKE-PQ / X-Wing once final)", "Stored or recorded ciphertext is the harvest-now-decrypt-later target; ML-KEM is cheap in CPU.", "+1.1 KB per message vs 32 B (X25519) or 256 B (RSA-2048)"),
 "sig-short-lived": ("Keep ES256/EdDSA; plan ML-DSA-44 (RFC 9964) when your JWT library supports it; HS256 where issuer and verifier are the same service", "A token expiring in minutes can't be forged retroactively; ML-DSA-44 tokens grow by about 3.2 KB in base64.", "64 B -> 2,420 B signature; signing about 7x Ed25519 CPU"),
 "sig-long-lived": ("ML-DSA-65 (or composite ML-DSA + ECDSA, RFC 10073) for keys you control; keep classical where peers can't verify PQ", "Long-lived signatures outlive the classical horizon (NIST deprecates RSA/ECC after 2030).", "sig 3,309 B, pk 1,952 B; verify is cheap, signing about 12x Ed25519"),
 "sig-artifact": ("ML-DSA-65, or SLH-DSA / LMS for firmware and roots", "Verified years later; SLH-DSA relies only on hash security.", "SLH-DSA-128s: 7,856 B sig, slow sign, 32 B pk"),
 "cert-private": ("Private PKI: ML-DSA-44/65 certificates (RFC 9881) where every verifier supports them; public web PKI: keep ECDSA", "No publicly trusted PQ certificates exist yet; rustls 0.23.44+ (aws-lc-rs), pyca 49+, OpenSSL 3.5+ can handle ML-DSA certs.", "about +5-7 KB per handshake chain with ML-DSA-44/65"),
 "pinning": ("Pin to a CA or a set of keys and include the planned PQ key", "Pins break silently when the peer moves to a PQ certificate.", "none"),
 "dtls": ("Report only", "WebRTC DTLS stacks in browsers have no ML-KEM key exchange yet.", "n/a"),
 "kms-pq": ("New ML-DSA / ML-KEM KMS key (AWS KMS, Google Cloud KMS support both)", "The key lives in KMS; migration is create-new-key plus dual-verify.", "ML-DSA-65 signature 3,309 B"),
 "sym-ok": ("No change", "Grover's speedup does not make AES-128+ or SHA-256 practical to break; AES-256 only if you must meet CNSA 2.0.", "none"),
 "sym-fix": ("AES-256-GCM or ChaCha20-Poly1305", "Classical weakness: fix regardless of quantum.", "none"),
 "hash-fix": ("SHA-256 (or SHA-3/BLAKE2)", "Classical weakness: fix regardless of quantum. Keep MD5/SHA-1 only for non-security checksums.", "none"),
 "password-fix": ("Argon2id with rehash-on-login", "Classical weakness; quantum changes nothing here.", "none"),
 "password-ok": ("No change", "Slow password KDFs are unaffected by quantum attacks.", "none"),
 "secret-hygiene": ("Remove from repo, rotate, load from a secret store", "Leaked keys break every algorithm, PQ or not.", "none"),
 "peer-dependent": ("No code change: hybrid needs both a PQ-capable client runtime and server", "The key exchange is negotiated with a server you may not control (managed DB, SaaS API). Ask the provider when they enable X25519MLKEM768.", "+1.1 KB per direction once both ends support it"),
 "tls-verify": ("Verify the peer: pin the private CA (ca=...) or use verify-full", "Encryption without authentication is open to an active attacker today; PQ key exchange does not change that.", "none"),
 "pq-ok": ("Already post-quantum or hybrid", "Keep; verify it is hybrid where a hybrid exists.", "n/a"),
}

PRIORITY = {  # lower = more urgent
    "secret": 0, "tls-kex": 1, "pke": 1, "key-agree": 1, "ssh-kex": 1, "tls-version": 2, "kms": 3,
    "certificate": 3, "artifact-signing": 3, "signature": 4, "jwt": 4, "ssh-auth": 4, "pinning": 4,
    "dtls": 4, "dependency": 5, "tls-verify": 2, "tls-client": 3, "mac": 8, "random": 8, "symmetric": 2, "hash": 2, "password": 2, "ssh-config": 2, "pq": 9}


# ---------------------------------------------------------------- facts
def vtuple(s):
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3]) if s else None


def gather_facts(files):
    f = {}
    for path, kind, text in files:
        base = os.path.basename(path).lower()
        if kind == "gomod":
            m = re.search(r"^toolchain\s+go(\d+\.\d+(?:\.\d+)?)", text, re.M) or re.search(r"^go\s+(\d+\.\d+(?:\.\d+)?)", text, re.M)
            if m: f.setdefault("go", m.group(1))
        elif kind == "pkgjson":
            try:
                eng = (json.loads(text).get("engines") or {}).get("node")
                if eng: f.setdefault("node", eng)
            except Exception:
                pass
        elif base in (".nvmrc", ".node-version"):
            f.setdefault("node", text.strip())
        elif kind == "docker":
            for img, key in (("node", "node"), ("golang", "go"), ("python", "python"), ("eclipse-temurin", "java"),
                             ("openjdk", "java"), ("nginx", "nginx"), ("caddy", "caddy"), ("rust", "rust")):
                m = re.search(r"(?im)^\s*FROM\s+(?:\S+/)?%s:(\d+(?:\.\d+)*)" % re.escape(img), text)
                if m: f.setdefault(key, m.group(1))
        elif base in ("wrangler.toml", "wrangler.json", "wrangler.jsonc"):
            f.setdefault("platform", "Cloudflare Workers")
        elif base == "vercel.json":
            f.setdefault("platform", "Vercel")
        elif base == "cargo.lock":
            for name in ("rustls", "aws-lc-rs", "ring", "openssl"):
                m = re.search(r'name = "%s"\nversion = "([^"]+)"' % re.escape(name), text)
                if m: f.setdefault(name, m.group(1))
        elif kind in ("manifest",) and base in ("pom.xml", "build.gradle", "build.gradle.kts"):
            m = re.search(r"<(?:maven\.compiler\.release|java\.version)>(\d+)<|languageVersion\.set\(JavaLanguageVersion\.of\((\d+)\)|sourceCompatibility\s*=\s*['\"]?(?:JavaVersion\.VERSION_)?(\d+)", text)
            if m: f.setdefault("java", next(g for g in m.groups() if g))
        elif base in ("requirements.txt", "pyproject.toml", "setup.cfg"):
            m = re.search(r"(?im)^\s*['\"]?cryptography\s*(?:==|>=|~=)\s*([\d.]+)", text)
            if m: f.setdefault("pyca-cryptography", m.group(1))
    return f


def ge(v, *want):
    t = vtuple(v) if isinstance(v, str) else v
    return bool(t) and t >= want


RUNTIME_GAPS = [  # (fact, predicate-ok, message, minimum)
    ("go", lambda v: ge(v, 1, 24), "Go < 1.24: no X25519MLKEM768 in crypto/tls", "Go 1.24 (hybrid TLS by default)"),
    ("node", lambda v: re.fullmatch(r"\D*(\d+)\D*", v) and int(re.sub(r"\D", "", v)) >= 22 or ge(v, 24, 5) or (vtuple(v) or (0,))[0] == 22 and ge(v, 22, 20) or (vtuple(v) or (0,))[0] > 24,
     "Node version may predate bundled OpenSSL 3.5 (no hybrid TLS)", "Node 22.20 / 24.5 (hybrid TLS by default)"),
    ("rustls", lambda v: ge(v, 0, 23, 27), "rustls < 0.23.27 does not prefer X25519MLKEM768", "rustls 0.23.27 with aws-lc-rs"),
    ("java", lambda v: ge(v, 27), "JDK < 27: no hybrid TLS key exchange (JEP 527)", "JDK 27"),
]


# ---------------------------------------------------------------- X.509 (tiny DER reader)
OIDS = {"1.2.840.113549.1.1.1": "RSA", "1.2.840.10045.2.1": "EC", "1.3.101.112": "Ed25519", "1.3.101.113": "Ed448",
        "1.3.101.110": "X25519", "1.2.840.10045.3.1.7": "P-256", "1.3.132.0.34": "P-384", "1.3.132.0.35": "P-521",
        "1.2.840.113549.1.1.11": "sha256WithRSAEncryption", "1.2.840.113549.1.1.12": "sha384WithRSAEncryption",
        "1.2.840.113549.1.1.13": "sha512WithRSAEncryption", "1.2.840.113549.1.1.5": "sha1WithRSAEncryption",
        "1.2.840.113549.1.1.4": "md5WithRSAEncryption", "1.2.840.113549.1.1.10": "RSASSA-PSS",
        "1.2.840.10045.4.3.2": "ecdsa-with-SHA256", "1.2.840.10045.4.3.3": "ecdsa-with-SHA384",
        "1.2.840.10045.4.3.4": "ecdsa-with-SHA512", "2.16.840.1.101.3.4.3.17": "ML-DSA-44",
        "2.16.840.1.101.3.4.3.18": "ML-DSA-65", "2.16.840.1.101.3.4.3.19": "ML-DSA-87",
        "2.16.840.1.101.3.4.4.1": "ML-KEM-512", "2.16.840.1.101.3.4.4.2": "ML-KEM-768", "2.16.840.1.101.3.4.4.3": "ML-KEM-1024"}


def _tlv(b, i):
    tag, ln = b[i], b[i + 1]
    i += 2
    if ln & 0x80:
        n = ln & 0x7F
        ln = int.from_bytes(b[i:i + n], "big")
        i += n
    return tag, i, ln


def _children(b, start, length):
    out, i = [], start
    while i < start + length:
        tag, vs, ln = _tlv(b, i)
        out.append((tag, vs, ln))
        i = vs + ln
    return out


def _oid(b):
    first = b[0]
    parts, v = [first // 40, first % 40], 0
    for x in b[1:]:
        v = (v << 7) | (x & 0x7F)
        if not x & 0x80:
            parts.append(v)
            v = 0
    return ".".join(map(str, parts))


def parse_cert(der):
    _, s, l = _tlv(der, 0)
    tbs_tag, tvs, tl = _children(der, s, l)[0]
    kids = _children(der, tvs, tl)
    if kids[0][0] == 0xA0:
        kids = kids[1:]
    sig_alg = _oid(der[kids[1][1] + 2: kids[1][1] + 2 + der[kids[1][1] + 1]])

    def cn(t):
        raw = der[t[1]:t[1] + t[2]]
        k = raw.find(b"\x06\x03\x55\x04\x03")
        if k < 0: return ""
        j = k + 5
        return raw[j + 2:j + 2 + raw[j + 1]].decode("utf-8", "replace")
    issuer, validity, subject, spki = kids[2], kids[3], kids[4], kids[5]
    vals = _children(der, validity[1], validity[2])
    not_after = der[vals[1][1]:vals[1][1] + vals[1][2]].decode()
    alg_seq, bitstr = _children(der, spki[1], spki[2])
    alg_kids = _children(der, alg_seq[1], alg_seq[2])
    key_oid = _oid(der[alg_kids[0][1]:alg_kids[0][1] + alg_kids[0][2]])
    key, size = OIDS.get(key_oid, key_oid), None
    if key == "EC" and len(alg_kids) > 1 and alg_kids[1][0] == 0x06:
        key = "ECDSA " + OIDS.get(_oid(der[alg_kids[1][1]:alg_kids[1][1] + alg_kids[1][2]]), "?")
    elif key == "RSA":
        bs = bitstr[1] + 1
        _, ns, nl = _tlv(der, bs)
        _, ms, ml = _tlv(der, ns)
        size = (ml - (1 if der[ms] == 0 else 0)) * 8
    na = ("20" + not_after[:6]) if len(not_after) == 13 else not_after[:8]
    return dict(key=key, size=size, sig=OIDS.get(sig_alg, sig_alg), subject=cn(subject), issuer=cn(issuer),
                not_after="%s-%s-%s" % (na[:4], na[4:6], na[6:8]), self_signed=(der[subject[1]:subject[1] + subject[2]] == der[issuer[1]:issuer[1] + issuer[2]]))


PEM_CERT = re.compile(rb"-----BEGIN CERTIFICATE-----\s+([A-Za-z0-9+/=\s]+?)-----END CERTIFICATE-----")


# ---------------------------------------------------------------- scanning
def git_ignored(repo):
    try:
        out = subprocess.run(["git", "-C", repo, "ls-files", "-oi", "--exclude-standard", "--directory"],
                             capture_output=True, text=True, timeout=30)
        return {os.path.normpath(os.path.join(repo, p)) for p in out.stdout.splitlines()}
    except Exception:
        return set()


SELF_DIR = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def is_self(path):
    """True for this skill's own folder (e.g. a project-level install at .agents/skills/harden)."""
    if os.path.realpath(path) == SELF_DIR:
        return True
    sk = os.path.join(path, "SKILL.md")
    try:
        return os.path.isfile(sk) and re.search(r"(?m)^name:\s*harden\s*$", open(sk, encoding="utf-8").read(400)) is not None \
            and os.path.isfile(os.path.join(path, "scripts", "pqscan.py"))
    except OSError:
        return False


def walk(repo):
    ignored = git_ignored(repo)
    for root, dirs, names in os.walk(repo):
        if root != repo and (is_self(root) or {"cbom.json", "findings.json", "gaps.md"} <= set(names)):  # own install / earlier output
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not os.path.isfile(os.path.join(root, d, ".git")) and os.path.normpath(os.path.join(root, d)) not in ignored
                         and os.path.normpath(os.path.join(root, d)) + os.sep not in ignored)
        for n in sorted(names):
            p = os.path.join(root, n)
            if os.path.normpath(p) in ignored or os.path.islink(p):
                continue
            yield p


def redact(s):
    s = re.sub(r"(?i)((?:secret|passw\w*|token|api_?key|private_?key)\W{0,3}[:=]\s*)\S+", r"\1…", s)
    s = re.sub(r"[A-Za-z0-9+/_=-]{32,}", "…", s)
    return " ".join(s.split())[:120]


def scan(repo):
    repo = os.path.abspath(repo)
    files, langs, skipped = [], {}, {"binary_or_large": 0}
    for p in walk(repo):
        kind = file_kind(p)
        base = os.path.basename(p).lower()
        if kind is None and base not in (".nvmrc", ".node-version", "requirements.txt"):
            continue
        try:
            if os.path.getsize(p) > MAX_BYTES:
                skipped["binary_or_large"] += 1
                continue
            raw = open(p, "rb").read()
        except OSError:
            continue
        rel = os.path.relpath(p, repo)
        if kind == "keyfile":
            files.append((rel, kind, raw))
            continue
        if b"\x00" in raw[:4096]:
            skipped["binary_or_large"] += 1
            continue
        text = raw.decode("utf-8", "replace")
        lang = LANG.get(os.path.splitext(base)[1])
        if lang:
            langs[lang] = langs.get(lang, 0) + 1
        files.append((rel, kind, text))

    facts = gather_facts([f for f in files if f[1] != "keyfile"])
    findings = []

    def add(rel, line, r, symbol, **extra):
        fid = hashlib.sha1(("%s:%s:%d" % (r["id"], rel, line)).encode()).hexdigest()[:8]
        d = dict(id=fid, rule=r["id"], file=rel, line=line, symbol=symbol, category=r["cat"], algorithm=r["alg"],
                 primitive=r["prim"], quantum=r["q"], classical=r["c"], action=r["act"], choice=r["choice"],
                 message=r["msg"], fix=r.get("fix"))
        if r.get("note"):
            d["note"] = r["note"]
        d.update(extra)
        findings.append(d)

    for rel, kind, data in files:
        if kind == "keyfile":
            scan_keyfile(rel, data, add)
            continue
        if kind in ("lock",):
            continue
        lang = LANG.get(os.path.splitext(rel.lower())[1])
        partial = lang and lang not in FULL
        line_starts = [0] + [m.end() for m in re.finditer("\n", data)]
        for r in R:
            if kind not in r["kinds"] and not (partial and r["kinds"] is ALL_CODE):
                continue
            for m in r["rx"].finditer(data):
                if r["check"] and not r["check"](m):
                    continue
                ln = _line(line_starts, m.start())
                line_text = data[line_starts[ln - 1]: data.find("\n", m.start()) if data.find("\n", m.start()) >= 0 else len(data)]
                if re.match(r"\s*(#|//|\*|/\*|--)", line_text) and r["cat"] not in ("secret",):
                    continue  # commented out
                sym = "(redacted)" if r["cat"] == "secret" else redact(m.group(0))
                add(rel, ln, r, sym)
        if kind in ("cargo", "pkgjson", "manifest") or os.path.basename(rel).lower() in ("requirements.txt", "go.mod"):
            for m in DEP_RX.finditer(data):
                ln = _line(line_starts, m.start())
                add(rel, ln, dict(id="dependency", cat="dependency", alg="crypto library: " + m.group(1), prim="other",
                                  q="n/a", c="ok", act="none", choice="pq-ok" if re.search(PQ_NAMES + "|oqs", m.group(1)) else "sym-ok",
                                  msg="Crypto library in the dependency graph", fix=None), m.group(1))

    # one finding per rule per line; drop bare imports when the same file has a real call
    uniq, seen = [], set()
    for f in findings:
        k = (f["rule"], f["file"], f["line"])
        if k not in seen:
            seen.add(k); uniq.append(f)
    COLLAPSE = {"selfsigned-cert", "cert-pinning", "webrtc-dtls", "csprng", "hash-sha2", "hmac", "aes-ok",
                "password-ok", "pq-present", "db-tls", "swift-sym", "swift-hash", "swift-sign", "swift-ecdh", "ec-keygen", "rsa-keygen", "ed25519", "sign-api"}
    first, kept = {}, []
    for f in uniq:
        k = (f["rule"], f["file"])
        if f["rule"] in COLLAPSE and k in first:
            first[k].setdefault("also_lines", []).append(f["line"])
            continue
        first.setdefault(k, f)
        kept.append(f)
    uniq = kept
    calls = {(f["rule"], f["file"]) for f in uniq if not f["symbol"].startswith("crypto/")}
    findings[:] = [f for f in uniq if not (f["symbol"].startswith("crypto/") and (f["rule"], f["file"]) in calls)]
    refine(findings, files, facts)
    return dict(repo=repo, facts=facts, langs=langs, skipped=skipped, findings=findings,
                files_scanned=len(files))


def _line(starts, pos):
    lo, hi = 0, len(starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if starts[mid] <= pos: lo = mid
        else: hi = mid - 1
    return lo + 1


def scan_keyfile(rel, raw, add):
    base = rel.lower()
    m = re.search(rb"-----BEGIN (?:(RSA|EC|DSA|OPENSSH|ENCRYPTED) )?PRIVATE KEY-----", raw)
    if m or base.endswith((".p12", ".pfx", ".jks", ".keystore")) or os.path.basename(base) in ("id_rsa", "id_ecdsa", "id_ed25519", "id_dsa"):
        kt = (m.group(1) or b"PKCS8").decode() if m else "keystore"
        add(rel, 1, dict(id="private-key-file", cat="secret", alg="Private key (%s)" % kt, prim="other", q="n/a", c="ok",
                         act="report", choice="secret-hygiene", msg="Private key file in the repo (value not shown)", fix=None), "(redacted)")
    for cm in PEM_CERT.finditer(raw):
        try:
            import base64
            c = parse_cert(base64.b64decode(b"".join(cm.group(1).split())))
        except Exception:
            continue
        ln = raw[:cm.start()].count(b"\n") + 1
        pq = c["key"].startswith("ML-")
        weak = (c["size"] or 4096) < 2048 or c["sig"].startswith(("sha1", "md5"))
        alg = c["key"] + ("-%d" % c["size"] if c["size"] else "")
        add(rel, ln, dict(id="x509-cert", cat="certificate", alg=alg, prim="signature", q="pq" if pq else "vulnerable",
                          c="weak" if weak else "ok", act="none" if pq else ("approval" if c["self_signed"] else "report"),
                          choice="pq-ok" if pq else "cert-private",
                          msg="X.509 certificate (%s, signed %s, expires %s%s)" % (alg, c["sig"], c["not_after"], ", self-signed" if c["self_signed"] else ""),
                          fix=None), c["subject"] or "(no CN)", cert=c)


TEST_PATH = re.compile(r"(?i)(^|/)(tests?|__tests__|spec|specs|testdata|fixtures?|e2e)/|(_test\.go|\.test\.[jt]sx?|\.spec\.[jt]sx?|(^|/)test_[^/]*\.py|_test\.py|Test\.java|Tests?\.cs)$")


def refine(findings, files, facts):
    """Context-sensitive adjustments: runtime gating, password context, dedupe."""
    text_of = {rel: data for rel, kind, data in files if kind != "keyfile"}
    for f in findings:
        if TEST_PATH.search(f["file"].replace(os.sep, "/")) and f["category"] != "secret":
            f["test"] = True
        lines = text_of.get(f["file"], "").splitlines()
        ctx = "\n".join(lines[max(0, f["line"] - 3): f["line"] + 2]).lower()
        if f["rule"] in ("hash-md5", "hash-sha1") and re.search(r"passw|pwd|passwd", ctx):
            f.update(category="password", choice="password-fix", message=f["algorithm"] + " used for password hashing")
        if f["rule"] == "go-tls-curves" and not ge(facts.get("go", ""), 1, 24):
            f.update(action="approval", note="Needs Go >= 1.24 (found: %s); upgrade Go first" % facts.get("go", "unknown"))
        if f["rule"] in ("node-ecdh-curve",):
            f["note"] = "set to 'auto': OpenSSL default, hybrid on Node 22.20+/24.5+, unchanged behaviour before"
        if f["rule"] in ("nginx-ecdh-curve", "openssl-groups", "haproxy-curves", "caddy-curves", "ssh-kex-pin"):
            f["note"] = {"ssh-kex-pin": "removing the pin restores OpenSSH's default, hybrid since 10.0",
                         "caddy-curves": "removing the pin restores Caddy's default, hybrid when built with Go 1.24+"}.get(
                f["rule"], "unpinning restores OpenSSL's default, hybrid since 3.5; harmless on older versions")
            if f["rule"] != "ssh-kex-pin":
                m = re.search(r"(?:ssl_ecdh_curve|Groups|Curves|curves)\s*=?\s*([^;\n]+)", f["symbol"])
                if m and cnsa_only(m):
                    f.update(action="approval", choice="tls-hybrid", note="P-384-only pin looks deliberate (CNSA?); use SecP384r1MLKEM1024")
        if f["category"] == "jwt" and f["rule"] == "jwt-asym" and re.search(r"verify|decode", ctx) and not re.search(r"sign|encode", ctx):
            f["note"] = "verification side"
    # drop generic signature findings that duplicate a more specific one on the same line
    seen = {(f["file"], f["line"]) for f in findings if f["rule"] in ("jwt-asym", "rsa-encrypt", "selfsigned-cert", "kms-classical")}
    findings[:] = [f for f in findings if not (f["rule"] in ("rsa-keygen", "ec-keygen", "sign-api", "ed25519") and (f["file"], f["line"]) in seen)]
    # runtime gaps
    for key, ok, msg, minimum in RUNTIME_GAPS:
        if key in facts and not ok(facts[key]):
            findings.append(dict(id=hashlib.sha1(("runtime:" + key).encode()).hexdigest()[:8], rule="runtime-" + key,
                                 file="(repo)", line=0, symbol="%s %s" % (key, facts[key]), category="tls-kex",
                                 algorithm="runtime", primitive="key-agree", quantum="vulnerable", classical="ok",
                                 action="approval", choice="runtime-upgrade", message=msg, fix=None, note="Minimum: " + minimum))
    if facts.get("ring") and not facts.get("aws-lc-rs") and facts.get("rustls"):
        if not any(f["choice"] == "rustls-aws-lc" for f in findings):
            findings.append(dict(id=hashlib.sha1(b"runtime:ring").hexdigest()[:8], rule="runtime-ring", file="Cargo.lock",
                                 line=0, symbol="ring %s, no aws-lc-rs" % facts["ring"], category="tls-kex", algorithm="runtime",
                                 primitive="key-agree", quantum="vulnerable", classical="ok", action="approval",
                                 choice="rustls-aws-lc", message="rustls resolves to the *ring* provider only (no ML-KEM)", fix=None))
    findings.sort(key=lambda f: (PRIORITY.get(f["category"], 6), {"auto": 0, "approval": 1, "report": 2, "none": 3}[f["action"]], f["file"], f["line"]))


# ---------------------------------------------------------------- outputs
def cbom(res):
    comps, by_key = [], {}
    QL = {"pq": None, "vulnerable": 0}
    for f in res["findings"]:
        if f["category"] in ("dependency",) or f["rule"].startswith("runtime"):
            continue
        name = f["algorithm"] if f["category"] != "secret" else "private-key" if "Private key" in f["algorithm"] else "secret-key"
        key = (f["category"], name)
        c = by_key.get(key)
        if not c:
            ref = "crypto/%s/%s" % (f["category"], re.sub(r"[^A-Za-z0-9.-]+", "-", name).strip("-").lower())
            if f["category"] == "secret":
                cp = {"assetType": "related-crypto-material",
                      "relatedCryptoMaterialProperties": {"type": "private-key" if "Private key" in f["algorithm"] else "secret-key"}}
            elif f["category"] == "certificate" and f.get("cert"):
                cp = {"assetType": "certificate", "certificateProperties": {
                    "subjectName": f["cert"]["subject"], "issuerName": f["cert"]["issuer"],
                    "notValidAfter": f["cert"]["not_after"] + "T00:00:00Z", "certificateFormat": "X.509"}}
                name = "%s (%s)" % (f["cert"]["subject"] or "certificate", f["algorithm"])
                ref = "crypto/certificate/" + hashlib.sha1((f["file"] + str(f["line"])).encode()).hexdigest()[:10]
                key = ("certificate", ref)
            elif f["category"] in ("tls-kex", "tls-version", "dtls", "tls-client", "tls-verify"):
                cp = {"assetType": "protocol", "protocolProperties": {"type": "tls" if f["category"] != "dtls" else "other"}}
            elif f["category"] in ("ssh-kex", "ssh-auth", "ssh-config"):
                cp = {"assetType": "protocol", "protocolProperties": {"type": "ssh"}}
            else:
                ap = {"primitive": f["primitive"] if f["primitive"] in PRIMS else "unknown"}
                if f["quantum"] == "vulnerable":
                    ap["nistQuantumSecurityLevel"] = 0
                cp = {"assetType": "algorithm", "algorithmProperties": ap}
            c = {"type": "cryptographic-asset", "bom-ref": ref, "name": name, "cryptoProperties": cp,
                 "evidence": {"occurrences": []}, "properties": []}
            by_key[key] = c
            comps.append(c)
            c["_props"] = {}
        occ = {"location": f["file"], "line": f["line"]}
        if f["symbol"] and f["category"] != "secret":
            occ["symbol"] = f["symbol"]
        c["evidence"]["occurrences"].append(occ)
        for k, v in (("pqe:quantum", f["quantum"]), ("pqe:classical", f["classical"]), ("pqe:action", f["action"]),
                     ("pqe:recommendation", CHOICES[f["choice"]][0])):
            c["_props"].setdefault(k, set()).add(v)
    for c in comps:
        props = c.pop("_props")
        c["properties"] = [{"name": k, "value": ", ".join(sorted(v))} for k, v in sorted(props.items())]
    deps = [{"type": "library", "bom-ref": "dep/%s/%d" % (f["file"], f["line"]), "name": f["symbol"],
             "evidence": {"occurrences": [{"location": f["file"], "line": f["line"]}]}}
            for f in res["findings"] if f["category"] == "dependency"]
    seen, uniq = set(), []
    for d in deps:
        if d["bom-ref"] not in seen:
            seen.add(d["bom-ref"]); uniq.append(d)
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "serialNumber": "urn:uuid:" + str(uuid.uuid4()), "version": 1,
            "metadata": {"timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "tools": {"components": [{"type": "application", "name": "pqscan (harden skill)", "version": VERSION}]},
                         "component": {"type": "application", "name": os.path.basename(res["repo"]), "bom-ref": "repo"},
                         "properties": [{"name": "pqe:fact:" + k, "value": str(v)} for k, v in sorted(res["facts"].items())]},
            "components": comps + uniq}


PRIMS = {"drbg", "mac", "block-cipher", "stream-cipher", "signature", "hash", "pke", "xof", "kdf", "key-agree", "kem", "ae", "combiner", "other", "unknown"}


def coverage(res):
    full = sorted(l for l in res["langs"] if l in FULL)
    partial = sorted(l for l in res["langs"] if l not in FULL)
    return full, partial


def gaps_md(res, baseline=None):
    F = res["findings"]
    tests = [f for f in F if f.get("test") and f["action"] != "none"]
    real = [f for f in F if f["category"] != "dependency" and not f.get("test")]
    auto = [f for f in real if f["action"] == "auto"]
    appr = [f for f in real if f["action"] == "approval" and f["classical"] == "ok"]
    rep = [f for f in real if f["action"] == "report" and f["category"] != "secret"]
    classical = [f for f in real if f["classical"] in ("weak", "broken")]
    secrets = [f for f in real if f["category"] == "secret"]
    fine = [f for f in real if f["action"] == "none"]
    qv = [f for f in real if f["quantum"] == "vulnerable"]
    full, partial = coverage(res)
    name = os.path.basename(res["repo"])
    o = ["# Quantum-readiness report: %s" % name, ""]
    if not real:
        verdict = "No cryptography found in covered files. This is not a clean bill of health; check the coverage section."
    else:
        verdict = ("%d crypto usage sites, %d quantum-vulnerable. %d can be fixed automatically now, %d need sign-off, "
                   "%d are blocked by the ecosystem (report only). %d classical weaknesses, %d secrets in the repo."
                   % (len(real), len(qv), len(auto), len(appr), len(rep), len(classical), len(secrets)))
    o += ["**Verdict:** " + verdict, ""]
    if baseline is not None:
        old = {b["id"] for b in baseline}
        new = {f["id"] for f in F}
        o += ["**Since baseline:** %d resolved, %d new." % (len(old - new), len(new - old)), ""]
        res_ = [b for b in baseline if b["id"] not in new and b["category"] != "dependency"]
        if res_:
            o += ["Resolved: " + "; ".join("`%s` %s:%s" % (b["id"], b["file"], b["line"]) for b in res_), ""]
    o += ["Scanned %d files. Generated %s by pqscan %s. Read-only: nothing in the repo was changed." %
          (res["files_scanned"], datetime.date.today().isoformat(), VERSION), ""]

    def table(rows, cols=("ID", "Where", "Finding", "Recommended", "Overhead")):
        if not rows:
            return ["_None._", ""]
        t = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for f in rows:
            ch = CHOICES[f["choice"]]
            where = "`%s:%s`" % (f["file"], f["line"]) if f["line"] else "`%s`" % f["file"]
            msg = f["message"] + (" (%s)" % f["note"] if f.get("note") else "")
            if f.get("also_lines"):
                where += " (+%d more in file)" % len(f["also_lines"])
            t.append("| `%s` | %s | %s: `%s` | %s | %s |" % (f["id"], where, msg, f["symbol"].replace("|", "\\|"), ch[0], ch[2]))
        return t + [""]
    o += ["## 1. Fix now (safe to auto-apply)", "Run `pqapply.py` on a branch, then the repo's tests.", ""] + table(auto)
    o += ["## 2. Needs your sign-off", "Real PQ gains, but they touch stored data, keys, runtimes or peers. Approve by ID.", ""] + table(appr)
    o += ["## 3. Blocked by the ecosystem (report only)",
          "Quantum-vulnerable, with no deployable PQ replacement for this context yet. Track these; do not force them.", ""] + table(rep)
    o += ["## 4. Classical weaknesses (fix regardless of quantum)", ""] + table(classical)
    if secrets:
        o += ["## 5. Secrets in the repo", "Values are never printed. Remove, rotate, and load from a secret store.", ""]
        o += ["- `%s` `%s:%s` %s" % (f["id"], f["file"], f["line"], f["message"]) for f in secrets] + [""]
    if tests:
        o += ["## 5b. In test code (not counted above)", "Usually deliberate; listed so nothing is hidden.", ""]
        o += ["- `%s` `%s:%s` %s: `%s`" % (f["id"], f["file"], f["line"], f["message"], f["symbol"]) for f in tests] + [""]
    o += ["## 6. Already fine (no PQ change needed)", ""]
    agg = {}
    for f in fine:
        agg.setdefault(f["algorithm"], []).append("%s:%s" % (f["file"], f["line"]))
    o += ["- **%s**: %d site(s), e.g. `%s`. %s." % (a, len(v), v[0], next(f["message"] for f in fine if f["algorithm"] == a)) for a, v in sorted(agg.items())] or ["_None._"]
    o += ["", "## 7. Coverage and limits", ""]
    o.append("- Full rules: %s" % (", ".join("%s (%d files)" % (l, res["langs"][l]) for l in full) or "none"))
    if partial:
        o.append("- **Not covered (generic patterns only):** %s. Crypto in these files may be missed; review by hand or run a language-specific scanner." %
                 ", ".join("%s (%d files)" % (l, res["langs"][l]) for l in partial))
    if not res["langs"]:
        o.append("- **No source files in supported languages were found.** An empty report here means nothing was checked.")
    o.append("- Config scanned: nginx, HAProxy, Caddy, Envoy, OpenSSL, sshd/ssh, Java security properties, Dockerfiles, Terraform, manifests.")
    o.append("- Not inspected: binaries, vendored/third-party dirs, git-ignored files, runtime configuration outside the repo (load balancers, CDN, cloud consoles), and the crypto inside dependencies.")
    if res["facts"]:
        o.append("- Runtime facts detected: " + ", ".join("%s %s" % kv for kv in sorted(res["facts"].items())))
    else:
        o.append("- Runtime versions: none detected; TLS defaults depend on the deployed runtime (OpenSSL 3.5+, Go 1.24+, Node 22.20+/24.5+, rustls 0.23.27+, JDK 27 are hybrid by default).")
    if res["facts"].get("platform") == "Cloudflare Workers":
        o.append("- Edge TLS is terminated by Cloudflare, which enables hybrid post-quantum key agreement for visitors by default; nothing to change in this repo for that hop. Check Cloudflare's origin post-quantum settings for Worker-to-origin traffic.")
    o.append("- Pattern-based scan: expect some false positives; every finding has a file:line to confirm.")
    return "\n".join(o) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("--out", help="output dir (default: $TMPDIR/pqe-<repo>; must not be inside the repo unless you pass --allow-in-repo)")
    ap.add_argument("--allow-in-repo", action="store_true")
    ap.add_argument("--baseline", help="previous findings.json to diff against")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)
    if not os.path.isdir(repo):
        sys.exit("not a directory: " + repo)
    out = os.path.abspath(a.out or os.path.join(tempfile.gettempdir(), "pqe-" + os.path.basename(repo)))
    if (out + os.sep).startswith(repo + os.sep) and not a.allow_in_repo:
        sys.exit("refusing to write inside the scanned repo (read-only by default); pass --allow-in-repo or another --out")
    os.makedirs(out, exist_ok=True)
    res = scan(repo)
    base = json.load(open(a.baseline))["findings"] if a.baseline else None
    findings_out = {k: v for k, v in res.items()}
    json.dump(findings_out, open(os.path.join(out, "findings.json"), "w"), indent=2)
    json.dump(cbom(res), open(os.path.join(out, "cbom.json"), "w"), indent=2)
    md = gaps_md(res, base)
    open(os.path.join(out, "gaps.md"), "w").write(md)
    if not a.quiet:
        print(md.split("\n## ")[0])
        print("Wrote %s/{cbom.json,findings.json,gaps.md}" % out)


if __name__ == "__main__":
    main()

"""Shared crypto knowledge for crypto-review: algorithm classification, OIDs, PQC replacements.

Quantum status vocabulary (used everywhere in scan/emit output):
  vulnerable  - broken by Shor on a CRQC (RSA, ECC, finite-field DH/DSA, EdDSA, X25519/X448)
  weakened    - Grover halves effective strength; fine for most, non-compliant for CNSA 2.0 / ASD (AES-128, SHA-256)
  broken      - already broken or deprecated classically (MD5, SHA-1 signatures, DES/3DES, RC4, RSA<2048, TLS<1.2)
  safe        - quantum-resistant (ML-KEM, ML-DSA, SLH-DSA, LMS/XMSS, AES-256, SHA-384+, hybrid PQ groups)
  unknown     - could not classify; Claude should look
"""

# canonical name -> attributes
# primitive values follow CycloneDX 1.6 algorithmProperties.primitive enum.
# qsl = nistQuantumSecurityLevel (0 = none), cbits = classicalSecurityLevel in bits.
ALGORITHMS = {
    # --- RSA family (vulnerable) ---
    "RSA-1024": dict(family="RSA", primitive="pke", qs="broken", qsl=0, cbits=80, oid="1.2.840.113549.1.1.1"),
    "RSA-2048": dict(family="RSA", primitive="pke", qs="vulnerable", qsl=0, cbits=112, oid="1.2.840.113549.1.1.1"),
    "RSA-3072": dict(family="RSA", primitive="pke", qs="vulnerable", qsl=0, cbits=128, oid="1.2.840.113549.1.1.1"),
    "RSA-4096": dict(family="RSA", primitive="pke", qs="vulnerable", qsl=0, cbits=152, oid="1.2.840.113549.1.1.1"),
    "RSA": dict(family="RSA", primitive="pke", qs="vulnerable", qsl=0, cbits=112, oid="1.2.840.113549.1.1.1"),
    "RSA-OAEP": dict(family="RSA", primitive="pke", qs="vulnerable", qsl=0, cbits=112, oid="1.2.840.113549.1.1.7"),
    "RSA-PKCS1v15-ENC": dict(family="RSA", primitive="pke", qs="vulnerable", qsl=0, cbits=112, oid="1.2.840.113549.1.1.1"),
    "RSASSA-PKCS1v15": dict(family="RSA", primitive="signature", qs="vulnerable", qsl=0, cbits=112, oid="1.2.840.113549.1.1.11"),
    "RSASSA-PSS": dict(family="RSA", primitive="signature", qs="vulnerable", qsl=0, cbits=112, oid="1.2.840.113549.1.1.10"),
    # --- Elliptic curve (vulnerable) ---
    "ECDSA-P256": dict(family="ECDSA", primitive="signature", qs="vulnerable", qsl=0, cbits=128, oid="1.2.840.10045.4.3.2", curve="secp256r1"),
    "ECDSA-P384": dict(family="ECDSA", primitive="signature", qs="vulnerable", qsl=0, cbits=192, oid="1.2.840.10045.4.3.3", curve="secp384r1"),
    "ECDSA-P521": dict(family="ECDSA", primitive="signature", qs="vulnerable", qsl=0, cbits=256, oid="1.2.840.10045.4.3.4", curve="secp521r1"),
    "ECDSA-secp256k1": dict(family="ECDSA", primitive="signature", qs="vulnerable", qsl=0, cbits=128, oid="1.2.840.10045.4.3.2", curve="secp256k1"),
    "ECDSA": dict(family="ECDSA", primitive="signature", qs="vulnerable", qsl=0, cbits=128, oid="1.2.840.10045.2.1"),
    "ECDH-P256": dict(family="ECDH", primitive="key-agree", qs="vulnerable", qsl=0, cbits=128, oid="1.2.840.10045.3.1.7", curve="secp256r1"),
    "ECDH-P384": dict(family="ECDH", primitive="key-agree", qs="vulnerable", qsl=0, cbits=192, oid="1.3.132.0.34", curve="secp384r1"),
    "ECDH-P521": dict(family="ECDH", primitive="key-agree", qs="vulnerable", qsl=0, cbits=256, oid="1.3.132.0.35", curve="secp521r1"),
    "ECDH": dict(family="ECDH", primitive="key-agree", qs="vulnerable", qsl=0, cbits=128, oid="1.2.840.10045.2.1"),
    "EC": dict(family="EC", primitive="other", qs="vulnerable", qsl=0, cbits=128, oid="1.2.840.10045.2.1"),
    "Ed25519": dict(family="EdDSA", primitive="signature", qs="vulnerable", qsl=0, cbits=128, oid="1.3.101.112", curve="Ed25519"),
    "Ed448": dict(family="EdDSA", primitive="signature", qs="vulnerable", qsl=0, cbits=224, oid="1.3.101.113", curve="Ed448"),
    "X25519": dict(family="XDH", primitive="key-agree", qs="vulnerable", qsl=0, cbits=128, oid="1.3.101.110", curve="Curve25519"),
    "X448": dict(family="XDH", primitive="key-agree", qs="vulnerable", qsl=0, cbits=224, oid="1.3.101.111", curve="Curve448"),
    # --- Finite field (vulnerable / broken) ---
    "DH": dict(family="FFDH", primitive="key-agree", qs="vulnerable", qsl=0, cbits=112, oid="1.2.840.113549.1.3.1"),
    "DSA": dict(family="DSA", primitive="signature", qs="broken", qsl=0, cbits=112, oid="1.2.840.10040.4.1"),
    # --- Symmetric ---
    "AES-128": dict(family="AES", primitive="ae", qs="weakened", qsl=1, cbits=128, oid="2.16.840.1.101.3.4.1.6"),
    "AES-192": dict(family="AES", primitive="ae", qs="safe", qsl=3, cbits=192, oid="2.16.840.1.101.3.4.1.26"),
    "AES-256": dict(family="AES", primitive="ae", qs="safe", qsl=5, cbits=256, oid="2.16.840.1.101.3.4.1.46"),
    "AES": dict(family="AES", primitive="block-cipher", qs="unknown", qsl=1, cbits=128, oid="2.16.840.1.101.3.4.1"),
    "AES-XTS": dict(family="AES", primitive="block-cipher", qs="unknown", qsl=1, cbits=128, oid="1.3.111.2.1619.0.1.1"),
    "AES-128-XTS": dict(family="AES", primitive="block-cipher", qs="weakened", qsl=1, cbits=128, oid="1.3.111.2.1619.0.1.1"),
    "AES-256-XTS": dict(family="AES", primitive="block-cipher", qs="safe", qsl=5, cbits=256, oid="1.3.111.2.1619.0.1.2"),
    "Serpent": dict(family="Serpent", primitive="block-cipher", qs="safe", qsl=5, cbits=256, oid=""),
    "Twofish": dict(family="Twofish", primitive="block-cipher", qs="safe", qsl=5, cbits=256, oid=""),
    "Camellia": dict(family="Camellia", primitive="block-cipher", qs="safe", qsl=5, cbits=256, oid="1.2.392.200011.61.1.1.1.4"),
    "SM4": dict(family="SM4", primitive="block-cipher", qs="weakened", qsl=1, cbits=128, oid="1.2.156.10197.1.104"),
    "PBKDF2": dict(family="PBKDF2", primitive="kdf", qs="safe", qsl=2, cbits=128, oid="1.2.840.113549.1.5.12"),
    "Argon2id": dict(family="Argon2", primitive="kdf", qs="safe", qsl=2, cbits=128, oid="1.3.6.1.4.1.19562.1.2.3"),
    "Argon2i": dict(family="Argon2", primitive="kdf", qs="safe", qsl=2, cbits=128, oid="1.3.6.1.4.1.19562.1.2.2"),
    "scrypt": dict(family="scrypt", primitive="kdf", qs="safe", qsl=2, cbits=128, oid="1.3.6.1.4.1.11591.4.11"),
    "bcrypt": dict(family="bcrypt", primitive="kdf", qs="safe", qsl=1, cbits=128, oid=""),
    "RIPEMD-160": dict(family="RIPEMD", primitive="hash", qs="weakened", qsl=0, cbits=80, oid="1.3.36.3.2.1"),
    "Whirlpool": dict(family="Whirlpool", primitive="hash", qs="safe", qsl=4, cbits=256, oid="1.0.10118.3.0.55"),
    "CRC32C": dict(family="CRC", primitive="other", qs="broken", qsl=0, cbits=0, oid=""),
    "AES-ECB": dict(family="AES", primitive="block-cipher", qs="broken", qsl=1, cbits=128, oid="2.16.840.1.101.3.4.1.1"),
    "ChaCha20-Poly1305": dict(family="ChaCha20", primitive="ae", qs="safe", qsl=5, cbits=256, oid="1.2.840.113549.1.9.16.3.18"),
    "3DES": dict(family="DES", primitive="block-cipher", qs="broken", qsl=0, cbits=112, oid="1.2.840.113549.3.7"),
    "DES": dict(family="DES", primitive="block-cipher", qs="broken", qsl=0, cbits=56, oid="1.3.14.3.2.7"),
    "RC4": dict(family="RC4", primitive="stream-cipher", qs="broken", qsl=0, cbits=0, oid="1.2.840.113549.3.4"),
    "Blowfish": dict(family="Blowfish", primitive="block-cipher", qs="broken", qsl=0, cbits=64, oid="1.3.6.1.4.1.3029.1.2"),
    # --- Hash / MAC ---
    "MD5": dict(family="MD5", primitive="hash", qs="broken", qsl=0, cbits=0, oid="1.2.840.113549.2.5"),
    "SHA-1": dict(family="SHA-1", primitive="hash", qs="broken", qsl=0, cbits=63, oid="1.3.14.3.2.26"),
    "SHA-256": dict(family="SHA-2", primitive="hash", qs="weakened", qsl=2, cbits=128, oid="2.16.840.1.101.3.4.2.1"),
    "SHA-384": dict(family="SHA-2", primitive="hash", qs="safe", qsl=4, cbits=192, oid="2.16.840.1.101.3.4.2.2"),
    "SHA-512": dict(family="SHA-2", primitive="hash", qs="safe", qsl=5, cbits=256, oid="2.16.840.1.101.3.4.2.3"),
    "SHA3-256": dict(family="SHA-3", primitive="hash", qs="weakened", qsl=2, cbits=128, oid="2.16.840.1.101.3.4.2.8"),
    "SHA3-512": dict(family="SHA-3", primitive="hash", qs="safe", qsl=5, cbits=256, oid="2.16.840.1.101.3.4.2.10"),
    "HMAC-SHA256": dict(family="HMAC", primitive="mac", qs="safe", qsl=2, cbits=256, oid="1.2.840.113549.2.9"),
    # --- Post-quantum (safe) ---
    "ML-KEM-512": dict(family="ML-KEM", primitive="kem", qs="safe", qsl=1, cbits=128, oid="2.16.840.1.101.3.4.4.1"),
    "ML-KEM-768": dict(family="ML-KEM", primitive="kem", qs="safe", qsl=3, cbits=192, oid="2.16.840.1.101.3.4.4.2"),
    "ML-KEM-1024": dict(family="ML-KEM", primitive="kem", qs="safe", qsl=5, cbits=256, oid="2.16.840.1.101.3.4.4.3"),
    "ML-KEM": dict(family="ML-KEM", primitive="kem", qs="safe", qsl=3, cbits=192, oid="2.16.840.1.101.3.4.4"),
    "Kyber (pre-standard)": dict(family="ML-KEM", primitive="kem", qs="unknown", qsl=3, cbits=192, oid=""),
    "ML-DSA-44": dict(family="ML-DSA", primitive="signature", qs="safe", qsl=2, cbits=128, oid="2.16.840.1.101.3.4.3.17"),
    "ML-DSA-65": dict(family="ML-DSA", primitive="signature", qs="safe", qsl=3, cbits=192, oid="2.16.840.1.101.3.4.3.18"),
    "ML-DSA-87": dict(family="ML-DSA", primitive="signature", qs="safe", qsl=5, cbits=256, oid="2.16.840.1.101.3.4.3.19"),
    "ML-DSA": dict(family="ML-DSA", primitive="signature", qs="safe", qsl=3, cbits=192, oid="2.16.840.1.101.3.4.3"),
    "Dilithium (pre-standard)": dict(family="ML-DSA", primitive="signature", qs="unknown", qsl=3, cbits=192, oid=""),
    "SLH-DSA": dict(family="SLH-DSA", primitive="signature", qs="safe", qsl=1, cbits=128, oid="2.16.840.1.101.3.4.3.20"),
    "FN-DSA": dict(family="FN-DSA", primitive="signature", qs="safe", qsl=1, cbits=128, oid=""),
    "LMS": dict(family="LMS", primitive="signature", qs="safe", qsl=5, cbits=256, oid="1.2.840.113549.1.9.16.3.17"),
    "XMSS": dict(family="XMSS", primitive="signature", qs="safe", qsl=5, cbits=256, oid="1.3.6.1.5.5.7.6.34"),
    "X25519MLKEM768": dict(family="Hybrid-KEM", primitive="kem", qs="safe", qsl=3, cbits=128, oid=""),
    "SecP256r1MLKEM768": dict(family="Hybrid-KEM", primitive="kem", qs="safe", qsl=3, cbits=128, oid=""),
    "SecP384r1MLKEM1024": dict(family="Hybrid-KEM", primitive="kem", qs="safe", qsl=5, cbits=192, oid=""),
    "mlkem768x25519-sha256": dict(family="Hybrid-KEM", primitive="kem", qs="safe", qsl=3, cbits=128, oid=""),
    "sntrup761x25519-sha512": dict(family="Hybrid-KEM", primitive="kem", qs="safe", qsl=3, cbits=128, oid=""),
    "mlkem768nistp256-sha256": dict(family="Hybrid-KEM", primitive="kem", qs="safe", qsl=3, cbits=128, oid=""),
    "mlkem1024nistp384-sha384": dict(family="Hybrid-KEM", primitive="kem", qs="safe", qsl=5, cbits=192, oid=""),
    # --- Protocol versions (treated as algorithms for classification) ---
    "SSLv3": dict(family="TLS", primitive="other", qs="broken", qsl=0, cbits=0, oid=""),
    "TLSv1.0": dict(family="TLS", primitive="other", qs="broken", qsl=0, cbits=0, oid=""),
    "TLSv1.1": dict(family="TLS", primitive="other", qs="broken", qsl=0, cbits=0, oid=""),
    "TLSv1.2": dict(family="TLS", primitive="other", qs="vulnerable", qsl=0, cbits=128, oid=""),
    "TLSv1.3": dict(family="TLS", primitive="other", qs="vulnerable", qsl=0, cbits=128, oid=""),
    "SSH": dict(family="SSH", primitive="other", qs="vulnerable", qsl=0, cbits=128, oid=""),
    "IPsec/IKE": dict(family="IKE", primitive="other", qs="vulnerable", qsl=0, cbits=128, oid=""),
    "WireGuard": dict(family="WireGuard", primitive="other", qs="vulnerable", qsl=0, cbits=128, oid=""),
}

# OID -> canonical name, for parsing certificates / keys
OIDS = {
    "1.2.840.113549.1.1.1": "RSA",
    "1.2.840.113549.1.1.4": "RSASSA-PKCS1v15",  # md5WithRSA
    "1.2.840.113549.1.1.5": "RSASSA-PKCS1v15",  # sha1WithRSA
    "1.2.840.113549.1.1.10": "RSASSA-PSS",
    "1.2.840.113549.1.1.11": "RSASSA-PKCS1v15",
    "1.2.840.113549.1.1.12": "RSASSA-PKCS1v15",
    "1.2.840.113549.1.1.13": "RSASSA-PKCS1v15",
    "1.2.840.10045.2.1": "EC",
    "1.2.840.10045.4.1": "ECDSA",
    "1.2.840.10045.4.3.2": "ECDSA-P256",
    "1.2.840.10045.4.3.3": "ECDSA-P384",
    "1.2.840.10045.4.3.4": "ECDSA-P521",
    "1.3.101.110": "X25519", "1.3.101.111": "X448",
    "1.3.101.112": "Ed25519", "1.3.101.113": "Ed448",
    "1.2.840.10040.4.1": "DSA", "1.2.840.10040.4.3": "DSA",
    "1.2.840.113549.1.3.1": "DH", "1.2.840.10046.2.1": "DH",
    "2.16.840.1.101.3.4.3.17": "ML-DSA-44", "2.16.840.1.101.3.4.3.18": "ML-DSA-65", "2.16.840.1.101.3.4.3.19": "ML-DSA-87",
    "2.16.840.1.101.3.4.4.1": "ML-KEM-512", "2.16.840.1.101.3.4.4.2": "ML-KEM-768", "2.16.840.1.101.3.4.4.3": "ML-KEM-1024",
}
# SLH-DSA has 12 parameter-set OIDs: 2.16.840.1.101.3.4.3.20 .. .31
for _i in range(20, 32):
    OIDS[f"2.16.840.1.101.3.4.3.{_i}"] = "SLH-DSA"

# signature-algorithm OIDs whose hash is classically broken
WEAK_SIG_HASH_OIDS = {"1.2.840.113549.1.1.4": "MD5", "1.2.840.113549.1.1.5": "SHA-1", "1.2.840.10045.4.1": "SHA-1"}

CURVE_OIDS = {
    "1.2.840.10045.3.1.7": "secp256r1", "1.3.132.0.34": "secp384r1",
    "1.3.132.0.35": "secp521r1", "1.3.132.0.10": "secp256k1",
}
CURVE_TO_SUFFIX = {"secp256r1": "P256", "prime256v1": "P256", "P-256": "P256", "secp384r1": "P384", "P-384": "P384",
                   "secp521r1": "P521", "P-521": "P521", "secp256k1": "secp256k1"}


def rsa_name(bits):
    if not bits:
        return "RSA"
    if bits < 2048:
        return "RSA-1024"
    return {2048: "RSA-2048", 3072: "RSA-3072"}.get(bits, "RSA-4096" if bits >= 4096 else "RSA-2048")


def classify(name):
    """Return the ALGORITHMS entry (with name) or an 'unknown' stub."""
    a = ALGORITHMS.get(name)
    if a is None:
        return dict(name=name, family=name, primitive="unknown", qs="unknown", qsl=0, cbits=0, oid="")
    return dict(a, name=name)


# function class drives HNDL exposure: confidentiality (key establishment / encryption) is harvestable today,
# authentication (signatures) only matters once a CRQC exists, except long-lived trust anchors and signed artefacts.
CONFIDENTIALITY_PRIMITIVES = {"pke", "key-agree", "kem", "ae", "block-cipher", "stream-cipher"}


def replacement(alg, profile_strength="default"):
    """Target algorithm text for a vulnerable/weak asset.
    profile_strength: default (NIST/EU/UK) | asd (ASD ISM: 1024/87 params, hybrid tolerated) | cnsa (CNSA 2.0: pure ML-KEM-1024)."""
    st = profile_strength
    fam, prim, name = alg.get("family"), alg.get("primitive"), alg.get("name")
    kem = {"cnsa": "pure ML-KEM-1024 (hybrid SecP384r1MLKEM1024 only as an interim step; not CNSA-compliant)",
           "asd": "SecP384r1MLKEM1024 hybrid or ML-KEM-1024 (ASD: ML-KEM-768 not approved beyond 2030)",
           "default": "hybrid X25519MLKEM768 (ML-KEM-768 + X25519)"}[st]
    sig = {"cnsa": "ML-DSA-87 (LMS/XMSS single-tree for software/firmware signing)",
           "asd": "ML-DSA-87 (ASD: ML-DSA-65 not approved beyond 2030)",
           "default": "ML-DSA-65 (composite ML-DSA+ECDSA per RFC 10073 while verifiers are mixed; LMS/XMSS or SLH-DSA for long-lived firmware/code signing)"}[st]
    if fam == "TLS":
        return "TLS 1.3 only, key exchange " + kem
    if fam == "SSH":
        return ("KexAlgorithms mlkem1024nistp384-sha384 (RFC 10042)" if st != "default" else
                "KexAlgorithms mlkem768x25519-sha256 (OpenSSH 10.0 default; RFC 10042), fallback sntrup761x25519-sha512") + \
               "; host keys -> ML-DSA composite when OpenSSH support is GA"
    if fam == "IKE":
        return "IKEv2 with RFC 9370 additional key exchange using " + ("ML-KEM-1024" if st != "default" else "ML-KEM-768")
    if fam == "WireGuard":
        return "Add a PQ-derived pre-shared key rotated per peer (e.g. Rosenpass) until PQ WireGuard exists"
    if fam == "Hybrid-KEM" or fam == "ML-KEM":
        return kem if alg.get("qsl", 0) < 5 and st != "default" else "no change needed"
    if fam == "ML-DSA":
        return sig if alg.get("qsl", 0) < 5 and st != "default" else "no change needed"
    if prim in ("key-agree", "kem") or fam in ("ECDH", "XDH", "FFDH"):
        return kem
    if fam == "RSA" and prim == "pke":
        return "ML-KEM for encryption/key transport (" + kem + "); ML-DSA where the key also signs"
    if prim == "signature" or fam in ("ECDSA", "EdDSA", "DSA", "EC", "RSA"):
        return sig
    if fam in ("DES", "RC4", "Blowfish") or name == "AES-ECB":
        return "AES-256-GCM (or ChaCha20-Poly1305) now: classically broken"
    if prim == "kdf":
        return ("PBKDF2-HMAC-SHA-512 (CNSA/FIPS-approved KDF; Argon2/scrypt/bcrypt are not)" if st == "cnsa" else
                "no change for quantum (symmetric KDF); use PBKDF2-HMAC-SHA-2 where FIPS 140-3 approval is required")
    if fam in ("Serpent", "Twofish", "Camellia", "SM4"):
        return "AES-256 (only AES is FIPS/CNSA-approved; 256-bit keys are quantum-resistant)" if st != "default" else \
               "no quantum change needed at 256-bit keys; prefer AES-256 for FIPS/approval"
    if fam == "CRC":
        return "keyed MAC (HMAC-SHA-384 / AES-GCM authenticated encryption): a CRC gives no tamper protection"
    if fam in ("RIPEMD", "Whirlpool"):
        return "SHA-384/SHA-512" if st != "default" else "SHA-256 or stronger (SHA-384 for CNSA)"
    if fam == "AES" and alg.get("cbits") == 256:
        return "no change needed (AES-256 meets every regime's floor)"
    if fam == "AES":
        return "AES-256-GCM" if st != "default" else "AES-128 acceptable; AES-256 preferred for long-lived data"
    if fam in ("MD5", "SHA-1"):
        return "SHA-256 minimum now" + ("; SHA-384/512 for CNSA/ASD scope" if st != "default" else "")
    if fam in ("SHA-2", "SHA-3"):
        return "SHA-384/512" if st != "default" and alg.get("qsl", 0) < 4 else "no change needed"
    return "review manually"


if __name__ == "__main__":
    assert replacement(classify("AES-256-XTS"), "cnsa").startswith("no change")
    assert classify("Argon2id")["primitive"] == "kdf"
    # self-check
    assert classify("RSA-2048")["qs"] == "vulnerable"
    assert classify("ML-KEM-768")["qsl"] == 3
    assert rsa_name(1024) == "RSA-1024" and rsa_name(3072) == "RSA-3072" and rsa_name(8192) == "RSA-4096"
    assert "X25519MLKEM768" in replacement(classify("ECDH-P256"))
    assert "ML-DSA-87" in replacement(classify("ECDSA-P256"), "cnsa")
    assert "pure ML-KEM-1024" in replacement(classify("X25519MLKEM768"), "cnsa")
    assert replacement(classify("X25519MLKEM768")) == "no change needed"
    assert OIDS["2.16.840.1.101.3.4.3.25"] == "SLH-DSA"
    print("cryptodb ok")

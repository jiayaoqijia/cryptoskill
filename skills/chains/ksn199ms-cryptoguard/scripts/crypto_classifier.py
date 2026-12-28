#!/usr/bin/env python3
"""Authoritative NIST-aligned cryptographic & post-quantum classification engine.

Separates algorithm identity, standardization status, classical strength bits,
NIST PQC security category (1-5 where applicable), and implementation misuse.
Never conflates PQC security categories with classical key sizes and marks
unknown/unrecognized algorithms for manual review rather than guessing levels.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class CryptoClassification:
    algorithm: str
    family: str
    primitive_type: str
    status: str  # recommended | legacy | deprecated | broken | misconfigured_mode | experimental | manual_review
    classical_security_bits: int | None
    nist_quantum_category: int | None  # 1..5 strictly for PQC NIST categories; None otherwise
    quantum_vulnerable: bool | None    # True (Shor), False (PQC/symmetric-resilient), None (unknown)
    quantum_exposure: str              # none | low_symmetric_halving | high_hndl | medium_signature_migration | unknown
    standard_reference: str
    rationale: str
    remediation_guidance: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_OID_ALIASES: dict[str, str] = {
    # PKCS#1 RSA signatures & RSA encryption
    "1.2.840.113549.1.1.1": "RSA",
    "1.2.840.113549.1.1.2": "MD2withRSA",
    "1.2.840.113549.1.1.4": "MD5withRSA",
    "1.2.840.113549.1.1.5": "SHA1withRSA",
    "1.2.840.113549.1.1.10": "RSASSA-PSS",
    "1.2.840.113549.1.1.11": "sha256WithRSAEncryption",
    "1.2.840.113549.1.1.12": "sha384WithRSAEncryption",
    "1.2.840.113549.1.1.13": "sha512WithRSAEncryption",
    "1.2.840.113549.1.1.14": "sha224WithRSAEncryption",
    "1.2.840.113549.1.1.15": "sha512-224WithRSAEncryption",
    "1.2.840.113549.1.1.16": "sha512-256WithRSAEncryption",
    # X9.62 ECDSA signatures & EC key
    "1.2.840.10045.2.1": "EC",
    "1.2.840.10045.4.1": "ecdsa-with-SHA1",
    "1.2.840.10045.4.3.1": "ecdsa-with-SHA224",
    "1.2.840.10045.4.3.2": "ecdsa-with-SHA256",
    "1.2.840.10045.4.3.3": "ecdsa-with-SHA384",
    "1.2.840.10045.4.3.4": "ecdsa-with-SHA512",
    # X9.57 / NIST DSA signatures
    "1.2.840.10040.4.1": "DSA",
    "1.2.840.10040.4.3": "dsa-with-SHA1",
    "2.16.840.1.101.3.4.3.1": "dsa_with_SHA224",
    "2.16.840.1.101.3.4.3.2": "dsa_with_SHA256",
    # EdDSA / X25519 / X448 (RFC 8410)
    "1.3.101.110": "X25519",
    "1.3.101.111": "X448",
    "1.3.101.112": "Ed25519",
    "1.3.101.113": "Ed448",
    # NIST Hash / AES / 3DES OIDs
    "1.2.840.113549.2.5": "MD5",
    "1.3.14.3.2.26": "SHA-1",
    "2.16.840.1.101.3.4.2.1": "SHA-256",
    "2.16.840.1.101.3.4.2.2": "SHA-384",
    "2.16.840.1.101.3.4.2.3": "SHA-512",
    "2.16.840.1.101.3.4.2.4": "SHA-224",
    "1.2.840.113549.3.7": "DES-EDE3-CBC",
    # NIST PQC CSOR OIDs (FIPS 203 / 204 / 205)
    "2.16.840.1.101.3.4.3.17": "ML-DSA-44",
    "2.16.840.1.101.3.4.3.18": "ML-DSA-65",
    "2.16.840.1.101.3.4.3.19": "ML-DSA-87",
    "2.16.840.1.101.3.4.4.1": "ML-KEM-512",
    "2.16.840.1.101.3.4.4.2": "ML-KEM-768",
    "2.16.840.1.101.3.4.4.3": "ML-KEM-1024",
}

_COMPOSITE_SIG_RE = re.compile(
    r"(?i)^(?:"
    r"(?:MD[245]|SHA-?(?:1|224|256|384|512(?:/224|/256)?)|SHA3-?(?:224|256|384|512))[_-]?(?:WITH|AND)[_-]?(?:RSA(?:ENCRYPTION)?(?:[/._-]?PSS|[/._-]?MGF1)?|ECDSA|DSA)"
    r"|(?:RSA(?:SSA)?|ECDSA|DSA)[_-]?(?:WITH[_-]?|/|[_-])(?:MD[245]|SHA-?(?:1|224|256|384|512(?:/224|/256)?)|SHA3-?(?:224|256|384|512)|PSS)"
    r"|RSASSA-PSS"
    r")$"
)


def classify_algorithm(
    algorithm: str,
    *,
    key_size_bits: int | None = None,
    mode: str | None = None,
    purpose: str | None = None,
) -> CryptoClassification:
    """Classify a cryptographic algorithm using authoritative NIST and IETF baselines."""
    raw = (algorithm or "").strip()
    mapped = _OID_ALIASES.get(raw.lstrip("oid:").strip(), raw)
    upper = mapped.upper()
    mode_upper = (mode or "").strip().upper()
    purpose_lower = (purpose or "").strip().lower()

    # 1. Standardized Post-Quantum KEMs (NIST FIPS 203) and PQ/T Hybrids (IETF RFC 9954 / RFC 10024)
    if "ML-KEM" in upper or "MLKEM" in upper:
        if "X25519MLKEM768" in upper or "SECP256R1MLKEM768" in upper or "768" in upper:
            is_hybrid = "X25519" in upper or "SECP256R1" in upper
            return CryptoClassification(
                algorithm=raw,
                family="ML-KEM",
                primitive_type="hybrid-kem" if is_hybrid else "kem",
                status="recommended",
                classical_security_bits=128 if is_hybrid else None,
                nist_quantum_category=3,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="NIST FIPS 203 (Aug 2024)" + (" + IETF RFC 10024 (Aug 2026)" if is_hybrid else ""),
                rationale="ML-KEM-768 is a finalized NIST Category 3 post-quantum key-encapsulation mechanism resistant to Shor's algorithm.",
                remediation_guidance="No quantum replacement needed; verify SP 800-227 key-reuse rules, HKDF combiner usage, and certificate/signature migration separately.",
            )
        if "1024" in upper:
            is_hybrid = "SECP384R1" in upper
            return CryptoClassification(
                algorithm=raw,
                family="ML-KEM",
                primitive_type="hybrid-kem" if is_hybrid else "kem",
                status="recommended",
                classical_security_bits=192 if is_hybrid else None,
                nist_quantum_category=5,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="NIST FIPS 203 (Aug 2024)" + (" + IETF RFC 10024 (Aug 2026)" if is_hybrid else ""),
                rationale="ML-KEM-1024 is a finalized NIST Category 5 post-quantum KEM.",
                remediation_guidance="No quantum replacement needed; validate SP 800-227 decapsulation handling.",
            )
        if "512" in upper:
            return CryptoClassification(
                algorithm=raw,
                family="ML-KEM",
                primitive_type="kem",
                status="recommended",
                classical_security_bits=None,
                nist_quantum_category=1,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="NIST FIPS 203 (Aug 2024)",
                rationale="ML-KEM-512 is a finalized NIST Category 1 post-quantum KEM (ML-KEM-768 is generally preferred for higher security margin).",
                remediation_guidance="Consider ML-KEM-768 where performance and packet budgets permit.",
            )
        return CryptoClassification(
            algorithm=raw,
            family="ML-KEM",
            primitive_type="kem",
            status="manual_review",
            classical_security_bits=None,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST FIPS 203 (Aug 2024)",
            rationale="ML-KEM family recognized, but exact parameter set (512/768/1024) was not specified.",
            remediation_guidance="Confirm exact FIPS 203 parameter set (prefer ML-KEM-768 or ML-KEM-1024).",
        )

    # 2. Standardized Post-Quantum Digital Signatures (NIST FIPS 204 / FIPS 205)
    if "ML-DSA" in upper or "MLDSA" in upper:
        cat = 2 if "44" in upper else 3 if "65" in upper else 5 if "87" in upper else None
        return CryptoClassification(
            algorithm=raw,
            family="ML-DSA",
            primitive_type="signature",
            status="recommended" if cat else "manual_review",
            classical_security_bits=None,
            nist_quantum_category=cat,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST FIPS 204 (Aug 2024)",
            rationale="ML-DSA is a finalized NIST post-quantum digital signature standard.",
            remediation_guidance="Verify parameter set (ML-DSA-65/87 recommended) and check FIPS 204 errata/FAQ guidance.",
        )

    if "SLH-DSA" in upper or "SLHDSA" in upper:
        cat = 1 if "128" in upper else 3 if "192" in upper else 5 if "256" in upper else None
        return CryptoClassification(
            algorithm=raw,
            family="SLH-DSA",
            primitive_type="signature",
            status="recommended" if cat else "manual_review",
            classical_security_bits=None,
            nist_quantum_category=cat,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST FIPS 205 (Aug 2024)",
            rationale="SLH-DSA is a finalized NIST stateless hash-based post-quantum signature standard.",
            remediation_guidance="Validate signature size/latency impact against target protocol budgets.",
        )

    if "KYBER" in upper or "DILITHIUM" in upper or "FN-DSA" in upper or "FALCON" in upper or "HQC" in upper:
        return CryptoClassification(
            algorithm=raw,
            family=raw.split("-")[0],
            primitive_type="pqc-draft-or-prestandard",
            status="experimental",
            classical_security_bits=None,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="Pre-standard draft / NIST progressing specification",
            rationale="Pre-standard or progressing PQC variant detected (e.g., draft Kyber/Dilithium or FN-DSA/HQC).",
            remediation_guidance="Migrate pre-standard Kyber/Dilithium drafts to finalized NIST FIPS 203 (ML-KEM) / FIPS 204 (ML-DSA); await final FIPS release before production FN-DSA/HQC deployment.",
        )

    # 2b. Compound KDF & MAC algorithms BEFORE raw hash / SHA substring checks (M3)
    if "ARGON2ID" in upper:
        return CryptoClassification(
            algorithm=raw,
            family="Argon2id",
            primitive_type="password-kdf",
            status="recommended",
            classical_security_bits=None,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="IETF RFC 9106",
            rationale="Argon2id is the primary recommended memory-hard password hashing KDF.",
            remediation_guidance="Verify memory >= 19 MiB, iterations >= 2, parallelism >= 1, and random 16-byte salts.",
        )
    if "BCRYPT" in upper:
        return CryptoClassification(
            algorithm=raw,
            family="bcrypt",
            primitive_type="password-kdf",
            status="legacy",
            classical_security_bits=None,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="OWASP Password Storage Cheat Sheet",
            rationale="bcrypt is acceptable for legacy password storage when work factor >= 10 and passwords <= 72 bytes; Argon2id is preferred.",
            remediation_guidance="Ensure cost >= 10 and consider Argon2id for new deployments.",
        )
    if "SCRYPT" in upper or "PBKDF2" in upper or "HKDF" in upper:
        is_pbkdf2 = "PBKDF2" in upper
        is_sha1_prf = is_pbkdf2 and ("SHA-1" in upper or "SHA1" in upper)
        return CryptoClassification(
            algorithm=raw,
            family="PBKDF2" if is_pbkdf2 else ("scrypt" if "SCRYPT" in upper else "HKDF"),
            primitive_type="kdf",
            status="legacy" if is_pbkdf2 else "recommended",
            classical_security_bits=None,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="RFC 8018 / NIST SP 800-132" if is_pbkdf2 else ("RFC 7914" if "SCRYPT" in upper else "RFC 5869"),
            rationale=(
                "PBKDF2 using HMAC-SHA1 is permitted for legacy compatibility under NIST SP 800-132 because PRF collision resistance is not required, though SHA-256 or Argon2id is preferred."
                if is_sha1_prf
                else "Standardized KDF; security depends on parameter tuning (iterations/memory) and salt/IKM entropy."
            ),
            remediation_guidance="Verify high iteration count (>= 600k for PBKDF2-HMAC-SHA256) or migrate password hashing to Argon2id.",
        )
    if "HMAC" in upper:
        is_md5_mac = "MD5" in upper
        is_sha1_mac = "SHA-1" in upper or "SHA1" in upper
        if is_md5_mac or is_sha1_mac:
            mac_bits = 64 if is_md5_mac else 80
            return CryptoClassification(
                algorithm=raw,
                family="HMAC",
                primitive_type="mac",
                status="deprecated" if is_md5_mac else "legacy",
                classical_security_bits=mac_bits,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="RFC 6151 / NIST SP 800-131A Rev. 2",
                rationale="HMAC-MD5/HMAC-SHA1 retain stronger PRF security than raw MD5/SHA-1 hashes, though NIST SP 800-131A deprecates legacy HMAC-MD5 and prefers HMAC-SHA256+.",
                remediation_guidance="Migrate legacy HMAC-MD5/SHA-1 MACs to HMAC-SHA256 or AES-GCM AEAD.",
            )
        bits = 256 if "512" in upper else (192 if "384" in upper else 128)
        return CryptoClassification(
            algorithm=raw,
            family="HMAC",
            primitive_type="mac",
            status="recommended",
            classical_security_bits=bits,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST FIPS 198-1 / RFC 2104",
            rationale="Standardized keyed-hash message authentication code (HMAC) using SHA-2/SHA-3 family.",
            remediation_guidance="Ensure keys >= 128/256 bits from a CSPRNG/KDF and use constant-time MAC verification.",
        )

    # 2c. Composite Digital Signatures (e.g. SHA256withRSA, sha256WithRSAEncryption, SHA256withECDSA, MD5withRSA, SHA1withRSA, OIDs)
    # MUST run BEFORE legacy/modern hash checks so signatures are never misclassified as hashes (Finding 2).
    is_composite_sig = bool(_COMPOSITE_SIG_RE.match(mapped)) or (
        ("WITHRSA" in upper or "WITHECDSA" in upper or "WITHDSA" in upper or "RSAENCRYPTION" in upper)
        and "PBKDF2" not in upper
    )
    if is_composite_sig:
        is_ecdsa_sig = "ECDSA" in upper
        is_dsa_sig = (not is_ecdsa_sig) and bool(re.search(r"DSA", upper))
        sig_family = "ECC" if is_ecdsa_sig else ("DSA" if is_dsa_sig else "RSA")
        weak_hash = (
            "MD2"
            if "MD2" in upper
            else ("MD4" if "MD4" in upper else ("MD5" if "MD5" in upper else ("SHA-1" if ("SHA1" in upper or "SHA-1" in upper) else None)))
        )
        if weak_hash is not None:
            sig_status = "broken"
            sig_std = "NIST SP 800-131A Rev. 2 (MD5/SHA-1 signatures disallowed) / NIST IR 8547"
            sig_rationale = (
                f"{raw} is a {sig_family} composite digital signature scheme using {weak_hash}; "
                f"{weak_hash} signature collision resistance is broken/disallowed, and {sig_family} is also vulnerable to Shor's algorithm."
            )
            c_bits = 0 if weak_hash in ("MD2", "MD4", "MD5") else 80
        elif is_dsa_sig:
            sig_status = "deprecated"
            sig_std = "NIST FIPS 186-5 (DSA disallowed for new signatures) / NIST IR 8547"
            sig_rationale = (
                f"{raw} is a finite-field DSA composite digital signature scheme (deprecated by FIPS 186-5) "
                "and is vulnerable to Shor's algorithm on a CRQC."
            )
            c_bits = 112 if key_size_bits == 2048 else (128 if key_size_bits and key_size_bits >= 3072 else None)
        elif is_ecdsa_sig:
            sig_status = "legacy"
            sig_std = "NIST FIPS 186-5 / NIST IR 8547"
            sig_rationale = (
                f"{raw} is an ECDSA composite digital signature scheme (paired with SHA-2 digest); "
                "classically strong with >=256-bit curves, but ECDSA is vulnerable to Shor's algorithm."
            )
            c_bits = 192 if ("384" in upper or key_size_bits == 384) else (256 if ("512" in upper or "521" in upper or key_size_bits == 521) else 128)
        else:
            sig_status = "legacy"
            sig_std = "NIST FIPS 186-5 / RFC 8017 / NIST IR 8547"
            sig_rationale = (
                f"{raw} is an RSA composite digital signature scheme (paired with SHA-2 digest); "
                "requires >=2048-bit modulus classically and is vulnerable to Shor's algorithm."
            )
            c_bits = 112 if key_size_bits == 2048 else (128 if key_size_bits and key_size_bits >= 3072 else None)
        return CryptoClassification(
            algorithm=raw,
            family=sig_family,
            primitive_type="signature",
            status=sig_status,
            classical_security_bits=c_bits,
            nist_quantum_category=None,
            quantum_vulnerable=True,
            quantum_exposure="medium_signature_migration",
            standard_reference=sig_std,
            rationale=sig_rationale,
            remediation_guidance=(
                f"Avoid {weak_hash} in signatures immediately and migrate to SHA-256/384 with ECDSA/Ed25519 while planning FIPS 204 (ML-DSA) transition."
                if weak_hash
                else "Verify key size (>=2048-bit RSA or P-256+ ECDSA; avoid DSA) and plan NIST FIPS 204 (ML-DSA) / FIPS 205 (SLH-DSA) migration."
            ),
        )

    # 3. Legacy / Broken Symmetric Ciphers and Hashes
    if any(tok in upper for tok in ("3DES", "3-DES", "DES3", "DES-3", "DESEDE", "DES-EDE3", "DES_EDE3", "TRIPLEDES", "TRIPLE-DES", "TRIPLE_DES", "EDE3", "TDEA")):
        return CryptoClassification(
            algorithm=raw,
            family="3DES",
            primitive_type="symmetric-cipher",
            status="deprecated",
            classical_security_bits=112,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST SP 800-131A Rev. 2/3 (3DES disallowed after 2023)",
            rationale="3DES has a 64-bit block size vulnerable to Sweet32 collision attacks and is disallowed.",
            remediation_guidance="Replace 3DES with AES-256-GCM or ChaCha20-Poly1305.",
        )
    if re.search(r"(?<![A-Z0-9])DES(?![A-Z0-9])", upper) or upper.startswith("DES-") or "EVP_DES" in upper:
        return CryptoClassification(
            algorithm=raw,
            family="DES",
            primitive_type="symmetric-cipher",
            status="broken",
            classical_security_bits=56,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST SP 800-131A (Withdrawn)",
            rationale="DES uses a 56-bit key trivially broken by modern brute-force attacks.",
            remediation_guidance="Replace immediately with AES-256-GCM or ChaCha20-Poly1305.",
        )
    if "RC4" in upper or "RC2" in upper or "BLOWFISH" in upper:
        return CryptoClassification(
            algorithm=raw,
            family=raw.split("-")[0],
            primitive_type="symmetric-cipher",
            status="broken",
            classical_security_bits=0,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="IETF RFC 7465 (RC4 prohibited)",
            rationale="Legacy cipher has severe keystream biases or 64-bit block weaknesses.",
            remediation_guidance="Replace immediately with AES-256-GCM or ChaCha20-Poly1305.",
        )
    if "MD5" in upper:
        return CryptoClassification(
            algorithm=raw,
            family="MD5",
            primitive_type="hash",
            status="broken",
            classical_security_bits=0,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="IETF RFC 6151 / NIST SP 800-131A",
            rationale="MD5 collision and chosen-prefix collision resistance are completely broken.",
            remediation_guidance="Use SHA-256/SHA-384 for integrity, HMAC-SHA256 for MACs, or Argon2id for passwords (benign non-security ETags are low risk).",
        )
    if "SHA-1" in upper or "SHA1" in upper:
        return CryptoClassification(
            algorithm=raw,
            family="SHA-1",
            primitive_type="hash",
            status="deprecated",
            classical_security_bits=80,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST FIPS 180-4 / SP 800-131A Rev. 2/3",
            rationale="SHA-1 collision resistance is broken; disallowed for digital signatures and certificates (legacy HMAC/KDF requires contextual prioritization).",
            remediation_guidance="Migrate signatures/integrity checks to SHA-256, SHA-384, or SHA3-256.",
        )

    # 4. AES & ChaCha20 Family (Separate algorithm family from operational mode!)
    if "CHACHA20" in upper:
        has_poly = "POLY1305" in upper or "CHACHAPOLY" in upper or mode_upper in ("POLY1305", "AEAD")
        if has_poly:
            return CryptoClassification(
                algorithm=raw,
                family="ChaCha20-Poly1305",
                primitive_type="aead",
                status="recommended",
                classical_security_bits=256,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="IETF RFC 8439 / RFC 8446",
                rationale="ChaCha20-Poly1305 is a modern 256-bit constant-time AEAD cipher; safe provided nonces never repeat.",
                remediation_guidance="Verify unique 96-bit (or 192-bit XChaCha20) CSPRNG/counter nonces per message.",
            )
        return CryptoClassification(
            algorithm=raw,
            family="ChaCha20",
            primitive_type="stream-cipher",
            status="legacy",
            classical_security_bits=256,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="IETF RFC 8439 §2.4 (unauthenticated stream cipher)",
            rationale="Plain ChaCha20 is an unauthenticated stream cipher without Poly1305 MAC protection; do not assume AEAD integrity unless Poly1305 or HMAC is paired externally.",
            remediation_guidance="Use ChaCha20-Poly1305 AEAD (or AES-256-GCM) with unique 96-bit nonces.",
        )

    if "AES" in upper:
        eff_mode = mode_upper
        if not eff_mode:
            for candidate in ("GCM-SIV", "GCM", "CCM", "ECB", "CBC", "CTR", "XTS", "OFB", "CFB"):
                if candidate in upper:
                    eff_mode = candidate
                    break
        eff_bits = key_size_bits
        if eff_bits is None:
            for b in (128, 192, 256):
                if str(b) in upper:
                    eff_bits = b
                    break

        if eff_bits is not None and eff_bits < 128:
            return CryptoClassification(
                algorithm=raw,
                family="AES",
                primitive_type="symmetric-cipher",
                status="broken",
                classical_security_bits=eff_bits,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="NIST FIPS 197",
                rationale=f"AES key size ({eff_bits} bits) is below the 128-bit FIPS 197 minimum.",
                remediation_guidance="Use 256-bit (or 128-bit minimum) AES-GCM keys.",
            )
        if eff_mode == "ECB":
            return CryptoClassification(
                algorithm=raw,
                family="AES",
                primitive_type="symmetric-cipher",
                status="misconfigured_mode",
                classical_security_bits=eff_bits,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="NIST SP 800-38A / CWE-327",
                rationale="AES-ECB is deterministic and leaks plaintext patterns across blocks without authentication.",
                remediation_guidance="Replace ECB mode with AES-256-GCM or ChaCha20-Poly1305 using unique 96-bit nonces.",
            )
        if eff_mode == "CBC":
            return CryptoClassification(
                algorithm=raw,
                family="AES",
                primitive_type="symmetric-cipher",
                status="legacy",
                classical_security_bits=eff_bits,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="low_symmetric_halving" if eff_bits == 128 else "none",
                standard_reference="NIST SP 800-38A",
                rationale="AES-CBC lacks built-in authentication and is vulnerable to padding-oracle attacks unless paired with Encrypt-then-MAC and fresh random IVs.",
                remediation_guidance="Prefer AES-256-GCM or ChaCha20-Poly1305; if CBC is mandated for legacy compatibility, require HMAC-SHA256 Encrypt-then-MAC and random CSPRNG IVs.",
            )
        if eff_mode in ("CTR", "OFB", "CFB"):
            return CryptoClassification(
                algorithm=raw,
                family="AES",
                primitive_type="symmetric-cipher",
                status="legacy",
                classical_security_bits=eff_bits,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="low_symmetric_halving" if eff_bits == 128 else "none",
                standard_reference="NIST SP 800-38A (unauthenticated stream modes)",
                rationale=f"AES-{eff_mode} provides confidentiality only without integrity protection; nonce/IV reuse completely compromises plaintext confidentiality.",
                remediation_guidance="Use AES-256-GCM or ChaCha20-Poly1305 for authenticated encryption.",
            )
        if eff_mode == "XTS":
            is_storage = any(k in purpose_lower for k in ("disk", "storage", "block", "volume"))
            return CryptoClassification(
                algorithm=raw,
                family="AES",
                primitive_type="symmetric-cipher",
                status="recommended" if is_storage else "manual_review",
                classical_security_bits=eff_bits,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="none",
                standard_reference="NIST SP 800-38E (IEEE P1619 block-storage only)",
                rationale="AES-XTS is standardized exclusively for fixed-sector storage encryption and provides no authentication tag for messaging or files.",
                remediation_guidance="Confirm XTS is restricted to sector-level disk encryption; use AES-256-GCM for application data/transit.",
            )
        if eff_mode in ("GCM", "GCM-SIV", "CCM"):
            return CryptoClassification(
                algorithm=raw,
                family="AES",
                primitive_type="aead",
                status="recommended",
                classical_security_bits=eff_bits or 128,
                nist_quantum_category=None,
                quantum_vulnerable=False,
                quantum_exposure="low_symmetric_halving" if eff_bits == 128 else "none",
                standard_reference="NIST FIPS 197 + SP 800-38D",
                rationale="AES-GCM/CCM is a standardized AEAD cipher; 256-bit keys provide stronger long-term margin against Grover's algorithm.",
                remediation_guidance="Ensure unique 96-bit nonces per key (SP 800-38D §8.3) and consider AES-256 for long-lived confidentiality.",
            )
        return CryptoClassification(
            algorithm=raw,
            family="AES",
            primitive_type="symmetric-cipher",
            status="manual_review",
            classical_security_bits=eff_bits,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="low_symmetric_halving" if eff_bits == 128 else "none",
            standard_reference="NIST FIPS 197",
            rationale="AES algorithm detected without an explicit AEAD mode; verify whether implicit default (e.g., SunJCE ECB) applies.",
            remediation_guidance="Specify AES/GCM/NoPadding (or AES-256-GCM) explicitly.",
        )

    # 5. Modern Hashes (check truncated SHA-512/224 & SHA-512/256 BEFORE generic 256/512!) (M3)
    if any(h in upper for h in ("SHA-512/224", "SHA512/224", "SHA-512/256", "SHA512/256", "SHA-224", "SHA224", "SHA3-224", "SHA-256", "SHA256", "SHA-384", "SHA384", "SHA-512", "SHA512", "SHA3-", "SHA-3")):
        if "512/224" in upper or "224" in upper:
            bits = 112
        elif "512/256" in upper or "256" in upper:
            bits = 128
        elif "384" in upper:
            bits = 192
        elif "512" in upper:
            bits = 256
        else:
            bits = 128
        return CryptoClassification(
            algorithm=raw,
            family="SHA-2/SHA-3",
            primitive_type="hash",
            status="recommended",
            classical_security_bits=bits,
            nist_quantum_category=None,
            quantum_vulnerable=False,
            quantum_exposure="none",
            standard_reference="NIST FIPS 180-4 / FIPS 202",
            rationale="Standardized collision-resistant cryptographic hash function (not suitable raw for password storage; 224-bit digests target 112-bit security).",
            remediation_guidance="Use Argon2id for passwords or HMAC/HKDF when keying material is involved; prefer SHA-256/384 for new systems.",
        )

    # 6. Classical Asymmetric Cryptography (Shor-vulnerable)
    if "RSA" in upper:
        bits = key_size_bits
        if bits is None:
            m = re.search(r"(1024|2048|3072|4096|512|768)", upper)
            bits = int(m.group(1)) if m else None
        is_kex = any(k in purpose_lower for k in ("key-exchange", "key-encapsulation", "encrypt")) or "RSA_WITH" in upper or "OAEP" in upper
        if bits is not None and bits < 2048:
            return CryptoClassification(
                algorithm=raw,
                family="RSA",
                primitive_type="asymmetric",
                status="broken",
                classical_security_bits=80,
                nist_quantum_category=None,
                quantum_vulnerable=True,
                quantum_exposure="high_hndl" if is_kex else "medium_signature_migration",
                standard_reference="NIST SP 800-131A Rev. 2 / FIPS 186-5",
                rationale=f"RSA-{bits} is below the 2048-bit minimum and classically weak, in addition to Shor quantum vulnerability.",
                remediation_guidance="Upgrade immediately to >= 2048/3072-bit RSA or ECDSA P-256/Ed25519 while planning NIST FIPS 203/204 PQC migration.",
            )
        classical_bits = 112 if bits == 2048 else (128 if bits and bits >= 3072 else None)
        return CryptoClassification(
            algorithm=raw,
            family="RSA",
            primitive_type="asymmetric",
            status="legacy",
            classical_security_bits=classical_bits,
            nist_quantum_category=None,
            quantum_vulnerable=True,
            quantum_exposure="high_hndl" if is_kex else "medium_signature_migration",
            standard_reference="NIST FIPS 186-5 / NIST IR 8547 (post-2030 deprecation, 2035 disallowance)",
            rationale="Classical RSA relies on integer factorization, which is vulnerable to Shor's algorithm on a CRQC.",
            remediation_guidance="Verify padding (OAEP/PSS, never PKCS#1 v1.5 decryption); prioritize ML-KEM hybrid for confidentiality (HNDL) and plan ML-DSA/SLH-DSA signature migration.",
        )

    if any(k in upper for k in ("ECDSA", "ECDH", "ECDHE", "ECC", "ED25519", "ED448", "X25519", "X448", "P-256", "P-384", "P-521", "SECP256", "SECP384", "SECP192")):
        if "192" in upper or "160" in upper or (key_size_bits is not None and key_size_bits < 224):
            return CryptoClassification(
                algorithm=raw,
                family="ECC",
                primitive_type="asymmetric",
                status="broken",
                classical_security_bits=96,
                nist_quantum_category=None,
                quantum_vulnerable=True,
                quantum_exposure="high_hndl",
                standard_reference="NIST SP 800-131A Rev. 2",
                rationale="Elliptic curve below 224 bits fails current minimum classical strength requirements.",
                remediation_guidance="Migrate immediately to P-256/X25519/Ed25519 paired with PQ/T hybrid KEMs where applicable.",
            )
        cbits = (
            256
            if ("521" in upper or key_size_bits == 521)
            else (
                224
                if ("ED448" in upper or "X448" in upper or key_size_bits == 448)
                else (192 if ("384" in upper or key_size_bits == 384) else 128)
            )
        )
        is_kex = any(k in upper for k in ("ECDH", "X25519", "X448")) or "key-exchange" in purpose_lower
        return CryptoClassification(
            algorithm=raw,
            family="ECC",
            primitive_type="asymmetric",
            status="legacy",
            classical_security_bits=cbits,
            nist_quantum_category=None,
            quantum_vulnerable=True,
            quantum_exposure="high_hndl" if is_kex else "medium_signature_migration",
            standard_reference="NIST FIPS 186-5 / RFC 7748 / RFC 8032 / NIST IR 8547",
            rationale="Classically strong ECC curve, but vulnerable to Shor's algorithm on a CRQC.",
            remediation_guidance="Pair ECDHE/X25519/X448 key exchange with ML-KEM-768/1024 to mitigate HNDL; plan ML-DSA signature transition.",
        )

    if re.search(r"(?<![A-Z0-9])DSA(?![A-Z0-9])", upper):
        bits = key_size_bits
        if bits is None:
            m = re.search(r"(1024|2048|3072|4096)", upper)
            bits = int(m.group(1)) if m else None
        is_broken = bits is not None and bits < 2048
        return CryptoClassification(
            algorithm=raw,
            family="DSA",
            primitive_type="signature",
            status="broken" if is_broken else "deprecated",
            classical_security_bits=80 if is_broken else (112 if bits == 2048 else (128 if bits and bits >= 3072 else None)),
            nist_quantum_category=None,
            quantum_vulnerable=True,
            quantum_exposure="medium_signature_migration",
            standard_reference="NIST FIPS 186-5 (DSA disallowed for new signatures)",
            rationale="Finite-field DSA is deprecated/disallowed by NIST FIPS 186-5 and vulnerable to Shor's algorithm.",
            remediation_guidance="Migrate digital signatures from DSA to ECDSA P-256 / Ed25519 and plan FIPS 204 ML-DSA transition.",
        )

    if re.search(r"(?<![A-Z0-9])(?:DH|DHE)(?![A-Z0-9])", upper) or "DIFFIE-HELLMAN" in upper or "DIFFIEHELLMAN" in upper:
        bits = key_size_bits
        if bits is None:
            m = re.search(r"(1024|2048|3072|4096|512|768)", upper)
            bits = int(m.group(1)) if m else None
        is_broken = bits is not None and bits < 2048
        return CryptoClassification(
            algorithm=raw,
            family="DH",
            primitive_type="asymmetric",
            status="broken" if is_broken else "legacy",
            classical_security_bits=80 if is_broken else (112 if bits == 2048 else (128 if bits and bits >= 3072 else None)),
            nist_quantum_category=None,
            quantum_vulnerable=True,
            quantum_exposure="high_hndl",
            standard_reference="RFC 7919 / NIST SP 800-56A Rev. 3 / NIST IR 8547",
            rationale="Finite-field Diffie-Hellman (with >= 2048-bit RFC 7919 groups) is classically legacy but vulnerable to Shor's algorithm (HNDL); sub-2048-bit groups are classically broken.",
            remediation_guidance="Prefer X25519/ECDHE paired with ML-KEM-768 hybrid key exchange (RFC 10024); reject DH groups < 2048 bits.",
        )

    # 7. Unknown or custom algorithms -> Manual Review (NEVER invent levels or mark broken blindly)
    return CryptoClassification(
        algorithm=raw or "unknown",
        family="unknown",
        primitive_type="unknown",
        status="manual_review",
        classical_security_bits=None,
        nist_quantum_category=None,
        quantum_vulnerable=None,
        quantum_exposure="unknown",
        standard_reference="Unmapped / requires manual standards lookup",
        rationale="Algorithm is unfamiliar or lacks verifiable parameters; refusing to guess security level or quantum risk.",
        remediation_guidance="Verify whether this is a standard standardized primitive, proprietary cipher (avoid custom crypto), or non-cryptographic identifier.",
    )

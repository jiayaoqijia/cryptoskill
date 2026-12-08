# Post-Quantum Cryptography (PQC) Reference

## 1. Authoritative Publications & Revision Tracking

| Standard / RFC | Official Title | Status & Date | URL | Errata / Implementation Notes |
|---|---|---|---|---|
| **NIST FIPS 203** | *Module-Lattice-Based Key-Encapsulation Mechanism Standard* (`ML-KEM`) | Final, Aug 13, 2024 | https://csrc.nist.gov/pubs/fips/203/final | Check CSRC FIPS 203 errata `.xlsx` and SP 800-227 alignment for KDF/input validation checks. |
| **NIST FIPS 204** | *Module-Lattice-Based Digital Signature Standard* (`ML-DSA`) | Final, Aug 13, 2024 | https://csrc.nist.gov/pubs/fips/204/final | Check CSRC FIPS 204 errata `.xlsx` and implementation FAQs (external $\mu$ / context string APIs). |
| **NIST FIPS 205** | *Stateless Hash-Based Digital Signature Standard* (`SLH-DSA`) | Final, Aug 13, 2024 | https://csrc.nist.gov/pubs/fips/205/final | Check CSRC FIPS 205 errata `.xlsx` and implementation FAQs. |
| **NIST SP 800-227** | *Recommendations for Key-Encapsulation Mechanisms* | Official NIST Publication | https://csrc.nist.gov/pubs/sp/800/227/final | Operationalizes IND-CCA2 KEM usage, key reuse constraints, and hybrid combiners. |
| **NIST IR 8547** | *Transition to Post-Quantum Cryptography Standards* | Final Report | https://csrc.nist.gov/pubs/ir/8547/final | Sets federal/industry transition expectations: post-2030 deprecation and **2035 disallowance** of quantum-vulnerable public-key algorithms (2030/2031 accelerated targets for High Value Assets). |
| **IETF RFC 9954** | *Hybrid Key Exchange in TLS 1.3* | Informational / Framework, July 2026 | https://www.rfc-editor.org/info/rfc9954 | Defines PQ/T hybrid key-share and combiner architecture for TLS 1.3. Verify errata at RFC Editor. |
| **IETF RFC 10024** | *Post-Quantum Traditional (PQ/T) Hybrid Key Agreement Mechanisms for TLS 1.3* | Standards Track, August 2026 | https://www.rfc-editor.org/info/rfc10024 | Registers `X25519MLKEM768` (`0x11EC`, Recommended=Y), `SecP256r1MLKEM768` (`0x11EB`), `SecP384r1MLKEM1024` (`0x11ED`). |

*Access verification note: Verify latest errata spreadsheets at CSRC and RFC Editor before finalizing compliance-critical target designs.*

## 2. Threat Models: Why PQC Assessment Separates Primitives

### Harvest Now, Decrypt Later (HNDL)
Adversaries capture and store encrypted network traffic or ciphertext backups today with the intent to decrypt them once a Cryptographically Relevant Quantum Computer (CRQC) can execute Shor's algorithm.
- **Urgent exposure:** Key establishment (`RSA` key transport, `ECDH`, `X25519`, `FFDH`) protecting data whose confidentiality lifetime (`X + Y > Z`) overlaps CRQC arrival.
- **Authentication vs Confidentiality:** Digital signatures (`ECDSA`, `RSA-PSS`, `Ed25519`) **cannot** be retroactively forged against past verified handshakes! Signature migration prevents *future* impersonation, supply-chain forgery, or document forgery once a CRQC exists — critical for long-lived roots/firmware, distinct from immediate HNDL data theft.

## 3. Six-Domain Separation Model (Mandatory in PQC Assessments)

Never aggregate PQC readiness into a single binary score. Assess all six domains separately:

1. **Quantum-vulnerable key establishment:** TLS 1.3/1.2 key exchange, SSH KEX, IPsec/IKEv2, KMS envelope key wrapping, encrypted messaging. (Highest HNDL priority -> `ML-KEM` / PQ-T hybrid).
2. **Quantum-vulnerable digital signatures:** TLS certificates, JWT/OIDC signing, SAML, code/container signing, root CAs. (Prioritize long-lived roots/code signing -> `ML-DSA` / `SLH-DSA` / SP 800-208).
3. **Symmetric encryption:** AES-128 vs AES-256, ChaCha20-Poly1305. Grover's algorithm does NOT break symmetric crypto; upgrade 128-bit to **256-bit** where long-term margins are desired.
4. **Cryptographic hashing:** SHA-256/384/512 and SHA-3 remain strong; use `>= 256`-bit digests (prefer SHA-384/512 for Category 3–5 alignment).
5. **Certificate and PKI infrastructure:** CA hierarchy, HSM firmware, OCSP/CRL/ACME pipelines, MTU/packet limits with larger PQC certs.
6. **Actual PQC library & runtime support:** E.g., **OpenSSL 3.5.0+** (released April 8, 2025, native ML-KEM, ML-DSA, SLH-DSA), Go `crypto/mlkem` (Go 1.24+), BoringSSL/rustls/BouncyCastle/liboqs. Verify exact version in target environment — never assume support!

## 4. The Non-Overclaiming Rule

**Never declare an application, server, or organization "quantum safe" or "PQC compliant" simply because TLS negotiates `X25519MLKEM768`.** Hybrid TLS 1.3 protects session confidentiality on that specific link, while:
- Certificates/authentication may remain classical (`ECDSA`/`RSA`),
- Data-at-rest key wrapping or internal service-to-service hops may still use RSA-OAEP/ECDH,
- Code signing and JWTs may still rely on classical signatures, and
- Legacy TLS 1.2 fallback connections remain vulnerable to HNDL.

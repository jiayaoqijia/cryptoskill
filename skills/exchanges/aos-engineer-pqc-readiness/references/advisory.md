# The advisory: what it asks, and what a repository can answer

Source: National Security Agency, Cybersecurity Advisory "Immediate Actions to Push Toward
Post-Quantum", PP-26-4956, Version 1.0, December 2026. This file is a working digest. When the
user has the PDF, the PDF wins; quote it, not this file, for exact wording.

The advisory orders six actions "to emphasize quick wins with the broadest reach first": gain
visibility, update TLS and trust/signing dependencies, enable capabilities through updates, and
contain what cannot yet be fixed. It frames them as part of a planned effort "in line with
Executive Order 14412". It sets no dates. Do not attach deadlines to it; if the user needs
dates, they come from their own program or from the CNSA 2.0 FAQ [2], which you must read
rather than recall.

Audience: the advisory is written for National Security Systems (NSS), where CNSA 2.0 is the
approved post-quantum suite. For everyone else it is the clearest public ordering of the work,
and the CNSA parameter sets are a reference point, not a requirement. That difference is the
`--profile` switch (see classification.md).

## Contents

1. The six actions, each with what a repo shows and what it cannot
2. CNSA 2.0 algorithms (advisory Table I)
3. CNSA 1.0 algorithms (advisory Table II)
4. Resources the advisory cites

## 1. The six actions

### Action 1: Inventory where cryptography is currently used

The advisory asks to:

- Enumerate internet-facing and internal systems that use cryptography, "including TLS, IPsec,
  SSH, PKI/certificates, code signing, Wi-Fi, and identity credentials".
- Record which algorithms each system uses for key establishment, signatures, and certificates,
  "particularly checking for algorithms not approved in CNSA 2.0 or CNSA 1.0 (e.g., DSA,
  elliptic curves other than P-384 or P-521 for ECDH or ECDSA, EdDSA, deprecated Diffie-Hellman
  groups, pairing-based cryptography)".
- Flag systems with data needing long term protection that are mission critical,
  internet-facing, or widely depended on by others.
- Produce a simple list of products (make/model/patch level), owners, and where the algorithms
  are operationally used.
- Use the inventory to prioritize remediation of the flagged systems first.

| A repo shows | A repo does not show |
|---|---|
| Algorithms and parameters in code and config, library and runtime versions, base images, certificates and keys committed to it, CODEOWNERS | What is deployed (drift), certificates issued at runtime, network gear, vendor appliances, SaaS in the path, who really owns a system, how long its data must stay confidential |

Output: `inventory.json`, `inventory.csv` (findings), `components.csv` (the make/model/patch
list). The three flags (long-term data, mission critical or internet-facing, widely depended
on) are judgment: record them in triage, with evidence or as a question.

### Action 2: Move TLS services to TLS 1.3 with approved crypto profiles

"TLS is the broadest-reach protocol"; updating servers "often delivers immediate risk reduction
through configuration changes". The advisory asks to:

- Identify all TLS-enabled servers and load balancers from the inventory.
- Upgrade and configure them, where possible, to TLS 1.3: enable PQC settings where available,
  otherwise the strongest approved classical options (CNSA 1.0); if a hybrid key exchange is
  needed, configure it per RFC 10024 [5]; remove weaker elliptic-curve and deprecated DH options
  (it names IKE groups 22 to 24) from cipher suite and key exchange preferences; validate the
  resulting configuration and document the change.
- Where TLS 1.3 is not possible, use TLS 1.2 and follow CNSA 1.0.
- Record servers that cannot reach TLS 1.3 or 1.2 and put them in the mitigation plan.

Footnote worth keeping: "TLS 1.3 selects algorithms differently than TLS 1.2. In particular,
the key establishment mechanism must be separately configured." Setting a cipher suite list
does not set the key exchange group.

| A repo shows | A repo does not show |
|---|---|
| Server and proxy TLS config, client TLS options in code, IaC TLS policies | The TLS library the binary links, defaults when nothing is set, a CDN or load balancer in front. Use `tls_probe.py` on a named endpoint for the deployed answer |

### Action 3: Stand up PQC Certificate Authorities and roots of trust

Organizations need infrastructure that can process the cryptography. Those who do not run
their own engage their provider on updated CAs and roots. "Verify the use of RSA 3K or P-384 as
the base size for roots when updating infrastructure" (footnote: 2K may be required for legacy
support in certain instances).

| A repo shows | A repo does not show |
|---|---|
| CA certificates committed to it, issuer config (cert-manager, step-ca, cfssl, Vault PKI), trust bundles | The real CA, its HSM, the provider's roadmap. This is almost always a plan item with an owner, not a code change |

### Action 4: Replace or reconfigure certificates, PKI, and code signing

- Review all X.509 certificates, CAs, trust chains, ICAM identities, and other credentials.
- Replace or reissue certificates that rely on deprecated algorithms with approved algorithms,
  and PQC algorithms as new hardware allows.
- Re-sign software, firmware, and update packages with the new algorithms. Install vendor
  updates so systems recognize future updates signed with the new certificates.
- Update configurations to remove references to old certificate chains or trust anchors.
- Track which teams own each certificate or signing process.
- Put credentials that cannot be updated in the mitigation plan.

| A repo shows | A repo does not show |
|---|---|
| Certificate requests and key parameters, signing steps in CI and release scripts, token signing algorithms, pinned trust anchors | The signing keys themselves, the HSM or KMS behind them, certificates issued outside the repo |

### Action 5: Update and upgrade software and firmware to enable PQC

- For each product, update software or firmware to enable PQC if available. Where no update
  exists, contact the vendor to assess PQC readiness [6].
- Prioritize widely deployed products, internet-facing systems, and shared infrastructure.
- Apply the update in a test environment first.
- After upgrading, "configure the product to exclusively use the approved cryptography profile.
  Do not leave non-PQC defaults in place."
- Record products that cannot be upgraded as a risk and escalate them to the mitigation plans.

| A repo shows | A repo does not show |
|---|---|
| Runtime, library, and base image versions against the version that first supports PQC | Firmware, appliances, managed services, the patch level actually running |

### Action 6: Triage non-upgradable systems and add live detection

- Identify systems that cannot currently be configured or upgraded.
- Starting with the highest-use, highest-impact systems, write a simple mitigation plan with
  the product, affected algorithm, mission criticality, and proposed path forward (POA&M,
  hardware refresh, or both). An interim solution may be CNSA 1.0 algorithms.
- Apply isolation wherever practical: segment the system or restrict the traffic path.
- Deploy live traffic detection tuned to identify weak, legacy cryptography still in use.
- Use detection results to drive remediation and verify that changes have the intended effect.

| A repo shows | A repo does not show |
|---|---|
| Vendored or frozen components, network policy and segmentation in IaC, whether access logs record negotiated protocol and group | Live traffic. The skill can specify what to detect and add logging fields; deploying sensors is someone else's change |

## 2. CNSA 2.0 algorithms (advisory Table I, from CNSS Policy 15, March 2025)

| Algorithm | Function | Specification | Parameters |
|---|---|---|---|
| AES | Symmetric block cipher | FIPS 197 | 256-bit keys |
| ML-KEM (was CRYSTALS-Kyber) | Key establishment | FIPS 203 | ML-KEM-1024 |
| ML-DSA (was CRYSTALS-Dilithium) | Digital signatures in any use case, including firmware and software signing | FIPS 204 | ML-DSA-87 |
| SHA | Hash | FIPS 180-4 | SHA-384 or SHA-512 |
| LMS and XMSS | Signing firmware and software only | NIST SP 800-208 | All parameters approved; LMS SHA-256/192 recommended |
| SHA-3 | Hash, internal hardware functionality only (for example boot-up integrity checks) | FIPS 202 | SHA3-384 or SHA3-512 |

Not in the table, so not CNSA 2.0: ML-KEM-512 and ML-KEM-768, ML-DSA-44 and ML-DSA-65, SLH-DSA,
FN-DSA, and every hybrid. A hybrid such as X25519MLKEM768 is quantum-resistant and is what most
of the commercial internet deploys; it is simply not an NSS parameter set.

## 3. CNSA 1.0 algorithms (advisory Table II, from CNSS Policy 15, October 2016)

The "strongest approved classical options" the advisory falls back to. All of the asymmetric
rows are quantum-vulnerable: CNSA 1.0 is an interim, not a destination.

| Algorithm | Function | Specification | Parameters |
|---|---|---|---|
| AES | Symmetric block cipher | FIPS 197 | 256-bit keys |
| ECDH | Key establishment | NIST SP 800-56A | Curve P-384 |
| ECDSA | Digital signatures | FIPS 186-4 | Curve P-384 |
| SHA | Hash | FIPS 180-4 | SHA-384 |
| DH | Key establishment | IETF RFC 3526 | Minimum 3072-bit modulus |
| RSA | Key establishment | NIST SP 800-56B | Minimum 3072-bit modulus |
| RSA | Digital signatures | FIPS 186-4 | Minimum 3072-bit modulus |

One wrinkle to state honestly: the inventory bullet in Action 1 flags "elliptic curves other
than P-384 or P-521", while Table II names P-384 only. The scanner marks P-521 as interim with
that note attached.

## 4. Resources the advisory cites

1. CNSS Policy 15, Use of Public Standards for Secure Information Sharing, March 2025. https://www.cnss.gov/CNSS/issuances/Policies.cfm
2. NSA, CNSA 2.0 and Quantum Computing FAQ. https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0__FAQ_v2.2.PDF
3. CISA, NSA, NIST, Strategy for Migrating to Automated Post-Quantum Cryptography Discovery and Inventory Tools. https://www.cisa.gov/resources-tools/resources/quantum-readiness-migration-post-quantum-cryptography
4. IETF Internet-Draft, CNSA Suite 2.0 Profile for TLS 1.3. https://datatracker.ietf.org/doc/draft-becker-cnsa2-tls-profile/ (a draft: it requires TLS 1.3, ML-KEM-1024 as the first supported group, and TLS_AES_256_GCM_SHA384; read the current revision before citing details)
5. IETF RFC 10024, Post-Quantum Traditional (PQ/T) Hybrid Key Agreement Mechanisms for TLS 1.3 (defines X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024). https://datatracker.ietf.org/doc/rfc10024/
6. ASD's ACSC, CISA, NSA, Post-quantum questions to ask your vendors. https://www.cyber.gov.au/publication/post-quantum-questions-to-ask-your-vendors

# Regulatory regimes & algorithm floors (checked 2026-12-05)

`emit.py` encodes these as `REGIMES` (keys: `NIST`, `USFED`, `CNSA2`, `ASD`, `EU`, `UK`, `CA`). Put the keys the user confirms into `triage.json → profile.regimes`. Each asset's **deadline is the earliest one across the selected regimes**, and the report names which regime sets it. If you change a date here, change `emit.py` too.

## Contents
1. Timelines table
2. Algorithm floors per regime
3. Hybrid stance per regime
4. How to pick regimes from context
5. Profile strength (what `replacement()` recommends)

## 1. Timelines

| Regime | Milestones | Applies to |
|---|---|---|
| **NIST IR 8547 (final, 2026-10-27)** | All quantum-vulnerable public-key crypto (RSA, ECDSA, EdDSA, DH, ECDH, of **any** size) **deprecated after 2030, disallowed after 2035**. 112-bit symmetric (3TDEA) disallowed 2030. SHA-1 out of FIPS modules after 2030. | US federal + anyone following NIST/FIPS (default) |
| **US EO 14412 / OMB M-26-15** | High-value/high-impact federal systems: **PQC key establishment by 2030-12-31**, **PQC signatures by 2031-12-31**, **TLS 1.3 support by 2030-01-02**. NSM-10: overall 2035. | US federal agencies & their suppliers |
| **NSA CNSA 2.0** | Exclusively CNSA 2.0 by: software/firmware signing **2030**; networking equipment (VPN, routers) **2030**; web browsers/servers/cloud **2033**; operating systems **2033**; niche **2033**; custom/legacy replaced by **2033**. New NSS acquisitions compliant from **2027-01-01**. All NSS quantum-resistant by **2035**. | US National Security Systems, defence supply chain |
| **ASD ISM (Australia)** | Cease traditional asymmetric crypto by **end of 2030**. Milestones: refine plan by end 2026, begin transition by end 2028 (critical systems first), complete by end 2030. | Australian government & suppliers; widely adopted by AU regulated sectors |
| **EU coordinated roadmap (2025-06-23)** | Start by **end 2026** (inventory, national plans). **High-risk use cases & critical infrastructure by end 2030.** Medium-risk by **2035**. | EU member states, critical entities; financial sector via DORA |
| **DORA** (Reg. 2024/1774 Art. 6) | No date or algorithm, but requires a crypto policy that can **update cryptography as cryptanalysis develops** (the recital names quantum). A CBOM plus a migration plan is how you evidence it. | EU financial entities, from 2025-01-17 |
| **UK NCSC** | Discovery & plan by **2028**; highest-priority migrations **2028–2031**; everything by **2035**. | UK public sector, CNI, wider good practice |
| **Canada ITSM.40.001** | High-priority systems by **end 2031**; the rest by **end 2035**. | Canadian federal |

## 2. Algorithm floors

| Function | NIST (default) | CNSA 2.0 | ASD ISM (post-2030) | EU / UK (typical national guidance) |
|---|---|---|---|---|
| Key establishment | ML-KEM-768 recommended default (512/1024 allowed) | **ML-KEM-1024 only** | **ML-KEM-1024** (768 not approved beyond 2030) | ML-KEM-768+; hybrid encouraged (BSI/ANSSI require hybrid) |
| Signatures | ML-DSA-44/65/87, SLH-DSA, LMS/XMSS | **ML-DSA-87**; **LMS/XMSS single-tree** for firmware (HSS / XMSS^MT not allowed) | **ML-DSA-87** (65 not approved beyond 2030) | ML-DSA-65+, SLH-DSA |
| Symmetric | AES-128/192/256 | **AES-256** | **AES-256** (128/192 not beyond 2030) | AES-128+ (AES-256 for long-lived data) |
| Hash | SHA-256+ | **SHA-384/512** | **SHA-384/512** (SHA-224/256 not beyond 2030) | SHA-256+ |
| Not allowed | – | SLH-DSA, FN-DSA, hybrids as the compliant end-state | SHA-3 outside ML-KEM/ML-DSA | – |

FN-DSA (FIPS 206) and HQC (FIPS 207) have **no published draft** as of 2026-12. Never recommend them as approved.

## 3. Hybrid stance

- **NIST:** hybrid allowed and FIPS-validatable when one component is approved (SP 800-56C combiners, SP 800-227). Hybrids are framed as transitional.
- **CNSA 2.0:** the NSA "will not require" hybrid. The IETF CNSA 2.0 TLS profile (draft-becker-cnsa2-tls-profile-06) requires **pure ML-KEM-1024 (0x0202)** and ML-DSA-87. **X25519MLKEM768 and SecP384r1MLKEM1024 are not CNSA-compliant end states**, though SecP384r1MLKEM1024 is a reasonable interim step on the way to pure ML-KEM-1024.
- **ASD:** "does not recommend, but does not prohibit" hybrids; the parameter sets must still be the 1024/87 ones after 2030.
- **EU/UK:** hybrid generally encouraged as the interim.

## 4. Picking regimes from context

| Signal in repo or conversation | Suggest |
|---|---|
| US gov, FedRAMP, `fips` flags, .gov/.mil, IL2–IL5 | NIST + USFED (+ CNSA2 if defence/NSS) |
| Defence contractor, classified, "NSS" | CNSA2 + NIST |
| .gov.au, IRAP, Australian bank/telco | ASD |
| EU bank/insurer/payment (DORA), NIS2 critical entity | EU (+ DORA note) |
| UK public sector, CNI | UK |
| Canadian federal | CA |
| Global commercial with no regulator named | NIST (+ EU/UK if they operate there) |

When several apply, keep them all. The engine takes the strictest deadline per asset, and the report shows which regime drives it.

## 5. Profile strength

`emit.py` derives this from the regimes: **cnsa** if CNSA2 is selected, else **asd** if ASD is selected, else **default**.
- **default:** X25519MLKEM768, ML-DSA-65 (composite while verifiers are mixed), AES-128+ OK.
- **asd:** SecP384r1MLKEM1024 or ML-KEM-1024, ML-DSA-87, AES-256, SHA-384+.
- **cnsa:** pure ML-KEM-1024 (hybrid as interim only), ML-DSA-87, LMS/XMSS for firmware, AES-256, SHA-384+.

Under **asd** and **cnsa**, assets that are already PQC but below the floor (ML-KEM-768, ML-DSA-65, X25519MLKEM768) are reported as **Medium: below the regime's parameter floor**.

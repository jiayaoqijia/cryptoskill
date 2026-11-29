# Example: Stolen ETH Trace — Phishing → Drainer → Peel → Tornado → CEX

> **Illustrative only.** Addresses, tx hashes, timestamps, and entity names
> below are fabricated for teaching the workflow. Do not use these as
> real-world IOCs. Findings are **investigative leads**, not court-ready
> evidence.

---

## 1. Header & TL;DR

```
Case:    "victim-2026-04-22-eth-phish"
Type:    Theft (signature phishing)
Chain:   Ethereum mainnet
Window:  2026-04-22T14:02:11Z – 2026-04-22T17:48:03Z
Value:   12.4 ETH (~$39,680 at user-supplied price $3,200 / ETH)
Verdict: 🟠 High (with 🔴 Critical sub-finding: Tornado Cash post-sanction contact)
```

**TL;DR.** Victim signed a Permit2 allowance to a drainer EOA. 12.4 ETH was
swept in one tx, then split via a short peel chain into two intermediate EOAs
funded for gas by the drainer cluster, both consolidated into a 10-ETH Tornado
Cash deposit (the OFAC-sanctioned 10-ETH pool). The 2.4 ETH residual was
bridged through a canonical bridge to an L2 and consolidated into a CEX
deposit address whose hot-wallet pattern matches a published mid-tier
exchange. A FIFO temporal-matching pass on the TC 10-ETH pool narrows
candidate withdrawals to a small set within the user-supplied window;
without exact published TC withdrawal timestamps for that pool, the skill
**does not assert a single match**. Touching a TC router post-2022 is a
sanctioned-cluster contact → 🔴.

---

## 2. Cluster table

| cluster_id | addresses (illustrative) | chain | heuristic | confidence |
|---|---|---|---|---|
| C-V (victim) | `0xV1ct1m...aa01` | ETH | self-identified by user | High |
| C-D (drainer) | `0xDra1ner...b1ad`, `0xDra1ner...b1ae` | ETH | shared funding source (single gas funder `0xFu…7c1`) + identical Permit2 drainer signature | Med |
| C-I (intermediaries) | `0xIntA…9001`, `0xIntB…9002` | ETH | common gas funder = C-D; behavioral linkage (created → funded → swept within 90 s) | Med |
| C-X (CEX deposit) | `0xCEXdep…c1f0` (ETH), `0xL2dep…d2a0` (L2) | ETH + L2 | exchange deposit-address hot-wallet pattern (downstream hot wallet `0xH0t…01`) | Med (illustrative attribution to "Exchange X") |

**Heuristic notes.**
- MIH is **not applicable** on Ethereum — only the account-based heuristics
  above were used.
- Drainer EOAs share a single gas funder (`0xFu…7c1`); on its own this is
  weak, but combined with the identical Permit2 drainer signature pattern it
  raises C-D's confidence to Med.
- Intermediaries C-I were funded for gas by C-D directly, then created,
  funded, and swept within ~90 seconds — a textbook peel-chain "drip"
  signature.

---

## 3. Hop-by-hop flow

| step | from | to | tx_hash (illustrative) | type | amount (native) | USD | notes |
|---|---|---|---|---|---|---|---|
| 1 | C-V | C-D `0xDra1ner...b1ad` | `0xTX01…` | direct (Permit2 drainer) | 12.4 ETH | $39,680 | victim Permit2 signature exploited at `t=0` |
| 2 | C-D | C-I-A `0xIntA…9001` | `0xTX02…` | peel (drip 1 of 2) | 5.2 ETH | $16,640 | created `t+12 s`; funded `t+18 s`; swept `t+62 s` |
| 3 | C-D | C-I-B `0xIntB…9002` | `0xTX03…` | peel (drip 2 of 2) | 4.8 ETH | $15,360 | same pattern as step 2 |
| 4 | C-I-A | TC router `0x910C…2bA8` | `0xTX04…` | mixer deposit | 5.0 ETH (rounded) | $16,000 | combined w/ step 5 → one 10-ETH deposit |
| 5 | C-I-B | TC router `0x910C…2bA8` | `0xTX05…` | mixer deposit | 5.0 ETH (rounded) | $16,000 | dust returned to C-I-B |
| 6 | TC withdrawal → fresh EOA | `0xWthdrw…f311` | `0xTX06…` | mixer withdrawal | 10.0 ETH | $32,000 | **FIFO candidate** — see Step 4 call-out |
| 7 | C-D | bridge contract (canonical) | `0xTX07…` | bridge (source) | 2.4 ETH | $7,680 | source-side lock |
| 8 | bridge → L2 | `0xL2dep…d2a0` | `0xL2TX08…` | bridge (dest) | 2.4 ETH (less fee) | $7,656 | dest-side mint; matches step 7 via lock-mint event pair |
| 9 | `0xL2dep…d2a0` | hot wallet `0xH0t…01` | `0xL2TX09…` | direct | 2.4 ETH | $7,656 | exchange hot-wallet pattern recognized |

**Value-preservation check.** Steps 1–5 conserve value within rounding
(0.4 ETH residual into step 7, matches step 7 amount). Steps 7–8 lose a
known fixed bridge fee. The TC 10-ETH deposit denomination is exact — this
is what enables FIFO temporal matching downstream.

---

## 4. Mixer / bridge / DEX call-outs

### 4a. Tornado Cash 10-ETH pool (steps 4–6) — 🔴 Critical

- **Sanction context.** The Tornado Cash router contracts were added to
  the OFAC SDN list in August 2022 (US persons are prohibited from
  transacting). One co-founder was criminally convicted (Roman Storm,
  IRS, 2024). Touching this router post-sanction is **itself** a
  sanctioned-cluster contact for compliance purposes.
- **Linkage attempt.** Per the FIFO temporal-matching method (arXiv
  2510.09433), the baseline address-reuse linkage rate across TC
  denominations is **5.1–12.6%** of withdrawals, plus **+15–22 percentage
  points** when FIFO timing is layered on. Applied here:
  - **Address-reuse signal:** the post-mix withdrawer EOA `0xWthdrw…f311`
    has **no prior history** in the supplied dataset → address-reuse
    linkage does not fire.
  - **FIFO temporal candidate set:** matching the two 5.0-ETH deposits at
    `t+02m / t+04m` to eligible withdrawals from the 10-ETH pool within a
    plausible 0–90-min window narrows the candidate set to **N candidates**
    (the exact N requires the full TC 10-ETH withdrawal list for the
    window, which the skill does not have access to fetch). Without that
    list, the skill **does not assert** that `0xWthdrw…f311` is the
    laundered output — it is **the strongest candidate consistent with
    the timing**, not a proof. **(Lead, not court-ready evidence.)**
  - **Gas-funder correlation:** the withdrawer's first gas tx came from
    `0xGas…feed`, which has no observed prior linkage to the C-D cluster
    in the supplied data → does not corroborate.
  - **Behavioral post-withdrawal pattern:** the withdrawer's downstream
    behavior (same bridge → same CEX deposit pattern as step 8) is
    consistent with C-D but is a *soft* signal.

### 4b. Canonical bridge (steps 7–8)

Source tx (step 7) is matched to destination tx (step 8) by the bridge's
emitted lock-mint event with a correlated nonce. This is a **strong**
cross-chain identity-preservation link. No intent-based solver intermediated
(direct canonical bridge), so the correlation is unbroken.

### 4c. CEX deposit (step 9)

The recipient (`0xH0t…01`) exhibits the published hot-wallet consolidation
pattern of "Exchange X" (illustrative): periodic ~50-ETH sweeps to a
secondary hot wallet, gas funder is a known Exchange X gas paymaster
address. Attribution is **Med** confidence — the *exchange* identification
is strong from the pattern, but the *user account behind the deposit
address* requires subpoena-backed KYC, which the skill cannot produce.

---

## 5. Attribution table

| cluster_id | likely entity | evidence | confidence |
|---|---|---|---|
| C-V | the victim (user-supplied) | self-identified | High |
| C-D | known phishing-drainer operator (illustrative — "PhishOp 7") | Lookonchain public disclosure 2026-03-08; matching Permit2 drainer signature; Etherscan tag | Med |
| C-I-A, C-I-B | same operator as C-D (mules) | common gas funder = C-D; same Permit2 drainer signature; peel-chain timing | Med |
| C-X (deposit address) | mid-tier centralized exchange "Exchange X" (illustrative) | published hot-wallet pattern; known Exchange X gas paymaster | Med (exchange) / **unknown** (end user — needs subpoena) |

---

## 6. IOCs

- **Sanctioned addresses touched:** TC 10-ETH pool router
  `0x910C…2bA8` (steps 4, 5; OFAC SDN, August 2022).
- **Known phishing-drainer cluster (illustrative):** C-D.
- **Recommended downstream action:** notify Exchange X compliance with the
  deposit address `0xL2dep…d2a0` and the lock-mint receipt pair (steps 7–8)
  for KYC freeze evaluation. **(User action — the skill does not contact
  exchanges.)**

---

## 7. Reproducibility log

```
Step 1: direct transfer (Permit2 drainer) — Etherscan tx 0xTX01… (illustrative)
Step 2: peel drip 1/2 — common gas funder heuristic; behavioral linkage
        (creation→funding→sweep within 90 s)
Step 3: peel drip 2/2 — same pattern; symmetric amounts (5.2/4.8)
Step 4: TC deposit (5.0 ETH) — TC router 0x910C…2bA8 (sanctioned: OFAC SDN, Aug 2022)
Step 5: TC deposit (5.0 ETH) — same router; second deposit within 2 min
Step 6: TC withdrawal — FIFO temporal-matching method, arXiv 2510.09433
        (baseline 5.1–12.6% + 15–22pp from FIFO); candidate set, not asserted match
Step 7: bridge source — canonical bridge contract; lock event
Step 8: bridge dest — matched to step 7 via emitted lock-mint event pair
Step 9: CEX deposit — exchange hot-wallet consolidation pattern + known gas
        paymaster (illustrative attribution to "Exchange X")
Cluster C-D: shared gas funder + identical Permit2 drainer signature
            (Med confidence — two corroborating signals)
Cluster C-I: common gas funder = C-D + 90-s peel-chain timing
            (Med confidence)
Cluster C-X: hot-wallet pattern + gas-paymaster match
            (Med exchange; end-user requires subpoena)
```

---

## 8. Disclaimer

**Leads, not court-ready evidence.** Clustering and mixer-deanonymization
heuristics are **probabilistic** and have known false-positive and
false-negative rates; the FIFO temporal matching candidate set narrows but
does not by itself identify a withdrawer. For law-enforcement, civil
litigation, or regulatory action, pair this analysis with professional
tooling (Chainalysis Reactor, TRM, Elliptic) and **subpoena-backed exchange
KYC data**, and have it reviewed by a qualified investigator and counsel.
Under the US federal **Daubert** standard, the methodology must be testable,
have known error rates, be peer-reviewed, and be generally accepted — this
report cites those standards but does not by itself satisfy them in a
courtroom. **Not legal advice.**

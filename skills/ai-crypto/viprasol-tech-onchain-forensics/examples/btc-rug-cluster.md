# Example: BTC Rug-Pull Cluster — MIH → Change-Address → Peel → CEX

> **Illustrative only.** Addresses, txids, timestamps, and entity names below
> are fabricated to teach the workflow. Do not use these as real-world IOCs.
> Findings are **investigative leads**, not court-ready evidence.

---

## 1. Header & TL;DR

```
Case:    "rug-2026-05-09-btc-pool"
Type:    Rug pull (founders drained deposit pool after promised return date)
Chain:   Bitcoin mainnet (UTXO)
Window:  2026-05-09T08:11:42Z – 2026-05-11T03:27:54Z
Value:   ~120 BTC (~$8.04M at user-supplied price $67,000 / BTC)
Verdict: 🔴 Critical
```

**TL;DR.** A pseudonymous BTC "structured yield" pool collected ~120 BTC
from 84 depositors into a published deposit address. On the promised
maturity date the operators consolidated funds across **four** separate
sweep txs and walked the proceeds through a 26-step peel chain into a
single CEX deposit address whose hot-wallet pattern matches a mid-tier
exchange. **Multi-Input-Ownership (MIH)** applied to the consolidation
sweeps clusters two operator wallets at **High** confidence; **change-
address detection** follows the proceeds through the peel chain. CEX
attribution is Med (exchange) / unknown (end user — needs subpoena).
Verdict: 🔴 Critical — direct receipt of confirmed theft proceeds.

---

## 2. Cluster table

| cluster_id | addresses (illustrative) | chain | heuristic | confidence |
|---|---|---|---|---|
| C-DEP (deposit pool, victims) | `bc1qD3p…s1Tea` | BTC | self-identified (public deposit address) | High |
| C-O1 (operator wallet 1) | `bc1qOp1A…f0r`, `bc1qOp1B…d0w`, `bc1qOp1C…m4n`, `1AbCop1…X7y` | BTC | **MIH** (4 inputs co-signed in tx `tx-sweep-3`) | **High** |
| C-O2 (operator wallet 2) | `bc1qOp2A…r8g`, `bc1qOp2B…h9k` | BTC | MIH (2 inputs co-signed in tx `tx-sweep-4`) + change-address linkage from C-O1 | **High** |
| C-PEEL (proceeds) | 24 intermediate addresses `bc1q…0001` … `bc1q…0024` | BTC | change-address heuristic along a 26-step peel | Med (per hop) → High (cumulative) |
| C-X (CEX deposit) | `bc1qCxDep…1ce` → hot wallet `1Ex…H0t` | BTC | exchange hot-wallet consolidation pattern (sweeps cadence + known label) | Med (exchange) / unknown (end user) |

**Heuristic notes.**
- **MIH (Multi-Input Ownership)** is the gold-standard heuristic for UTXO
  chains. When `tx-sweep-3` consumed 4 inputs all signed in one tx, those 4
  input addresses are *very probably* one entity — that's how we cluster
  C-O1 at **High** confidence. Same logic for C-O2 in `tx-sweep-4`.
- **CoinJoin defeat check.** Both sweep txs have **non-equal output values**
  (no equal-output co-spend signature), so the MIH assumption is not
  defeated by CoinJoin. Recorded explicitly per Daubert traceability.
- **Change-address heuristic** identifies the change output at each peel
  step: one output is a fresh, never-seen address with no prior history
  (the change); the other is sent to a candidate "next intermediate"
  cluster. Confidence Med per hop; rises with the *cumulative* peel
  signature (consistent script type, consistent fee bands, consistent
  ~30–55-minute cadence — behavioral pattern corroborates change-address).

---

## 3. Hop-by-hop flow

| step | from | to | txid (illustrative) | type | amount (BTC) | USD | notes |
|---|---|---|---|---|---|---|---|
| 1 | C-DEP | C-O1 input `bc1qOp1A…f0r` | `tx-sweep-1` | direct sweep | 32.40 | $2.17M | first sweep of deposit pool |
| 2 | C-DEP | C-O1 input `bc1qOp1B…d0w` | `tx-sweep-2` | direct sweep | 27.85 | $1.87M | second sweep |
| 3 | C-DEP | **MIH-clustered C-O1** | `tx-sweep-3` | direct sweep (4 inputs co-signed) | 41.20 | $2.76M | **MIH High-confidence cluster point** |
| 4 | C-DEP | **MIH-clustered C-O2** | `tx-sweep-4` | direct sweep (2 inputs co-signed) | 18.55 | $1.24M | MIH on a second operator wallet |
| 5–28 | C-O1 + C-O2 | C-PEEL `bc1q…0001 → …0024` | 24 txs over ~38 hours | **peel chain** | ~3–8 BTC per "drip" | $0.20–$0.54M per drip | change-address heuristic at each hop; consistent fee band 9–13 sat/vB; cadence ~30–55 min |
| 29 | C-PEEL terminus | C-X deposit `bc1qCxDep…1ce` | `tx-deposit-29` | direct deposit | 119.40 (cumulative) | $8.00M | final consolidation into CEX deposit |
| 30 | C-X deposit | exchange hot wallet `1Ex…H0t` | `tx-hot-30` | exchange-internal | 119.40 | $8.00M | matches "Exchange Y" hot-wallet pattern (illustrative) |

**Conservation check.** ~120 BTC into C-O1 + C-O2 (steps 1–4), ~119.40 BTC
into the CEX deposit (step 29). ~0.60 BTC delta is consumed by 25 tx fees
across the peel — consistent with the observed fee band (9–13 sat/vB ×
median vsize). No leakage to an unmodeled destination.

---

## 4. Mixer / bridge / DEX call-outs

- **No mixer hops.** No detected use of Wasabi / Whirlpool / JoinMarket
  CoinJoins in the supplied window. (CoinJoin would be flagged by
  equal-output co-spends; none seen.)
- **No bridges.** All flows stayed on Bitcoin mainnet.
- **No DEX swaps.** No atomic-swap or PSBT-swap signatures detected.
- **Peel chain — primary obfuscation.** The 26-step peel (steps 5–28) is
  the textbook BTC laundering signature: one big consolidation split into
  a long sequence of small "drip" txs that each generate a change output
  continuing the chain. The change-address heuristic + consistent
  behavioral fingerprint (fee band + cadence + script type) traces the
  proceeds end-to-end at Med per-hop / High cumulative confidence.

---

## 5. Attribution table

| cluster_id | likely entity | evidence | confidence |
|---|---|---|---|
| C-DEP | victim deposit pool | public deposit address; depositor self-reports | High |
| C-O1, C-O2 | the pool operators ("Operators of Pool Z" — illustrative) | direct sweeps of the deposit address; subsequent peel & cash-out; OSINT: operator's promotional X / Telegram account previously named the deposit address | High (control of funds) / Med (legal identity of operators — requires subpoena) |
| C-X (deposit address) | mid-tier centralized exchange "Exchange Y" (illustrative) | hot-wallet consolidation cadence (~50-BTC sweeps to `1Ex…H0t` every ~6 hours); script-type fingerprint matches published "Exchange Y" hot-wallet pattern | Med (exchange) / **unknown** (end user — needs subpoena) |

---

## 6. IOCs

- **C-O1 addresses (4):** `bc1qOp1A…f0r`, `bc1qOp1B…d0w`,
  `bc1qOp1C…m4n`, `1AbCop1…X7y` (MIH-clustered).
- **C-O2 addresses (2):** `bc1qOp2A…r8g`, `bc1qOp2B…h9k` (MIH-clustered).
- **CEX deposit address:** `bc1qCxDep…1ce` — recommend the user notifies
  "Exchange Y" compliance with the txid `tx-deposit-29` and the
  cluster evidence for KYC freeze evaluation. **(User action — the skill
  does not contact exchanges.)**
- **No sanctioned-cluster contact** detected in the supplied window.

---

## 7. Reproducibility log

```
Step 1–2: direct sweeps from C-DEP — mempool.space txids tx-sweep-1 / tx-sweep-2
Step 3:   MIH cluster point — tx-sweep-3 has 4 inputs co-signed in one tx;
          outputs are non-equal (no CoinJoin defeat); cluster C-O1 at High
          confidence per multi-input-ownership heuristic
Step 4:   MIH on a second operator wallet — tx-sweep-4, 2 inputs co-signed;
          one of its inputs is the change output of tx-sweep-3, linking C-O1
          and C-O2 via change-address heuristic (Med per hop; combined with
          MIH, the linked operator cluster is High)
Steps 5–28: peel chain — change-address heuristic per hop; corroborated by
          consistent fee band (9–13 sat/vB), cadence (~30–55 min), and
          script type (P2WPKH) — behavioral pattern; cumulative High
Step 29:  CEX deposit — direct transfer into bc1qCxDep…1ce
Step 30:  exchange hot-wallet consolidation pattern (illustrative
          attribution to "Exchange Y" via published cadence + script-type
          fingerprint); user behind deposit address requires subpoena
CoinJoin defeat check: outputs of tx-sweep-3 and tx-sweep-4 are non-equal;
          MIH assumption holds
```

---

## 8. Disclaimer

**Leads, not court-ready evidence.** Multi-Input-Ownership and change-address
heuristics are **probabilistic** and have known defeats (CoinJoin, PayJoin,
multi-sig, randomized wallets) — this report checked and ruled out CoinJoin
within the supplied window but cannot prove the operators didn't use
unrelated wallets outside it. For law-enforcement, civil litigation, or
regulatory action, pair this analysis with professional tooling (Chainalysis
Reactor, TRM, Elliptic) and **subpoena-backed exchange KYC data** to convert
exchange-level attribution into end-user identity. Under the US federal
**Daubert** standard, methodology must be testable, have known error rates,
be peer-reviewed, and be generally accepted — MIH and change-address meet
the published-method bar but the specific application here must be reviewed
by a qualified investigator and counsel. **Not legal advice.**

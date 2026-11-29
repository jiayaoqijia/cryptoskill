# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-06-13

### Added
- Initial release of the **onchain-forensics** Agent Skill.
- `skill.md` methodology with the canonical 6-stage forensic workflow
  (intake, heuristic selection, hop-by-hop tracing, obfuscation handling,
  attribution & evidence, red flags / severity, and a structured case-report
  output).
- **UTXO heuristics** — Multi-Input Ownership (MIH / common-input),
  change-address detection, address reuse, behavioral/temporal patterns —
  each with its known defeat (CoinJoin / PayJoin, randomized wallets).
- **Account-based heuristics** — direct transfer chain, exchange
  deposit-address clustering, common gas funder, ENS / .eth name reuse,
  bridge-receipt matching, contract-interaction fingerprints.
- **Mixer handling** — Tornado Cash OFAC sanction (Aug 2022) and founder
  conviction context; FIFO temporal-matching defeat from arXiv 2510.09433
  (5.1–12.6% address-reuse baseline + 15–22pp from FIFO); Railgun and eXch
  flagged.
- **Bridge correlation** — canonical lock-mint pairing, AMM-bridge event-log
  scan, intent-solver caveat.
- **Severity ladder** — 🔴 Critical / 🟠 High / 🟡 Medium / 🟢 Low / ℹ️ Info.
- **Investigator's case report** template — header & TL;DR, cluster table,
  hop-by-hop flow table, mixer/bridge/DEX call-outs, attribution table,
  IOCs, and a reproducibility log labeled with the heuristic + source on
  every step.
- **Daubert-grounded disclaimer** — testable / known error rates /
  peer-reviewed / generally accepted; honest limits about not fetching
  on-chain state and not substituting for professional tooling +
  subpoena-backed exchange data.
- Two worked example reports: a phishing-victim stolen-ETH trace and a
  Bitcoin rug-pull cluster.
- "Not legal advice" disclaimer in both `skill.md` and `README.md`.
- CI validator (`scripts/validate_skill.py`) and GitHub Actions workflow
  (`.github/workflows/validate.yml`).

[1.0.0]: https://github.com/Viprasol-Tech/onchain-forensics/releases/tag/v1.0.0

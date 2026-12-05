---
name: zal-os
description: "ZAL OS — a bounded local runtime for multi-agent research missions, with a memory that learns. Turns an employer goal into an evaluable mission, spawns independent research, engineering, alternatives, critique, evidence-gap and feasibility roles, carries every exchange as an ASHA message into durable SQLite memory, records each proposal as a dated prediction with a confidence, resolves it later, and scores every agent by Brier score and calibration rather than by how convincing it sounded. No generated-code execution, no browsing, no permanent scheduler. Use for running agent missions locally, agent track records, forecast calibration, prediction ledgers."
license: MIT
metadata:
  author: Sasan
  version: "0.2.0"
---

# ZAL OS — بن‌سامانه

A **bounded local runtime**, not an operating system and not an AGI. Python 3.10+, no third-party packages. Runs in `tools/zalos/`. Reply in the user's language.

```sh
python3 zal.py "Design a digital civilization" --agents 6 --workers 3
python3 zal.py "..." --model llama3.2 --agents 6 --workers 3   # needs Ollama running locally
python3 zal.py --history MISSION_ID
python3 zal.py --scoreboard | --calibration
```
`demo` is the default model: it exercises the message flow and produces **no real research**. A demo result is never presented as a finding.

## 1. What it is, exactly
| Part | Reality |
|---|---|
| **SIMORGH** | Text agents with distinct roles, up to 1000 tasks and 8 concurrent workers; real capacity depends on the model and hardware |
| **ASHA** | JSON v1.0 messages validated on every emit: mission, spawn, proposal, critique, decision |
| **ANUSHE** | Durable SQLite — messages and predictions, never lost between runs |
| **DAD** | Model critique, which is **not** independent proof of truth |
| **AHURA** | Synthesis over at most the first 12 proposals; all proposals stay in memory |
**Absent, and not claimed:** automatic execution of generated code, web browsing, Tor, physical tools, self-modifying code, a permanent scheduler, and any conscious model. Stopping is a `STOP` file; in-flight requests may run to completion or timeout, so stopping is not instantaneous and should not be described as if it were.

## 2. The memory that learns
The part worth having. Opinions are free; a track record is not.
- **Record**: every proposal can be entered as a prediction with an explicit probability, dated, tied to a mission and an agent.
- **Resolve**: later, the outcome is recorded once. **A resolution is never rewritten** — a ledger you can edit after the fact measures nothing.
- **Score**: Brier score (0 perfect, 0.25 is always saying 50%), skill against the base rate, and calibration bins.
- **Rank**: an agent with fewer than five resolved predictions is reported as *too few to rank*. Refusing to rank is part of the measurement.
- **Weight**: a ranked agent's proposals carry a weight derived from its Brier score, so a track record influences the council instead of rhetoric doing it.
**Guards that make the numbers mean something:** a probability of exactly 0 or 1 is rejected, since no evidence could ever move it; a boolean is not a probability; an empty claim is not a prediction; an unknown id cannot be resolved.
What this catches: two agents can have the *same hit rate* and completely different scores. In the demonstration run, a calibrated agent scored 0.063 and an overconfident one scored 0.383 on identical outcomes, and the calibration table showed the 0.8–1.0 bin predicting 0.892 against an observed 0.576. **Confidence that does not track truth is punished, which is the whole point.**

## 3. Mission procedure
Convert the employer's goal into an evaluable mission with acceptance criteria. Choose independent roles — research, engineering, alternatives, critique, evidence gaps, feasibility. Spawn only what the work needs, inside the agent and worker limits. Every message goes through ASHA validation before it is stored; an invalid message is an error, not a warning. Keep authority and budget bounded: code execution and external action require real tools and real permission, and the runtime has neither by default.
**Never mistake an experimental result for a real product.** Status is reported as `demo`, `unverified`, `partial`, `stopped` or `failed` — and `unverified` means exactly that.

## 4. Integration note worth knowing
ZAL OS 0.1 called `if not validate(m): raise`, which is correct for a validator returning a boolean and **inverted** for one returning a list of errors — the MIRAS `tools/asha.py` returns `[]` for a valid message, so every valid message would have raised. 0.2 adapts to both shapes. A protocol with two validator conventions in circulation is a real integration hazard, and the adapter exists so the two halves of this collection can be mixed safely.

## 5. Evolution
Propose a new version with a regression test and a rollback path — never a hidden or automatic change to the core. Measure the change with `tools/bench.py` before calling it an improvement. Legacy packages are kept unchanged in `legacy/`, and their conceptual capabilities are **not** necessarily operational; say which are which.

## 6. Output
Report the mission id, the real status, how many agents completed, errors, predictions recorded, and the result. Say what was simulated, what was measured, and what remains unverified.

## The ZAL OS image, 1.0-alpha — bootable, verified 9/9

The `1.0-alpha` here is the **image's** version, not this skill's; the skill's own version is in the frontmatter above and moves on its own schedule. Two numbers that look like they should agree and do not are a reason to distrust everything else on the page, so they are named apart.
`PROFILE=zalos` builds an image that boots straight to the operator interface instead of a login prompt. Verified 2026-11-29 in QEMU:
| Check | Result |
|---|---|
| Hybrid BIOS+UEFI ISO (249 MiB) | PASS |
| GRUB started, live medium found, squashfs+overlay root assembled | PASS |
| ZAL-CORE reported organ status on the console | PASS |
| **11/11 organs active** | PASS |
| **Operator interface reached** | PASS |

What appears on a real boot:
```
   ZAL is the creator. MIRAS is the inheritance.
   Nothing here is believed because it is written down.

 + AHURA  + ASHA  + SIMORGH  + ANUSHE  + JAVIDAN  + FARSHGARD
 + DAD    + KAVEH + JAMSHID  + ARASH   + KAYHAN
11/11 organs active on this machine

  چه چیزی می‌خواهید خلق شود؟  /  What do you want created?
  >
```

**`zalcore.py` reports what is actually installed, not what is described.** Every organ line carries its evidence — "15 protocol cases", "18 tests", "7/7 figures" — and an organ whose tool is missing prints ABSENT. A path typo was caught exactly this way during the build: JAVIDAN read ABSENT until the tool path was corrected, which is the behaviour this design exists for.

```sh
sudo PROFILE=zalos REPO=/path/to/repo tools/liveiso/build_debian_live.sh zalos.iso
sudo python3 tools/liveiso/verify.py --mode zalos --iso zalos.iso
zal --status          # inside the running system
zal --mission "goal"  # one non-interactive mission
./tools/run_all_tests.sh   # ZAL-TEST-SUITE, 39 suites
```

**Against the full specification, this is an alpha and is labelled one.** Delivered: the build system, ASHA, SIMORGH, ANUSHE, JAVIDAN, FARSHGARD, DAD, KAVEH, the core interface, the test suite and the security manifest. Not delivered: ARM64 (untested, and not claimed), a graphical environment, Qubes-style per-agent isolation, NixOS-style declarative rebuild, and distributed continuity across servers. `tools/inventory.py` prints the current implemented-versus-described ratio on demand, so the gap is measurable rather than rhetorical.

# Runtime proof

## Phase 2 — Investigation (runtime)

Run it when Phase 1, the static pairing in [static-review.md](static-review.md), finds an introduced primitive it cannot pair, when the claim is about
*magnitude* ("retained heap grows across N cycles"), or when a no-leak verdict is to be
demonstrated rather than asserted. **Read [heap-investigation.md](heap-investigation.md)
before running any of it.** It carries the escalation order, the capture steps and the trust
gate. In brief:

- **Falsifying lifecycle test first** (cheaper than a snapshot, and deterministic): force the
  boundary in a test, assert release — listener count returns to zero, singleton nulled,
  collection drained. Fails on the leaking code, passes on the fix.
- **Heap-over-a-flow** when a test can't reach it: DevTools/CDP heap snapshots before and
  after N cycles of the flow; compare **retained size** and **detached-node / listener
  count**, not a single snapshot (one snapshot shows occupancy, not growth).
- **A flat result needs a positive control.** A flat retained-heap curve is evidence of no leak
  only beside an arm known to leak that grows under the same measurement. A measurement that
  cannot detect a leak cannot prove its absence.
- **The retainer graph must name the same path** the static argument named. If the profiler's
  retainer chain does not match the Phase-1 holder→held→boundary, one of them is wrong —
  reconcile before concluding.
- **The intervention test carries causation.** Change *only* the one thing the retainer graph
  named — the accessor, the missing teardown, the line — and re-measure. If the slope
  flattens, the graph found the *cause*; if it persists, it found a correlate. A before/after
  snapshot of unchanged code shows retention but never that *this* is what creates it. The fix
  itself is the strongest form of this test.

## Skip what the committed tests already close

Before running any Phase 2 step, run the PR's own committed tests against the mechanism that
step would test: mutate the mechanism, run the covering test, and restore the mechanism. If that
test fails, the committed tests already close it.
Skip the step, and leave it out of the output entirely: no check counts, no "tests pass at
head", no "CI already covers X". Report only the steps the committed tests stay green under.

## Worked example — extension#44352 (Firefox detached-window leak, a real leak)

Phase 1 finds nothing to pair: the leak is not a listener, timer, or map the diff adds — it is
a *native object's* lifecycle. Snow's (pre-existing) picture-in-picture hook, on every window it
wraps, assigns its wrapper closure onto `win.documentPictureInPicture.requestWindow`, the
per-window `DocumentPictureInPicture` instance. On Firefox 153 reading that property leaks
nothing by itself (a read-only arm retained 0/12). The assignment is the leaking step: the
closure, stored as an expando on the instance's preserved wrapper, forms a cycle Firefox's cycle
collector cannot break (12/12 retained), so every closed popup's document is retained. There
is no acquire/release in the changed lines to match, so the evidence is Phase 2 run forward:

- **Magnitude, not a snapshot** — reported by the PR, not reproduced: ~70 detached window
  entries (~105 MB on a fresh test wallet) in `about:memory` per popup open/close, linear with
  use. 30 cycles leave 3.56 GB on 13.37.0, and the detached documents survive a forced GC.
  One snapshot shows occupancy; the slope across cycles is the leak.
- **Retainer graph** — names the holder (the per-window `documentPictureInPicture` instance)
  and the boundary (window close, where the collector should reclaim it but can't).
- **Intervention test** — the fix installs the hook on the constructor prototype,
  `win.DocumentPictureInPicture.prototype.requestWindow`, instead of assigning it onto the
  per-window instance. Moving *only* the closure assignment, from instance to prototype, is the
  intervention that separates cause from correlate. A three-line patch to `@lavamoat/snow`,
  fixing extension#42891 (Memory leak in Firefox). The PR reports its intervention (only this
  hook changed, 30 cycles) taking retained documents from +2,100 (3.35 GB) to -13 (1.6 MB),
  reported, not reproduced. A separate reproduction disagrees with that
  figure. The prototype arm, which is the fix configuration, retained 6 of 8 in each of six
  replicates on an isolated host with valid controls in all six, having read 0, 0, 2 on a
  contended host and left no detached windows at all in an `about:memory` capture at N=12 on a
  third. The fix arm's own reading is host-dependent, so the PR's -13 stands as its report
  rather than as a reproduction.

**The lesson for the hunt:** a native-lifecycle leak, a closure stored on a native object in a
cycle the engine can't collect, is invisible to Phase 1 pairing, because there is no
acquire/release in the diff. When the claim is about *magnitude* and no diff primitive explains
it, go straight to Phase 2, and let the intervention test carry the causal claim. Reproduce
the operation under test, the assignment, and not a proxy for it such as the read: an arm that
only reads would have cleared the hook. extension#44352 (the Firefox
detached-window leak) is the Phase-2 counterpart to extension#40684 (the patch-store substream
extraction, worked in [static-review.md](static-review.md)): the read settles the absence of a leak there, and runtime measurement has to carry
the presence of one here.

# Static review

A race is an ordering assumption that some interleaving breaks. Before any harness, find the
primitives in the diff that carry one, name each assumption, and check it against the code. One
the code cannot settle goes to [runtime-repro.md](runtime-repro.md).

## First-order checks

Each needs only the diff and the file around it.

- **Every promise is awaited or returned.** A promise left floating needs a comment saying why
  its completion order does not matter. A `void` under an `eslint-disable` comment is not that
  reason: the floating call was the race in extension#43636 (multi-SRP social import).
- **No snapshot crosses an await.** A value read before an `await` and written after it is
  re-read, or the read and the write share one lock.
- **The lock is acquired before the read it protects** and released on every path.
- **A listener is registered at the moment the snapshot it must not miss is taken**, not
  earlier and not later.
- **An effect's cancel flag is a `let` local to each run**, never a ref shared across runs.
- **A second UI surface can act in the same window.** Name every tab, side panel or popup that
  can call the same background method while the operation is pending.

## Cues

Each link opens the line as it stood before the race was fixed.

| Cue in the diff | Assumption that breaks | Check |
| --- | --- | --- |
| **Superseded result applied.** An async result written with no check that its request is current: [`useTransactionInsightSnap.js#L46`](https://github.com/MetaMask/metamask-extension/blob/0511d6f0b1b5f34943ea528b11cd2d3b0e982d5b/ui/hooks/flask/useTransactionInsightSnap.js#L46), [`quotes.ts#L53`](https://github.com/MetaMask/core/blob/0451dab1d600955ab26b78722ba79fdb064d8dbd/packages/transaction-pay-controller/src/utils/quotes.ts#L53) | The last response to resolve belongs to the newest request | A cancel flag per run, an `AbortController` per request, or a re-check of the current id |
| **Snapshot before an await.** A field captured, then awaits, then a write: [`index.js#L269`](https://github.com/MetaMask/metamask-extension/blob/165666b315c0a6d4b2b03f6b8858e8e24c5ea1d2/app/scripts/controllers/transactions/index.js#L269); a status set after the await instead of before it: [`index.js#L594`](https://github.com/MetaMask/metamask-extension/blob/e20cf61915397bfd030634806c9c26e626ca8cf3/app/scripts/controllers/transactions/index.js#L594) | The object is unchanged across the await, and nothing re-enters the method before the status flips | Re-read after the `await`; flip the status before it |
| **Lock acquired after the read.** State read at L240, lock taken at L312: [`TokensController.ts#L240`](https://github.com/MetaMask/core/blob/014a78a9cca70233ab719bbe0f2d713349e9dbaa/packages/assets-controllers/src/TokensController.ts#L240) | The state read is inside the lock | Move the acquire above the read |
| **Lock not released on error.** `releaseLock` taken, then awaits with no `try`/`finally`: [`nonce-tracker.js#L51`](https://github.com/MetaMask/metamask-extension/blob/77dc75c9b1889699fe44db1fbcda4587d58bd665/app/scripts/controllers/transactions/nonce-tracker.js#L51) | Every path after the acquire releases | `finally` around the release |
| **Lock held across unbounded I/O.** `return await callback(keyring)` inside `withKeyring`, where the callback reads a hardware device: [`metamask-controller.js#L9132`](https://github.com/MetaMask/metamask-extension/blob/0f5ef841a33b71fcaa454d91addfd2ea4594cfd0/app/scripts/metamask-controller.js#L9132) | The read inside the lock finishes promptly | Read outside the lock, with a timeout |
| **Lock too narrow.** An operation that must exclude another runs unlocked, or the lock is released between two calls: [`metamask-controller.js#L8732`](https://github.com/MetaMask/metamask-extension/blob/31eba9b0476c583a5cbdb6f047adb302afcfc20a/app/scripts/metamask-controller.js#L8732), [`actions.ts#L403`](https://github.com/MetaMask/metamask-extension/blob/5418dedc88737e48c589dcbb895cd44cb7e1fb79/ui/store/actions.ts#L403) | Nothing runs between the two steps | One lock over both steps and every operation that must not interleave with them |
| **A boolean counts concurrent holders.** The doc comment says "`isBlocked` is not concurrent safe": [`rpcBlockingMiddleware.ts#L19`](https://github.com/MetaMask/metamask-extension/blob/7317eee75e2e7c5d591bc8c75fc7d49315cf76fb/app/scripts/lib/rpcBlockingMiddleware.ts#L19) | One blocker at a time | A set or counter per holder |
| **State published before it is complete.** A listener registered in the constructor and the snapshot taken later: [`PatchStore.ts#L28`](https://github.com/MetaMask/metamask-extension/blob/79e6640989c98e4ebefb1b77b7b33a5e48f829c2/app/scripts/lib/PatchStore.ts#L28); a derived map rebuilt after the state update that `stateChange` subscribers read: [`NetworkController.ts#L1639`](https://github.com/MetaMask/core/blob/d6a4c8fd340edd6ebc5aedf350af0834ccf4d5a5/packages/network-controller/src/NetworkController.ts#L1639) | Subscribers see the state only once it is whole | Publish once, when complete; start the listener where the snapshot is taken |
| **Effect lifecycle.** A shared `cancelledRef` reset on every run: [`useOHLCVRealtime.ts#L194`](https://github.com/MetaMask/metamask-extension/blob/29a325c8c06b1486f26be4e26d1494fa60420d31/ui/pages/asset/components/chart/useOHLCVRealtime.ts#L194); unmount cleanup moved into an effect with deps: [`useMultiPolling.ts#L67`](https://github.com/MetaMask/metamask-extension/blob/0230847b1e876c6c12181603937ed50f16e49990/ui/hooks/useMultiPolling.ts#L67) | The cancel flag belongs to one run; cleanup runs only on unmount | A flag per run; deps matching what the effect reads and when cleanup must run |
| **Side effect ordered against an await or teardown.** `await disableMetametrics()` before `trackEvent`: [`metametrics-item.tsx#L68`](https://github.com/MetaMask/metamask-extension/blob/ccdb492dba512236c32a708db18d46937258b859/ui/pages/settings-v2/privacy-tab/metametrics-item.tsx#L68); a preference persisted after `sidePanel.open`: [`actions.ts#L4368`](https://github.com/MetaMask/metamask-extension/blob/83aabc9a8bbb3238626aa44483483d8ab39a2658/ui/store/actions.ts#L4368) | The effect lands before the step that disables it or closes the surface | Do the effect first |
| **Unawaited promise.** `updateSecurityAlertResponse({` with no `await`: [`metamask-controller.js#L5164`](https://github.com/MetaMask/metamask-extension/blob/4d5940ec6368afc648db2d8859c6e8586ec589e1/app/scripts/metamask-controller.js#L5164); fire-and-forget under `no-void`: [`metamask-controller.js#L5111`](https://github.com/MetaMask/metamask-extension/blob/e9592dacc9f7153c6f862bcc415008ac4bc13808/app/scripts/metamask-controller.js#L5111) | The update completes before the next request reads it | `await` it, or gate the dependent work on the state it needs |

A sort can replace a meaningful order with no concurrency involved: a sort added over a list
whose order was nonce order
([`transaction-list.component.js#L221`](https://github.com/MetaMask/metamask-extension/blob/2a1c0e23ebb8cb2df0b11a203c8decee694d70c1/ui/components/app/transaction-list/transaction-list.component.js#L221)).
A debounce with no `maxWait` never flushes while updates keep arriving
([`metamask-controller.js#L472`](https://github.com/MetaMask/metamask-extension/blob/123f62f3579f7d5d11d953027eaf4e855f412469/app/scripts/metamask-controller.js#L472));
that is one case, not yet a pattern.

## Output

```
Race review — <change>
FINDING <primitive> at <permalink>
  assumes:     <ordering assumption>
  breaks when: <interleaving, naming the second actor>
  settle:      <the change that removes it> | runtime proof
OK      <primitive> at <permalink>: <the line that settles it>
Examined: <N> of <M> race-prone primitives the diff adds or alters
```

Every site is a permalink pinned to a commit sha.

## Hand-off to the runtime proof

Hand [runtime-repro.md](runtime-repro.md) any assumption that depends on runtime semantics (a
microtask against a timer, what an `AbortController` cancels), any overlap the code cannot rule
out, and any ordering guarantee a fix must prove. A fix's own test is not
that proof: a fix can add no race test, or add one that passes without ordering the race.

A sort-order finding, or a side effect called in the wrong order, needs no forced interleaving.
Its test asserts the order of the two calls: the test in extension#41784 (metametrics setting
event order) asserted only that the event was sent.

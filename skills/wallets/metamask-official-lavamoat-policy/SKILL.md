---
name: lavamoat-policy
description: >
  Triage a LavaMoat policy change for least privilege: which newly granted capabilities can be
  dropped or narrowed without breaking anything, found by reading each grant's use at the
  installed version to see what has to hold for our code to reach it and how much of the API it
  hands over, with the removal test proposed for the policy owners to run. Never an
  accept/reject verdict. Use on any change that edits a
  `lavamoat/**/policy.json` or `allowScripts`, or adds, removes or bumps a dependency that ships
  in the extension bundle, since the policy diff follows from that whatever the task is about.
  Also on /mms-lavamoat-policy, or when asked about a grant, scuttling, or why a package needs a
  global or builtin. The engine behind `supply-chain-audit`'s capability-containment lane.
maturity: experimental
---

# /lavamoat-policy

The job is least privilege: which grants can be dropped. Detection is LavaMoat's, and a
call-site search on a statically generated policy cannot come back negative.

`@metamaskbot update-policies` regenerates the `policy.json` files and CI's
`validate-lavamoat-policies` fails the build if the committed policy drifts from that
regeneration, so the bot's delta is the input. The policy comes from **static analysis** rather
than from observing a run: `lavamoat-tofu` parses each module with `@babel/parser` and records
global and builtin references (`inspectGlobals` / `inspectImports`,
[generatePolicy.js](https://github.com/LavaMoat/LavaMoat/blob/f5e52ab457c16c3aea72cc8a9dd0833547dd7d2c/packages/core/src/generatePolicy.js)).
A grant means the identifier is textually present in a parsed module, so "each addition has a
call site, therefore each is justified" reports N of N every time.

What `policy.json` does not record is what the code does with the capability, or how much of the
module it touches, and that discarded half is what a reviewer needs. An identifier surviving
into the bundle also says nothing about whether our usage reaches it, which a runtime trace
would have shown, so removal candidates are common. What makes one a candidate is its gate: the
condition that has to hold for our code to reach the read, such as a config flag nobody sets or
a branch our usage never takes. So for each grant, find the gate and sort:

| label | what puts a grant there |
|---|---|
| `candidate` | nothing on our path executes the read → propose the test |
| `candidate`, at a cost | only a convenience or error-detail path executes it → name the cost |
| `no gate found` | our path executes the read and the reading found no gate → say so briefly and move on |

The lead is the first two rows plus anything the reading turned up that bears on security.
`no gate found` grants still each get a row in the capability → call-site table (step 6),
but not paragraphs.

> **Falsifier.** A grant you marked `no gate found` that a build with it removed still passes.
> The test is cheap and it is the only thing that settles the question: drop the grant from the
> resource, rebuild, run the relevant e2e.
>
> **Run it yourself whenever the steps are clear enough to run.** A removal candidate handed
> over untested asks the reviewer to do the work that would settle it, and most of them will
> not, so the finding sits. A build that passes with the capability removed converts
> `candidate` into a demonstrated non-breaking reduction, and that is a different object: it
> can be merged rather than considered. Publish the run as the evidence, not the conclusion
> drawn from it.
>
> Hand the test over only when you genuinely cannot run it: a variant needing credentials you
> do not have, an e2e suite the environment cannot host, a policy whose regeneration needs CI's
> toolchain. Say which of those it is, since "propose the test" as a default is the failure
> mode this replaces.
>
> **Exercise the capability, not the app.** A build that compiles, or an app that boots, with the
> grant removed shows only that nothing on the startup path needed it. Most grants are not on the
> startup path (that is usually *why* they look removable), so "it still builds" is the null you
> should expect either way, and it is not evidence. Name the scenario that would actually execute
> the read: the error path that formats a `span.url`, the source-map write, the importer resolving
> a relative `@use`, the config flag that turns the feature on. Then run that.
>
> **And prove the arms differ before believing either.** Two things, both cheap. That the
> effective policy really changed: merge the override into the base and print the resource,
> rather than assuming an edit took. And that a fully-denied arm actually *fails*. If denying
> everything still passes, the grant is not enforced on that path, and no arrangement of arms on
> that path can tell you anything. Report that: "this suite does not arbitrate this grant" is a
> real finding, and more useful than a green you cannot cash.

**Corollary: the reading is where the real findings come from.** Locating each call site means
reading the code that uses the capability, and that is when genuine issues surface: unbounded work
on remote input, a decode path with no size cap, a feature-detection fallback that makes a grant
droppable. Those observations are worth more than the grant inventory. Lead with them.

## Method

1. **Take the diff from LavaMoat; don't re-derive it.** The bot's `update-policies` run
   produces the authoritative delta and CI enforces it. Your input is the list of
   newly-`true` grants per package, not a hand-rolled scan. (`scripts/policy-audit.py` turns a
   base/head policy pair into that list as a worklist. It enumerates, it does not classify.)

   **When no current CI policy exists, regenerate locally. That is the fallback, not a
   competing method.** The bot hasn't run, the branch is unpushed, or a variant CI didn't
   cover: `yarn webpack:lavamoat:policy:build` (`:mv2` / `:mv3`) produces the same base/head
   pair to feed step 2. Note what changes and what doesn't: the *worklist* is equally valid,
   but its **provenance is weaker**: it reflects your node version, OS, and lockfile
   resolution rather than CI's. Say which source the diff came from when handing the
   justification over, and re-check against the bot's policy once it runs. Never regenerate
   locally *in preference to* an available CI policy; that re-does a trusted machine and
   substitutes a less reproducible artifact for a more reproducible one.

2. **Know what denial actually does before you reason about it.** An ungranted global is **absent
   from the package's endowments and reads as `undefined`**, and does not throw.
   `getEndowmentsForConfig` collects `whitelistedReads`, `makeMinimalViewOfRef` builds an object
   holding only those, and a `false` value simply keeps the path out of that list
   ([endowmentsToolkit.js](https://github.com/LavaMoat/LavaMoat/blob/f5e52ab457c16c3aea72cc8a9dd0833547dd7d2c/packages/core/src/endowmentsToolkit.js#L101-L162)).
   This is the whole basis of the analysis, so get it right: **do not confuse per-package
   `globals` policy with scuttling**, which is a separate root-realm mechanism.

   The consequence is what makes denial testable: a package that reads a global behind a
   `globalThis.X || <fallback>` guard **keeps working when denied**, because the read yields
   `undefined` and the fallback engages. A feature-detection shim is therefore evidence *for*
   removability, not against it.

3. **Read each grant's call site, then ask what executes it under our usage.** Read the
   dependency's code *at the version being installed*. Locating the use is the start, not the
   answer; the question the reading has to settle is whether anything on our path runs it. Look
   for the gate: a config flag (`BigNumber.set({CRYPTO:true})`), an API we never call
   (`.random()`), a feature-detection fallback, a branch keyed on a payload type we never send
   (`data instanceof Blob`, which *does* break when denied, since `instanceof undefined`
   throws), an error-only path. A gated read whose gate we never open is a removal candidate.

   Check reachability from *our* side too, not just the dependency's: does our code subscribe to
   the feed, import the subpath, take that option? A capability behind a feature we don't use is
   the cleanest removal candidate there is, and a capability behind one we *do* use is
   `no gate found`, which is worth one line and no more.

4. **Record what each grant reaches versus what it uses: breadth is the usual finding.**
   Reachability and width are independent. "Nothing calls it" finds removable grants and says
   nothing about a grant that *is* called and hands over far more than the call needs. LavaMoat
   grants whatever path you name, and
   [dotted sub-paths are supported](https://github.com/LavaMoat/LavaMoat/blob/f5e52ab457c16c3aea72cc8a9dd0833547dd7d2c/packages/core/src/endowmentsToolkit.js#L101-L162)
   for globals and builtins alike, and the extension's own override already grants
   [`crypto.getRandomValues` to `copy-webpack-plugin>serialize-javascript`](https://github.com/MetaMask/metamask-extension/blob/b1bca3855bab7a078bd1ba7f3268db76fedce759/lavamoat/webpack/build/policy-override.json#L25-L30)
   rather than bare `crypto`. So put each grant's used surface next to its call site, and when a
   grant is wider than its use, name the narrowest path that covers every call: `crypto.getRandomValues`
   not `crypto`, `node:url.fileURLToPath` not `node:url`, `document.visibilityState` not `document`.
   A bare global whose only use is one property is a finding even though it is reached.

   Name the exploit-relevant grants present: code loading (`eval`, `Function`, `importScripts`,
   `WebAssembly`, `Worker`, `Blob`+`createObjectURL`), network (`fetch`, `XMLHttpRequest`,
   `WebSocket`, `sendBeacon`, `postMessage`), crypto/storage (bare `crypto`, `indexedDB`,
   `localStorage`, `chrome.storage`), UI/navigation (`clipboard`, `window.open`, `location`,
   `document`, `chrome.tabs`), Node builtins (`child_process`, `fs`, `net`, `http`, `vm`), and
   **hand them over without assessing them**. Do not explain what an attacker could do, do not
   rank them. That is threat-model work owned by someone else.

   Do not inflate benign grants to look like findings. `clearTimeout` takes a timer id and cancels
   it; it confers no reach. A reachable grant can still be wider than its use: `crypto` reached
   only for `getRandomValues` is a finding whether or not the read is gated.

5. **Cite it at a pinned tag, not a branch head.** A permalink to `…/blob/<tag>/<file>#Ln` is
   immutable; a branch-head link drifts out from under the citation. The permalink *is* the
   evidence: a reader clicks it and lands on the code, convinced without re-running anything.
   "It needs X" retyped into a table proves nothing about provenance.

6. **Lead with removal candidates and anything security-relevant, then give the full table.**
   Open on what can be dropped and what the reading turned up, not on an inventory. Outside the
   exceptions under Output, every grant still gets its own row in the capability → call-site
   table, `no gate found` ones included: that mapping is what a reviewer came for, and such a
   row is one short row, not a reason to merge it into prose with its neighbors. **Removed
   grants get their names only** (`WebSocket` and `CustomEvent` are removed by this bump), with no
   table and no justification column, since a removal reduces capability and needs no defense. The
   exception is a removal that is itself interesting: one that was load-bearing implies a
   behavior change worth a sentence.

   Target a few hundred words of *prose*; the table does not count against that and must not be
   compressed to hit it.

   **The accept/reject call belongs to the human reviewer; never write it.** No `accept`
   column, no `REJECT`, no "Verdict: safe to take", no check or cross marks. Those words do
   the reviewer's deciding for them and anchor the judgment before they have read the
   evidence, and if the call is wrong, it is wrong in a document that looks authoritative.
   State what the code does with the capability as a fact about the call site ("this reads the
   global on every exception path"). Do not characterize risk: no severity words, and no
   summary of what a grant cannot
   reach. State findings and open questions, and let the reviewer conclude.

   **A grant with no locatable call site is a real finding, and rare.** On a generated policy it
   usually means the identifier is present but the generator saw it in a path you haven't found.
   Say what you searched rather than implying nothing uses it.

7. **Put it where the policy is reviewed, but do not tag anyone.** Post the justification as a
   comment on the PR carrying the `policy.json` change, so it lands in front of the people who
   own the policy rather than standing as a unilateral assertion elsewhere.

   **Show the full comment body in the response before running `gh pr comment`.** The permission
   prompt renders the command, not the `--body-file` contents, so approving it blind is approving
   unseen text published under the user's name. Paste the table and prose inline first, then ask
   whether to post it on that PR, and post only on the user's explicit yes. Naming the scratchpad
   path instead of showing the text is the same failure.

   **Do not add `cc @MetaMask/policy-reviewers`, or any `@`-mention, unless the user asks for
   it in this session.** Authorization to post a comment is not authorization to notify a team,
   and this step being written into the skill does not supply that authorization; editing the
   comment afterwards does not un-send the ping. Draft without the tag, post, then offer the cc
   line as a separate ready-to-paste suggestion.

8. **One reason covers the variants.** Extension builds carry several policy files
   (`lavamoat/webpack/{mv2,mv3}/{beta,experimental,flask,main}/policy.json`). When the grant
   delta is identical across them, a single justification covers all. Confirm the identity
   once. A grant that appears in one variant and not others is itself a question.

## Output

**The capability → call-site table is the deliverable. Never dissolve it into prose.**
One row per grant, every grant, except in the two cases below, with its permalink, its used
surface and its breadth in the row. A reviewer scans the column, not paragraphs: 11 rows is
denser and faster to read than three paragraphs carrying the same 11 facts, so the table *is*
the trimmed form. Prose around it is what gets cut.

**A grant on an `@metamask/*` package gets no finding section.** It appears in one line naming
what changed, unless it reaches a capability that no existing entry for the same package holds.

**A run with nothing to lead with is a short report.** When a run turns up no `candidate`, no
grant wider than its use and nothing bearing on security, the output has no capability →
call-site table. With nothing at all to report, say that in a sentence and stop. Grants that are
standard for their package (`crypto` on `uuid`, `URL` on a parser) are not named: the package
needs them, and naming them is inventory, not triage.

**Present findings; do not explain the mechanism.** Reviewers here know what a LavaMoat policy is,
what the bot does and what CI enforces. Restating it spends their attention on what they already
know. No paragraph on why call-site search is tautological, no methodology section. Open on what
was found.

```
<!-- LAVAMOAT_DILIGENCE_START -->
> Trial run of an automated LavaMoat policy diligence pass: each newly granted capability
> read against its use at the installed version. No accept or reject call.

LavaMoat grants — <package> <old> -> <new>

<one line naming the findings: which grant is wider than its use, which look stale>

| capability | surface used | what it does | breadth |
|---|---|---|---|
| <cap> | <the members actually called, counted> | <what the code does, permalinked per boundary> | wider than its use — <narrowest path covering every call> |
| <cap> | <members> | <what it does> | <n of m members, and any property of the API worth stating> |
| <cap> | not referenced at any spelling | — | candidate — <why it is now unreferenced> |
…every grant gets a row…

<recommended override diff — see below>

Test: <edit the resource, regenerate, run the suite>.
Loose ends: <what you could not settle, and what would make a row wrong>
Removed: <cap>, <cap>.        ← names only, no table, no justification column
<!-- LAVAMOAT_DILIGENCE_END -->
```

The marker pair is not decoration: a re-run replaces the region between them instead of
appending a second comment. Keep the name distinct from any other tool's marker pair, or that
tool's re-run overwrites this region.

Order is the point: the lead names the findings, the table carries them, the diff makes them
actionable. Post it on the PR carrying the `policy.json` change, untagged.

**End with a diff a reviewer can apply, not a description of one.** Every narrowing or removal in
the table gets a fenced `diff` block against the matching
`lavamoat/webpack/<variant>/policy-override.json`, because that is the file a human edits. The
generated `policy.json` is regenerated and would lose the change. Prose like "could be narrowed to
`node:url.fileURLToPath`" makes the reviewer translate; a diff makes it a decision.

```diff
   "resources": {
+    "sass-loader": {
+      "builtin": {
+        "node:url.fileURLToPath": true,
+        "node:url.pathToFileURL": true,
+        "node:url": false
+      }
+    },
```

Dotted paths already work in these files: `copy-webpack-plugin>serialize-javascript` is granted
`crypto.getRandomValues`, not bare `crypto`. Cite that precedent rather than asserting support.

**Runtime claims need a runtime artifact.** A permalink witnesses what a line says; it does not
witness what *you ran*. "The tarball's complete specifier set is X", "byte-identical across all 8
policy files", any grep or `npm pack` result: those are claims about a local run, and the reader
cannot check them. Publish the output next to the exact command or script that produced it and
link both, since a prose description of the method is not provenance. Otherwise state the claim
as the search it was ("searched N files, found no match") rather than as a property of the
package. Bare integers in prose need the same treatment: a reader who cannot trace "14 call
sites" to something shown is being asked to take it on trust.

## Worked example: [metamask-extension#42867 (upgrade `@sentry/browser` to 10.38.0)](https://github.com/MetaMask/metamask-extension/pull/42867)

The bump added grants across the `@sentry/*` subtree; the bot produced the diff and CI
enforced it, and detection was never in question. On `mv2/main/policy.json` a reviewer questioned
two grants: *"I wonder what it's using this for. Likewise for `importScripts`."* Each was
answered with the upstream line, pinned to `10.38.0`:

- **`WebAssembly`** → the event builder's `isWebAssemblyException` check, which runs on *every*
  exception (defined L165, called on the exception path L186 and L203):
  `https://github.com/getsentry/sentry-javascript/blob/10.38.0/packages/browser/src/eventbuilder.ts#L163-L168`
- **`importScripts`** → the profiling utils' main-thread detection at module scope
  (`typeof importScripts === 'undefined'`):
  `https://github.com/getsentry/sentry-javascript/blob/10.38.0/packages/browser/src/profiling/utils.ts#L33-L34`

Both run unconditionally, on the exception path and at module scope. Both reads also sit behind
a `typeof` check, the feature-detection fallback step 3 looks for, so the reading does not settle
whether either grant is needed, and the removal test does. That is the useful conclusion: *not*
"each grant has a reason" (it always will) but "here is the unconditional path each one runs on,
and here is the test that settles it."

**Counter-example from [metamask-extension#45024 (upgrade `@metamask/perps-controller` to
v10)](https://github.com/MetaMask/metamask-extension/pull/45024).** An earlier policy comment
on it reported
"11 additions, 11 reasons, each resolving to a line" as its headline. Tautological: the policy
is generated by static analysis, so the count was guaranteed. Reading for *gates* instead surfaced the
actual findings: `crypto` on `bignumber.js` is reachable only via `BigNumber.set({CRYPTO:true})`
or `.random()`, neither of which the consumer calls, so it is a removal candidate; and the
`DecompressionStream` grant sits on a `fastAssetCtxs` decode path that inflates remote input
with no size cap. Same reading, same permalinks: the first framing hid both.

## Scope: what this skill is NOT

This covers **capability containment only**: what a dependency is *permitted to reach* under
LavaMoat, and whether each new permission has a reason. It says nothing about whether the
dependency is *known-vulnerable* or *behaving maliciously*: those are different questions with
different detectors and different falsifiers, and they live in `supply-chain-audit`:

| question | detector | skill |
|---|---|---|
| does this dep now reach a capability it didn't? | LavaMoat policy diff | **this skill** |
| is this dep version known-vulnerable? | `yarn npm audit`, advisories | `supply-chain-audit` |
| is this package behaving maliciously / newly-authored / install-scripted? | Socket Security | `supply-chain-audit` |

A clean policy diff does not mean a safe dependency, and a known CVE does not show up as a new
grant. Run the umbrella skill when the question is "is this bump safe"; run this one when the
question is "why does it need that".

## Called by supply-chain-audit

`supply-chain-audit` delegates its capability-containment lane here. Engine helper:
`scripts/policy-audit.py`. Usable standalone whenever a policy grant needs a reason.

## Background: extension messaging and isolation

Containment questions on this codebase keep running into the same few architectural facts, and
the intuitive answer is reliably the wrong one: whether a page can reach a background listener,
whether a port-based content script is in a `runtime.onMessage` sender set, whether an ISOLATED
content script carries the LavaMoat runtime, and whether scuttling can be disabled for one chunk
without affecting its neighbors.

They are written down, each checked against the repo, in the installed
`knowledge/extension-messaging-and-isolation.md`.
Read it before concluding that a sender check, a world boundary, or a manifest key does or does
not hold. The reviewer checklist at the end of that file is the short version.

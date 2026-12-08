---
name: supply-chain-audit
description: >
  Decide whether a dependency change is safe to take, across the detectors that each answer part
  of it (Socket Security, `yarn npm audit` advisories, lockfile and manifest diffs, LavaMoat
  grants via `lavamoat-policy`) and what no upstream scanner sees: yarn patches, `resolutions`,
  `npmAuditIgnoreAdvisories`, CI actions on mutable tags, and yarn plugins. Use on any change that
  touches `package.json`, `yarn.lock`, `.yarnrc.yml`, `.yarn/patches/`, a `resolutions` entry or a
  workflow's `uses:` ref, whatever the task is about, and not only when asked whether a bump is
  safe. Also on /mms-supply-chain-audit, or a Socket or audit finding to triage. Detection belongs
  to the tools; the job is disposition.
maturity: experimental
---

# /supply-chain-audit

**"Is this bump safe?" is not one question.** A dependency can be free of known CVEs and still
reach `child_process` for the first time. It can have a clean policy diff and ship a
newly-added install script from a maintainer who joined last week. Each detector answers a
different question and is blind to the others, so a single green check is never the answer.

> **Falsifier.** Any lane's finding left unaccounted for: a Socket alert nobody dispositioned,
> an advisory with no upgrade path or accepted-risk note, a capability grant with no call site.
> An unexplained finding is the output, not a nit to wave through.

## Lanes

| question | detector | disposition |
|---|---|---|
| what actually changed? | lockfile / `package.json` diff | direct vs transitive; resolution swaps; version range widening |
| known-vulnerable? | `yarn npm audit`, GitHub advisories, Dependabot | fixed-in version, or an explicit accepted-risk with reachability |
| behaving maliciously or anomalously? | **Socket Security** | per-alert disposition — see below |
| new capability reached? | **LavaMoat** policy diff | **delegate to `lavamoat-policy`** |
| install-time code execution? | `allowScripts` in `package.json` (`@lavamoat/allow-scripts`) | a newly-`true` entry is a finding in its own right |
| **is dependency source modified in-repo?** | **`.yarn/patches/*.patch`** | read the diff — see below |
| **is a version being forced?** | **`resolutions`** in `package.json` | inside the advisory's affected range? stubbed out? |
| **are findings being suppressed?** | **`npmAuditIgnoreAdvisories`** in `.yarnrc.yml` | every entry needs a reason and the condition that retires it |
| **does untrusted code run in CI?** | **`uses:` pinning** in `.github/workflows` | third-party actions pinned to a full SHA, not a mutable tag |
| **does untrusted code run at install?** | **`.yarn/plugins/*.cjs`** + their `spec:` URLs | committed bundle reviewed; spec pinned, not `main` |

## The five lanes no upstream scanner covers

Socket, `audit`, and LavaMoat all examine the dependency **as published**. The last five lanes
in the table above are things *your own repo, or your CI,* does around dependencies afterwards,
so no upstream scanner sees them. Their sizes move with every dependency PR, so measure them on
the commit under review, from the repo root:

```sh
ls .yarn/patches | wc -l                    # patch files
for f in .yarn/patches/*.patch; do          # patch files package.json no longer references
  grep -qF "$(basename "$f")" package.json || echo "$f"
done
jq '.resolutions | length' package.json     # resolutions
grep -cE '^ +- [0-9]+$' .yarnrc.yml         # npmAuditIgnoreAdvisories advisory IDs
grep -c '(deprecation)' .yarnrc.yml         # ignored deprecations
grep -rhE '^ *-? *uses:' .github \
  | grep -vE "uses: *[\"']?(\./|actions/|github/|MetaMask/)" \
  | grep -vE '@[0-9a-f]{40}'                # third-party actions not pinned to a SHA
```

The figures below are examples from `metamask-extension` at
[`a08f9fa`](https://github.com/MetaMask/metamask-extension/tree/a08f9fa407250a966c4e1346ad72a4108ab682b5):

- **Yarn patches — 55 files, 46 applied.** The other 9 are files no `package.json` entry
  references, so they never apply. A bump that re-makes a patch for the new version deletes
  the old file. The package can be clean at every scanner and still
  execute your patch. **Read every patch diff on change**, the same way you'd read a diff to
  `app/`. A patch that grows beyond its stated purpose, or touches a file unrelated to the bug it
  works around, is the finding. **Each patch names its removal trigger where a reviewer can
  check it**: in the patched source, or in its entry's `description` in
  `.vscode/package.json-schema.json`, which is where `metamask-extension` documents
  `resolutions` and patches. The trigger names the upstream release, version or PR that retires
  the patch. The three tar 8 patches from
  [metamask-extension#48464 (fix all audit advisories except `react-router`)](https://github.com/MetaMask/metamask-extension/pull/48464)
  carry `TAR8-WORKAROUND (n/3)` comments that retire them when `@metamask/foundryup` and `node-gyp` release tar 8 support and say how to
  remove them. An unattributed patch is technical debt with a security surface.

  **A patch or narrow bump that takes a newer upstream fix is diffed against the upstream
  change it claims to carry**: the patch against the upstream commit or PR, a bump against the
  diff between the two release tags, since a release carries every commit since the last one.
  The `@lavamoat/webpack` 3.0.2 patch from
  [metamask-extension#48501 (stabilize generated LavaMoat Webpack policy notes)](https://github.com/MetaMask/metamask-extension/pull/48501)
  adds the one `policyGenerator.js` line that
  [LavaMoat/LavaMoat#2172 (make generated policy notes deterministic)](https://github.com/LavaMoat/LavaMoat/pull/2172)
  adds, and that PR was still unmerged on 2026-12-07. The 3.0.1 to 3.0.2 bump in
  [metamask-extension#48438 (bump `@lavamoat/webpack` for indexed module resource lookups)](https://github.com/MetaMask/metamask-extension/pull/48438),
  taken for one lookup fix, also carried `fix(webpack): handle moduleID/path duplication
  scenarios at build time`, the new build failure that PR lists under Breaking changes.

- **`resolutions` — 181 entries.** Forcing a version across the tree. **Judge a pin against the
  advisory's affected range, not only its fixed version.** A pin below the first patched version
  is correct when it sits outside the range: `depcheck@npm:1.4.7/minimatch: ^5.1.6`, added by
  the same audit-fix PR because minimatch 11 broke `depcheck`, is below 11.0.1 and outside
  [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) (`>= 7.0.0, < 11.0.1`).
  A pin inside the range is the finding. Read the range with
  `gh api /advisories/<GHSA-id> --jq '.vulnerabilities[] | [.package.name, .vulnerable_version_range, .first_patched_version] | @tsv'`.
  A resolution added to clear an advisory is tested by removing it: re-run `yarn npm audit`
  and the advisory returns, as that PR records for each of its seven. The other failure mode is
  outright substitution, which `metamask-extension` uses on three packages mapped to
  `npm:npm-empty-package@1.0.0` to neutralize them. Substitution is legitimate and deliberate,
  but it means **"same version range" does not imply "same code"**, so treat a resolution change
  as a dependency change and re-run the lanes on it.

- **`npmAuditIgnoreAdvisories` — a suppression list.** Entries here are accepted risks by
  definition: 11 advisory IDs and 6 deprecation entries, each carrying a comment that names the
  advisory and the reason. Three of the 11 also name the condition that retires them (two on a
  React Router upgrade, one on a patched `picomatch`, with a tracking issue); the other eight
  name no condition, and none of the 17 names an owner. An ignore list nobody revisits converts
  a finding into silence. **For an advisory no release in the repo's major line fixes, check two
  things together**: either a code mitigation that keeps the vulnerable path unreachable, with
  tests that fail when it is reverted, or a stated reason the path is already unreachable; and
  one ignore entry per advisory whose comment names a checkable retiring condition, a version or
  a release rather than a promise to follow up.
  [metamask-extension#48455 (block React Router ReDoS from repeated slashes in links)](https://github.com/MetaMask/metamask-extension/pull/48455)
  is the shape. React Router 6 has no fix for the slash-run ReDoS or the tab-character open
  redirect. For the ReDoS, the UI collapses slash runs before the router reads the hash path and
  refuses content links whose path contains `//`; the redirect is reachable only from route
  loaders and actions, which the extension does not define. Both entries end `Remove this entry
  when React Router is upgraded to 7.18.3 or later` with a tracking issue.

- **CI action pinning — all 8 third-party actions are SHA-pinned.** The MetaMask org's Actions
  policy blocks unpinned or non-allowlisted third-party actions at workflow dispatch, and allows
  GitHub-owned (`actions/*`, `github/*`) and `MetaMask/*` actions by tag. On a diff, the lane's
  question is whether a `uses:` line adds a third-party action, and whether that action is
  pinned to a full 40-char commit SHA.

- **Yarn plugins execute at install with full privilege.** Three `.cjs` bundles are committed,
  so the committed bytes are what runs, and the two carrying a `spec:` URL point at
  `raw.githubusercontent.com/.../main/...`, a moving branch. Re-importing pulls whatever `main`
  holds that day. Pin the spec to a tag or SHA, and review the bundle diff when it changes.

**Also consider `enableHardenedMode`** (Yarn 4), unset in `metamask-extension` at that commit.
It validates resolutions and checksums against the registry, and is designed for exactly the
untrusted-PR case. And leave `checksumBehavior` at its default (`throw`): a checksum mismatch
means the registry served different bytes for a version you already resolved, which is a signal,
not a nuisance.

Run the lanes the change actually touches. A lockfile-only bump of a build-time dev dependency
does not need the same treatment as a new runtime dependency in the wallet's hot path, but
say which lanes you ran and which you skipped, and why.

## Method

1. **Establish what changed before assessing it.** Direct bump, transitive pull-through, or a
   *resolution swap* (same range, different resolved package)? A resolution swap in the
   lockfile can mean the dependency was replaced rather than updated. A policy path that changes
   while the package stays the same (`a>b>pkg` becoming `pkg`, or `pkg` becoming `a>pkg`) is the
   generator re-deriving the name, since it names a package by its shortest path. It is not a
   change to report. Flag one where the new path runs through a package that is third-party or
   newly introduced.

2. **Take each tool's findings as the worklist; don't re-derive them.** Socket, audit, and
   LavaMoat all run in CI and are trusted machines. Re-implementing their detection by hand
   re-does work and produces a less reproducible artifact. Your input is their output.

3. **Prefer the CI-generated artifact over a local regeneration.** Where a bot regenerates
   something (policies especially) and CI enforces drift, that committed artifact is
   authoritative. Regenerate locally only as a **fallback** (bot hasn't run, branch unpushed,
   variant not covered), and note that the provenance is weaker (your node version, OS, and
   lockfile resolution, not CI's). Re-check against the bot's artifact once it runs.

4. **Disposition every finding; the reason is the deliverable.** For each alert or advisory:
   what the tool flagged, whether it is reachable from how *this* project uses the package, and
   the outcome — fixed by upgrading to X, accepted with a stated reason, or blocking. Socket's
   common alert classes need different reasoning: `install scripts` (what does it run, at whose
   trust level), `new author` / `low download count` (typosquat and takeover surface),
   `network access` / `filesystem access` in a package with no business doing either,
   `obfuscated code`, `protestware`. A tool's severity is an input to that judgment, not a
   substitute for it.

5. **Cite at a pinned version, not a branch head.** Every claim about what a dependency does
   resolves to a permalink at the version being installed. A branch-head link drifts out from
   under the citation; the permalink *is* the evidence, because a reader clicks it and is
   convinced without re-running anything.

6. **Hand it to the owners.** Post the disposition where the people who own the dependency
   read it, not as a unilateral assertion. This skill produces a justification for humans to
   act on; it does not approve anything.

## Capability containment → `lavamoat-policy`

LavaMoat policy grants are a specialized lane with their own method and tooling. **Delegate to
`lavamoat-policy`** and fold its result in as this audit's capability-containment lane.

Do not restate that lane's question as "does each new capability have a call site": the policy
is generated by static analysis, so it always does, and that check cannot fail. The lane's actual
output is a least-privilege triage: which grants are removal candidates (`candidate`, their
gate is never opened by our usage), which are candidates at a stated cost, and which show no gate
(`no gate found`), plus anything the reading turned up bearing on security. Carry those
findings through; do not compress them to a pass/fail.

Keep the boundary straight in the writeup: **a clean policy diff does not mean a safe
dependency, and a known CVE does not appear as a new grant.** They are independent.

## Output

```
Supply-chain assessment — <package> <old> -> <new>   (<direct|transitive|resolution swap>)
  lockfile/manifest  <what moved, incl. transitives of note>
  advisories         <id> → fixed in <v> | accepted: <reason> | none
  Socket             <alert> → <disposition + reason>        | no alerts
  install scripts    <allowScripts change> | unchanged
  patches            <.yarn/patches touched> → diff read: <purpose, scope ok?>, removal trigger: <release> | unchanged
  upstream fix       <patch or bump> → diffed against <upstream commit, PR or tag range>: <matches | also carries …> | none
  resolutions        <forced/stubbed entries touched> | unchanged
  audit ignores      <npmAuditIgnoreAdvisories added> → reason + retire-when | unchanged
  ci actions         <third-party uses: added> → SHA-pinned? | unchanged
  capabilities       → lavamoat-policy: <candidate: …; no gate found: …>  | no policy change
  lanes skipped      <lane> — <why>
Unresolved: <finding> — <what would settle it>   | none
```

Lead with whatever is actionable — an unresolved finding, a removal candidate, a patch whose
scope exceeded its purpose. Lanes that came back clean are a compact line each, not sections.
**No overall accept/reject verdict and no `@`-mentions**: the disposition belongs to the people
who own the dependency, and tagging them is the user's call, not this skill's. Close on what is
unresolved and what would settle it.

## Related

- `lavamoat-policy` — the capability-containment engine this skill delegates to.
- `assets/dependency-bump-audit` — the other half of *is this bump safe?*: whether the new
  versions break the code of the repo taking the bump, audited against release notes and call
  sites. It fires on
  the same `package.json` and `yarn.lock` diffs this skill does and answers a different question,
  so on a bump PR both apply: that skill rules on behavior, this one on risk.
- `knowledge/extension-messaging-and-isolation.md` — who can reach a background handler, which isolation boundaries actually hold, and what a deeplink signature covers.

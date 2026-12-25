---
name: orbit-upgrade
description: Update Orbit to a newer version, check it worked, and go back if it did not. Load when the user asks to upgrade, update, roll back, or says Orbit stopped loading after an update.
metadata:
  version: 0.1.20-rc.1
  reviewed_against: 0.1.6
  author: Dialectic Atelier AG
---
# Orbit Upgrade
<!-- write-build-only -->
If a tool named here isn't in your list, call `open_tools` with `group` "owner" (packages, limits and what the owner signs) or "settings" (names and connections), then use it. Once setup is done, Orbit lists fewer tools.
<!-- /write-build-only -->
## Before
1. `health_check`: nothing should be mid-action. Wait for unfinished sends (`list_incomplete_operations`).
2. Back up. Copy the state folder (`~/.orbit`, or the folder `ORBIT_STATE_DIR` names) and the host's config entry. The owner's recovery backup (orbit-onboarding) is separate and must already be saved.
3. Run `orbit-mcp doctor` so a problem that is already there is not blamed on the update.
## Update
Homebrew installs update with `brew upgrade`. Other installs use `orbit-mcp self-update`: it downloads the release for this computer, checks it, swaps it in one step, keeps the old one as a `.prev` copy, restarts services and refreshes the bundled guides.
From chat, updating to the newest release or to a newer version the owner names works through the `self_update` tool; the owner does not need a terminal.
<!-- write-build-only -->
Going back to an older or equal version, or to the previous binaries (`rollback`), needs the owner's signature: `self_update` first returns `signing_link` and a `confirm` reference. Name the version in plain words, paste the link in full, then call again with the same `tag` or `rollback`, `confirm` and the signature they paste back. One wallet that controls every Safe set up here must sign. If none does (`no_common_owner`), the owner goes back in a terminal with `orbit-mcp self-update --tag <version>` (or `--rollback`), or on the owner page.
<!-- /write-build-only -->
In the read-only build, going back is the owner's step in a terminal (`orbit-mcp self-update --tag <version>` or `--rollback`).
## Check
1. `orbit-mcp --version`, and `health_check` for the running version. They must agree and be the one asked for.
2. `orbit-mcp doctor`: it checks the binary loads the way a host starts it, and the position database (see orbit-operations).
3. Host entry. If the host still says Orbit failed to load after the swap, doctor says the entry is stale: remove and re-add it with the verified binary path. Config and state are untouched.
4. Packages: `package_health`. Read `docs/BEHAVIOR-CHANGELOG.md` for the new version and report anything that changes what you told the owner.
5. Watchdog: it keeps running through the update, on the version it started with. Restart the watchdog so it runs the new version. After the computer restarts it doesn't come back by itself: `health_check` lists a stopped one under `blocking`; start it again with `prepare_watchdog` for each Safe.
6. Copied host guides: follow `get_guide`, and offer to replace any copy with the stub it returns.
## Expected after an upgrade, not a bug
These look like Orbit faults but are not. When a refusal or failure is one of them, tell the owner which one in one line, and do not report it as an Orbit problem.
1. The app still lists the old tools or an old tool count: it keeps its tool list until it restarts. Restart or refresh the app.
2. `health_check` says an older Orbit acts and this one only watches: an app opened before the update still runs the older Orbit. Close or restart that app; this one takes over within the minute. When both run the same version, that is normal: one app acts and the other watches.
3. `health_check` suggests compacting the history database: normal once old history has been thinned. It is optional; run `orbit-mcp repair-database --compact` while Orbit is not running.
4. `verify_setup` is not ready only because a wait-between-actions setting is missing on a network: a gap in that Safe's setup from before, not new. The next permissions update fixes it.
5. A small swap or repay quote or simulation fails for lack of balance: the Safe's idle balance is too low; no limit is refusing it. Name the balance; do not call it a refusal.
6. The watchdog has no total-loss limit: that is the owner's choice, not a fault.
7. `health_check` shows a stale heartbeat, or feeds marked stale because their data is older than two polls, in the first minutes after the update (a feed is never called fresh on data that old): the new Orbit is still starting its background work. It settles by itself; an action fetches fresh market data first, so nothing is sent on old data. Check again later.
8. After updating, restart the watchdog so it runs the new version: it keeps running, and protecting, through the update. `health_check` says when the running watchdog is from an older Orbit; restart it with restart_watchdog, passing get_watchdog_settings' restart.call_args exactly as given.
9. A call refused with identity_shape_removed: it named the Safe in an older form, which 0.1.5 no longer takes. Call again with the refusal's use_instead, which is the whole call in the current form. The separate chat confirmations for Gas Top Up, Token Transfers and perp markets are gone too: the owner's signature on the batch approves saved values.
10. An add-network step refused with add_chain_revision_outdated: the reference is from 0.1.2. Read get_add_chain_context again and confirm with the owner.
11. Tool answers arrive as compact JSON, and get_onboarding_status on a finished setup leaves out the finished setup steps; everything that can still change is there. Pass detail: true for every stage.
12. The settings reads (`get_gas_top_up`, `get_erc20_allowlist`, `get_perp_permissions`) no longer report the `approval` value `confirmed_in_chat`; such a draft reads `saved`. There is no chat confirmation step to look for: the owner's signature on the batch approves saved values.
13. After the update, `hyperliquid-perps` may show `update_available` (0.1.14 adds the HYPE spot sale). Taking it is a permissions update the owner signs; it is optional. Before 0.1.8-rc.3, Orbit listed 0.1.14 as rejected and `get_package` / `audit_package` for it failed: that was the older Orbit, not the package, and Safes with an earlier version kept trading.
14. An owner is asked once more to approve Orbit's proposal key for a Safe: Safe moved its queue to a new service and didn't carry that Safe's approval over. It's the same single approval as before, not a new setup step.
15. From 19 January 2027, a proposal-key signing link made before the update no longer works: ask the agent for a new one.
## Roll back
`orbit-mcp self-update --rollback` restores the `.prev` copy. From a shell it runs only at the owner's own terminal; from chat, use `self_update` with `rollback` and the owner's signature. If the state folder was changed by the new version, restore the backup you took first. Say what was rolled back and why.

## More detail
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.20/using/updates/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.

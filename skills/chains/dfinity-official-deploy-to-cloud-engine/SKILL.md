---
name: deploy-to-cloud-engine
description: "Deploys a built Internet Computer project to a cloud engine (OpenCloud). With the ICP MCP connector's `icp_deploy` tool this is one call: the project's IC-network environment plus the engine's subnet id as `subnet` (see `deploy-with-mcp`). Omitting `subnet` silently bills canisters on a public subnet. Without it: install each wasm through the engine-operator's `proxy` (wasm only), or the icp CLI (`icp identity link web`, then `icp deploy --subnet`). Each route needs the subnet (or engine) id, an enrolled principal, `setApp` or `__META_*` to name and icon a console app, version metadata (service:git:sha), the II derivation origin, and a proxy canister for Bitcoin/Ethereum signing, VetKeys or exchange rates. Use when shipping to a cloud engine, on mention of OpenCloud, an engine subnet id or icp_deploy, when sandbox sign-in never completes, or when funding a proxy or topping up a balance (failing proxied calls: cloud-engine-canisters). Do NOT use for a mainnet deploy with no engine (icp-cli) or canister logic."
license: Apache-2.0
compatibility: "icp_deploy route: the ICP MCP connector with Actions & questions access and an `icp_deploy` tool, plus icp-cli >= 0.3.0 where the bundle is built. Engine-operator `proxy` route: the same connector, on an engine whose engine-operator has `proxy`. CLI route: icp-cli >= 0.3.0 (verified against 0.3.0, 1.0.2, 1.3.0; delegation handoff needs 1.0.x; the `proxy` template needs `icp new --subfolder`) and a browser for the Internet Identity sign-in. All: a cloud engine console account"
metadata:
  title: Deploy to Cloud Engine
  category: CloudEngine
  summary: "Deploy a built ICP project to a cloud engine (OpenCloud)."
  keywords: "deploy, cloud engine, OpenCloud, ship, publish, hosting, MCP, icp_deploy, bundle, engine subnet, icp deploy, console app, proxy canister, suite, launcher, group apps"
---

# Deploy to Cloud Engine

> **If you have the ICP MCP `icp_deploy` tool and the project bundles in a form the server runs, deploy with it.** The connector's `deploy-with-mcp` guide (`skill://deploy-with-mcp`) is the procedure; this skill adds what is engine-specific. One deploy ships a whole bundle to a cloud engine, and it is asked for with one call, made again with exactly the same arguments for as long as it answers `in_progress` (a large bundle takes longer than one call lasts; the deploy runs on the server meanwhile): the project's **IC-network environment** as `environment` — `ic` unless the manifest names another, such as `production` — plus **the engine's subnet id as `subnet`**. `icp_deploy` detects a `CloudEngine` subnet, resolves its engine-operator through the engine registry, and creates the canisters **on the operator** — free, 0 cycles, with nothing spent from the user's cycles-ledger balance. Everything after the create (settings, environment variables, the Candid compatibility check, the install with chunking, the asset sync) runs exactly as it does for a mainnet deploy. No `proxy` calls, no CLI on the deploy side, no identity linking, and an asset canister ships like any other.
>
> **Which bundle argument `icp_deploy` advertises tells you whether an upload is involved.** `bundle_path` means the server reads the bundle off the filesystem and nothing is uploaded. `bundle_upload` means the archive must be `PUT` from the environment that built it — so if that environment has no outbound HTTPS, the bundle cannot reach the server, and the deploy goes through the Engine Operator's `proxy` instead (the route below; the operator's own API doc has the current steps) — but that route installs wasm modules and nothing else, so a project with any sync step (an asset canister's included) goes elsewhere: bundled and uploaded from a machine that does have HTTPS when it bundles, otherwise deployed with the CLI. The rest of this skill is the `icp` CLI path, for when neither applies.
>
> **Read this skill either way.** `deploy-with-mcp` covers calling the tool; what is engine-specific is here: the subnet id, enrolling the principal that deploys, and everything after the deploy — the console app record, the Internet Identity derivation origin, which balance pays for what, and the chain-key proxy canister.

**Two different things are called "proxy" in this skill.** The **proxy canister** of Step 5 is a console-funded canister on a normal subnet that relays *chain-key services* (XRC, threshold ECDSA/Schnorr, vetKD, the Bitcoin API, EVM/SOL RPC) for your app's code at runtime. The engine-operator's **`proxy` method** is a management-call relay used to *create and install* canisters at deploy time. They share a name and nothing else: neither can do the other's job.

## What This Is

A **cloud engine** is a user-owned slice of Internet Computer capacity, administered from a web console (by default `https://opencloud.org`). Each engine runs on a single **subnet**. This skill takes a project that already builds and gets it deployed onto that engine, from a coding agent or an AI chat app.

This skill only covers the cloud-engine-specific steps: choosing how to deploy, signing in as an identity the engine accepts, and putting the canisters on the engine. For everything else about the CLI (`icp.yaml`, recipes, environments, bindings, identities), load the **`icp-cli`** skill.

## Choose the Deploy Route First

There are three ways onto an engine. Pick one **before you write any code**: the route decides how the deploy signs in and what you can ship.

| Route | Use it when | What it ships |
|---|---|---|
| **`icp_deploy`** (ICP MCP) | The tool is in your tool list; the project bundles (no `script` sync step) and, on a hosted server, syncs only with plugins the server runs; and either it takes `bundle_path` or the environment that builds the bundle has outbound HTTPS | A whole project bundle in one call: every canister, settings, environment variables, the Candid check, the install, the asset sync |
| **Engine-operator `proxy`** (ICP MCP) | No canister has a sync step, and either you are in a sandbox whose connector has no `icp_deploy`, or `icp_deploy` takes `bundle_upload` and the build environment cannot `PUT` the archive | One wasm module per canister, hand-driven. The connector cannot call into the canister it installed, so no asset upload |
| **icp CLI** | No ICP MCP tools at all; a local session whose connector has no `icp_deploy`; or any project no MCP route can finish — a `script` sync step rules out `icp_deploy` (it does not bundle) and `proxy` runs no sync step at all, frontend or not | Everything the CLI does, including asset canisters |

Decide like this:

1. **`icp_deploy` is in your tool list** → **use it**, following `deploy-with-mcp`, with the engine's subnet id as `subnet` (see "The `icp_deploy` Route" below for what is engine-specific). Do not link a CLI identity, do not hand-drive the operator's `proxy`, and do not ask the user to move to a local session. This holds in a sandbox and in a local session alike.
   - Two exceptions. `icp_deploy` advertises `bundle_upload` and the environment that builds the bundle has no outbound HTTPS, so the archive cannot be uploaded: fall back to the engine-operator `proxy` route only when no canister has a sync step; otherwise bundle and upload from a networked machine. And the project must bundle at all: `icp project bundle` refuses a canister with a `script` sync step (`canister 'X' has a script sync step, which is not supported in bundles`) — only `plugin` sync steps survive a bundle — so such a project goes the CLI route — and not to `proxy` instead, which hand-installs wasm and runs no sync step of any kind, whether or not the project has a frontend. Do not treat rewriting the step as a plugin as the quick way out. A hosted server runs only the sync plugins it knows by module hash — the released asset-upload plugins — and refuses any other on the upload (`422`, listing the hashes it runs) or at the deploy; `deploy-with-mcp` has the rule. A project synced by any other plugin switches to a listed release, or deploys with a server of its own (`imcp2-local`) or the CLI.
2. **The connector's canister tools are there but `icp_deploy` is not** (`open_app`, `get_app_principal`, `canister_update_call`, …):
   - **In a sandbox** — a web or mobile chat (ChatGPT, Claude on the web or a phone), or a cloud coding session → **the engine-operator `proxy` route**, when no canister has a sync step; then do not ask the user to move to a local session, and do not attempt `icp identity link web` or the delegation handoff. A project with a sync step cannot be finished by `proxy` and needs the CLI: ask the user for a local session, and use the Step 1.0 delegation handoff only when they cannot start one.
   - **In a local session** (a coding agent on the user's own computer: Claude Code, Codex CLI, Cursor, or the local environment of the Claude desktop app) → **the CLI route** (Steps 1 to 4). The link flow works there, and the CLI ships what this connector route cannot — an asset canister's files.
3. **No ICP MCP tools at all** → **the CLI route** (Steps 1 to 4).
   - **Local session**: the normal link flow works, because the CLI and the browser share a loopback.
   - **Sandbox**: the CLI sign-in cannot finish there (see Step 1.0). Tell the user before you build anything, and ask them to start a local session instead. If their chat app can add MCP connectors, adding the ICP MCP connector is the other way, and the better one. A cloud session cannot move to their computer later, so ask before you build, not after, and wait for the answer. Continue in the sandbox with the CLI only when the user has neither option. Then do the delegation handoff in Step 1.0 **first**, and build only after the sandbox CLI signs as the user: do not leave the sign-in for deploy time.

The routes differ only in how the code gets onto the engine. **Everything else in this skill applies to all three**: the engine's subnet id, the console app record (Step 2), version metadata, the Internet Identity derivation origin, the balances, and the chain-key proxy canister (Step 5). Which principal the engine must accept is the one thing that is per-route — the user's console principal (derived for `https://opencloud.org`) for `icp_deploy` and the CLI alike (Step 1), and the engine-operator-origin principal for `proxy` (M3).

Before running any `icp` command you are unsure of, run `icp <subcommand> --help` (e.g. `icp identity link --help`, `icp deploy --help`) to confirm the command and flags exist. Do not infer flags. Authoritative reference: https://cli.internetcomputer.org/llms.txt

## What You Need

Two values, and a third for some apps. Look for them first in `icp.yaml` or earlier in the conversation. One has a default, and the other two you can usually look up before asking:

1. **Console origin** — the URL the user signs in to their cloud engine console with. **Defaults to `https://opencloud.org`** (the main OpenCloud console). Its host is the `--app` value in Step 1, so the linked CLI identity derives the **same principal that administers the engine**. Use the default, but say so and give the user a chance to override before linking:
   - Say: "I'll link the CLI against `https://opencloud.org`, the default console. If you sign in to your engine console at a different URL, tell me now."
   - Only use a different origin when the user names one — never substitute another URL on your own; the `--app` domain determines the derived principal (see "Wrong or missing `--app` domain" among the CLI-route pitfalls).
   - On either ICP MCP route there is no `--app`; the console origin is where you look the engine up and where the owner confirms the deploying principal's access (M1, M3).
2. **Subnet id**: the subnet the engine runs on — `subnet` for `icp_deploy`, `--subnet` for `icp deploy`. Required on every deploy of the app on both of those routes (see "Always pass the engine's subnet id" below). You can usually get it yourself rather than asking:
   - **Read it from the engine registry.** Signed as the user, the registry canister behind the console answers `listMyEngines` with every engine they are on (owner or member) and its `engine_operator_id`, and the public `getEngineViews '(vec { "<id>"; … })'` returns each one's `subnet_id`. `listVisibleEngines` returns `subnet_id` directly, but only for the engines whose owner-and-admin set includes the caller: a developer gets an empty list. That is the same lookup M1 does, and it gives you all three values at once. With the CLI, `getEngineOperatorBySubnet` goes the other way (Step 2, step 1).
   - **Or ask the user**, when the registry is not reachable or the user has several engines and you cannot tell which they mean: "What is your engine's subnet id? It is on your engine's **Settings** page in the console, under the engine's identifiers." It is also in the console's command palette.
   - **Never guess or invent one.** A wrong subnet id fails the deploy or lands the canisters somewhere else entirely, at the user's expense.
   - On the engine-operator `proxy` route you need the **engine id** instead (M1): the operator creates canisters on its own engine, so there is no subnet to pass.
3. **Proxy canister id**: only if the app calls threshold ECDSA/Schnorr, vetKD, the exchange-rate canister, the Bitcoin API, or the EVM/SOL RPC canisters (look for a `PROXY_CANISTER_ID` variable, or a call to a `proxy` method). There is **no default**, and a self-deployed proxy is no substitute (Step 5). If absent, **look it up before deploying**: signed as anyone on the engine, the engine registry's `listEngineProxyIds` query names the engine's proxies (Step 5, "Find the engine's proxy"). If it answers `Unauthorized`, or finds none, **ask before deploying**:
   - Ask: "This app needs your engine's proxy canister. If the engine has one, send me its id (engine → Integrations → Proxy canisters). If not, the engine owner can deploy one there with Deploy a proxy: it is paid from the engine's balance, no card. Then send me its id."

Record them so you do not re-ask within the session.

## Prerequisites

- `icp` on `$PATH` — see the **`icp-cli`** skill to install. The CLI route runs every command with it; the `icp_deploy` route needs it only to build the bundle (`icp project bundle`), not to sign or deploy; the engine-operator `proxy` route needs no CLI at all when the user supplies a built wasm (M4), which is what makes that route work from a phone or a chat app. Verify with `icp --version` (this skill's commands are verified against 0.3.0 and 1.0.2). If the installed version differs, confirm the flag set with `icp <cmd> --help` before running — flags have changed across major versions.
- A project that already builds. If it does not build or package yet, set that up first (see the `icp-cli` skill), then return here.
- **No project yet, and no description of one?** Ask the user what to build before you write any code or create any files: "What app do you want to build?" Do **not** pick a sample app (a guestbook, a counter, a to-do list) on your own. A prompt that only says "build and deploy an app" is a request to ask, not a request to choose.
- CLI route, macOS: `icp` stores its data under `~/Library/Application Support/org.dfinity.icp-cli/`. If the shell cannot write there (`Operation not permitted` from macOS TCC, e.g. when commands run through a bridge), redirect the data to an unprotected path for the session — `HOME=/tmp/icp-home icp …` — and keep that same `HOME` on **every** subsequent `icp` command, or the later commands will not see the linked identity.
- Either ICP MCP route: the connector's tools in your tool list, connected with **Actions & questions** access (M0). The `icp_deploy` route additionally needs the principal it signs as to hold a role on the engine — see "The `icp_deploy` Route" below.

## The `icp_deploy` Route (ICP MCP)

`environment` names an environment in the project's manifest, not a network: pass the one that targets the IC network — `ic` in a default project, but a manifest is free to call it `production` or `staging`. Pass the wrong name and the deploy reads and writes a different mapping file, which on a first deploy means a second set of canisters.

The deploy procedure itself — bundling the project with `icp project bundle`, calling the tool, and writing the `canister_ids` it returns back into `.icp/data/mappings/<environment>.ids.json` — is the connector's **`deploy-with-mcp`** guide (`skill://deploy-with-mcp`). Follow it there. It is the one copy, and it covers uploads, following a deploy that outlasts one call, failures, interruptions and cycles. What follows is only what a **cloud engine** adds on top.

### Always pass the engine's subnet id

`subnet` is optional on `icp_deploy`, and omitting it is silent rather than safe. The subnet is resolved in this order: the explicit `subnet` → else the subnet of a canister already in `canister_ids` (the one whose name sorts first, not the file's first line) → else **a random public application subnet**.

So a first deploy — one with `canister_ids` empty or absent — that omits `subnet` creates ordinary **billed** canisters on a public subnet, funded from the user's cycles balance at roughly $4 each, and still answers `status: "deployed"`. Nothing in the result says the engine was missed.

The mistake is also **sticky**: `canister_ids` now names canisters on that public subnet, so by the rule above every later deploy of the app resolves to the same subnet, even one that again leaves `subnet` out.

**And passing `subnet` afterwards does not undo it.** `subnet` governs only the canisters a deploy *creates*, and a deploy has to land in one place. The engine's subnet id passed with a mapping whose canisters sit on a public subnet would span both, so `icp_deploy` **refuses the call before it creates or changes anything**: the canister ids stay exactly as they were, still on the public subnet and still billed. That refusal is not a wrong subnet id, and retrying with the same mapping gets the same answer. Landing on the engine means **new** canisters: deploy under an environment whose mapping is empty, move the app's state across, and agree with the user before anything old is deleted.

If the **canister id itself** must survive, the CLI's [`icp canister migrate-id` guide](https://github.com/dfinity/icp-cli/blob/main/docs/guides/canister-migration.md) is the workflow: follow it, not a summary. For an engine target, skip its top-up step (engine canisters hold no cycles), and add the engine-operator back to the controllers it restores (a canister from a public subnet never listed it, and without it the console and `proxy` cannot manage the canister). Plan for chain-key keys to change too: on an engine, signing and vetKD go through a proxy that derives from its caller, so addresses and vetKD keys change once for the proxy and again when `migrate-id` swaps the id, and that same step deletes the source. So before stopping the source, move funds and decrypted data somewhere independent of both canisters and check that copy; re-fund and re-encrypt only under the final derivation, after the id move. The derivation rules are in `cloud-engine-canisters`.

**The single safe rule: pass the engine's subnet id on every deploy of that app.** It is required on the first deploy, and harmless on every later one, since the app is then on the engine.

With the engine's subnet id in `subnet`, the canisters the deploy **creates** are free. The tool sees a `CloudEngine` subnet, resolves the engine's operator through the registry (`getEngineOperatorBySubnet`), and has the canisters created **on the Engine Operator** for 0 cycles instead of paying for them out of the user's cycles-ledger balance. The user's cycles balance is not touched, and `cycles` has nothing to fund. Everything after the create — settings, environment variables, the Candid compatibility check, the install with chunking, the asset sync — is the same as a mainnet deploy.

### Enrol the principal `icp_deploy` signs as

On a cloud engine, `icp_deploy` signs as the user's **console principal**: the one Internet Identity derives for `https://opencloud.org`. Read it with `get_app_principal`, `derivation_origin: "https://opencloud.org"`, and no `account`. It is **not** the principal the engine-operator `proxy` route signs as, derived for the operator's own origin `https://<engine_operator_id>.icp.net` (M3), and enrolling that one does nothing for `icp_deploy`.

**Enrol it as a developer only if it lacks access.** Check first with the operator's public `getRole` query (M3, step 2) rather than deploying to find out. The engine's owner holds a role already, and so does anyone the owner has invited at the console, so for them there is nothing to do, as long as that is their **unnamed** account (below). Any role carries the `CreateCanister` permission the deploy needs, so `developer` is enough — do not ask for `admin`. A principal with no role is refused as unauthorized until it is enrolled. Enrolment is one-time **per engine, per user**: the principal is stable across reconnects and expired sessions.

**A named default account is refused.** With no `account`, `get_app_principal` returns whichever account the user has set as their default at `https://opencloud.org` in Internet Identity. An engine deploy signs only as the **unnamed** account there, the one the icp CLI signs as, so under a named default `icp_deploy` refuses the deploy before creating anything, even when that named account already holds a role on the engine. On that refusal: have the user clear the default account for the console in Internet Identity, read the principal again the same way, then check `getRole` and enrol that unnamed principal as a developer only if it has no role. An owner who owns the engine through a named account is not the owner as far as the deploy is concerned, so for them it usually does need enrolling.

To enrol it: signed as the owner (their console principal, M1), the engine registry's `enrollEngineDeveloper` with `("<engine-id>", principal "<deploy-principal>")` grants `developer` and is idempotent; a `ControllerError` means the operator did not confirm, so fall back to the link. Otherwise hand the owner, or an engine admin, the same link as in M3, with the deploy principal in it:

```
https://opencloud.org/console/engines/<engine-id>/team?modal=invite-member&principal=<principal>&role=developer
```

Use the user's console origin in the link if it is not `https://opencloud.org`.

A role is permission to *create* on the engine, though, and not control of canisters that already exist. Canisters an app deployed from the CLI linked against the console (Step 1) are controlled by this same principal, so `icp_deploy` upgrades them as they are. Canisters controlled by any other identity refuse its settings and install calls until a current controller adds the console principal as one: have a controller add it, or go on deploying that app with the identity that controls it.

### What the bundle carries, and what it does not

The bundle is deployed as the project manifest declares it, so engine-specific configuration belongs in the project rather than in tool arguments:

- **`settings.controllers`** is applied from the manifest as usual. The hand-written `create_canister` of the `proxy` route, where forgetting to list the engine-operator strands the canister (M5, step 1), has no counterpart here: the Engine Operator creates the canister itself.
- **`settings.environment_variables`** are applied as usual, so the `__META_*` console-naming variables (Step 2) and `PROXY_CANISTER_ID` (Step 5) are set from `icp.yaml` exactly as on the CLI route. There is no `update_settings` to drive by hand, and no ordering problem: variables are in place before the install that reads them.
- **Version metadata** is baked into each wasm by its recipe at `icp project bundle` time (Step 2, "Version metadata"), like any other build.
- **Asset canisters ship normally.** The sync step runs from the bundle, so a `@dfinity/static-site` frontend deploys in the same call. "The connector cannot upload an asset canister's files" is true of the engine-operator `proxy` route only, and is not a reason to leave this one.
- **A wasm over 2 MiB is chunked automatically**, so the per-message install limit is no reason to fall back to `proxy`, whose own limit is a different thing entirely (M5, step 4). The bundle itself still has upload and extraction size limits: `deploy-with-mcp` gives them.

`setApp` (Step 2) is not part of a deploy on any route. Make that call on the engine-operator with the connector's `canister_update_call`, as M6 describes — and note that it signs as the **operator-origin** principal (M3), not the console principal `icp_deploy` deploys as. Enrolling the deploy principal does not authorize it: the operator-origin principal needs its own membership and the right Step 2 names, or an owner or admin writes the record instead.

## Engine-Operator `proxy` Route (ICP MCP, without `icp_deploy`)

For an agent that has the ICP MCP connector's canister tools but no usable `icp_deploy` (see "Choose the Deploy Route First"): either the tool is absent, or it takes `bundle_upload` and the environment that built the bundle cannot `PUT` the archive. **If `icp_deploy` is usable, stop and use it instead** — it does all of the below in one call, ships asset canisters, and chunks large wasms by itself.

This route installs one wasm module per canister by hand. No `icp` CLI on the deploy side, no loopback, no delegation handoff. Steps 1 and 3 are the CLI route and do not apply. Step 2 (naming the app) and Step 5 (the proxy canister for chain-key services) still do: M6 shows how to set their variables without `icp.yaml`.

The engine-operator canister's own API guide is the authoritative, current walkthrough of the calls below: read it in M2 before you call anything.

### M0. The connector and its access level

If the tools are missing and the user's app can add MCP connectors, ask them to add it: in ChatGPT the plugin **Internet Computer (ICP)** by DFINITY Stiftung, in Claude its connector, and in any other MCP-capable app a custom connector at `https://mcp.internetcomputer.org/mcp`. The steps are at https://mcp.internetcomputer.org/.

On connecting, the user signs in with Internet Identity, picks how long the session lasts, and picks an access level. A deploy needs **Actions & questions**. With **Questions only**, reads work, but the network rejects every state-changing call, so `create_canister` and `install_code` fail. If an update call is rejected that way, ask the user to reconnect with Actions & questions. Sessions expire by design: reconnecting later is normal.

### M1. Find the engine

You need two values: the engine's **id** and its **engine-operator canister id** (`engine_operator_id`). Its **platform domain** (`platform_domain`, like `<engine-name>--<slug>.opencloud.org`) is the address to give the user, not one to open or sign in for.

- Ask the user for the engine id. It is in the console URL (`/console/engines/<engine-id>/…`) and on the engine's **Settings** page.
- `open_app` on the console origin (`https://opencloud.org`) lists the engine registry canister. Read its public `getEngineViews` query with `(vec { "<engine-id>" })`; the record carries `engine_operator_id` and `platform_domain`. Signed as the user, `listVisibleEngines` returns the same fields for the engines whose owner-and-admin set includes them; a developer on the engine gets an empty list there, so use `listMyEngines` (every engine they are on, with its `engine_operator_id`) and then `getEngineViews`.

A new or renamed engine's platform domain takes about ten minutes to register. Do not open or fetch it before then: a lookup that finds no record can be cached as missing for up to 30 minutes, and the domain keeps failing for you after it is live. Reach the engine through its operator's `https://<engine_operator_id>.icp.net` host instead, which works as soon as `engine_operator_id` is set. `GET https://icp.net/custom-domains/v1/<platform_domain>` answers `registration_status` `registered` once the platform domain serves: give the user that address from then on.

### M2. Open the engine and read the operator's guide

1. `open_app` on `https://<engine_operator_id>.icp.net`. The engine-operator publishes the engine's `/.well-known/ic-architecture` manifest, so it comes back as `[declared]`; that is what lets the connector call it. The connector refuses calls to any canister an app does not declare. The `derivation_origin` it returns is that same icp.net origin: the operator's `/.well-known/ii-derivation-origin` is built from its canister id. Open the engine by this host, not by its platform domain, and do not wait for the platform domain before M3.
2. `get_canister_api_doc` on the operator, and read its section **"Creating a canister and installing a wasm"**.
3. `get_canister_candid` on the operator, and check that its service has a `proxy` method. If it has none, the engine still runs an engine-operator from before this route existed: tell the user, and use `icp_deploy` or the CLI route.

### M3. Get the connector's principal added to the engine

Internet Identity derives a principal per origin. At the engine, the connector signs as the principal derived for the origin in the operator's `/.well-known/ii-derivation-origin`: **`https://<engine_operator_id>.icp.net`**, built from the operator's canister id. That is **not** the principal the user signs in to the console with, nor a CLI identity linked against the console origin. So the engine does not know it yet, even when the user owns the engine.

1. `get_app_principal` with the `derivation_origin` that `open_app` returned in M2 gives you that principal, `P`. Its reply also says whether the session is query-only: if it is, stop and have the user reconnect with Actions & questions (M0). If the user has several accounts at the engine, pick one with `account` and keep passing the same one, since each account is a different principal.
2. Check whether it is a member: the operator's public `getRole` query with `(record { principal_id = opt principal "<P>" })`. Any role is enough, because every role has the `CreateCanister` permission that `proxy` needs.
3. If the role is null and you can sign as the engine's **owner** at the console (M1's `open_app`), the registry's `enrollEngineDeveloper` with `("<engine-id>", principal "<P>")` grants `developer`; it is idempotent, and a `ControllerError` means the operator did not confirm, so fall back to the link. Otherwise you cannot add `P` yourself. Give the user (the engine owner, or an engine admin) this link. It opens the engine's invite dialog with the grant filled in, so they only sign in and confirm:

   ```
   https://opencloud.org/console/engines/<engine-id>/team?modal=invite-member&principal=<P>&role=developer
   ```

   Use their console origin instead of `https://opencloud.org` if it differs. `developer` is enough to deploy: do not ask for `admin`. Wait for them to confirm, then repeat step 2.

Renaming the engine changes its platform domain but not `P`: the derivation origin is built from the operator's canister id, so the enrolment survives a rename.

### M4. Build a wasm the connector can ship

The connector installs a **wasm module** and nothing else.

- **Build it where you can.** In a code sandbox with the toolchain, `icp build` needs no sign-in (see `icp-cli`), and its recipe bakes in Step 2's version metadata as usual. Or use a prebuilt `.wasm` / `.wasm.gz` the user attaches. Canister code follows the engine's call rules: load `cloud-engine-canisters`.
- **Keep it small.** The module travels inside the tool call as a **textual** Candid blob literal, and the limit that bites is the 1 MiB ceiling on that argument, not the IC's message size: `\xx` escaping costs up to four characters per byte, so roughly **300 KB of wasm** is as much as one `install_code` carries here. Build for release and gzip it — the operator accepts a gzipped module. Above that, it has to go up in chunks (M5, step 4). This ceiling is a property of this route: `icp_deploy` chunks anything over 2 MiB itself and never hits it.

#### What the connector cannot do

The connector calls only canisters that an app declares, and the engine's manifest declares only its operator. So your new canister is reachable only through the operator's relayed management calls (M5): the connector **cannot call the new canister's own methods**. That rules out anything that needs calls after the install, such as uploading the files of an asset canister (`@dfinity/static-site`, `@dfinity/asset-canister`). Pass configuration in the init argument (`arg`), or as environment variables (M6). If the app needs an asset upload, it needs the `icp_deploy` route or the CLI route — both run the sync step — so check for `icp_deploy` before telling the user this cannot be done.

### M5. Create the canister and install the wasm through the operator's `proxy`

The connector may not call the IC management canister (`aaaaa-aa`) directly. The engine-operator's **`proxy` method** calls it for you, as the caller you sign as. Do not confuse it with the **proxy canister** of Step 5: that one relays chain-key calls for your app's code, and has nothing to do with deploying.

Each step is one `canister_update_call` with `canister_id` the engine-operator, `method = "proxy"`, `app_url` the app URL and `derivation_origin` the derivation origin that `open_app` returned in M2 (plus the same `account` as in M3, if you chose one). **Always pass `derivation_origin`**: without it the call runs anonymously, and `proxy` answers `UnauthorizedUser`. The `args` are:

```candid
(record {
  canister_id = principal "aaaaa-aa";
  method = "<management method name>";
  args = blob "<the method's argument, Candid-encoded>";
  cycles = 0;
})
```

`args` holds the **binary** Candid encoding (bytes starting with `DIDL`) of the management method's argument, written as a `blob "…"` literal with `\xx` escapes. It is not textual Candid: encode it with a Candid library in your code sandbox. A success is `variant { Ok = record { result = blob "…" } }`, where `result` is the method's reply in binary Candid. The argument and reply types are in https://docs.internetcomputer.org/references/ic.did.

1. **Create.** `method = "create_canister"`, and `args` encodes:

   ```candid
   (record { settings = opt record { controllers = opt vec { principal "<engine-operator-id>" } } })
   ```

   List the engine-operator as a controller. You (`P`) are added as a controller automatically, but without the operator `proxy` can never reach the canister again: no install, no settings, and no `deleteCanisters` for the owner either. If the code reads an environment variable when it initializes (such as `PROXY_CANISTER_ID`), add `environment_variables` to these `settings` now: it must be in place before step 2 (see M6). `result` decodes to `(record { canister_id : principal })`.
2. **Install.** `method = "install_code"`, and `args` encodes:

   ```candid
   (record {
     mode = variant { install };
     canister_id = principal "<canister id from step 1>";
     wasm_module = blob "<wasm bytes, gzipped or not>";
     arg = blob "DIDL\00\00";
     sender_canister_version = null;
   })
   ```

   `arg` is the binary-Candid init argument; `DIDL\00\00` passes none. `result` decodes to `()`.
3. **Replace the code later.** The same call with `mode = variant { upgrade = null }` keeps the stable memory; `variant { reinstall }` wipes all state. A canister built with enhanced orthogonal persistence (current Motoko) rejects `upgrade = null`: upgrade it with `variant { upgrade = opt record { wasm_memory_persistence = opt variant { keep } } }`. Use `keep` **only** for such a build: the IC rejects it when the new module lacks the `enhanced-orthogonal-persistence` custom section (a Rust canister, or classical-persistence Motoko), so those keep `upgrade = null`. (The operator's guide says other canisters ignore `keep`; the IC interface spec says otherwise, and the spec wins.)
4. **A module too large for one call** — in practice over roughly 300 KB of wasm, once `\xx` escaping is counted against the 1 MiB textual-argument limit (M4) — goes up with `upload_chunk`, then installs with `install_chunked_code`. Each chunk is bounded the same way, so size the chunks by the escaped length, not by the raw bytes.

The operator relays only `create_canister`, `canister_status`, `update_settings`, `install_code`, `upload_chunk`, `clear_chunk_store`, `install_chunked_code`, `start_canister` and `stop_canister`, and only on canisters that list you as a controller. Any other method, the operator itself, and protected canisters come back as `Err` `CallFailed` with a `reason`, as does any `proxy` call on a canister while an `update_settings` on it is in flight: retry once it completes. `cycles` is ignored, since the engine charges nothing. `Err` `UnauthorizedUser` means the call was not signed by a member: check that you passed `derivation_origin`, then go back to M3.

### M6. Name the app, and pass configuration

Name the app with the operator's `setApp` (Step 2): a `canister_update_call` on the engine-operator itself, not through `proxy`, with the same `app_url`, `derivation_origin` (and `account`) as in M5, and `args` the textual `(record { … })` of Step 2. Read `getApps` first, as Step 2 says. The principal the connector signs as controls the canisters it created in M5, so it may write their record.

Only an engine-operator from before app records lacks `setApp` (its Candid has no such method). There, Step 2's `__META_*` variables name the app. They, and `PROXY_CANISTER_ID` from Step 5, are canister environment variables. With no `icp.yaml` to carry them, you set them yourself, and **when** matters:

- **A variable the code reads at init or upgrade** (`PROXY_CANISTER_ID`, a key name, any configuration) must be set **before** the `install_code` that reads it. Otherwise init sees it missing, and traps or bakes in a fallback that a later upgrade does not undo. Put it in `create_canister`'s `settings` (M5, step 1), or set it with `update_settings` between steps 1 and 2. Before an upgrade or reinstall that should see a new value, set that value first.
- **Display-only metadata** (`__META_*`, on an older engine-operator) is read by the console, not by your code, so it can follow at any time. `__META_BASE_URL` needs the canister id, so it comes after step 1 anyway.

Either way it is `update_settings` through `proxy`, with `args` encoding:

```candid
(record {
  canister_id = principal "<canister id>";
  settings = record {
    environment_variables = opt vec {
      record { name = "__META_PROJECT"; value = "My App" };
      record { name = "__META_NAME"; value = "App" };
      record { name = "__META_MAIN_CANISTER"; value = "true" };
    };
  };
})
```

The list **replaces** the canister's whole set of variables, so send all of them every time. The rules for their values are in Step 2.

### M7. Verify

- `canister_status` through `proxy`, with `args` encoding `(record { canister_id = principal "<canister id>" })`, shows `status = variant { running }` and the installed `module_hash`.
- A canister that serves HTTP is reachable at `https://<canister-id>.icp.net`. On an all-in-one engine it is under the engine's own domain instead: the operator's guide names which.
- The canister appears on the engine's **Your apps and services** page in the console, and `getApps` on the engine-operator lists the app you wrote.

Report the canister id(s), and the URL if any, back to the user.

## Step 1 — Link the CLI to your engine identity (CLI route only, once per machine)

> **Skip this whole section — identity linking, the delegation handoff, and the no-network script — on either ICP MCP route.** `icp_deploy` and the engine-operator's `proxy` both sign with the connector's own Internet Identity session; there is no CLI identity to link, no loopback to reach, and no sign-in for the user to complete in a browser. Running `icp identity link web` there wastes a round trip and cannot succeed in a sandbox. Everything in this section is for an agent deploying with the `icp` CLI.

The CLI must sign as the **same identity that administers the engine** — that is the principal you log in to the console with.

### Step 1.0 — First determine WHERE the CLI runs relative to the browser

`icp identity link web` completes the sign-in via a redirect to `http://127.0.0.1:<port>` **on the machine where the CLI runs**. The browser in which the user completes the Internet Identity sign-in must be able to reach that loopback address. Determine the environment before linking:

- **CLI and browser on the same machine, with network** (local development, or a terminal-integrated agent on the user's own machine) → use the normal link flow below.
- **CLI in a remote or isolated sandbox, with network** (the agent runs in the cloud; the user's browser is on a different machine) → the normal flow **cannot** work: the sign-in URL carries a `callback=http://127.0.0.1:<port>` bound to the sandbox, the user's browser resolves `127.0.0.1` to its *own* machine, and the delegation never reaches the CLI. Later commands then fail with authorization errors. If an ICP MCP route can finish this project, by the conditions in the route table ("Choose the Deploy Route First"), stop here and use it instead. If none can, the CLI is the only route left, so read on. Otherwise ask the user to switch to a local session, or to add the ICP MCP connector (see "Choose the Deploy Route First"). Use the **delegation handoff** below only if they can do neither.
- **CLI shell with no network at all** (e.g. a sandboxed device bridge on the user's own machine: DNS blocked, HTTPS requests fail, writes limited to `/tmp`) → **no** `icp` network command can run there — not the link, and not `icp deploy` either. The delegation handoff does not help: it only moves signing authority, not network access. Do not retry, tunnel, or proxy. Prepare the project and hand the user **one script** to run in their real terminal — see "No-network CLI host" below.

When in doubt, probe before linking: `curl -sI https://<console-origin>` failing (or DNS not resolving) from the CLI shell means the no-network case.

**Never** present a sandbox `127.0.0.1` URL to the user as something to open in their browser — it is unreachable from their machine. And do not invent a headless flag on `icp identity link web`: as of icp-cli 1.0.2 it has none (confirm with `icp identity link web --help`).

### Delegation handoff (CLI host and browser on different machines)

Only when the CLI is the route. If an ICP MCP route can finish this project, by the route table's conditions, there is nothing to hand off: skip to that route above. The handoff is for a project those routes cannot ship. `icp identity delegation` transfers signing authority from an identity linked on the **user's** machine to a session key on the **CLI host**, without the browser ever reaching the CLI host. It requires `icp` installed on the user's machine too, and exists in icp-cli 1.0.x — verify with `icp identity delegation --help` on both machines. If the user's machine has `icp` and you can run commands there, the simplest path is to run this whole skill there instead; otherwise:

1. **On the CLI host (sandbox)** — create a pending identity with a fresh session key:

   ```bash
   icp identity delegation request <your-identity-name>
   ```

   It prints the session **public** key as a PEM to stdout. Give that PEM block to the user. (If the default `--storage keyring` fails in a headless sandbox, retry with `--storage plaintext`.)

2. **On the user's machine** — the user links there if not already linked (`icp identity link web <local-name> --app <console-domain>` — the normal flow works locally), saves the PEM to a file, and signs a delegation to it:

   ```bash
   icp identity delegation sign --identity <local-name> --key-pem session-key.pem --duration 8h > delegation.json
   ```

   `--duration` takes e.g. `30m`, `8h`, `1d`; optionally `--canisters <ids>` restricts the delegation. The user sends `delegation.json` back. If `sign` fails with `delegation for identity <name> has expired or will expire within 5 minutes`, the local web session has lapsed — run `icp identity reauth <local-name>` (the normal browser flow, which works locally) and retry.

3. **On the CLI host** — complete the pending identity and activate it:

   ```bash
   icp identity delegation use <your-identity-name> --from-json delegation.json
   icp identity default <your-identity-name>
   icp identity principal   # must print the user's console principal
   ```

Treat `delegation.json` as a **time-limited credential**: whoever holds the sandbox's session key can sign as the user's console principal until it expires. Keep the duration short and re-run the handoff when it lapses.

### No-network CLI host — hand the user one script

**This is for the CLI route only** — including a local session whose connector has no `icp_deploy`, which the route list sends here. On an ICP MCP route none of it applies: a connector's calls leave from the client, not from this shell, so an `icp_deploy` or `proxy` deploy is unaffected by a shell with no network, the one exception being an `icp_deploy` that takes `bundle_upload`, whose archive has to be `PUT` from here. If the CLI shell cannot reach the network, the user's real terminal is the deploy machine — and because their terminal and browser share a loopback there, the **normal** link flow works; no delegation handoff is needed. Your job shifts to preparation:

1. Get the built project into a directory the user's terminal can reach.
2. Write one script at the project root that does the whole network-bound sequence — adapt this template (fill in the real identity name, console domain, and subnet id; do not leave placeholders):

   ```bash
   #!/usr/bin/env bash
   set -euo pipefail
   icp --version
   icp identity list | grep -E '^\*? *<your-identity-name> ' >/dev/null || icp identity link web <your-identity-name> --app <console-domain>
   icp identity default <your-identity-name>
   icp deploy -e ic --subnet <subnet-id>
   ```

3. Ask the user to run it in their terminal, complete the Internet Identity sign-in when the browser opens, and paste the output back.
4. Verify from the pasted output (canister ids, frontend URL) and continue — the Step 2 `setApp` call (or, on an older engine-operator, a re-deploy for the `__META_*` variables) goes through the same script.

### Normal link flow (CLI and browser share a loopback)

First check what already exists:

```bash
icp identity list      # names + principals; * marks the active identity
```

The list does **not** show which console (if any) an identity was linked against — that cannot be determined from the CLI. Decide like this:

- **Only `anonymous` (or plain local identities) listed** — no web-linked identity exists; run the link command below.
- **An identity the user recognizes as their engine identity** (by name or principal) — set it active (below) and skip to Step 2.
- **Unsure** — ask the user, or simply relink under a new name; linking again is cheap and safe.

To link, run this, substituting a name the user picks — `<your-identity-name>` is any local label, not a fixed value (do not hardcode something like `my-engine-admin`); reuse the **same** name in every command below:

```bash
icp identity link web <your-identity-name> --app <console-domain>
```

- `<console-domain>` is the host of the console origin, with no scheme, port or path: `opencloud.org` for the default console, `beta.opencloud.org` for `https://beta.opencloud.org`. The console derives its principal from the host it serves, so this is the domain to name. Do not take it from `/.well-known/ii-derivation-origin`: that file serves the engine-operator `proxy` route and can name another host.
- Never omit `--app`. Without it, Internet Identity derives the principal for `cli.id.ai`, which is **not** your console, and the engine rejects every deploy as unauthorized.
- Do not use `--auth <console-origin>` for the OpenCloud console. It reaches the same principal, but through the console's own `/cli` page, so the user signs in on two screens instead of one. Use `--auth <console-origin>` (no `--app`) only when the user says their console signs in with its own Internet Identity rather than `id.ai`, as a test deployment does.
- The command first waits at a **"Press Enter to log in"** prompt before anything happens. Run it interactively when you can; in a non-interactive shell (e.g. a background process) pipe a real newline:

  ```bash
  printf '\n' | icp identity link web <your-identity-name> --app <console-domain>
  ```

  Do **not** redirect stdin from `/dev/null` — the bare EOF does not satisfy the prompt, and the command sits on "Press Enter to log in" indefinitely with no browser ever opening.
- After Enter it opens a **browser tab**. The **user** completes the Internet Identity sign-in there. Wait for them to confirm before continuing — you cannot complete the sign-in for them.
- On first use, id.ai can stop at a **"CLI access disabled"** screen. That is the expected first run, not an error. Tell the user to turn on **CLI access** for their identity in the Internet Identity settings, then run the link command again from the start: the old sign-in URL is single-use. See the `agent-web-identity` skill, Pitfall 1.
- `--app` must be the **exact** console host, e.g. `opencloud.org`. Another domain derives a *different* principal, and the engine will reject the deploy as unauthorized.
- This is a **one-time, per-machine** step.

Then make it the active identity and verify:

```bash
icp identity default <your-identity-name>
icp identity default     # prints the active identity name
icp identity principal   # prints the principal the deploy will sign as
```

## Step 2 — Name the app (and give it an icon) in the console (recommended)

By default, CLI-deployed canisters appear on the engine console's **Your apps and services** page as bare rows labelled only by their principal id. The engine-operator keeps a **record of each app**: which canisters form it and their labels, its main canister, its name, its address and its icon. The console shows apps from these records, and the operator checks who writes them. Write the record with the operator's **`setApp`** once the canister ids exist: after the first deploy (Step 3), and again whenever a canister joins or leaves the app.

**1. Find the engine-operator.** The engine registry behind `opencloud.org` answers it from the engine's subnet id, with a public query:

```bash
icp canister call q6cfj-fyaaa-aaaar-qb77q-cai getEngineOperatorBySubnet '(record { subnet_id = opt principal "<subnet-id>" })' -n ic --query
```

`engine_operator_id` in the answer is the id. On another console origin, ask the user for it. These calls name the canister by id, so they take `-n ic`, which works from any directory (`-e ic` needs the project's manifest).

**2. Read what the operator already has.** Any member of the engine can read every app:

```bash
icp canister call <engine-operator-id> getApps '()' -n ic --query
```

An app the owner edited in the console, or one the operator imported from older `__META_*` variables, is already there under its `key`. Reuse that key, and keep the canisters and fields the user did not ask you to change.

**3. Write the whole record:**

```bash
icp canister call <engine-operator-id> setApp '(record {
  key = opt "my-app";
  name = opt "My App";
  canisters = opt vec {
    record { canister_id = opt principal "<frontend-canister-id>"; name = opt "Frontend" };
    record { canister_id = opt principal "<backend-canister-id>"; name = opt "Backend" };
  };
  main_canister = opt principal "<frontend-canister-id>";
  base_url = opt "https://<frontend-canister-id>.icp.net";
  icon_path = opt "/favicon.svg";
})' -n ic
```

It answers `(variant { ok })`, or `err` with the reason.

- **`key`** identifies the app for good. Pick it once (a slug of the project name) and send the same key on every later call. **`name`** is what the console shows, and may change.
- **The call replaces the whole record.** `canisters` is the complete list: a canister left out leaves the app. A field left out is cleared. Send every canister and every field each time.
- **`main_canister`** must be one of `canisters`: the app's entry point, usually the frontend. The console's "Open" button, the icon and a custom domain use it.
- **`base_url`** is an absolute `https://` URL: the address "Open" uses while the app has no custom domain on the engine (a custom domain comes first). The frontend canister's `https://<frontend-canister-id>.icp.net` is the usual value.
- **`icon_path`** is a path the frontend serves (such as `/favicon.svg`), resolved against `base_url` (or the main canister's own address when there is none), or a full `https://` URL. Never a `data:` URI.
- **Who may write.** Whoever controls every canister listed and the app's current main canister: the identity you deployed with controls what `icp deploy` created. The engine's owner and admins may write any app. Anyone else gets `err = variant { Unauthorized }`.
- **Limits.** A name up to 100 characters, a key up to 200, a description up to 500, URLs up to 2,048 and paths up to 512, with no control characters, and at most 50 canisters in one app.
- Optional fields: `open_url`, `description`, `site_protection_secret_path`. `removeApp` drops an app's record, and `releaseCanisters` takes canisters out of their apps.

**The engine configures every recorded app (`on_config_update`).** Once an app is recorded, the engine-operator calls `on_config_update` on every canister of the app, frontend and backend, after every change to its domains, name, icon or suite. Asset canisters write their own `ic-domains`, `ii-derivation-origin` and `ii-alternative-origins` from it, and backends learn where the app's other canisters are served. This is how the engine manages custom domains and sign-in for every app, in a suite or not, so build every app for it:

- Every asset canister on certified-assets **v1.1.0** or later: `recipe.type: "@dfinity/static-site@v1.1.0"`. `@dfinity/static-site` v1.0.0 and older lack the method. Add a `_preserve` file for the three files.
- Every other canister, backends included, implements `on_config_update`: it accepts the call only from the engine-operator's id and answers `Ok`, even when it has no use for the config. The engine does not make itself a controller of a backend.
- The frontend reads `derivationOrigin` from `/.well-known/ii-derivation-origin` at page load, and keeps sign-in disabled until it has a non-empty value: falling back to the page's own origin signs the person in as another user. Load it and build the `AuthClient` inside an async function called from the app's startup or a lifecycle hook, never with a top-level `await` (Vite 6 and earlier reject it): copy the snippet in `references/engine-config.md`.

`references/engine-config.md` has the recipe, the Candid, a backend example and how to check each canister's state.

**Suites: apps that belong together.** `setSuite` groups apps under one name in the console. Name a `sign_in_app` and the suite also gives its apps one principal per person, so they are the same user in every app (shared sessions are the `single-sign-in` skill's), and every canister gets the suite's config instead of its app's.

```bash
icp canister call <engine-operator-id> setSuite '(record { key = opt "my-suite"; name = opt "My Suite"; apps = opt vec { "launcher"; "my-app" }; sign_in_app = opt "launcher" })' -n ic
```

`apps` holds app keys and replaces the suite's list. An app belongs to one suite at most. It takes the same right as `setApp` on every app it lists, and `removeSuite` keeps the apps. Choose the sign-in app before the apps have users: see "Suites" in `references/engine-config.md`.

**A bundle that declares its apps: `icp_appmanifest.yaml`.** Put this file next to the top-level `icp.yaml` and the bundle says which apps its canisters make, the suite they form and the app people sign in through. The console reads it at install and records every app and the suite, so no `setApp` or `setSuite` follows. After a deploy from a terminal, one `applyManifest` call on the engine-operator records the same content.

```yaml
suite:
  key: my-suite
  name: My Suite
  signIn: launcher            # the key of one of `apps`
apps:
  - key: launcher
    name: Launcher
    main: launcher            # the canister the app opens at
    canisters:
      launcher: Frontend      # name in the project: label in the console
      launcher-backend: Backend
  - key: my-app
    name: My App
    main: apps/my-app:frontend   # a canister of a dependency project is <path>:<name>
    canisters:
      apps/my-app:frontend: Frontend
```

Every canister of the bundle goes in exactly one app, and `suite` and `apps` come together. `main` is per app; `signIn` picks the one app whose `main` every app signs in through. `references/app-manifest.md` has the whole format, the rules the console checks, the one-app form and the `applyManifest` call.

The owner and admins can also edit an app from the console (**Edit** on its page): its name, canisters, main canister, address, icon and suite. Your next `setApp` replaces what they set, which is why step 2 reads the record first.

On either ICP MCP route, make the same calls with `canister_update_call` on the engine-operator (M6). `setApp` is never part of a deploy, so it is the same extra call whether the canisters got there through `icp_deploy`, through `proxy`, or from the CLI — and it is signed by the principal the connector holds for the engine-operator's own origin (M3), which needs the right above in its own name. A deploy principal enrolled for `icp_deploy` does not carry it.

### Older engine-operators: `__META_*` variables

An engine-operator from before app records has no `setApp`: the call fails because the method does not exist. Its console reads **canister environment variables** instead, which group canisters into a single named application with readable per-canister labels, an "Open" button, and an icon. Set them once in your project config:

- `__META_PROJECT` — the application name. Canisters that share the **same** value are grouped into one named app, so set an identical value on every canister of the app.
- `__META_NAME` — the per-canister display label (e.g. `Backend`, `Frontend`).
- `__META_MAIN_CANISTER` — the literal string `"true"` on exactly one canister (the entry point, usually the frontend/asset canister). This marks the app's **main canister**: the console reads `__META_BASE_URL` and `__META_ICON_PATH` only from it, and the "Open" button targets it.
- `__META_BASE_URL` — an **absolute `https://` URL**, set on the main canister (e.g. the frontend canister's URL `https://<frontend-canister-id>.icp.net`, or a custom domain). When present and valid, it is the URL the "Open" button opens; when absent or not `https`, the "Open" button falls back to the main canister's gateway URL. It is also the base that `__META_ICON_PATH` resolves against.
- `__META_ICON_PATH` — the path to the app icon, resolved against `__META_BASE_URL` to form the icon the console renders (e.g. `/favicon.svg` → `https://<base>/favicon.svg`). Set it on the **main** canister, alongside `__META_BASE_URL`.

The icon and "Open" link are read **only from the main canister** (the one marked `__META_MAIN_CANISTER: "true"`) — `__META_BASE_URL` / `__META_ICON_PATH` on any other canister are ignored.

On the engine-operator `proxy` route there is no project config: set the same variables with `update_settings` (M6). On the CLI **and `icp_deploy`** routes, set them under each canister's `settings.environment_variables` in the project manifest — this is valid alongside a recipe, and the bundle carries it. With per-canister `canister.yaml` files:

```yaml
# frontend/canister.yaml
name: frontend
recipe:
  type: "@dfinity/static-site@v1.1.0"
  configuration:
    build:
      - npm install
      - npm run build
    dir: dist
settings:
  environment_variables:
    __META_PROJECT: "My App"
    __META_NAME: "Frontend"
    __META_MAIN_CANISTER: "true"
    __META_BASE_URL: "https://<frontend-canister-id>.icp.net"
    __META_ICON_PATH: "/favicon.svg"
```

```yaml
# backend/canister.yaml
name: backend
recipe:
  type: "@dfinity/motoko@v5.0.0"   # v5 reads main/candid from mops.toml ([canisters.backend]) — see the icp-cli skill
settings:
  environment_variables:
    __META_PROJECT: "My App"
    __META_NAME: "Backend"
```

For a single inline `icp.yaml` (canisters defined there directly), put the same `settings.environment_variables` block under each canister entry. Note the inline form: `canisters` is an **array** of `{name, recipe, settings}` items, not a map keyed by canister name:

```yaml
# icp.yaml — canisters defined inline
canisters:
  - name: frontend
    recipe: # … as in the canister.yaml example above
    settings:
      environment_variables:
        __META_PROJECT: "My App"
        __META_NAME: "Frontend"
        __META_MAIN_CANISTER: "true"
        __META_BASE_URL: "https://<frontend-canister-id>.icp.net"
        __META_ICON_PATH: "/favicon.svg"
  - name: backend
    recipe: # … as in the canister.yaml example above
    settings:
      environment_variables:
        __META_PROJECT: "My App"
        __META_NAME: "Backend"
```

Notes:
- icp-cli **merges** these with the `PUBLIC_CANISTER_ID:<name>` variables it injects automatically at deploy time — the asset canister keeps serving and the app keeps working. (Verified against icp-cli 0.3.0.)
- All values are strings; `__META_MAIN_CANISTER` must be the exact string `"true"`.
- They are applied during `icp deploy` (the "Setting environment variables" step). After deploy, confirm with `icp canister settings show <name> -e ic`.

Icon specifics (the console builds the icon as `__META_BASE_URL` + `__META_ICON_PATH`):
- `__META_ICON_PATH` must be **on the main canister**. It resolves against `__META_BASE_URL`, or against the main canister's own address when that is missing.
- `__META_BASE_URL` must parse as an absolute **`https://`** URL. A bare host, an `http://` URL, or a `data:` / `javascript:` value is rejected: the icon then does not render, and the "Open" button falls back to the main canister's gateway URL (it does not disappear). (The console validates the scheme before using it.)
- `__META_ICON_PATH` is a **path to an asset your frontend actually serves** (e.g. `/favicon.svg`), not an inline image. The resolved URL is rendered as an `<img>` `src`, so it must return an image. Do **not** put a `data:` URI here: engine env values are length-capped (≤128 chars observed), so it would not fit, and the field is a path by design.
- The frontend canister's id is only known **after** the first deploy. The usual flow is: deploy once, read the frontend canister id from the output, set `__META_BASE_URL` to `https://<that-id>.icp.net` (and `__META_ICON_PATH`), then re-deploy to apply. If you control a custom domain for the app, you can set it up front instead.

Newer engine-operators still read these variables while tools move to `setApp`. The operator imports them, records the app at once when its canisters have the same controllers, and otherwise holds it until the engine's owner or an admin approves it in the console. An app written with `setApp` ignores its canisters' variables from then on.

### Pin the Internet Identity derivation origin (if the app signs users in)

Internet Identity derives a principal **per origin**. An app reached at both its canister address and a custom domain signs the same person in as two different users.

The engine console names the app's **canister address** as the origin to derive from. It cannot be renamed or removed, so it survives adding, changing, or dropping a custom domain. It is the address of the canister that **serves your frontend** (the asset/static-site canister the browser loads the app from), built from that canister's id:

```
https://<frontend-canister-id>.icp.net
```

On an engine this is the address of the app's **main canister** (`main_canister` in `setApp`, `apps[].main` in `icp_appmanifest.yaml`): the engine's config gives every frontend of the app the main canister's address as its derivation origin, so an app with several frontends gives a person one principal (`references/engine-config.md`). So the main canister is not only what the console opens. Record as main canister the frontend people sign in through, and choose it before anyone signs in: recording another one later gives every user a new principal. A backend canister cannot be a derivation origin: the browser is never on it, and it cannot serve the `.well-known/ii-alternative-origins` file Internet Identity fetches from that origin to validate the claim. An app whose main canister is a backend, or does not take the config, gets each frontend's own address instead.

Build the value from the canister id, **not** from the app's address (`base_url`, or `__META_BASE_URL`). The two match only while that address still points at the canister address. Pointing it at a custom domain is normal and supported (see the icon notes above), and the two then differ. A custom domain is the one value that must never become the derivation origin.

**Do this before the app has users, not after.** A domain that has already collected sign-ins cannot be repointed at a derivation origin without orphaning every account created under it. If the app might ever get a custom domain, set `derivationOrigin` on the first deploy even while the canister address is the only origin — it costs nothing then and cannot be applied retroactively without losing accounts.

On certified-assets v1.1.0 or later the frontend canister writes that value to `/.well-known/ii-derivation-origin` itself, from the engine's config (above). Read it from there at page load instead of building it into the code, and do not ship the file: see `references/engine-config.md`. An agent reads the file to sign in as the user.

A suite whose apps share one sign-in derives every app from the suite's sign-in canister instead of each app's own. The canister then writes the sign-in canister's address to the same file, so the same code follows the suite without a rebuild.

For the mechanics — the `derivationOrigin` option and the `.well-known/ii-alternative-origins` file, including the `_headers` entry the `@dfinity/static-site` recipe needs — load the **`user-sign-in`** skill.

Caffeine apps are the exception: Caffeine owns their address, so it is not the app's to derive from. The console withholds the canister-address row for them.

### Version metadata (recommended)

Embed build provenance into each canister's wasm so tooling and the console can show what version is running (console support is rolling out; the metadata is already readable — see the verify note below). Add this **by default on every deploy** — do not wait for the user to ask. All official recipes (motoko, rust, static-site, asset-canister, prebuilt) accept a `metadata` list under the recipe `configuration`; each entry is baked into the wasm as a custom section. Values are interpolated into a shell command at build time, so `$(…)` command substitution works. (Verified by live builds against `@dfinity/motoko` v4.1.0 and v5.0.0 on icp-cli 1.0.2.)

**Git project** (check first: `git rev-parse HEAD` succeeds):

```yaml
recipe:
  type: "@dfinity/motoko@v5.0.0"
  configuration:
    metadata:
      - name: service:git:sha
        value: $(git rev-parse HEAD)$(git diff --quiet HEAD 2>/dev/null || echo +dirty)
      - name: service:git:origin
        value: $(git remote get-url origin)
      - name: service:git:updated_at
        value: $(git log -1 --format=%cI)
      - name: service:version
        value: $(node -p "require('./package.json').version" 2>/dev/null || echo 1.0.0)
```

**Non-git project** — the git substitutions above do **not** fail the build; they silently bake garbage (`service:git:sha` becomes the literal `+dirty`, `service:git:origin` comes out empty). Use only an explicit version, and bump it on each subsequent deploy:

```yaml
metadata:
  - name: service:version
    value: "1.0.0"
```

Notes:

- Use these exact names (`service:git:sha`, `service:git:origin`, `service:git:updated_at`, `service:version`) — they are the agreed convention the console will read; differently named entries will not be picked up.
- Prefer command results over literals where possible: `+dirty` on the sha flags uncommitted changes, so a deploy is traceable to its exact source state.
- Values must be **deterministic** for a given source tree: sha, origin, the last commit's date, a version string. Never embed a build time (`$(date)`) or other build-time-varying values. The commit date (`%cI`) is allowed because it is a property of the commit, not of the build — but note it means "code last changed", not "last deployed": deploying an old commit shows the old date. The deploy time itself comes from the canister history the network records automatically.
- If the project has no `package.json` (or no version field), the fallback `1.0.0` applies; replace it with the project's real versioning scheme when one exists.
- The sections are injected as `icp:private`, readable by the canister's controllers (you, and the console acting as you) via read_state — no canister call needed. Verify after deploy, with the linked identity active: `icp canister metadata <canister-name> service:git:sha -e ic`.

## Step 3 — Deploy to the engine's subnet (CLI route only)

On the `icp_deploy` route this is the tool call instead, with the same subnet id as `subnet` — see "The `icp_deploy` Route". On the engine-operator `proxy` route it is M5. From the project root:

```bash
icp deploy -e ic --subnet <subnet-id>
```

- `-e ic` targets mainnet (the engine runs on an IC subnet); `--subnet <subnet-id>` pins the deploy to **your engine's** subnet. Confirm the exact flags with `icp deploy --help` before running if unsure.
- Deploying consumes capacity on the engine; make sure the engine has room.

**Alternative: packaged upload.** If the project is distributed as a built `.icp` package and a direct `icp deploy` is not available, the user can upload the bundle instead: engine → **Your apps and services** → **Upload a bundle**, which walks through uploading the `.icp` bundle. The page's other button, **Build with agents**, gathers the other ways in: a coding agent, Caffeine, the CLI instructions this skill automates, and OpenSaaS for ready-made apps.

## Step 4 — Verify

- The `icp deploy` output reports the deployed canister ids.
- The canisters appear on the engine's **Your apps and services** page in the console; each canister's detail view offers an "Open in browser" link.
- After Step 2, the canisters are grouped under the app's name with their labels, and the app shows an "Open" button instead of bare principal rows. With an address and an icon path, it also shows its icon (allow for a short console cache delay). `getApps` on the engine-operator lists the record.
- A frontend (asset) canister is served at `https://<frontend-canister-id>.icp.net`.

Report the deployed canister ids (and the frontend URL, if any) back to the user.

## Step 5: Deploy a proxy canister (only if the app needs chain-key services)

Skip this step unless the app calls **threshold ECDSA or Schnorr** (Bitcoin, Ethereum), **vetKD / VetKeys**, the **exchange-rate canister** (XRC), the **Bitcoin API**, or the **EVM / SOL RPC** canisters: a console proxy relays nothing else for the engine's canisters (the exact list is in `cloud-engine-canisters`). Everything else (the app's own execution, storage, messaging, and HTTPS outcalls) is free on an engine and needs no proxy at all.

Those services live on other subnets and charge cycles per call, and an engine canister can neither hold cycles nor send a cycle-bearing message across the engine boundary. A **proxy canister** on a normal Application subnet makes the call on its behalf and pays from its own balance.

If you are writing or deploying such an app and do not have the proxy id yet, look it up now ("Find the engine's proxy" below), or ask for it (What You Need, item 3), rather than deploying with a placeholder: the first proxied call would fail.

### Which proxy

Two different canisters can play this role, and picking the wrong one produces a working-looking setup that fails at the first call:

| | **Console proxy** | **Self-deployed proxy** |
|---|---|---|
| Deployed by | The engine's **owner**, from the console (or the registry's `createProxy`, signed as the owner) | You, with `icp` |
| Authorized callers | Every canister on the engine's **subnet** (checked with the NNS registry), plus its controller | **Controllers only** |
| Your engine canisters may call it | Yes, automatically | Only after you add each one as a controller |
| What it relays for them | Only chain-key, Bitcoin and exchange-rate / RPC services (list in `cloud-engine-canisters`) | Anything |
| Your CLI identity may call it | **No** (rejected as `UnauthorizedUser`) | Yes: you are a controller |
| Threshold-key derivation | Isolated per calling canister | No isolation |
| Funded with | The engine's balance, automatically (no card) | Cycles you hold (`icp cycles mint`) |

- **App code calling chain-key services → the console proxy.** It is the one that admits your engine's canisters without per-canister configuration.
- **You calling something from the CLI** (`icp canister call --proxy`, `icp deploy --proxy`, canister-only management methods like `canister_info` or `raw_rand`) **→ your own proxy.** The console proxy cannot serve this: it rejects ingress from any non-controller principal, and your CLI identity is not one.

They are not substitutes, and they derive **different keys**: see the derivation warning in `cloud-engine-canisters` before switching an app from one to the other.

### Find the engine's proxy

The engine registry canister (`q6cfj-fyaaa-aaaar-qb77q-cai` on mainnet, the `engine-canister` in `https://opencloud.org/.well-known/ic-architecture`) keeps every engine's console proxies. Its `listEngineProxyIds` query names the ones the engine's canisters can call to **anyone on the engine** (owner, admin or developer), signed as the principal they use on the console:

- **CLI route**: the identity linked in Step 1 against the console origin. You need the engine id: the user's, from the console URL (`/console/engines/<engine-id>/…`), or one `listMyEngines` lists (the engines you are on). With several, `getEngineViews '(vec { "<id>"; … })'` gives each one's `subnet_id`: take the one on the engine's subnet (What You Need, item 2). These queries are free:

  ```bash
  icp canister call q6cfj-fyaaa-aaaar-qb77q-cai listMyEngines '()' -n ic --query
  icp canister call q6cfj-fyaaa-aaaar-qb77q-cai listEngineProxyIds '("<engine-id>")' -n ic --query
  ```

- **ICP MCP route**: `open_app` on the console origin (M1), then query `listEngineProxyIds` with `("<engine-id>")`, passing the `derivation_origin` that `open_app` returned. A Questions-only session can make this read. Not the principal you sign as at the engine (M3): that one is derived for the engine-operator's own origin, and the registry answers it `Unauthorized` unless the operator has already reported it as a member.

Read the answer:

- **`ok` with records `{ proxy_id = "…"; canister_id = principal "…" }`**: each is installed and relays for the engine's canisters, and its `canister_id` is the id to wire into the app (below). If there is exactly one, use it and tell the user which id you took.
- **Several, and the app signs or derives keys**: ask the user which one the app is to use, since every derived key follows that choice. Never pick one for them. For other targets any of them relays the same calls: take one and name it.
- **`ok = vec {}`**: no proxy is installed yet, but one may still be deploying, and another deploy takes another 3T cycles from the engine's balance. Signed as the owner, query `listProxies` with the same argument: a `Creating` or `Created` proxy is a deploy under way, so query again shortly. Signed as anyone else, ask the user whether a deploy is under way and wait for it. Only when none is does the owner deploy one (below).
- **`err = variant { Unauthorized }`** or **`NotFound`**: you are not signed as someone on the engine (for example, signed for another origin), or the engine id is wrong. Ask the user for the id (What You Need, item 3).
- **An error that the canister has no query method `listEngineProxyIds`**: the registry predates it. Its `listProxies` query, same argument and route, answers the engine's **owner** only; anyone else gets `Unauthorized` (ask the user, as above). Use a proxy whose `state` is `Ready = record { canister_id = principal "…" }`; `Creating` or `Created` is a deploy still under way, so query again shortly.

### Console proxy: the engine owner deploys it

Only the engine's **owner** can deploy one. There is no `icp` subcommand for it: the console's **Deploy a proxy** button calls the engine registry's `createProxy`, signed as the owner, and that takes the proxy's first cycles (3T) out of the engine's balance. So hand the owner these steps, then look the proxy up again ("Find the engine's proxy") or wait for them to send its id:

1. Open the engine in the console → **Integrations** in the engine's sidebar → the **Proxy canisters** card.
2. **Deploy a proxy**, then **Deploy proxy** in the dialog. There is no amount to choose and no card is charged: the proxy is created on a normal Application subnet out of the engine's balance, starting with a few dollars' worth of cycles.
3. Copy the **proxy canister id** from the card's table (it opens after a deploy; otherwise expand it with the **N deployed** toggle). That id is what the app calls. Admins and developers see the same ids there, without balances.

The deploy is refused while the engine is not serving, or when the engine's balance has too little free to cover the proxy's first cycles: the owner adds funds to the engine, then retries.

**Deploying it for the owner.** Only when the owner tells you to, and signed as the owner as in "Find the engine's proxy" (on the ICP MCP route, the same arguments in a `canister_update_call` on the registry):

```bash
icp canister call q6cfj-fyaaa-aaaar-qb77q-cai createProxy '(record { engine_id = "<engine-id>"; proxy_id = "proxy-<uuid-v4>" })' -n ic
```

`proxy_id` is your name for the proxy, unique on the engine: generate one and keep it. A call repeated with the same `proxy_id` finishes that proxy or answers with it, while a new `proxy_id` pays for a second proxy, so retry a timeout or an error with the same one. `err = variant { BadRequest = "another write is in flight for this engine" }` is transient: retry after a few seconds. Any other `BadRequest` says why the engine cannot fund a proxy (as above), and `Unauthorized` means you are not signed as the owner.

**How it stays funded.** Every few minutes while its balance is below a low threshold, the proxy asks for a top-up, which is sent out of the engine's balance: capped per hour, and never out of what the engine owes for its nodes. There is no **Top up** button and no automatic top-up setting for it; its row shows the balance and the cycles it has drawn so far. If it runs dry anyway, fund the engine (see "Paying for an engine" below).

Also on the owner's table: **Refresh balance** (a live read, since the displayed figure is cached) and **Delete proxy** (stops and deletes the canister; its unspent cycles, less the small reserve a canister keeps to run, go back to the engine's balance).

An engine may have **more than one** proxy ("Deploy another proxy"). Each has its own balance (all refilled from the same engine balance) and, for a signing app, its own key namespace.

### Wire the proxy id into the app

The app needs the id at runtime. Pass it as a canister environment variable rather than hardcoding it in source, so the same code can run against a local mock and against the engine:

```yaml
settings:
  environment_variables:
    PROXY_CANISTER_ID: "<proxy-canister-id>"
```

On the engine-operator `proxy` route, set it with `update_settings` (M6); on the `icp_deploy` route it comes from the manifest like any other variable. Read it in the canister the same way as any other environment variable, and treat it as **permanent configuration**: for an app that derives threshold keys, changing this value changes every address the app owns.

### Self-deployed proxy: the CLI path

For proxying *your own* calls. This one is the upstream `dfinity/proxy-canister`, deployed from a template:

```bash
icp new my-proxy --subfolder proxy       # pre-built wasm, no init args
cd my-proxy
icp deploy -e ic                         # NOT --subnet <engine-subnet>: see below
export PROXY_ID=$(icp canister status -e ic --id-only proxy)
```

Fund it, and check on it, with the cycles ledger:

```bash
icp cycles balance -e ic                 # what you hold
icp cycles mint --icp 1 -e ic            # ICP -> cycles, if you need more
icp canister top-up "$PROXY_ID" --amount 5t -e ic
icp canister status "$PROXY_ID" -e ic    # the proxy's own balance
```

Then pass it to any command that needs cycles or a canister-only management method:

```bash
icp canister call my-canister charge_me '()' -e ic --proxy "$PROXY_ID" --cycles 1_000_000_000_000
icp deploy -e ic --proxy "$PROXY_ID"
```

Three things to get right:

- **Do not deploy it onto the engine's subnet.** A proxy on a `CloudEngine` subnet is useless: it holds 0 cycles and cannot send a cycle-bearing message either. Omit `--subnet` (Step 3's engine-subnet flag is for your app, not for this) so it lands on a normal Application subnet.
- **It authorizes controllers only.** For an *engine canister* to call it, that canister's principal must be added as a controller (`icp canister settings update "$PROXY_ID" --add-controller <canister-id> -e ic`), one call per canister, repeated whenever a canister is added. This is the maintenance burden the console proxy exists to remove.
- **It does not isolate key derivation.** Any authorized caller can request any derivation path, and the keys it produces differ from the console proxy's. Do not point a signing app at one casually.

## Paying for an engine: which balance

Two balances exist, they are funded differently, and the app's own canisters have neither. Do not "top up the canister" on an engine without first establishing which of these is meant:

| Balance | What it pays for | How it is funded | What happens when it empties |
|---|---|---|---|
| **Engine balance** | The engine itself (its nodes, day by day), and the top-ups of its console proxies | **Add funds** on the engine's **Billing** page (charged to the card on file), and automatic top-ups that charge the card about a week before the balance would run out | The engine is **deleted**, with everything on it: not reversible, so treat a low-runway warning as urgent. An engine whose automatic top-up keeps failing is **halted**, and runs again once a payment lands |
| **Proxy cycle balance** | Only the calls the proxy relays (signing, vetKD, XRC, Bitcoin API, EVM/SOL RPC) | A console proxy refills itself from the engine balance (Step 5); a self-deployed one takes `icp canister top-up` | Relayed calls fail with `InsufficientCycles`; the proxy freezes rather than being deleted, and recovers on a later top-up |

A console proxy's top-ups come out of the engine balance, so a busy proxy shortens the engine's runway, though never by what the engine owes for its nodes.

The app's own canisters have **none** of these: they hold 0 cycles by design and cannot be topped up. A "0 cycles" reading on an engine canister is normal (see `cloud-engine-canisters`, pitfall 5).

## Code that runs on the engine

A cloud engine runs on a **`CloudEngine` subnet** with protocol-level call rules that differ from normal Application subnets: engine canisters hold 0 cycles and must **never attach cycles** to any call, **cross-subnet calls must be bounded-wait**, HTTPS outcalls are made directly and free, and cycle-bearing cross-subnet targets (exchange-rate XRC, threshold ECDSA/Schnorr, vetKD) go through the engine's funded **console proxy canister**. Before writing or debugging any canister code that will run on the engine, load the **`cloud-engine-canisters`** skill — it has the rules, the proxy interface, and the pitfalls.

## Common Pitfalls

The first group applies to every route. The rest are specific to how the code got onto the engine — read the group for the route you picked in "Choose the Deploy Route First", and the first group always.

### Any route

1. **Deploying to an engine without its subnet id — omitted, or guessed.** Both failures are expensive and neither announces itself. **Omitting it** is the quieter one: `subnet` on `icp_deploy` (and `--subnet` on `icp deploy`) is optional, and with no explicit value the subnet falls back to the one of the first canister already in `canister_ids`, or, on a first deploy, to **a random public application subnet**. The canisters are then ordinary billed canisters, about $4 each out of the user's cycles balance, the engine is untouched, and the tool still reports `deployed`; every later deploy of that app inherits that subnet from the mapping. **Guessing it** fails the deploy or puts the canisters on somebody else's subnet. Pass the engine's real subnet id on **every** deploy of that app: required on the first, harmless after. Passing it only after the canisters exist elsewhere moves nothing: that deploy is refused before it changes anything ("Always pass the engine's subnet id"). Read it from the engine registry (`listMyEngines`, then `getEngineViews` for the ids it returns — `subnet_id`, `engine_operator_id` and `platform_domain`) or ask the user for it (console → **Settings**) — never invent one.

2. **Confusing the two things called "proxy".** The **proxy canister** (Step 5) is a console-funded canister on a normal subnet that relays *chain-key services* — XRC, threshold ECDSA/Schnorr, vetKD, the Bitcoin API, EVM/SOL RPC — for the app's code at runtime. The engine-operator's **`proxy` method** (M5) is a management-call relay used to *create and install* canisters at deploy time. Neither can do the other's job: the console proxy cannot create a canister, and the operator's `proxy` relays nothing for your running code. A chain-key call routed at the engine-operator, or a deploy attempted through the console proxy canister's id, fails in ways that read like a permissions problem.

3. **Picking the wrong route.** With a *usable* `icp_deploy` in your tool list, hand-driving the engine-operator's `proxy`, linking a CLI identity, or asking the user to move to a local session all waste round trips the tool makes unnecessary — in a sandbox *and* in a local session. Usable is the whole test, and the route table says what makes a route usable: a project that does not bundle, syncs with a plugin a hosted server does not run, or cannot get its bundle to the server goes elsewhere however prominently the tool appears. Reach for the `proxy` route only for a project with no sync step, and only in a sandbox where `icp_deploy` is absent or cannot take the bundle — in a local session without `icp_deploy`, the CLI ships what that route cannot. In a sandbox with neither tool, the CLI sign-in cannot complete at all: ask the user for a local session or the connector before you build, not after.

4. **Skipping the app record.** Without one (Step 2), the canisters still deploy and work but render as bare, unnamed principal rows in the console. The engine-operator's `setApp` (or, on an older engine-operator, the `__META_*` variables) is what produces a named app with labelled canisters and an "Open" button. Once an app is written with `setApp`, its canisters' `__META_*` variables are ignored: fix its name, main canister or icon with `setApp`, not with the variables.

5. **No main canister, or a wrong `__META_MAIN_CANISTER` value.** In `setApp`, `main_canister` must be one of `canisters`; without it the app has no "Open" button. On an older engine-operator, `__META_MAIN_CANISTER` is matched as the exact string `"true"`. A boolean, `"True"`, or marking more than one canister means no (or the wrong) "Open" button. Mark exactly one entry-point canister.

6. **Inventing an icon field.** In `setApp` the icon is `icon_path`, resolved against `base_url`. On an older engine-operator the variable is `__META_ICON_PATH` (a path resolved against `__META_BASE_URL`). Do not guess `__META_ICON`, `__META_LOGO`, or `__META_ICON_LINK` — they are ignored, so the icon silently never appears.

7. **Icon on the wrong canister, or an icon that is not a served path.** With `setApp`, the icon is the record's `icon_path`. With the variables, it is `__META_ICON_PATH` on the **main** canister: on any other canister it does nothing. A relative path resolves against the app's address (`base_url`, or `__META_BASE_URL`), or against the main canister's own address when there is none, and a full `https://` URL is used as it is. A `data:` URI, a non-https address, or a path the frontend does not serve means no icon. (The "Open" button still works: it falls back to the main canister's gateway URL.)

8. **Build timestamps in wasm metadata.** Metadata is baked into the wasm and must be deterministic — a build time (`$(date)`) changes every build even with identical source, breaking reproducibility and changing the module hash on every deploy. The deterministic alternative is the last commit's date, `service:git:updated_at` = `$(git log -1 --format=%cI)` — a property of the source tree, not the build. The deploy time itself comes from the canister history recorded by the network, never from metadata.

9. **Git metadata substitutions in a non-git project.** Outside a git repository, `$(git rev-parse HEAD)` does not fail the build — it silently bakes garbage: `service:git:sha` becomes the literal `+dirty` and `service:git:origin` comes out empty. Check for a git repo first (`git rev-parse HEAD` succeeds); if there is none, set only `service:version` with an explicit value (or `git init` and commit before deploying, if version control is wanted anyway).

10. **Letting an engine app collect sign-ins before pinning a derivation origin.** Internet Identity principals are per-origin, so adding a custom domain later turns every existing user into a stranger at the new address — and the fix cannot be applied retroactively without orphaning the accounts already made under the old origin. On the first deploy of any app that uses II, set `derivationOrigin` to the address of the canister that serves the frontend, built from its canister id (`https://<frontend-canister-id>.icp.net`), even when that is currently the app's only origin. Do **not** copy the app's address (`base_url`, or `__META_BASE_URL`): it is allowed to point at a custom domain, and a custom domain is exactly what must not become the derivation origin. See the `user-sign-in` skill for the `.well-known/ii-alternative-origins` half.

11. **Deploying the console proxy on your own initiative, or with a fresh name on each retry.** There is no `icp` subcommand for it. The console's button calls the engine registry's `createProxy`, which only the engine's owner may call, and each proxy takes 3T cycles out of the engine's balance. Hand the owner the console steps (engine → **Integrations** → **Proxy canisters** → **Deploy a proxy**) unless they tell you to deploy it for them. Then call `createProxy` signed as the owner, and retry with the same `proxy_id`: a new one pays for a second proxy (Step 5). It needs no funding step: it is paid from the engine's balance. An agent *can* do the whole self-deployed-proxy path unattended, but that is a different canister with different authorization (Step 5).

12. **Deploying a self-deployed proxy onto the engine's subnet.** Reusing Step 3's `--subnet <engine-subnet-id>` puts the proxy on the `CloudEngine` subnet, where it holds 0 cycles and may not send cycle-bearing messages either, so it cannot do the one thing a proxy is for. Omit `--subnet` so it lands on a normal Application subnet.

13. **Expecting a self-deployed proxy to accept calls from engine canisters.** It authorizes **controllers only**. An engine canister calling it gets `UnauthorizedUser` until that canister's principal is added with `icp canister settings update <proxy> --add-controller <canister-id> -e ic`, and again for every canister added later. The console proxy authorizes every canister on the engine's subnet instead, which is why it is the right one for app code.

14. **Deleting a proxy that a signing app derives keys from.** The delete button sends the unspent cycles back to the engine's balance, which makes it look like a tidy-up. It is not: threshold keys are derived from the proxy's own principal, so deleting it (or repointing the app at another proxy) changes every Bitcoin/Ethereum address the app owns and strands any funds at the old ones. See `cloud-engine-canisters` for the derivation rules before touching a proxy that an app already signs with.

15. **Confusing the balances.** "The canister is out of cycles" means something different for each: an engine canister holds 0 cycles by design and cannot be topped up, the *engine's* balance running low is fixed with **Add funds** on its Billing page, and `InsufficientCycles` from a relayed call is the *proxy's* balance (for a console proxy, which refills from the engine's balance, that again means funding the engine). Establish which one before topping anything up, and note that the engine's balance running out deletes the engine.

16. **Deploying a proxy-dependent app without the proxy id.** An app that signs, derives vetKeys, reads exchange rates or calls the Bitcoin API or EVM/SOL RPC deploys fine with a placeholder, a guessed id or an id from another engine, then fails on its first proxied call (`UnauthorizedUser`, or keys and addresses that belong to someone else's proxy). Look the id up with `listEngineProxyIds`, or ask for it, before deploying (What You Need, item 3). If the engine has none, the owner deploys one (Step 5); never stand in a self-deployed proxy for it.

17. **Serving a custom domain from a canister without `on_config_update`, or dropping a file the app ships.** The HTTP gateway needs each custom domain in `/.well-known/ic-domains`, and Internet Identity needs it in `/.well-known/ii-alternative-origins`. On certified-assets v1.1.0 or later the canister writes both from the engine's config: build frontends on `@dfinity/static-site@v1.1.0` (`references/engine-config.md`). On certified-assets 0.4.3 to 1.0.x (`@dfinity/static-site` up to v1.0.0) the engine falls back to writing them itself with `upload_asset`. On an older canister the console warns that the engine can't write these files, and the domain does not work. To fix an app that is already deployed, bump the recipe to `@dfinity/static-site@v1.1.0` and run `icp deploy -e ic`. If the sync then stops with `assets canister version mismatch`, run `icp canister install <frontend> --mode upgrade -e ic` (v0.4.x or v1.0.x to v1.1.0 is non breaking, so the state stays), then `icp deploy -e ic` again. From v0.3.x the bump is breaking: see the `static-site` skill, pitfall 11. The engine keeps what the app ships in these files and removes only its own entries, so keep shipping any of them the app needs: a canister other apps sign in through must keep shipping its `ii-alternative-origins`. An app that ships neither can list both in a `_preserve` file at the root of `dir`. A deploy drops the engine's entries until its next pass (within 10 minutes): after deploying a canister that has domains, or one other apps sign in through, call the engine-operator's `refreshCanister` on it. On v1.1.0 or later, list all three files in `_preserve` and ship none of them instead.

18. **Sending `setApp` only what changed.** The call replaces the app's whole record: a canister missing from `canisters` leaves the app, and a field left out is cleared, so an icon or address set in the console disappears. Read the app with `getApps`, change what the user asked for, and send the rest unchanged. A new `key` makes a second app instead of renaming the first: keep the key, change `name`.

19. **Shipping an app whose canisters lack `on_config_update`.** The engine configures every recorded app through `on_config_update`, in the form only certified-assets v1.1.0 and later read (and v1.1.0-beta.5), and which backends must implement themselves. An earlier v1.1.0 beta takes the call but signs in on its own. On `@dfinity/static-site` v1.0.0 or older, or a backend without the method, the canister shows `unsupported`. In a suite with a `sign_in_app` its asset canister then writes no sign-in or domain files, and its users get another principal. A `derivationOrigin` baked into the build, or `ii-*` files shipped in it, override what the canister writes. Point the recipe at `@dfinity/static-site@v1.1.0`, list the three files in `_preserve`, read `/.well-known/ii-derivation-origin` at page load, implement the method in every backend, and wait for `applied` before anyone signs in: see `references/engine-config.md`.

### `icp_deploy` route (ICP MCP)

1. **Enrolling the wrong principal for `icp_deploy`, or one that needs nothing.** On a cloud engine `icp_deploy` signs as the user's console principal: `get_app_principal` with `derivation_origin: "https://opencloud.org"` and no `account`. Do not read one at `https://cli.id.ai`, and do not enrol the operator-origin principal the `proxy` route uses; neither is the one this deploy presents. Check the console principal with the operator's `getRole` first: the engine's owner, and anyone the owner invited at the console, already hold a role, so enrol only a principal that has none, as `developer`, once per engine (see "The `icp_deploy` Route"). If the deploy is refused because Internet Identity resolved it to a named default account, enrolling that account does not help: clear the default, re-read the principal, and enrol the unnamed one only if it lacks a role. Do not answer an unauthorized deploy by linking the CLI or relinking the connector.

2. **Falling back to the `proxy` route for a large wasm or an asset canister.** Neither is a reason. `icp_deploy` chunks a module over 2 MiB by itself, and it runs the sync step from the bundle, so a `@dfinity/static-site` frontend ships in the same call. The limits that make those hard belong to the hand-driven `proxy` route: no calls into the canister it installed, and roughly 300 KB of wasm per `install_code` once `\xx` escaping is counted against the 1 MiB textual-argument ceiling.

3. **Dropping the `canister_ids` the deploy returned.** Writing them back to `.icp/data/mappings/<environment>.ids.json` is `deploy-with-mcp`'s first pitfall, and an engine does not soften it. The duplicate set the next deploy creates costs no cycles here, which is exactly why it goes unnoticed: it shows up as a second, unexplained group of canisters in the engine console, and the app record (Step 2) still points at the first. Write the mapping back after every final answer, including a failed or interrupted one. An `in_progress` answer is not final: its `canister_ids` are still growing, so follow the deploy to its end first (pitfall 4).

4. **Treating a timed-out or `in_progress` call as a failed deploy.** The deploy runs on the server, not inside the call. A call answers within about half a minute, with the final result or with status `in_progress`, and a call that timed out in the client, was cancelled, or lost its connection left the deploy running. In every one of those cases, make the **same call again, with exactly the same arguments** (`bundle_upload`, `environment`, `subnet`, `canister_ids`, `attempt`): it follows the deploy that is running, or returns the result of the one that ended (kept for a day), instead of beginning a second one. Do not bundle again, upload again, or deploy from an empty or older mapping, and do not tell the user the deploy failed: each of those starts a second deploy, which on an engine is a second set of free canisters nobody notices. Changing any argument while the first deploy runs is refused. After a deploy that did end `failed` or `interrupted`, write its `canister_ids` back and deploy again with that mapping and the same `bundle_upload` (the upload is kept for five more minutes, five deploys in all); pass `attempt` one higher only when no argument would otherwise change. An `icp_deploy` whose schema has no `attempt` argument is an older server, where the call lasts as long as the deploy: keep that call open instead. Repeating the call is the safest move, not a guarantee. A server that crashed mid-deploy can run the same call again, so while you follow a deploy keep the ids each answer lists in mind (the mapping file is still written only from the final answer): if a later answer to the same call lists fewer ids, names other ids for the same canisters, or has a smaller `elapsed_secs`, a second run began, and canisters from the first run exist which this answer does not list. Tell the user, and settle with them which to keep before anything is deployed again. Likewise when a final `interrupted` or `failed` answer's error says a call went unanswered or was given up on, or that the server was stopped while the deploy ran: a canister may exist that nothing lists, so do not deploy again until the user has checked.

### icp CLI route

1. **Sign-in not completed.** Running `icp identity link web …` but not finishing the Internet Identity sign-in in the browser leaves the CLI unlinked; later commands fail with authorization errors. Re-run and wait for the user to confirm the browser flow finished. If no browser ever opened, the command is stalled at the "Press Enter to log in" prompt — relaunch with a piped newline, `printf '\n' | icp identity link web …`, never `< /dev/null` (see Step 1). If the CLI runs in a remote sandbox, re-running can never complete — see "Assuming the browser and CLI share localhost" below, and the delegation handoff in Step 1.0.

2. **Wrong or missing `--app` domain.** Any domain other than the console host, or no `--app` at all, derives a different principal, and the engine rejects the deploy as not authorized. Relink with the exact domain (Step 1). If the deploy is rejected as unauthorized after linking with the default `--app opencloud.org`, ask the user for the exact URL they sign in with and relink with its host.

3. **Deploying with the anonymous identity.** The default local identity is anonymous and is not the engine admin. You must link and `icp identity default <your-identity-name>` first.

4. **Using `dfx`.** This ecosystem uses `icp`, never `dfx`. The correct sequence is `icp identity link web <name> --app <console-domain>` (Step 1), then `icp deploy -e ic --subnet <subnet-id>` (Step 3). See the `icp-cli` skill.

5. **Assuming the browser and CLI share localhost.** `icp identity link web` returns the delegation to `127.0.0.1:<port>` on the CLI host. If the CLI runs in a remote sandbox while the user's browser is on a different machine, the sign-in never completes and later commands fail with authorization errors — no amount of re-running the link fixes it. If an ICP MCP route can finish the project, by the route table's conditions, use it instead. Without either, see Step 1.0: prefer a local session, where the browser and CLI share a loopback, or the ICP MCP connector, and use the delegation handoff (`icp identity delegation request` / `sign` / `use`) only when the user has neither option. Ask before you build in the sandbox, not after.

6. **Expecting the delegation handoff to fix a missing network.** The handoff moves signing authority, not connectivity — `icp deploy` still needs the network from the shell that runs it. If the CLI shell has no network at all (a sandboxed device bridge: DNS blocked, HTTPS fails), no `icp` network command can run there, link or deploy. Do not offer to "do the rest" from that shell and do not tunnel — hand the user one script for their real terminal (see "No-network CLI host" in Step 1.0), where the normal link flow works because terminal and browser share a loopback.

7. **A sync step that fails through `--proxy`.** `icp deploy --proxy <engine-operator-id>` creates and installs the canisters, but a sync step that reads a canister's metadata through the management canister (some script plugins do, to find the canister's interface) is refused there, and the deploy ends with the sync steps failed. The canisters are installed. Finish with `icp sync -e <environment>` without `--proxy`, as a controller of the canisters.

8. **A large site's upload stops at the plugin's time limit.** A sync plugin gets 60 seconds of compute by default. A site with many or large files runs out while it compresses them. Raise the limit for that run: `ICP_CLI_PLUGIN_COMPUTE_LIMIT_SECS=900 icp sync -e <environment>`.

### Engine-operator `proxy` route (ICP MCP)

1. **Assuming the connector signs as the console principal.** Internet Identity principals are per-origin, and at the engine the connector signs as the principal derived for the engine-operator's own origin, `https://<engine_operator_id>.icp.net`. It is not the user's console principal and not a CLI identity, so a `proxy` call answers `UnauthorizedUser` until that principal is an engine member, even for the engine's owner. Read it with `get_app_principal`, then enrol it: signed as the owner, with the registry's `enrollEngineDeveloper`; otherwise with the invite link the owner confirms (M3). A `canister_update_call` without `derivation_origin` gets the same answer for a different reason: it runs anonymously, so pass the derivation origin `open_app` returned on every call.

2. **A Questions-only connector session.** With the **Questions only** access level, reads work and every state-changing call is rejected by the network, `create_canister` and `install_code` included. This is not an engine permission problem, so the invite link does not fix it. Ask the user to reconnect with **Actions & questions** (M0).

3. **Calling the management canister directly, or confusing the two proxies.** The connector refuses calls to `aaaaa-aa`; deploys go through the engine-operator's `proxy` method (M5). That method is not the chain-key proxy canister of Step 5, and the console proxy canister cannot create or install canisters: it relays only chain-key, Bitcoin and exchange-rate / RPC services. See "Confusing the two things called proxy" above.

4. **Creating a canister without listing the engine-operator as a controller.** `create_canister` through `proxy` always adds you, but the operator only when you list it in `settings.controllers`. Without it, `proxy` can no longer reach the canister (no install, no settings), and the owner cannot remove it with `deleteCanisters` either. List the operator in the create call (M5, step 1).

5. **Textual Candid in `proxy`'s `args`.** `args` is a `blob` holding the **binary** Candid encoding of the management method's argument (bytes starting with `DIDL`), and `result` comes back the same way. Passing the textual `(record { … })` as `args` makes the management canister fail to decode the argument. Encode it with a Candid library first (M5).

6. **Expecting the connector to finish a deploy that needs calls into the new canister.** The connector calls only canisters an app declares, and the engine's manifest declares only its operator. It can install your wasm through `proxy`, but it cannot call the canister you installed, so it cannot upload an asset canister's files. Ship configuration in the init argument or environment variables — or, for an app that needs an asset upload, check your tool list for `icp_deploy` before concluding it cannot be done, and otherwise use the CLI route.

## Additional References

- Read the connector's **`deploy-with-mcp`** guide (`skill://deploy-with-mcp`) for the `icp_deploy` procedure itself: bundling with `icp project bundle`, the `bundle_path` / `bundle_upload` distinction and the upload, the tool's arguments and answer, following a deploy with the same call while it answers `in_progress` or after a call that timed out, writing `canister_ids` back, and what to do on a failed, interrupted or under-funded deploy. It is the canonical copy — this skill adds only what a cloud engine needs (the subnet id, enrolling the deploy principal).
- Read `references/engine-config.md` before building any app for an engine: the engine's config (`on_config_update`) for every app's frontend and backend canisters, the certified-assets release frontends need, the `_preserve` file, reading the derivation origin at page load, `frontend_origins` for backends that check attributes, suites whose apps sign in together, and how to check each canister's state.
- Load `cloud-engine-canisters` for the call rules for code that runs on the engine: never attach cycles, bounded-wait cross-subnet calls, direct HTTPS outcalls, and the console proxy for cycle-bearing cross-subnet targets (XRC, threshold signing, vetKD). Load it before writing or debugging engine canister code.
- Load `icp-cli` for general icp CLI usage (`icp.yaml`, recipes, environments, bindings, identities). Load it for anything beyond this cloud-engine deploy flow — in particular when the project does not build or package yet.
- Load `user-sign-in` for details of the Internet Identity sign-in that Step 1 triggers in the browser.
- Load `service-discoverability` for the `/.well-known/ic-architecture` manifest that decides which canisters the ICP MCP connector may call, including how an app you deployed can declare its own canisters, and the operator terms that publishing it accepts.
- ICP MCP connector setup (ChatGPT plugin, Claude, custom connector URL): https://mcp.internetcomputer.org/.
- Load `vetkeys` for what vetKD is and how VetKeys are used, once a proxy is in place: its call code targets a normal subnet, so see `cloud-engine-canisters` for the proxied form an engine needs.
- Load `cycles-management` for cycles on ordinary (non-engine) canisters: balances, freezing thresholds, and ICP-to-cycles conversion via the CMC.

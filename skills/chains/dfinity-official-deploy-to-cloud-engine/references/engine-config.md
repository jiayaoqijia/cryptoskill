# The Engine's Config: Domains and Sign-In for Every App

The engine-operator configures every app on the engine the same way: it calls `on_config_update` on every canister of the app with the app's config. It calls again after every change: a custom domain added or removed, a new name or icon, the app joining or leaving a suite. Each canister applies what it needs:

- an asset canister writes its own `/.well-known/ic-domains`, `/.well-known/ii-derivation-origin` and `/.well-known/ii-alternative-origins`, so its custom domains pass the gateway's check and Internet Identity gives people the same principal at every address of the app;
- a backend keeps the domains of the app's other canisters, for example to build links.

This holds for **every app**, in a suite or not: a frontend and a backend recorded with `setApp` (SKILL.md, Step 2) get their app's config. Build every app for it:

1. Every asset canister runs certified-assets **v1.1.0-beta.2** or later, with a `_preserve` file (below).
2. Every other canister of the app, backends included, implements `on_config_update` (below). A backend with no use for the config still implements it and answers `Ok`.
3. The frontend reads `derivationOrigin` from `/.well-known/ii-derivation-origin` at page load.

A canister without `on_config_update` shows `unsupported`. For an asset canister of an app in no suite, the engine then falls back to writing its `ic-domains` and `ii-alternative-origins` itself with `upload_asset`. Do not build new apps on that fallback: `on_config_update` is the way the engine configures apps.

## Asset canisters: certified-assets v1.1.0-beta.2

Only certified-assets v1.1.0-beta.2 and later take `on_config_update`. `@dfinity/static-site` in the recipe registry is v1.0.0, which does not, so point at the release's own recipe. A recipe given by URL needs its `sha256`:

```yaml
# icp.yaml
canisters:
  - name: frontend
    recipe:
      type: https://github.com/dfinity/certified-assets/releases/download/v1.1.0-beta.2/recipe.hbs
      sha256: 821e40780f25ea9a6255f173724128e4ae030c032affa3a579abcf6b8fd5f7a4
      configuration:
        dir: dist
        build:
          - npm run build
```

Moving a deployed canister from `@dfinity/static-site` v0.4.x or v1.0.0 to this recipe is an upgrade that keeps its files. Run `icp deploy -e ic` with the engine's subnet as usual. Do not use v1.1.0-beta.1: it writes the sign-in address as `https://<id>.icp0.io`, which backends that check attributes reject (see "Backends that check attributes" below).

Keep the three written files across deploys. A deploy deletes every file the build does not ship, so list them in a `_preserve` file at the root of `dir`. With Vite, put it in `public/` so it lands in `dist/`:

```text
# Written by the canister from the engine's config.
/.well-known/ic-domains
/.well-known/ii-derivation-origin
/.well-known/ii-alternative-origins
```

Do not ship any of the three in the build: a shipped copy replaces what the canister wrote. Without `_preserve`, ask the engine to send the config again after each deploy with `refreshCanister` (below).

## What the config holds

```candid
type CanisterConfig = record {
  canister_id : principal;
  domains : vec text;
  derivation_origin_canister : opt bool;
  display_name : opt text;
  icon : opt text;
};
service : {
  on_config_update : (vec record { text; CanisterConfig }) -> (variant { Ok; Err : text });
}
```

Each call carries an entry for every canister that is configured together, and each canister finds its own by id:

- **An app in no suite:** every canister of the app, keyed by its `name` in `setApp` (its id when it has none). No entry sets `derivation_origin_canister`, so each asset canister is its own derivation origin.
- **An app in a suite with a sign-in app:** every canister of every app of the suite, keyed `<app key>/<canister name>`, lowercased (`crm/frontend`). The sign-in app's main canister has `derivation_origin_canister = opt true`.

`display_name` is the app's name and `icon` its icon as an `https://` address. `domains` are bare hostnames.

## What each asset canister writes

| File | App in no suite | Suite: sign-in app's main canister | Suite: every other canister |
|------|-----------------|-----------------------------------|-----------------------------|
| `/.well-known/ii-derivation-origin` | Its own `https://<id>.icp.net` | Its own `https://<id>.icp.net` | The sign-in canister's `https://<id>.icp.net` |
| `/.well-known/ii-alternative-origins` | Its own custom domains | Every other canister's `https://<id>.icp.net`, and every domain of the suite | An empty list |
| `/.well-known/ic-domains` | Its own custom domains | Its own custom domains | Its own custom domains |

## Sign in with the written derivation origin

Read the derivation origin at page load, never from the build. The same code works in and out of a suite: an app in no suite reads its own address, and an app that joins a suite later follows it without a rebuild.

```ts
import { AuthClient } from "@icp-sdk/auth/client";

// Throws until the canister has written the file: never sign in without it.
async function loadDerivationOrigin(): Promise<string> {
  const response = await fetch("/.well-known/ii-derivation-origin", { cache: "no-store" });
  const origin = response.ok ? (await response.text()).trim() : "";
  if (!origin) throw new Error("the sign-in address is not configured yet");
  return origin;
}

// Call from the app's async startup or a framework lifecycle hook (onMount, useEffect).
export async function createAuthClient(): Promise<AuthClient> {
  return new AuthClient({ derivationOrigin: await loadDerivationOrigin() });
}
```

Do not `await` at the top level of a module instead: Vite 6 and earlier reject top-level `await` with their default build target, and raising `build.target` to make it compile is not the fix (`user-sign-in` skill, pitfall 3).

**Do not fall back to the page's own origin when the file is missing, empty or fails to load.** Signing in without the derivation origin derives the principal from the address the person happens to be on, which in a suite, or at a custom domain, is another user. Keep sign-in disabled, show that it is not available yet, and retry the load.

Pass the value as written. Internet Identity gives the same principal for `icp.net`, `icp0.io` and `ic0.app`, but attributes carry the origin with the spelling the page sent.

A freshly installed canister serves no `ii-derivation-origin` until the engine's first `on_config_update`, so sign-in stays disabled until then: wait for `applied` (below) before the app goes live. Outside an engine, on a local replica, nothing sends the config: call `on_config_update` yourself with the canister's own entry, as the engine would.

## Backends: implement `on_config_update`

The engine sends the config to every canister of an app, not only to asset canisters. Implement the method in every backend:

- Accept the call from the engine-operator only. The engine does not make itself a controller of a backend (it joins only certified-assets canisters' controllers), so compare the caller with the operator's id, passed at install or set as a canister environment variable.
- Keep the latest config whole: it replaces what the canister held.
- Answer `Err` with a reason to refuse. The engine shows it as `failed`.
- Read only the fields you need: Candid drops the rest.

A Motoko backend that keeps the config and builds a link to its app's frontend from the frontend's current custom domain:

```motoko
import Principal "mo:core/Principal";

// `operator` is the engine-operator's id, given at install.
persistent actor class Backend(operator : Principal) {
  type CanisterConfig = { canister_id : Principal; domains : [Text] };

  var config : [(Text, CanisterConfig)] = [];

  public shared ({ caller }) func on_config_update(update : [(Text, CanisterConfig)]) : async {
    #Ok;
    #Err : Text;
  } {
    if (caller != operator) return #Err("only the engine-operator sends the config");
    config := update;
    #Ok;
  };

  // Where a canister is served now: its first custom domain, or its canister address.
  func urlOf(name : Text) : ?Text {
    for ((n, c) in config.vals()) {
      if (n == name) {
        return ?(if (c.domains.size() > 0) "https://" # c.domains[0] else "https://" # Principal.toText(c.canister_id) # ".icp.net");
      };
    };
    null;
  };

  // For example, the link an invitation email carries. In a suite the name is "<app key>/frontend".
  public query func inviteLink(team : Text) : async ?Text {
    switch (urlOf("frontend")) {
      case (?url) ?(url # "/join/" # team);
      case null null;
    };
  };
};
```

A launcher that lists the apps of its suite reads `display_name` and `icon` the same way.

## Backends that check attributes

A backend that verifies Internet Identity attributes with the `identity-attributes` library (see the `user-attributes` skill) compares the attested `implicit:origin` with its `frontend_origins` as text. Set `frontend_origins` to the derivation origin exactly as the file holds it: the app's own frontend canister for an app in no suite, the sign-in canister in a suite.

```text
https://<derivation-origin-canister-id>.icp.net
```

The `icp0.io` form of the same canister fails with `FrontendOriginMismatch`, although sign-in itself works.

## Suites: apps that sign in together

A **suite** is a group of apps on one engine that act as one product: every app derives the same principal for a person, so they are the same user in every app. One app of the suite, the **sign-in app** (often a launcher), is the one every app signs in through, by its main canister.

```bash
icp canister call <engine-operator-id> setSuite '(record {
  key = opt "my-suite";
  name = opt "My Suite";
  apps = opt vec { "launcher"; "crm"; "hr" };
  sign_in_app = opt "launcher";
})' -n ic
```

- `apps` holds app keys and replaces the suite's list. An app left out leaves the suite and gets its own app's config again. An app is in one suite at most.
- `sign_in_app` is one of `apps`. Without it, the suite only groups its apps in the console, and each app keeps its own app's config.
- You may write a suite when you may `setApp` every app it lists or held: the engine's owner and admins, or a member who controls each app's canisters.
- **Choose the sign-in app before anyone signs in.** Changing or dropping it later gives every user of every app a new principal. The operator refuses that without `force_sign_in = opt true`.
- **Write the suite before you protect any of its canisters.** A suite with a protected canister takes no new app and no new sign-in app.
- The engine writes no file for a canister of a suite with a sign-in app. A suite asset canister without `on_config_update` gets no domain or sign-in files, so shared sign-in and its domains do not work.

This replaces the manual setup the `custom-domains` skill describes for a suite (Step 2: shipping the sign-in canister's `ii-alternative-origins`, `setSignInCanister`). Do not combine the two.

Steps for a suite:

1. Build every app as above.
2. Deploy the apps and record each with `setApp`, with its canisters and its main canister.
3. Write the suite with `setSuite`, naming its `sign_in_app`.
4. Wait until `getSuiteConfigs` shows `applied` for every canister, usually within seconds.
5. Set each app's custom domain (below).
6. Open two apps of the suite and sign in to both: the principal is the same.

A shared principal is not a shared session: each app still signs the person in on its own origin. To sign in once and be signed in to the other apps too, add the shared state and per-app reauthentication the `single-sign-in` skill describes, using the sign-in canister's address as the primary origin.

## Domains

Set a custom domain on the app's **Domain** page in the console, or with `addCanisterDomain` (the engine's owner or an admin):

```bash
icp canister call <engine-operator-id> addCanisterDomain '(record { canister_id = opt principal "<frontend-canister-id>"; domain = opt "app.example.com" })' -n ic
```

The engine sends the new config to every canister of the app, or of its suite, and the asset canister writes the domain into its files. Register the domain with the HTTP gateway as the `custom-domains` skill describes.

## Check the state, send again

| Status | Meaning |
|--------|---------|
| `applied` | The canister took the latest config. |
| `pending` | The engine has not sent it yet. |
| `busy` | A deploy was writing to the canister. The engine tries again at its next sweep. |
| `unsupported` | The canister has no `on_config_update`: an asset canister older than v1.1.0-beta.2, or a backend without the method. |
| `failed` | The canister refused, with its reason in `message`. |

- Any canister: `getCanisterRegistry` (engine members) gives each canister's `config` state. `refreshCanister` sends its app's config again, for example after a deploy without `_preserve`:

  ```bash
  icp canister call <engine-operator-id> refreshCanister '(record { canister_id = opt principal "<canister-id>" })' -n ic
  ```

- A suite: `getSuiteConfigs` (engine members) lists every suite with a sign-in app, its sign-in canister and each canister's state. `pushSuiteConfig` sends the suite's config again:

  ```bash
  icp canister call <engine-operator-id> pushSuiteConfig '(record { key = opt "my-suite" })' -n ic
  ```

## Let the engine call asset canisters

Certified-assets' `on_config_update` accepts a controller or a principal authorized to sync. When an asset canister refuses the engine-operator as unauthorized, the operator adds itself to the canister's controllers, keeping the others, and calls again. You need to do nothing, except for a canister that is protected or deployed by proposal: it shows `failed` with an authorization error, because the operator can't add itself.

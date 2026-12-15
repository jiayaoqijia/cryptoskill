# The App Manifest: Declare a Bundle's Apps and Suite

`icp_appmanifest.yaml` sits next to the project's top-level `icp.yaml`. `icp project bundle` copies it into the `.icp` file as it is. It tells a cloud engine which apps the bundle's canisters make, whether they form a suite, and which app people sign in through. With it, nobody calls `setApp` and `setSuite` by hand after an install.

## The file

```yaml
version: 1

# What the bundle is called when it is uploaded.
name: My Suite
description: Three apps that share one sign-in.

suite:
  # A suggestion: the person installing may change it.
  key: my-suite
  name: My Suite
  # The key of one of `apps`. Every app derives its principals for that app's
  # main canister. Do not change it once people have signed in.
  signIn: launcher
  # Optional, off when left out: give every app a subdomain of the engine's domain.
  subdomain: true

apps:
  # key: the app's identity on the engine. Do not change it after the first install.
  - key: launcher
    name: Launcher
    description: Start page of the suite
    # A name from `canisters`: the canister the app opens at.
    main: launcher
    # Left: the canister's name in the project. Right: its label in the console.
    canisters:
      launcher: Frontend
      launcher-backend: Backend

  - key: my-app
    name: My App
    # A path the main canister serves.
    icon: /icon.svg
    main: apps/my-app:frontend
    canisters:
      apps/my-app:frontend: Frontend
```

## What each part decides

- **`apps[].main`** is the canister the app opens at: the console's **Open** button, the icon's address and the default target of a new domain. In an app with a frontend and a backend it names the frontend.
- **`suite.signIn`** names one app. That app's `main` is the one address every app of the suite derives Internet Identity principals for, and the canister that lists every other address as an allowed origin. Three apps have three `main`s, so the suite has to say which one is shared.
- **Without `suite` and `apps`**, the bundle is one app (see "A bundle that is one app"). The console refuses `apps` without `suite`. `applyManifest` from a terminal accepts apps without a suite: each app then stands alone, its own `main` is what its own canisters sign in through, and nothing is shared between apps.
- **`suite.subdomain`** asks the engine for one subdomain per app (below). It is a boolean and is off when left out.
- **`suite.key`** and `suite.name` are suggestions. The console lets the person installing change the name, and picks another key when one is taken, so the same bundle can be installed twice on one engine.

## A subdomain for each app

With `subdomain: true` under `suite`, each app's main canister is served at

```text
<app key>-<suite key>.<engine domain>
```

for example `openhr-mysuite.myengine--ab1.opencloud.me`. It works the same from the console and from a terminal: the platform maps the names within about five minutes of the suite being recorded, and the console asks for it right after an install.

- Use app and suite keys that are DNS labels: lowercase letters, digits and hyphens, not starting or ending with a hyphen. The app key, the hyphen and the suite key together are at most 63 characters, so keep the suite key short.
- An app whose key, or whose suite's key, is not a DNS label, whose name would be too long, or whose name another canister already has, gets no subdomain. Keys are never rewritten to fit. The other apps still get theirs, and the console lists the ones left out with the reason.
- A canister that already has a subdomain under the engine's domain keeps it.
- Installing the same bundle a second time on one engine gives the second suite a key such as `mysuite (2)`, which is not a DNS label, so that install gets no subdomains.
- While the switch is on, a subdomain removed by hand comes back at the next pass. Turning the switch off removes nothing: names already given stay until removed.
- Each asset canister needs `on_config_update` (certified-assets v1.1.0-beta.5 or later, see `engine-config.md`) to write the new name into its `/.well-known/ic-domains`, which the HTTP gateway checks before it serves the name.

## How canisters are named

Use the names the bundle gives its canisters:

- a canister of the top-level project keeps its bare name: `launcher`;
- a canister of a project listed under `dependencies:` is `<path of that project>:<canister name>`: `apps/my-app:frontend`.

So one manifest at the top describes a single project and a workspace of one project per app alike. A YAML key may hold the `:` and `/` unquoted.

## Rules the console checks before it deploys

The install is refused, with nothing deployed, when:

- `suite` is given without `apps`, or `apps` without `suite` (a bundle that is one app uses the top-level `main_canister` instead, see below);
- an app has no canisters, or two apps have the same key;
- an app's key is empty, longer than 200 characters, or has spaces or line breaks around it;
- a canister named in an app is not in the bundle, or is in two apps;
- a canister of the bundle is in no app;
- an app's `main` is not one of its `canisters`;
- `suite.signIn` names no app.

## A bundle that is one app

Leave out `suite` and `apps` and name the entry point at the top:

```yaml
name: My App
description: One app, a frontend and a backend.
main_canister: frontend
```

The console records the whole bundle as one app that opens at, and signs in through, `main_canister`.

## What the engine does with it

Installed through the console (**Your apps and services** → **Upload an app**), the console creates the canisters, then records each app and the suite with its sign-in app on the engine-operator. From then on the operator sends `on_config_update` to every canister of every app of the suite after each change (see `engine-config.md`).

In a workspace, an app's own project does not know the sign-in app's canister, so its own deploy cannot write "sign in through the launcher". Do not let it write its own address as a stand-in: the page would turn sign-in on with it, and anyone who signs in before the suite's config arrives gets another principal once it does. Either ship no `/.well-known/ii-derivation-origin` on a first install, so sign-in stays off until the engine's config arrives, or write the real shared origin from a sync step of the top-level project, which knows every canister's id. List the file in `_preserve`, so an upgrade keeps what is there.

## From a terminal: `applyManifest`

`icp deploy` reads `icp.yaml` only, so after a deploy from a terminal the engine has no record of the apps. One call on the engine-operator records the whole manifest. It takes the manifest's content as Candid, with the id each canister got:

```bash
icp canister call <engine-operator-id> applyManifest '(record {
  suite = opt record { key = opt "my-suite"; name = opt "My Suite"; sign_in = opt "launcher"; subdomain = opt true };
  apps = opt vec {
    record { key = opt "launcher"; name = opt "Launcher"; main = opt "launcher";
      canisters = opt vec {
        record { name = opt "launcher"; label = opt "Frontend"; canister_id = opt principal "<launcher id>" };
        record { name = opt "launcher-backend"; label = opt "Backend"; canister_id = opt principal "<backend id>" } } };
    record { key = opt "my-app"; name = opt "My App"; icon_path = opt "/icon.svg"; main = opt "apps/my-app:frontend";
      canisters = opt vec {
        record { name = opt "apps/my-app:frontend"; label = opt "Frontend"; canister_id = opt principal "<frontend id>" } } };
  };
})' -n ic
```

- `name` is the canister's name in the project, used to resolve `main`. `label` is what the console shows. `canister_id` is required.
- It is all or nothing: if any app or the suite is refused, no record changes. The answer says which rule was broken.
- It needs the same right as `setApp` on every app and `setSuite` on the suite.
- Sending the same manifest again changes nothing and sends no config. It is safe to run after every deploy, but it does not put back files a deploy replaced. List the engine-written files in `_preserve` (see `engine-config.md`) so a deploy keeps them, or call `pushSuiteConfig` after the deploy.
- `subdomain` is the manifest's `suite.subdomain`. A call without the field turns the switch off, so send it every time for a suite that wants subdomains.
- It does not change or remove the sign-in app of a suite that has one. That takes `setSuite` with `force_sign_in`, and gives every person a new principal.
- One call takes at most 100 canisters.
- An engine-operator from before this method answers that it has no such method. Use `setApp` once per app and then `setSuite` there.

Check the result with `getSuiteConfigs` on the engine-operator: every asset canister of the suite should read `applied`. A backend without `on_config_update` reads `unsupported`. That does not stop sign-in or domains, which the asset canisters carry; it only means that backend is not told about its peers.

### A manifest with many canisters

Do not write the argument by hand for a workspace of many apps. After `icp deploy`, the project's `.icp/data/mappings/<environment>.ids.json` is a `name: id` map with the same canister names the manifest uses. Build the Candid text from the two files with a short script, one `record` per app and one per canister as above, write it to a file and pass it with `--args-file`:

```bash
icp canister call <engine-operator-id> applyManifest --args-file manifest.arg -n ic
```

Before you send it, check that every canister of the id map is in exactly one app, and that every canister the manifest names is in the map. A canister an environment leaves out (a test ledger declared only for local use) must not be in the manifest: the console refuses a manifest that names a canister the bundle does not ship.

## Add a manifest to a project that is already deployed

A project that set `__META_*` variables or called `setApp` by hand moves to the manifest without a reinstall:

1. Write `icp_appmanifest.yaml` with one app per group of canisters that was one app before, keeping each app's main canister. Name as `suite.signIn` the app every page already derives its principals for. Naming another app gives every person a new principal.
2. Move every asset canister to certified-assets v1.1.0-beta.5 or later (`engine-config.md`). This is an upgrade and keeps the canister's files.
3. Deploy to the same canisters with `icp deploy`, then call `applyManifest` with the ids they already have and the app keys they are already recorded under. Do not upload the bundle in the console for this: an upload creates new canisters, so the sign-in canister gets a new id and every person a new principal.
4. A sync step of the project's own that writes the sign-in files keeps working against the upgraded canister. Make sure it writes the same derivation origin the manifest names.

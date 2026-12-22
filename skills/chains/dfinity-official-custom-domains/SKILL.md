---
name: custom-domains
description: "Register and manage custom domains for IC canisters via the HTTP gateway custom domain service. Covers DNS record configuration (CNAME, TXT, ACME challenge), the .well-known/ic-domains file, domain registration/validation/update/deletion via the REST API, TLS certificate provisioning, and HttpAgent host configuration. Use when the user wants to serve a canister under a custom domain, configure DNS for IC, register a domain with boundary nodes, troubleshoot custom domain issues (including a cloud engine console warning that the engine can't write /.well-known/ic-domains), or update/remove a custom domain. On a cloud engine (OpenCloud) the engine's config sets an app's domain files and sign-in: follow deploy-to-cloud-engine's references/engine-config.md for that part. Do NOT use for general frontend hosting or asset/static-site canister configuration without custom domains — use static-site instead."
license: Apache-2.0
compatibility: "curl, DNS registrar access, deployed canister"
metadata:
  title: "Custom Domains"
  category: Frontend
  summary: "Serve a canister under your own domain name with DNS and TLS."
  keywords: "custom domain, domain name, DNS, CNAME, TXT record, TLS, SSL, HTTPS certificate, ic-domains, boundary node, own domain, website address, vanity URL"
---

# Custom Domains

## What This Is

By default, canisters are accessible at `<canister-id>.icp.net`. The custom domains service lets you serve any canister under your own domain (e.g., `yourdomain.com`). You configure DNS, deploy a domain ownership file to your canister, and register via a REST API. The HTTP gateways then handle TLS certificate provisioning, renewal, and routing automatically.

Custom domains work at the boundary node level — they map a domain to any canister ID via DNS. This works with any canister that can serve `/.well-known/ic-domains` over HTTP, not just asset canisters. That includes asset canisters, Juno satellites, and custom canisters implementing `http_request`.

## Prerequisites

- A registered domain from any registrar (e.g., Namecheap, GoDaddy, Cloudflare)
- Access to edit DNS records for that domain
- A deployed canister that serves `/.well-known/ic-domains` over HTTP (asset canisters, Juno satellites, or any canister implementing `http_request`). On a cloud engine (OpenCloud) the frontend canister writes that file itself from the engine's config, which needs certified-assets v1.1.0 or later: see pitfall 10
- `curl` for the registration API calls
- `jq` (optional, for formatting JSON responses)

## Mistakes That Break Your Setup

1. **Not disabling your DNS provider's SSL/TLS.** Providers like Cloudflare enable Universal SSL by default. This interferes with the ACME challenge the IC uses to provision certificates and can prevent certificate renewal. Disable any certificate/SSL/TLS offering from your DNS provider before registering.

2. **Setting a CNAME on the apex domain.** Many DNS providers don't allow CNAME records on the apex (e.g., `example.com` with no subdomain). Use ANAME or ALIAS record types (CNAME flattening) if your provider supports them. Otherwise, use a subdomain like `www.example.com`.

3. **Missing the `_acme-challenge` CNAME.** Without `_acme-challenge.CUSTOM_DOMAIN` pointing to `_acme-challenge.CUSTOM_DOMAIN.icp2.io`, the HTTP gateways cannot obtain a TLS certificate. Registration will fail.

4. **Multiple TXT records on `_canister-id`.** If more than one TXT record exists for `_canister-id.CUSTOM_DOMAIN`, registration fails. Keep exactly one containing your canister ID.

5. **Forgetting the `.well-known/ic-domains` file.** The canister must serve `/.well-known/ic-domains` listing your custom domain. Without it, domain ownership verification fails during registration.

6. **Stale `_acme-challenge` TXT records from your DNS provider.** Previous ACME challenges by your provider may leave TXT records on `_acme-challenge.CUSTOM_DOMAIN` that don't appear in your dashboard. These conflict with the IC's ACME flow. Disable all TLS offerings from your provider to clear them. Verify with `dig TXT _acme-challenge.CUSTOM_DOMAIN`.

7. **Not explicitly registering the domain.** DNS configuration alone is not enough. You must call `POST /custom-domains/v1/CUSTOM_DOMAIN` to start registration. It is not automatic.

8. **Setting `HttpAgent`'s `host` to your custom domain.** `host` is the **API endpoint** canister calls go to, not the domain your frontend is served from. Your custom domain is the HTTP gateway — it does not serve `/api/v2`, so pointing `host` at it (or at `window.location.origin`) makes calls fail. You do not need to set `host`: a recent `@icp-sdk/core` `HttpAgent` resolves an omitted `host` to `https://icp-api.io` (the mainnet API boundary nodes) on a custom domain. Leave it unset, or set it explicitly to `https://icp-api.io` — never the gateway domain.

9. **Adding a custom domain to an app that already has users.** II principals are per-origin, so the new domain hands every returning user a brand-new account. Pin a derivation origin — the canister address, which a custom domain can never displace — and list the domain in `.well-known/ii-alternative-origins` **before** the domain goes live. A domain that has already collected sign-ins cannot be repointed without orphaning those accounts. See the `user-sign-in` skill.

10. **Shipping the domain files on a cloud engine, or a frontend that can't take the engine's config.** On a cloud engine (OpenCloud), the engine-operator calls `on_config_update` on every canister of the app with the app's config, and again after every change. A frontend on certified-assets v1.1.0 or later writes its own `/.well-known/ic-domains` (the HTTP gateway checks the domain against it), `/.well-known/ii-derivation-origin` and `/.well-known/ii-alternative-origins` (Internet Identity reads them) from that config. Do not ship any of the three in the build: a shipped copy replaces what the canister wrote. List them in `_preserve` instead (Step 2). Add domains through the engine (Step 2), never by editing these files: a domain only in the app's own files is one the engine does not know. A frontend on `@dfinity/static-site` v1.0.0 or older has no `on_config_update` and shows `config.status` `unsupported` in `getCanisterRegistry`. One on v1.1.0-beta.1 to beta.4 takes the call but reads the config another way, so its sign-in files are wrong while the status reads `applied`. For an app in no suite the engine then falls back to writing `ic-domains` and `ii-alternative-origins` itself with `upload_asset`, which needs 0.4.3 or newer: on an older canister it writes nothing, `domain_files.status` reads `unsupported`, the console warns `The engine can't write this app's /.well-known/ic-domains and /.well-known/ii-alternative-origins: its canister doesn't run certified-assets 0.4.3 or newer, or has no code yet`, and the domain does not work. In a suite with a sign-in app there is no fallback: the domain does not work. Fix in both cases: move the frontend to the `@dfinity/static-site@v1.1.0` recipe and run `icp deploy -e ic` (an upgrade from v0.4.x, v1.0.0 or a v1.1.0 beta, which keeps the canister's files; from v1.1.0-beta.1 to beta.4 the deploy stops at the Candid compatibility check, see `references/engine-config.md` for that case), then call `refreshCanister` for it (Step 2). The `_preserve` file and the rest are in the `deploy-to-cloud-engine` skill, `references/engine-config.md`.

11. **Setting up a suite's sign-in by hand on a cloud engine.** When the apps of a suite sign in through one canister (each passes that canister's address as `derivationOrigin`), do not ship that canister's `ii-alternative-origins` and do not mark it with `setSignInCanister`. Record the apps with `setApp` and write the suite with `setSuite` and its `sign_in_app`: the engine then sends every canister of the suite the suite's config, the sign-in canister writes every app's address and every domain of the suite into its own `ii-alternative-origins`, and every app's canister writes the sign-in canister's address into its `ii-derivation-origin`. Do not combine the two setups. Steps, limits and checks: the `deploy-to-cloud-engine` skill, `references/engine-config.md`, "Suites".

## Implementation

### Step 1: Configure DNS Records

Add three DNS records (replace `CUSTOM_DOMAIN` with your domain, e.g., `app.example.com`):

| Record Type | Host | Value |
|---|---|---|
| CNAME | `CUSTOM_DOMAIN` | `CUSTOM_DOMAIN.icp1.io` |
| TXT | `_canister-id.CUSTOM_DOMAIN` | your canister ID (e.g., `hwvjt-wqaaa-aaaam-qadra-cai`) |
| CNAME | `_acme-challenge.CUSTOM_DOMAIN` | `_acme-challenge.CUSTOM_DOMAIN.icp2.io` |

Some DNS providers omit the main domain suffix. For `app.example.com` on such providers:
- `app` instead of `app.example.com`
- `_canister-id.app` instead of `_canister-id.app.example.com`
- `_acme-challenge.app` instead of `_acme-challenge.app.example.com`

For apex domains without CNAME support, use your provider's ANAME or ALIAS record type pointing to `CUSTOM_DOMAIN.icp1.io`.

### Step 2: Create the `ic-domains` File

Your canister must serve `/.well-known/ic-domains` over HTTP. Create this file listing each custom domain on its own line:

```text
app.example.com
www.example.com
```

**Frontend canister users:** place `.well-known/` inside your `public/` directory (Vite projects) or alongside your source files so it ends up in your `dir`. With the recommended `@dfinity/static-site` recipe, `.well-known/` is uploaded automatically (no config needed). With the legacy `@dfinity/asset-canister` recipe, ensure `.ic-assets.json5` includes `{ "match": ".well-known", "ignore": false }` so the hidden directory gets deployed. See the `static-site` skill for details on file placement.

**Custom `http_request` canisters:** serve the file contents at `/.well-known/ic-domains` directly from your HTTP request handler.

**Apps on a cloud engine (OpenCloud):** add the domain through the engine, not by editing these files. In the engine console, open the app's domains, choose **Add a domain** → **A domain you own**, and enter it. An agent calls the engine-operator instead, as the engine's owner or an admin (from the icp CLI linked to the console, or with `canister_update_call` through the ICP MCP connector):

```bash
icp canister call <engine-operator-id> addCanisterDomain '(record { canister_id = opt principal "<frontend-canister-id>"; domain = opt "app.example.com" })' -n ic
```

The engine then sends the new config to every canister of the app, or of its suite (`on_config_update`), and the frontend writes the domain into its own `/.well-known/ic-domains`, with no redeploy. Where the domain goes in `/.well-known/ii-alternative-origins` depends on the app:

- **An app in no suite:** the app's main canister lists its own address and domains in its own `ii-alternative-origins`, then those of the app's other canisters.
- **An app in a suite with a sign-in app:** the sign-in canister lists every address and every domain of the suite. Every other canister of the suite lists only its own address and domains, on purpose. A list without the other apps there is not a failed update: do not ship, upload or edit the file to fill it. This needs certified-assets v1.1.0 or later (pitfall 10). `getCanisterRegistry` on the operator lists each canister's domains and its `config.status` (`applied` once the canister took the latest config).

Ship none of the three files the canister writes, and keep them across deploys with a `_preserve` file at the root of `dir` (with Vite, in `public/`):

```text
# Written by the canister from the engine's config.
/.well-known/ic-domains
/.well-known/ii-derivation-origin
/.well-known/ii-alternative-origins
```

Without `_preserve`, a deploy deletes them until the engine sends the config again. Ask for it at once (any engine member, once a minute per canister):

```bash
icp canister call <engine-operator-id> refreshCanister '(record { canister_id = opt principal "<frontend-canister-id>" })' -n ic
```

**A suite whose apps sign in through one canister** (each app passes that canister's address as `derivationOrigin`): write the suite with `setSuite` and its `sign_in_app`, and add each app's domain as above. The engine sends every canister of the suite every domain of the suite, and the sign-in canister lists them in its own `ii-alternative-origins` (pitfall 11). The `deploy-to-cloud-engine` skill, `references/engine-config.md`, has the steps and `getSuiteConfigs`, which shows each canister's state.

You still add the three DNS records (Step 1) and register the domain: the console's **Check** button registers it with the HTTP gateway, or run Steps 4–6.

### Step 3: Deploy

Deploy your canister so that `/.well-known/ic-domains` is accessible at `https://<canister-id>.icp.net/.well-known/ic-domains`.

### Step 4: Validate

Check DNS records and canister configuration before registering:

```bash
curl -sL -X GET "https://icp.net/custom-domains/v1/CUSTOM_DOMAIN/validate" | jq
```

Success response:

```json
{
  "status": "success",
  "message": "Domain is eligible for registration: DNS records are valid and canister ownership is verified",
  "data": {
    "domain": "CUSTOM_DOMAIN",
    "canister_id": "CANISTER_ID",
    "validation_status": "valid"
  }
}
```

If validation fails, common errors and fixes:

| Error | Fix |
|---|---|
| Missing DNS CNAME record | Add the `_acme-challenge` CNAME pointing to `_acme-challenge.CUSTOM_DOMAIN.icp2.io` |
| Missing DNS TXT record | Add the `_canister-id` TXT record with your canister ID |
| Invalid DNS TXT record | Ensure the TXT value is a valid canister ID |
| More than one DNS TXT record | Remove duplicate `_canister-id` TXT records, keep one |
| Failed to retrieve known domains | Ensure `.well-known/ic-domains` is deployed and served by the canister. On a cloud engine, check that the frontend's `config.status` in `getCanisterRegistry` reads `applied`, and the console's domain page for a warning that the engine can't write the file (pitfall 10) |
| Domain missing from list | Add the domain to the `ic-domains` file and redeploy. On a cloud engine, add it in the console instead (Step 2) |

### Step 5: Register

```bash
curl -sL -X POST "https://icp.net/custom-domains/v1/CUSTOM_DOMAIN" | jq
```

Success response:

```json
{
  "status": "success",
  "message": "Domain registration request accepted and may take a few minutes to process",
  "data": {
    "domain": "CUSTOM_DOMAIN",
    "canister_id": "CANISTER_ID"
  }
}
```

### Step 6: Wait for Certificate Provisioning

Poll until `registration_status` is `registered`:

```bash
curl -sL -X GET "https://icp.net/custom-domains/v1/CUSTOM_DOMAIN" | jq
```

Status values: `registering` → `registered` (success), or `failed` (check error message).

After `registered`, wait a few more minutes for propagation to all HTTP gateways before testing.

## Updating a Custom Domain

To point an existing custom domain at a different canister:

1. Update the `_canister-id` TXT record to the new canister ID.
2. Notify the service:

```bash
curl -sL -X PATCH "https://icp.net/custom-domains/v1/CUSTOM_DOMAIN" | jq
```

3. Check status:

```bash
curl -sL -X GET "https://icp.net/custom-domains/v1/CUSTOM_DOMAIN" | jq
```

## Removing a Custom Domain

1. Remove the `_canister-id` TXT record and `_acme-challenge` CNAME from DNS.
2. Notify the service:

```bash
curl -sL -X DELETE "https://icp.net/custom-domains/v1/CUSTOM_DOMAIN" | jq
```

3. Confirm deletion (should return 404):

```bash
curl -sL -X GET "https://icp.net/custom-domains/v1/CUSTOM_DOMAIN" | jq
```

## HttpAgent Configuration

A frontend served from your custom domain still makes its canister calls through the mainnet **API boundary nodes** (`https://icp-api.io`), not through the domain it is served from. `HttpAgent`'s `host` is that API endpoint — *not* your frontend's origin. The custom domain is the HTTP gateway and does not serve `/api/v2`.

You do not need to set `host`. When it is omitted, a recent `@icp-sdk/core` `HttpAgent` resolves to `https://icp-api.io` on a custom domain (and on `icp.net`). Do **not** point `host` at your custom domain or `window.location.origin` — that is the gateway, so calls would fail.

```typescript
import { HttpAgent } from "@icp-sdk/core/agent";

// host omitted on a custom domain → resolves to https://icp-api.io
const agent = await HttpAgent.create();

// equivalent, explicit:
const agentExplicit = await HttpAgent.create({ host: "https://icp-api.io" });
```

## Deploy & Test

```bash
# 1. Deploy your canister with the ic-domains file served at /.well-known/ic-domains

# 2. Validate DNS + canister config
curl -sL -X GET "https://icp.net/custom-domains/v1/yourdomain.com/validate" | jq

# 3. Register
curl -sL -X POST "https://icp.net/custom-domains/v1/yourdomain.com" | jq

# 4. Poll until registered
curl -sL -X GET "https://icp.net/custom-domains/v1/yourdomain.com" | jq
```

## Verify It Works

```bash
# 1. Verify DNS records
dig CNAME yourdomain.com
# Expected: yourdomain.com. CNAME yourdomain.com.icp1.io.

dig TXT _canister-id.yourdomain.com
# Expected: "<your-canister-id>"

dig CNAME _acme-challenge.yourdomain.com
# Expected: _acme-challenge.yourdomain.com. CNAME _acme-challenge.yourdomain.com.icp2.io.

# 2. Verify ic-domains file is served by the canister
curl -sL "https://<canister-id>.icp.net/.well-known/ic-domains"
# Expected: your domain listed

# 3. Verify registration status is "registered"
curl -sL -X GET "https://icp.net/custom-domains/v1/yourdomain.com" | jq '.data.registration_status'
# Expected: "registered"

# 4. Verify the custom domain serves your canister
curl -sI "https://yourdomain.com"
# Expected: HTTP/2 200

# 5. Verify no stale ACME TXT records
dig TXT _acme-challenge.yourdomain.com
# Expected: no TXT records (only the CNAME)
```

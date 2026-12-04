---
name: walrus-sites-publishing
description: >
  Deploys, updates, and manages static websites on Walrus Sites with the
  site-builder CLI. Use when the user wants to deploy or publish a built
  frontend (React, Vite, dist/) to Walrus Sites on testnet or mainnet, update a
  site after code changes, asks the difference between site-builder deploy, publish
  and update, chooses --epochs (e.g. "is --epochs 5 enough?"), sees a 404 on a
  Walrus Site (expired blobs or SPA routes like /dashboard), configures
  ws-resources.json routes or headers, checks expiry with site-builder sitemap,
  or destroys a site. For running a local portal to view testnet sites, see
  the `walrus-sites/portal` skill.
---

# Walrus Sites publishing

## Setup
- Install: `suiup install site-builder` and `suiup install walrus`.
- Download the config: `curl https://raw.githubusercontent.com/MystenLabs/walrus-sites/refs/heads/$NETWORK/sites-config.yaml -o ~/.config/walrus/sites-config.yaml` (`$NETWORK` is `testnet` or `mainnet`).
- `site-builder` picks the network from the config context, not from `sui client active-env`. The shipped config defaults to `mainnet`; for testnet pass `--context testnet` before the subcommand: `site-builder --context testnet deploy ...`.
- You need SUI for gas and WAL for storage. Testnet has a faucet.

## Deploy
```bash
npm run build                          # always build first
site-builder deploy --epochs 30 --ws-resources ws-resources.json dist/  # dist/, never src/
```
- `deploy` is the command to use every time. The first run publishes a new site and writes its `object_id` to `ws-resources.json`. Later runs read that `object_id` and update the same site.
- The output gives the site object ID and a base36 subdomain.
- Keep `ws-resources.json` outside `dist/` (for example at the project root, or `public/ws-resources.json`) and pass `--ws-resources <path>` on every deploy. The file must exist before the first deploy (`{}` is enough). site-builder reads and writes `object_id` at that path; without the flag it uses `dist/ws-resources.json`, which the next build wipes, so the next deploy creates a new site. Commit the file.

Epoch choice (Walrus caps storage at 53 epochs ahead; `--epochs max` requests the cap):
- Testnet: an epoch is 1 day. Use `--epochs 30` or higher.
- Mainnet: an epoch is 2 weeks. Use `--epochs max` (53 epochs, about 2 years).
- Storage cannot be bought past the cap, so redeploy with `--epochs` before the site expires to extend it.
- `--epochs 5` on testnet expires in 5 days, and the site then silently returns 404.
- `--permanent` makes blobs non-deletable. They still expire at the end of `--epochs`.

Viewing the site: the public portal at `wal.app` serves **mainnet only**. Testnet sites need a self-hosted local portal; see the `walrus-sites/portal` skill.

## publish and update
- `site-builder publish --epochs 30 dist/` always creates a **new** site object, which means a new object ID and a new URL.
- `site-builder update --epochs 30 dist/ <site-object-id>` updates an existing site. The object ID is a required argument; `update` does not read it from `ws-resources.json`.
- Updates re-upload only changed resources, add new ones and remove deleted ones. A longer `--epochs` value extends the existing blobs.
- To update individual files only: `site-builder update-resources --site-object 0x<id> --epochs 30 --resources dist/new-file.html:/new-file.html`.

## 404 troubleshooting

**Whole site 404s and nothing changed:** the blobs probably expired. Do not suggest code changes. Check expiry:
```bash
site-builder sitemap 0x<site-object-id>
```
This lists every resource with its blob ID and earliest expiration date. If the dates are in the past, redeploy with a higher `--epochs` value.

**Homepage works but `/dashboard` (direct navigation) 404s:** this is SPA routing, not a deployment bug. The portal looks up the exact path as a resource, and `/dashboard` is not a file. Add a fallback to `ws-resources.json`, then run `site-builder deploy --ws-resources ws-resources.json dist/` again:
```json
{
  "site_name": "My App",
  "object_id": "0x...",
  "routes": { "/*": "/index.html" }
}
```

## Other
- Custom header keys in `ws-resources.json` are glob patterns matched against the resource path: `"headers": { "/assets/*": { "Cache-Control": "public, max-age=31536000, immutable" } }`. If several patterns match, the one with the most path segments wins. Redeploy to apply them.
- Destroy a site: `site-builder destroy 0x<site-object-id>`. This deletes the site's deletable blobs from Walrus and burns the Sui object, returning the storage rebate. Blobs stored with `--permanent` stay until they expire.

---
name: walrus-sites-portal
description: >
  Sets up and troubleshoots a self-hosted Walrus Sites portal for viewing
  testnet sites locally. Use when the user wants to view a testnet Walrus Site,
  run the portal from MystenLabs/walrus-sites, sees "Page not found"/404 from the
  portal, has a port 3000 conflict, asks what original_package_id is or whether to
  change it, asks why wal.app doesn't show their testnet site, or asks about base36
  subdomains and localhost:3000 URLs. For publishing sites, use the
  `walrus-sites/publishing` skill.
---

# Local Walrus Sites Portal (testnet)

`wal.app` serves **mainnet sites only**. Testnet has no public portal, so to view a testnet site you must self-host the portal from `MystenLabs/walrus-sites`. It is not a separate portal repo. Never give a `wal.app` URL for a testnet site.

## Setup

```bash
npm install -g bun            # if Bun isn't installed (1.0+)
git clone --depth 1 https://github.com/MystenLabs/walrus-sites.git
cd walrus-sites/portal
bun install
cp server/portal-config.testnet.example.yaml server/portal-config.yaml
bun -F server start           # run from walrus-sites/portal/, not repo root
```

**Do not change `original_package_id`** in the copied config. The example value is already correct.

The portal listens on port 3000. Site URLs look like this:

```
http://<base36-site-id>.localhost:3000
```

`site-builder deploy` prints the exact URL. To convert a hex object ID to base36, run `site-builder convert <hex-site-object-id>`.

## original_package_id

`original_package_id` is the **Walrus Sites framework package**, the package that defines the `site::Site` Move type. It is not your app's Move package ID, not the site object ID, and not a deployment package.

Setting it to your app's package ID breaks all site lookups. The testnet example config already ships with the correct value.

To verify, run `sui client object <your-site-object-id>` and look at `objType`, for example `0xf99aee9...::site::Site`. The hex prefix is the correct `original_package_id`.

## Troubleshooting

### "Page not found" (404)

1. **Blobs expired.** Run `site-builder sitemap <site-object-id>` and check "Earliest Expiration Date". If the dates are past, the `--epochs` value was too low; redeploy with `site-builder deploy --epochs 30` or higher.
2. **Wrong `original_package_id`.** If the config was edited, restore the value from the example file and verify it with `sui client object <site-id>` as described above. Never set it to the app's package ID.
3. **Stale URL.** `site-builder publish`, or `deploy` without the saved `object_id` in `ws-resources.json`, creates a new site object with a different base36 subdomain. Take the new URL from the command output. `site-builder deploy` with the saved `object_id` updates the site in place and keeps the URL.

### Port 3000 already in use

```bash
lsof -i :3000 -P | grep LISTEN      # identify the process
lsof -i :3000 -t | xargs kill       # kill it
cd walrus-sites/portal && bun -F server start   # restart portal
```

Common conflicts are the Vite dev server, the Next.js dev server and other Node processes.

### Crash on startup

- Check that `portal/server/portal-config.yaml` exists.
- Check that `bun install` succeeded in `portal/`.
- Check that `bun --version` reports 1.0 or later.

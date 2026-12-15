---
repo: metamask-mobile
parent: clipboard
---

# Clipboard — MetaMask Mobile

Import the default export from `app/core/ClipboardManager.js`.

## Expiry

On iOS, `setStringExpire` tries the native expiring write and falls back to
ordinary, non-expiring `setString` if it fails. On Android, the manager writes
normally and schedules a best-effort clear after 60 seconds. That timer checks
for text at expiry and may clear newer clipboard text; it does not verify that
the original value is still present. Do not promise removal on either platform.

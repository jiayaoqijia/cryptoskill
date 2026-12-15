---
name: clipboard
description: >-
  Use when adding, updating, or reviewing clipboard presence, paste, copy, or
  expiry in MetaMask Mobile, including ClipboardManager callers and direct
  @react-native-clipboard/clipboard imports.
maturity: stable
base: true
---

# Clipboard

Use the existing `ClipboardManager` for clipboard code, new and existing.

## When To Use

- Adding, updating, or reviewing Mobile clipboard presence, paste, or copy.
- Updating a clipboard caller that imports `@react-native-clipboard/clipboard` directly.

## Workflow

- **Text presence:** Use `await ClipboardManager.hasString()`. If the check
  fails, treat paste as unavailable. For UI that stays in sync, check on focus
  and register `const subscription = ClipboardManager.addListener(refreshPresence)`.
  On cleanup, call `subscription?.remove?.()`.
- **Explicit paste:** Call `await ClipboardManager.getString()` inside the
  user's paste handler. Handle empty text and validate it for the destination.
  Never read clipboard contents just to decide whether to show a paste control.
- **Ordinary copy:** Use `await ClipboardManager.setString(text)` in the copy
  handler. Handle write failures in the copy action; show success feedback only
  after the write resolves.
- **Existing approved sensitive copy:** Prefer
  `await ClipboardManager.setStringExpire(text)`. Expiry is best effort. Keep
  the existing approval and access checks; do not add credential-copy flows.

## Existing Direct Callers

Migrate direct imports only for clipboard callers already in scope. Move
`hasString`, `getString`, `addListener`, and `setString` to the same methods on
`ClipboardManager`. `setString` also increments the manager revision.
Preserve listener cleanup and clipboard lifetime. `await` migrated writes and handle rejections.
Leave untouched callers, the manager's native import, and shared native mocks in place.

---
name: open-link
description: >-
  Opens external links from MetaMask Mobile through the shared open-link
  platform API. Use when adding or editing a help, support, legal, provider
  or app-store link, a mailto or tel action, or reviewing Linking.openURL,
  Linking.canOpenURL or InAppBrowser for an outbound link. Covers system versus
  sheet mode, fallbacks, dismissal and caller-owned analytics. Keep OAuth and
  auth sessions, inbound deeplinks, WalletConnect, payment flows and specialized
  browser routes on their existing entry points.
maturity: stable
base: true
---

# Open link

## When To Use

Use this skill for outbound links opened from Mobile, even when the task does not name the API. Follow the Mobile overlay and check the API exports and types in the target checkout before using it. If the API is absent, keep the feature's existing opener until the platform dependency is available.

Preserve existing entry points when the flow relies on auth-session redirects or callbacks (OAuth), wallet routing (inbound deeplinks, WalletConnect, payments), or specialized browser behavior (dapp browser, provider sessions with their own redirect handling). A direct `Linking` or `InAppBrowser` call is a cue to check the flow, not a reason to migrate it. Do not recommend a blanket deeplink handler for a rejected link.

## Workflow

1. **Choose the mode explicitly.** The mode is required, and the feature decides it. `system` hands the link to the OS (browser, mail, phone, app store). `sheet` shows a native in-app browser sheet and is for `https:` pages the user should return from. Do not default to either.
2. **Choose the entry point.** Use the hook in React components, so repeat taps are gated and a calling bottom sheet can be closed. Use the imperative function in adapters and services. The hook's pending state is for the UI only.
3. **Pick the sheet fallback deliberately.** If the native sheet is unavailable or fails, the API applies one fallback. The default is SimpleWebview: use it only for feature-approved destinations and redirect chains, never arbitrary user input. It does not apply the dapp browser's phishing checks. Choose `'system'` or `'none'` when you cannot justify loading the destination inside the app.
4. **Keep the calling sheet mounted.** Pass `closeSheet` in the hook's options to close the caller after native dismissal while mounted. Imperative callers can pass a separate dismissal callback and own its lifetime. Cancel also counts as dismissal. Neither callback runs for a fallback, failure or rejection.
5. **Handle every result.** `opened` means handoff, not that a page loaded. Handle `rejected` and `failed` in the feature; ignore `in-flight` on a repeat tap where appropriate. Do not automatically retry or reroute rejected links.
6. **Own analytics in the caller.** Use `onOpen` for a dispatch attempt, and inspect the result for the final handoff surface. Keep `logContext` a static feature identifier, never URL data.

## Troubleshooting

- **iOS tap does nothing:** inspect `rejected` or `failed` before changing the opener. For a system link, call from the tap handler without an async preflight such as `Linking.canOpenURL`; the API dispatches directly.
- **Partner universal link opens in the browser:** choose `system` if the feature wants the OS to handle the link. The OS decides whether to open the partner app; verify on a device.
- **MetaMask link rejected:** the API rejects known MetaMask deeplink hosts and schemes. Keep the feature's existing routing for that link family.
- **Two browsers at once:** a second sheet open is rejected as already in progress. Wait for the first result.

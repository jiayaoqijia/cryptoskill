---
repo: metamask-mobile
parent: open-link
---

# Open link — MetaMask Mobile

The target checkout is the source of truth. Before using the API, read `app/platform/links` in the checkout:

- `index.ts` for public exports (import from `#app/platform/links`, never internal files).
- `types.ts` for modes, fallbacks, options, and result shapes.
- `openLink.test.ts` for the behavioral contract (`openLink.ts` and `useOpenLink.ts` for implementation details).

Where this skill and the checkout disagree, the checkout wins.

## Ownership and migration

Owned by `@MetaMask/mobile-platform`. There is no lint rule, so existing direct `Linking.openURL` and `InAppBrowser` callers stay as they are until their feature team migrates them.

## Tests

In feature tests, mock `#app/platform/links` (or `react-native-inappbrowser-reborn` and `Linking.openURL`). Assert the mode and URL passed and the feature's handling of the result; do not re-test the platform's internal validation.

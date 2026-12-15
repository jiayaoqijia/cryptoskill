---
name: device-permissions
description: >-
  Guides MetaMask Mobile native device permission checks, requests, and
  validation, including camera, microphone, Bluetooth, location, and other
  react-native-permissions keys. Use when adding or editing any permission
  request, prompt, status check, or grant handling in React or non-React code,
  when migrating direct react-native-permissions imports, or when choosing
  between checkDevicePermissions, requestDevicePermission, and
  requestDevicePermissions. Not for wallet
  or dApp permissions, Vision Camera, or notification-specific flows.
maturity: stable
base: true
---

# Device permissions

## When To Use

Use for any native device permission check or request in React and non-React code, new or existing. Wallet and dApp permissions, Vision Camera permissions, and notification-specific flows keep their own APIs.

Supported keys (`camera`, `microphone`, `bluetooth`) go through the shared capability. For any other `react-native-permissions` key (for example location), extend the shared capability (`DevicePermission`, its iOS/Android mappings, and any required native iOS handler or `Info.plist` usage description) instead of adding a direct `react-native-permissions` import.

## Workflow

1. **Choose the operation.** Use `checkDevicePermissions` for prompt-free checks, `requestDevicePermission` for a single key with an optional Android rationale, and `requestDevicePermissions` for a batch request without rationale. Call these async functions from React handlers or hooks, adapters, and services. Follow the repository overlay for imports and examples.
2. **Use logical keys and prompt explicitly.** Pass `camera`, `microphone`, or `bluetooth`; the capability maps these keys to native permissions. Request access from the user action or flow step that needs it. Use the check API to read status without prompting.
3. **Preserve outcomes and errors.** Both batch operations return `{ allGranted, statuses }`. Gate operations that require every permission on `allGranted` and use `statuses` to explain missing access. Android checks cannot report `blocked`. Handle native rejections separately from permission outcomes. The feature owns retry, fallback, and offering a Settings action; a `blocked` result does not automatically open Settings.
4. **Migrate the flow you touch.** Replace direct `react-native-permissions` calls and manual native permission mapping. Preserve product-level guards, prompt timing, status handling, and error behavior unless the task changes them. Use the single-request API for an existing rationale. Remove a legacy lint exception once that file no longer imports the native library. Leave unrelated call sites alone.

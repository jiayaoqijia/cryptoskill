---
repo: metamask-mobile
parent: device-permissions
---

# Device permissions — MetaMask Mobile

`#app/platform/permissions` (`app/platform/permissions`) exports:

- `checkDevicePermissions(permissions)` — checks without prompting. Android checks cannot report `blocked`.
- `requestDevicePermission(permission, rationale?)` — requests one `DevicePermission` and returns `PermissionStatus`. With a rationale on a compound permission (Android 12+ `bluetooth`), requests native requirements in order and stops at the first non-granted status.
- `requestDevicePermissions(permissions)` — requests a batch. Does not accept a rationale.
- `RESULTS` and types `DevicePermission` (`'camera' | 'microphone' | 'bluetooth'`), `DevicePermissionsResult`, `PermissionStatus`, and `Rationale`.

Both batch operations return `DevicePermissionsResult<Permission>`: `{ allGranted, statuses }` keyed by the supplied device permissions. `allGranted` is `true` only when every requested key is granted. For `[]`, both return `{ allGranted: true, statuses: {} }` without calling native code. Call the async functions directly from React handlers or hooks, adapters, and services.

## Platform mapping and status reduction

Callers do not branch on `Platform.OS` or Android API level to pick native constants:

- **iOS:** `camera` → `IOS.CAMERA`, `microphone` → `IOS.MICROPHONE`, `bluetooth` → `IOS.BLUETOOTH` (`ios/Podfile` registers `Bluetooth`, `Camera`, and `Microphone` handlers).
- **Android:** `camera` → `ANDROID.CAMERA`, `microphone` → `ANDROID.RECORD_AUDIO`, `bluetooth` → `BLUETOOTH_SCAN` + `BLUETOOTH_CONNECT` on API 31+ and `ACCESS_FINE_LOCATION` below API 31.
- **Unsupported platforms:** resolve to `RESULTS.UNAVAILABLE` (`allGranted: false` for batch) without calling the native library.

Legacy example: when migrating `ensureLedgerPermissions` in `app/core/HardwareWallet/adapters/shared/ledger-permissions.ts`, replace the Android version branch with the `bluetooth` key. Keep its Android-only feature guard: the capability also supports iOS, but this caller currently returns early without prompting there. Keep its recovery and rejection handling caller-owned.

A key is `granted` only when every underlying native requirement is `granted`; a missing native result counts as `unavailable`. Mixed non-granted statuses on a compound permission reduce in order: `unavailable`, `blocked`, `denied`, `limited`, `granted`. Native rejections propagate unchanged across all three functions.

## Native import boundary

Oxlint's `no-restricted-imports` rule in `.oxlintrc.json` blocks `react-native-permissions` and subpath imports in `app/`. The permission capability and the existing Immersve and Ledger files and tests are exempt. When migrating an exempt caller or test, remove its `excludeFiles` entry once it no longer imports the native library.

## React: check, then request a batch on user action

Read current access without prompting when needed, and request only when the user triggers the action. Handle native rejections separately from permission statuses.

```ts
import {
  checkDevicePermissions,
  requestDevicePermissions,
  type DevicePermissionsResult,
} from '#app/platform/permissions';

async function hasRecordingAccess(): Promise<boolean> {
  const { allGranted } = await checkDevicePermissions(['camera', 'microphone']);
  return allGranted;
}

async function requestRecordingAccess(
  onMissingAccess: (
    statuses: DevicePermissionsResult<'camera' | 'microphone'>['statuses'],
  ) => void,
  onRequestFailure: () => void,
): Promise<boolean> {
  try {
    const { allGranted, statuses } = await requestDevicePermissions([
      'camera',
      'microphone',
    ]);
    if (!allGranted) {
      onMissingAccess(statuses);
    }
    return allGranted;
  } catch {
    onRequestFailure();
    return false;
  }
}
```

## Single permission or adapter migration

For a single permission (with optional Android `rationale`) or when migrating a legacy adapter such as Ledger BLE, drop manual platform/API-level permission constants and call `requestDevicePermission`. Keep feature guards, rejection handling, and recovery.

```ts
import {
  requestDevicePermission,
  RESULTS,
  type PermissionStatus,
  type Rationale,
} from '#app/platform/permissions';

async function requestCameraWithRationale(
  rationale?: Rationale,
): Promise<PermissionStatus> {
  return requestDevicePermission('camera', rationale);
}

// Call after the existing Android-only feature guard.
async function requestLedgerBluetoothAccess(): Promise<boolean> {
  const status = await requestDevicePermission('bluetooth');
  return status === RESULTS.GRANTED;
}
```

## Tests

In feature tests, mock `#app/platform/permissions` (preserving `RESULTS`) and assert how the feature handles `granted`, `denied`, `blocked`, `unavailable`, and rejected promises. Do not re-test the capability's internal platform or Android API-level mappings in feature tests.

# 02 — Mobile rules (OWASP MASVS v2.1 + MASTG)

> Open this file when the intake includes **any mobile app** (native iOS, native Android, Flutter, React Native).
> Rules tagged `· Flutter` or `· React Native` apply only to that framework. Untagged rules apply to all mobile apps.
> MASVS control IDs: STORAGE, CRYPTO, AUTH, NETWORK, PLATFORM, CODE, RESILIENCE, PRIVACY.
> For mobile PQC, also open `07-pqc.md` §PQC-MOB.

---

## MOB-STORE — Secure storage

#### MOB-STORE-01 · MUST
**Rule:** Store tokens, refresh tokens, keys, and credentials only in the iOS Keychain or in Android Keystore-backed storage (`EncryptedSharedPreferences` is deprecated in Jetpack Security; use a Keystore-wrapped key with DataStore, or Tink-encrypted DataStore).
**Why:** Plaintext files and preferences can be read on rooted or jailbroken devices and from backups.
**Verify:** Grep for `UserDefaults`, `SharedPreferences`, `AsyncStorage`, `shared_preferences`, `NSUserDefaults`, and plain SQLite holding any token or secret; there should be 0 hits.
**Ref:** MASVS-STORAGE-1; MASTG-TEST (storage); CWE-312, CWE-922

#### MOB-STORE-02 · MUST
**Rule:** Ship no secrets in the app bundle (APK/AAB/IPA): no API secret keys, signing keys, DB passwords, or private keys. Assume everything in the binary is public. Move privileged calls behind your backend.
**Why:** Binaries are trivially decompiled (jadx, Hopper, `strings`, `blutter` for Flutter).
**Verify:** Run `apktool d` or `jadx`, unzip the IPA, then `gitleaks detect --no-git -s <extracted>` and `strings | grep -Ei 'sk_live|secret|BEGIN PRIVATE'`. MobSF static scan shows no hardcoded secrets.
**Ref:** MASVS-STORAGE-1, MASVS-CRYPTO-2; CWE-798

#### MOB-STORE-03 · MUST
**Rule:** Set the iOS Keychain accessibility class to `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` (or `...AfterFirstUnlockThisDeviceOnly` for background needs). Use the `ThisDeviceOnly` variants for secrets.
**Why:** It stops keychain items from migrating via backups to other devices.
**Verify:** Code review of the `SecItemAdd` attributes or of the wrapper library's config.
**Ref:** MASVS-STORAGE-1; Apple Platform Security Guide (Keychain data protection)

#### MOB-STORE-04 · SHOULD
**Rule:** Generate keys inside hardware where available: Secure Enclave (`kSecAttrTokenIDSecureEnclave`, CryptoKit `SecureEnclave.P256`) and Android StrongBox (`setIsStrongBoxBacked(true)`, with a fallback to TEE). Mark keys non-exportable.
**Why:** Hardware-bound keys can't be extracted even from a compromised OS.
**Verify:** Code review; on Android, check Key Attestation (`KeyInfo.getSecurityLevel()` is `SECURITY_LEVEL_STRONGBOX` or `TRUSTED_ENVIRONMENT`).
**Ref:** MASVS-CRYPTO-2; MASVS-STORAGE-1

#### MOB-STORE-05 · MUST
**Rule:** Encrypt local databases or files that hold sensitive data (SQLCipher, Realm encryption, or file encryption with a Keystore- or Keychain-held key). Use iOS Data Protection `NSFileProtectionComplete` for sensitive files.
**Why:** Device storage can be imaged or read from backups.
**Verify:** Pull the app sandbox from a test device or emulator; the DB file isn't readable with the `sqlite3` CLI.
**Ref:** MASVS-STORAGE-1; CWE-311

#### MOB-STORE-06 · MUST
**Rule:** On logout or account deletion, wipe tokens, keys, cached files, WebView cookies and storage, and local DB rows for the user.
**Why:** It stops the next user of a shared device (or a thief) from recovering the session.
**Verify:** Log out, then inspect the Keychain, Keystore, and sandbox; no user data remains.
**Ref:** MASVS-STORAGE-2; ASVS 5.0 V7 (Session Management)

---

## MOB-NET — Network security

#### MOB-NET-01 · MUST
**Rule:** iOS: keep App Transport Security on. No `NSAllowsArbitraryLoads`, `NSAllowsArbitraryLoadsInWebContent`, or `NSExceptionAllowsInsecureHTTPLoads` in release builds. Any exception is narrow, documented, and time-boxed.
**Why:** ATS enforces TLS 1.2+ with forward-secret ciphers.
**Verify:** `plutil -p Info.plist | grep -i NSAppTransportSecurity` shows no arbitrary loads.
**Ref:** MASVS-NETWORK-1; CWE-319

#### MOB-NET-02 · MUST
**Rule:** Android: ship a Network Security Config with `cleartextTrafficPermitted="false"`, trust only system CAs in release (`<certificates src="user"/>` only inside `<debug-overrides>`), and `android:usesCleartextTraffic="false"` set explicitly in the manifest, so a library or build plugin can't turn it on.
**Why:** It blocks cleartext and user-installed MITM CAs in production.
**Verify:** `res/xml/network_security_config.xml` is reviewed and the manifest references it; a MobSF scan agrees.
**Ref:** MASVS-NETWORK-1; Android Network Security Configuration docs; CWE-319

#### MOB-NET-03 · SHOULD
**Rule:** For high-risk apps (finance, health, government, or MASVS-L2), pin the **SPKI hash** of your own intermediate CA or leaf key, with **at least one backup pin** (a key that isn't deployed yet) and a written **rotation plan**: pin expiry (`<pin-set expiration=...>`), a remote config kill switch, and an app update path. Use Android NSC `<pin-set>`, iOS `NSPinnedDomains` (Info.plist), or TrustKit, or OkHttp `CertificatePinner`.
**Why:** It defeats rogue or compromised CAs; the backup pin stops pinning from bricking the app.
**Verify:** MITM with a trusted user CA (Burp, mitmproxy) fails; the backup pin is listed; the rotation runbook exists. Note for PQC: when your server certificates move to ML-DSA keys, the pins change. Keep the pins in agile config (PQC-PKI-01).
**Ref:** MASVS-NETWORK-2; OWASP Pinning Cheat Sheet; CWE-295

#### MOB-NET-04 · MUST
**Rule:** Never disable certificate validation: no trust-all `X509TrustManager`, no `HostnameVerifier` that returns true, no `onReceivedSslError → proceed()`, no `URLSessionDelegate` that accepts any `serverTrust`, no `badCertificateCallback => true` (Dart), no `rejectUnauthorized: false`.
**Why:** It is an instant MITM.
**Verify:** Grep for these patterns; SAST (Semgrep mobile rules, MobSF) shows 0 hits in release code paths.
**Ref:** MASVS-NETWORK-1; CWE-295

#### MOB-NET-05 · SHOULD
**Rule:** Report pinning and TLS failures to the backend (without PII) and monitor them; ship pin changes ahead of certificate rotations.
**Why:** It detects MITM attempts and catches pin-rotation mistakes early.
**Verify:** A telemetry event exists; the dashboard or alert exists.
**Ref:** MASVS-NETWORK-2; MASVS-RESILIENCE-4

---

## MOB-AUTH — Authentication on device

#### MOB-AUTH-01 · MUST
**Rule:** Bind biometric authentication to a cryptographic operation. On Android: a Keystore key with `setUserAuthenticationRequired(true)`, `setInvalidatedByBiometricEnrollment(true)`, used through `BiometricPrompt.CryptoObject`. On iOS: a Keychain item or Secure Enclave key with `SecAccessControlCreateWithFlags(... .biometryCurrentSet)`. Never rely on a boolean "biometric succeeded" callback alone.
**Why:** Boolean results can be hooked (Frida) and bypassed.
**Verify:** Code review; a Frida bypass of `onAuthenticationSucceeded` doesn't unlock secrets.
**Ref:** MASVS-AUTH-2; MASTG biometric tests; CWE-287

#### MOB-AUTH-02 · MUST
**Rule:** Enforce all authentication and authorization decisions on the server. Local checks (PIN screens, feature flags, "isPremium") are UX only.
**Why:** The client is fully attacker-controlled.
**Verify:** Call the APIs directly without the app; the server enforces each rule.
**Ref:** MASVS-AUTH-1; OWASP API Top 10 2023 API1, API5

#### MOB-AUTH-03 · MUST
**Rule:** Do OAuth/OIDC login with Authorization Code + PKCE through the system browser (`ASWebAuthenticationSession`, Android Custom Tabs, AppAuth). Don't use embedded WebView login or the implicit flow. Use claimed HTTPS redirect URIs (App Links or Universal Links) where possible.
**Why:** Embedded WebViews expose credentials to the app; the implicit flow leaks tokens.
**Verify:** Code review of the auth library config; `code_challenge_method=S256` appears in the auth request.
**Ref:** RFC 8252; RFC 7636; RFC 9700; MASVS-AUTH-1

---

## MOB-PLAT — Platform interaction (deep links, intents, IPC)

#### MOB-PLAT-01 · MUST
**Rule:** Use verified links for sensitive deep links: Android App Links (`autoVerify="true"` + `assetlinks.json`) and iOS Universal Links (`apple-app-site-association`). Treat **every** deep-link parameter as untrusted input: validate it, and never auto-execute actions (payments, auth, account changes) from a link without user confirmation. Never put auth tokens, session IDs, or one-time secrets in deep-link URLs (except the OAuth `code` and `state`, handled per MOB-AUTH-03).
**Why:** Custom schemes can be hijacked by other apps, and link parameters are attacker-controlled.
**Verify:** `adb shell pm get-app-links <pkg>` shows `verified`; the AASA file is served over HTTPS; a test with a malicious parameter is rejected.
**Ref:** MASVS-PLATFORM-1; CWE-939

#### MOB-PLAT-02 · MUST
**Rule:** Android: set `android:exported="false"` on every component that doesn't need external access. Protect exported ones with signature-level `android:permission`. Validate all incoming `Intent` extras.
**Why:** Exported components are attack surface for other apps.
**Verify:** Manifest review (`aapt dump xmltree` or MobSF); drozer or `adb shell am start` tests against exported components.
**Ref:** MASVS-PLATFORM-1; CWE-926

#### MOB-PLAT-03 · MUST
**Rule:** Android: make `PendingIntent` explicit and `FLAG_IMMUTABLE` unless mutability is required. Never pass implicit intents carrying sensitive data. Set `grantUriPermissions` narrowly.
**Why:** It prevents intent redirection and data theft.
**Verify:** Grep for `PendingIntent.get` flags; Android Lint `UnspecifiedImmutableFlag` is clean.
**Ref:** MASVS-PLATFORM-1; CWE-927

#### MOB-PLAT-04 · MUST
**Rule:** Android `ContentProvider`s are not exported (or require permissions), use parameterized selection arguments, and canonicalize file paths (no `../`).
**Why:** It prevents SQL injection and path traversal via providers.
**Verify:** Manifest and provider code review; a drozer `scanner.provider.injection` run comes back clean.
**Ref:** MASVS-PLATFORM-1; CWE-89; CWE-22

#### MOB-PLAT-05 · SHOULD
**Rule:** Keep sensitive data (OTPs, passwords, keys) off the clipboard, or set it as sensitive (Android 13+ `ClipDescription.EXTRA_IS_SENSITIVE`, iOS `UIPasteboard` with `expirationDate` / `localOnly`).
**Why:** Other apps and cloud clipboard sync can read the clipboard.
**Verify:** `grep -rnE "setPrimaryClip|UIPasteboard|Clipboard\.set" <src>` — every hit on sensitive data sets the sensitive flag or expiry.
**Ref:** MASVS-PLATFORM-3; CWE-200

---

## MOB-WEB — WebView hardening

#### MOB-WEB-01 · MUST
**Rule:** Keep JavaScript off in WebViews unless required. Disable file access (`setAllowFileAccess(false)`, `setAllowFileAccessFromFileURLs(false)`, `setAllowUniversalAccessFromFileURLs(false)`, `setAllowContentAccess(false)`).
**Why:** It reduces XSS-to-native and local file theft.
**Verify:** Code review of WebView settings; MobSF agrees.
**Ref:** MASVS-PLATFORM-2; CWE-749

#### MOB-WEB-02 · MUST
**Rule:** Expose JS bridges (`addJavascriptInterface`, `WKScriptMessageHandler`, RN `onMessage`, Flutter `JavascriptChannel`) only to an allowlist of trusted origins. Validate the message origin and every message field; expose minimal methods.
**Why:** Any page loaded in the WebView can call the bridge.
**Verify:** Code shows an origin check before dispatch; a test page from another origin can't invoke methods.
**Ref:** MASVS-PLATFORM-2; CWE-749

#### MOB-WEB-03 · MUST
**Rule:** Restrict WebView navigation to an allowlist (`shouldOverrideUrlLoading`, `decidePolicyFor navigationAction`). Open external links in the system browser. Block `javascript:`, `file:`, `intent:`, and `data:` schemes.
**Why:** It prevents loading attacker content into a privileged WebView.
**Verify:** A unit or UI test navigates to a disallowed host and is blocked.
**Ref:** MASVS-PLATFORM-2; CWE-601

#### MOB-WEB-04 · SHOULD
**Rule:** Enable Safe Browsing (Android `WebSettings.setSafeBrowsingEnabled(true)`, the default since WebView 66). Don't override `onReceivedSslError` (see MOB-NET-04). Clear WebView data on logout.
**Why:** Defense in depth for content loaded into WebViews.
**Verify:** Code review.
**Ref:** MASVS-PLATFORM-2

---

## MOB-LEAK — Data leakage (screenshots, backups, keyboard, logs)

#### MOB-LEAK-01 · MUST
**Rule:** Protect sensitive screens from screenshots and the task switcher. On Android: `WindowManager.LayoutParams.FLAG_SECURE`. On iOS: hide content on `sceneWillResignActive` / `applicationWillResignActive` (blur or overlay) and detect `UIScreen.capturedDidChangeNotification`.
**Why:** Recents thumbnails and screen recorders leak data.
**Verify:** Open the app switcher on a sensitive screen; the content is hidden.
**Ref:** MASVS-PLATFORM-3; MASVS-STORAGE-2; CWE-200

#### MOB-LEAK-02 · MUST
**Rule:** Exclude secrets and sensitive data from backups. On Android: `android:allowBackup="false"`, or `android:dataExtractionRules` / `fullBackupContent` that exclude sensitive files. On iOS: `isExcludedFromBackupKey` on sensitive files, plus `ThisDeviceOnly` Keychain classes.
**Why:** Backups are extractable and can move to other devices.
**Verify:** Manifest review; `adb backup` or a device-to-device transfer test doesn't contain secrets.
**Ref:** MASVS-STORAGE-2; CWE-530

#### MOB-LEAK-03 · SHOULD
**Rule:** Disable keyboard learning and autofill caching on sensitive fields (`autocorrectionType = .no`, `textContentType` set properly; Android `inputType="textPassword"` or `textNoSuggestions`, `importantForAutofill="no"` where appropriate).
**Why:** Keyboard caches and third-party keyboards can capture input.
**Verify:** `grep -rnE "textContentType|autocorrectionType|inputType|importantForAutofill|autoCorrect|secureTextEntry" <src>` shows the settings on every password, OTP, and card field.
**Ref:** MASVS-STORAGE-2; CWE-524

#### MOB-LEAK-04 · MUST
**Rule:** Strip debug logging from release builds: `Log.d`/`Log.v` via R8 `-assumenosideeffects`, `print`/`NSLog`/`os_log` with private redaction (`%{private}`), `debugPrint` in Flutter, `console.log` in RN via `babel-plugin-transform-remove-console`. Never log tokens or PII (XC-LOG-02).
**Why:** Device logs can be read by other tools and support bundles.
**Verify:** Run a release build and watch `adb logcat` or Console.app through the login and payment flows; nothing sensitive appears.
**Ref:** MASVS-STORAGE-2; CWE-532

#### MOB-LEAK-05 · MUST
**Rule:** Scrub crash, error, and telemetry payloads before they are stored on the device or sent: mask emails, phone numbers, tokens, and free-text user input (crash SDK `beforeSend` hooks or equivalent, regex masking). Local pending-report queues are capped, short-lived, and contain no tokens. Disable SDK features that capture screenshots, view hierarchies, or request bodies on sensitive screens.
**Why:** Crash reports and their queues end up in unencrypted storage and third-party dashboards.
**Verify:** Trigger an error containing a test email and a test token; both the stored queue and the received report show them masked; SDK config reviewed.
**Ref:** MASVS-STORAGE-2; MASVS-PRIVACY-1; CWE-532

---

## MOB-PUSH — Push notifications

#### MOB-PUSH-01 · MUST · push
**Rule:** Request notification permission in context. Register the push token only after login, and unregister it on logout. Don't show sensitive content in notification text by default (lock screen), and offer a privacy setting. Treat notification payloads and notification-tap deep links as untrusted input (MOB-PLAT-01), and fetch details over the authenticated API.
**Why:** Lock-screen previews leak data, and notification payloads are an input channel.
**Verify:** Lock-screen preview test with a sensitive event; logout removes the token on the server; a crafted notification with a malicious deep link is rejected.
**Ref:** MASVS-PLATFORM-1; MASVS-PLATFORM-3; MASVS-PRIVACY-1

---

## MOB-RES — Resilience (defense in depth only)

#### MOB-RES-01 · SHOULD
**Rule:** Detect root or jailbreak, hooking (Frida), and emulators **as defense in depth only**. React by raising server-side risk signals or limiting high-risk features, never as the only control. Use maintained libraries (for example freeRASP, or commercial RASP).
**Why:** Detection is always bypassable; it raises the attacker's cost.
**Verify:** The documented response matrix; the server-side controls still hold when detection is bypassed.
**Ref:** MASVS-RESILIENCE-1; MASVS-RESILIENCE-4

#### MOB-RES-02 · SHOULD
**Rule:** Use platform attestation, verified **on the server**: Google Play Integrity API (Android), App Attest or DeviceCheck (iOS), Firebase App Check where Firebase is used. Never trust a client-side verdict.
**Why:** It lets the backend tell genuine app instances from scripts and repackaged apps.
**Verify:** The server verifies attestation tokens (signature, nonce, package name, cert digest) on sensitive endpoints.
**Ref:** MASVS-RESILIENCE-2; OWASP API Top 10 2023 API6

#### MOB-RES-03 · SHOULD
**Rule:** Enable code shrinking and obfuscation in release: Android R8 (`minifyEnabled true`, `shrinkResources true`); Flutter `--obfuscate --split-debug-info=<dir>`; iOS strip symbols. Keep the mapping files private and archived for crash symbolication. After enabling shrinking, run a release-build smoke test of every critical flow (login, camera and media, payments, notifications) before shipping.
**Why:** It raises the cost of reverse engineering (it's not a security boundary).
**Verify:** Build config; a decompiled release shows obfuscated names.
**Ref:** MASVS-RESILIENCE-3

#### MOB-RES-04 · MUST
**Rule:** Release builds are not debuggable (`android:debuggable` absent or false; no `get-task-allow` entitlement in iOS release). Use anti-debugging or tamper checks (signature verification at runtime) only as defense in depth.
**Why:** A debuggable build exposes memory and lets attackers change logic.
**Verify:** `aapt dump badging` / `codesign -d --entitlements :- <app>`; the MobSF report.
**Ref:** MASVS-RESILIENCE-2; MASVS-RESILIENCE-4; CWE-489

#### MOB-RES-05 · MUST
**Rule:** Sign releases with keys kept outside the repo (Play App Signing with an upload key in CI secrets or a KMS; Apple certificates in the keychain or CI secure storage). Release builds are never signed with the debug keystore: the release build fails if the release key isn't configured. Enable Play App Signing key upgrade or rotation where available, and document the plan for PQ app signing (Google announced ML-DSA support for Play app signing in the Android 17 cycle — see PQC-MOB-02).
**Why:** A leaked signing key lets attackers ship "official" malicious updates.
**Verify:** No `.jks`, `.keystore`, or `.p12` in the repo (gitleaks); the CI uses secret-backed signing; `apksigner verify --print-certs <app-release.apk>` shows your upload or app-signing certificate, not `CN=Android Debug`.
**Ref:** MASVS-CODE-1; MASVS-RESILIENCE-2; CWE-321

---

## MOB-PRIV — Privacy and permissions

#### MOB-PRIV-01 · MUST
**Rule:** Request the minimum permissions, at runtime, at the moment of use, with a clear rationale. Prefer privacy-preserving APIs (Photo Picker, approximate location, scoped storage). Review the **merged** manifest, including permissions added by libraries, and remove unneeded ones (`tools:node="remove"`, or `blockedPermissions` in Expo app config). Flag high-risk permissions such as `SYSTEM_ALERT_WINDOW`, `QUERY_ALL_PACKAGES`, legacy `WRITE_EXTERNAL_STORAGE`, and background location.
**Why:** Fewer permissions mean less to abuse and less data collected.
**Verify:** `aapt dump permissions <app-release.apk>` (or the merged-manifest report) and `Info.plist` usage strings list only permissions that map to a feature; there are no unused permissions.
**Ref:** MASVS-PRIVACY-1; MASVS-PLATFORM-1

#### MOB-PRIV-02 · MUST
**Rule:** Keep store privacy declarations accurate and complete: the iOS Privacy Manifest (`PrivacyInfo.xcprivacy`, including required-reason APIs and third-party SDK manifests), App Store privacy labels, and the Google Play Data safety form.
**Why:** It is a legal and store requirement, and it keeps the app honest about data flows.
**Verify:** The declarations match the observed network traffic and SDK list.
**Ref:** MASVS-PRIVACY-2; MASVS-PRIVACY-3; GDPR Art. 13

#### MOB-PRIV-03 · MUST
**Rule:** Inventory and review every third-party SDK (analytics, ads, crash reporting): what data it collects, where it sends data, and whether it is configured to minimize PII (for example, no IDFA without ATT consent).
**Why:** SDKs are a major hidden data-exfiltration path.
**Verify:** The SDK inventory table with the data each one collects; network capture confirms it.
**Ref:** MASVS-PRIVACY-1; MASVS-CODE-3

---

## MOB-CODE — Code quality and platform currency

#### MOB-CODE-01 · MUST
**Rule:** Keep platform targets current: Android `targetSdkVersion` at or above Google Play's current requirement, and an iOS deployment target that still gets security updates. Document the minimum OS in the intake and check it against the PQC needs (iOS 26 is required for system hybrid PQ TLS; see PQC-MOB-01).
**Why:** Newer targets turn on platform security behaviors.
**Verify:** `build.gradle` / Xcode settings compared against the current store requirement (check the official Play policy page at run time).
**Ref:** MASVS-CODE-1; MASVS-CODE-2

#### MOB-CODE-02 · MUST
**Rule:** Run SCA on mobile dependencies (Gradle, CocoaPods, SPM, pub, npm) per XC-SUP-02, and make the app enforce a minimum supported app version on the server (forced update) for critical fixes.
**Why:** It lets you retire vulnerable app versions in the field.
**Verify:** The SCA job covers mobile lockfiles; a server-side min-version check exists.
**Ref:** MASVS-CODE-2; MASVS-CODE-3

#### MOB-CODE-03 · MUST
**Rule:** Validate and sanitize all data from untrusted sources inside the app (deep links, push payloads, QR codes, IPC, files, clipboard, server responses used in WebViews or `eval`-like sinks).
**Why:** Mobile apps have injection sinks too (SQLite, WebView, intents).
**Verify:** Code review of the input handlers; SAST is clean.
**Ref:** MASVS-CODE-4; CWE-20

---

## MOB-FLT — Flutter-specific

#### MOB-FLT-01 · MUST · Flutter
**Rule:** Use `flutter_secure_storage` (Keychain or Keystore backed; on Android use its current Keystore-based cipher options as documented for your version) for secrets. Never use `shared_preferences`, `hive` without encryption, or files.
**Why:** `shared_preferences` is plaintext XML or plist.
**Verify:** `grep -R "SharedPreferences\|shared_preferences" lib/` shows no secrets stored that way.
**Ref:** MASVS-STORAGE-1; CWE-312

#### MOB-FLT-02 · MUST · Flutter
**Rule:** Don't put secrets in `--dart-define`, `--dart-define-from-file`, `.env` assets (`flutter_dotenv`), or `assets/`. All of these are embedded in the binary in recoverable form.
**Why:** Tools like `blutter` and `strings` recover them.
**Verify:** Search the build scripts and `pubspec.yaml` assets; run `strings` on `libapp.so` / the App framework for known key prefixes.
**Ref:** MASVS-STORAGE-1; CWE-798

#### MOB-FLT-03 · SHOULD · Flutter
**Rule:** Build releases with `--obfuscate --split-debug-info=build/symbols` and keep the symbols private.
**Why:** It hides Dart symbol names from casual reverse engineering.
**Verify:** CI release command line.
**Ref:** MASVS-RESILIENCE-3

#### MOB-FLT-04 · MUST · Flutter
**Rule:** Validate every argument that crosses a `MethodChannel` / `EventChannel` / FFI boundary on the native side (type, range, allowlist). Native handlers must not run privileged actions based on unvalidated Dart input.
**Why:** Platform channels are an internal trust boundary that compromised Dart code or plugins can abuse.
**Verify:** Code review of the native channel handlers.
**Ref:** MASVS-CODE-4; CWE-20

#### MOB-FLT-05 · MUST · Flutter
**Rule:** Never set `HttpClient.badCertificateCallback` to return `true` (and no `HttpOverrides` that do so) outside explicit debug-only code. For pinning, use `SecurityContext(withTrustedRoots: false)` with your pinned CA, or a maintained pinning package, and keep a backup pin (MOB-NET-03).
**Why:** It is the most common Flutter TLS bypass bug.
**Verify:** `grep -R "badCertificateCallback" lib/` shows no `=> true` in release paths.
**Ref:** MASVS-NETWORK-1; CWE-295

---

## MOB-RN — React Native-specific

#### MOB-RN-01 · MUST · React Native
**Rule:** Treat the JS bundle as public. `react-native-config`, `react-native-dotenv`, and `EXPO_PUBLIC_*` values are embedded in plaintext. Never put secrets there.
**Why:** The bundle (even Hermes bytecode) can be extracted from the APK or IPA and decompiled (for example with `hermes-dec`).
**Verify:** Unpack the bundle and grep for secrets; `.env` files have only public values.
**Ref:** MASVS-STORAGE-1; CWE-798

#### MOB-RN-02 · MUST · React Native
**Rule:** Store secrets with `react-native-keychain` or `expo-secure-store` (Keychain/Keystore-backed). Never use `AsyncStorage` or MMKV without encryption for tokens.
**Why:** AsyncStorage is unencrypted.
**Verify:** Grep for `AsyncStorage.setItem` with token-like keys; there should be 0.
**Ref:** MASVS-STORAGE-1; CWE-312

#### MOB-RN-03 · MUST · React Native
**Rule:** Disable dev tooling in release: no Flipper, no remote JS debugging, no dev menu, `__DEV__` gates for debug code. Make sure Metro / `localhost` URLs aren't reachable in release builds.
**Why:** Debug bridges expose app internals.
**Verify:** Release build inspection; the shake gesture shows no dev menu.
**Ref:** MASVS-RESILIENCE-4; CWE-489

#### MOB-RN-04 · MUST · React Native
**Rule:** If you use OTA updates (EAS Update, or a self-hosted CodePush-compatible server), enable **code signing** of update bundles (EAS Update code signing) and HTTPS-only update URLs, and restrict who can publish.
**Why:** Unsigned OTA updates mean remote code execution for whoever controls the channel.
**Verify:** `expo-updates` config has a `codeSigningCertificate`; the publish permissions are reviewed.
**Ref:** MASVS-CODE-1; CWE-494

#### MOB-RN-05 · MUST · React Native
**Rule:** Validate URLs received through `Linking` (deep links) and messages from `react-native-webview` `onMessage` (check `event.nativeEvent.url` against the allowlist). Set `originWhitelist` narrowly, and disable `allowFileAccess` and `allowUniversalAccessFromFileURLs`.
**Why:** RN WebView and Linking are common injection and redirect paths.
**Verify:** Code review; tests with malicious URLs.
**Ref:** MASVS-PLATFORM-1; MASVS-PLATFORM-2; CWE-601

#### MOB-RN-06 · MUST · React Native (Expo prebuild/CNG)
**Rule:** When native folders are generated (Expo prebuild / Continuous Native Generation), set every security-relevant native setting through app config and config plugins: cleartext traffic off, `allowBackup` false, release signing, R8 and resource shrinking, blocked permissions, network security config, ATS. Don't hand-edit the generated `android/` or `ios/` folders, because they are overwritten.
**Why:** Hand edits disappear on the next prebuild, silently reverting the hardening.
**Verify:** Run `npx expo prebuild --clean`, then inspect the generated manifest, Gradle files, and `Info.plist`: every setting is present.
**Ref:** MASVS-CODE-1; MASVS-RESILIENCE-3; Expo docs (Continuous Native Generation, config plugins)

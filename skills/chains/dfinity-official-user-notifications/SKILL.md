---
name: user-notifications
description: "Notify your app's users from your canister, on their devices and even while the app is closed. Internet Identity delivers each notification (web push): no push service, VAPID keys or device tokens in the app. Covers consent in the frontend (requestNotificationConsent, getNotificationConsentStatus, revokeNotificationConsent), the /.well-known/ii-notification-senders document, sending with the identity-notifications library from Motoko or Rust, delivering through the app's own service worker (subscribeToNotifications, fetchNotificationPayload), which an installed app (PWA) needs and a browser tab may use for its own presentation, and moving off the app's own web push. Use when an app must tell a user something while they are not looking, when adding notifications or a notifications toggle, or when nothing arrives, also in a Home Screen app. Assumes sign-in works: load user-sign-in first. Do NOT use for in-app notification UI, email, or reaching anyone who is not a signed-in user of this app."
license: Apache-2.0
compatibility: "@icp-sdk/auth >= 11.1.0 (11.3.0 for the service worker path), moc >= 2.0.0"
metadata:
  title: User Notifications
  category: Integration
  summary: "Send push notifications to your app's users through Internet Identity."
  keywords: "notifications, push notifications, web push, alerts, notify users, messages, reminders, background notifications, service worker, PWA notifications, home screen app, turn off notifications on this device"
---

# User Notifications

## Prerequisite

Load the `user-sign-in` skill first. The sender list below is served from the app's **primary origin**, which that skill elects.

## How it works

Your canister can notify your app's users, on their devices and while the app is closed. The canister addresses a user; Internet Identity holds that user's devices and delivers to them, so there is no push service, no VAPID keys, and no device tokens in the app.

Three pieces, all required. Missing any one of them produces silence rather than an error at the point you left out.

1. The frontend asks the user's consent, through II.
2. The origin names the sending canister at `/.well-known/ii-notification-senders`.
3. The canister sends, through the `identity-notifications` library.

## Who shows the notifications

- **A website** (for example, a news site telling readers about new articles): let Internet Identity show them. Add the three pieces below, nothing else.
- **An app** (for example, a chat app telling users about new messages): show them from your own service worker, with your own icon, badge, image, actions and click handling. Add "Delivering through your own service worker" as well. Required if users install the app from Safari (iOS Home Screen, macOS Dock; `pwa-ready-app` skill).

Already sending your own web push? Start with "Moving from your own push notifications".

## 1. Consent, in the frontend

Needs `@icp-sdk/auth` 11.1.0 or later. Earlier 11.x has none of these methods.

```javascript
const { granted } = await authClient.requestNotificationConsent();
const { granted } = await authClient.getNotificationConsentStatus();
await authClient.revokeNotificationConsent();
```

| Call | Opens II | Needs a session | Answers |
|---|---|---|---|
| `requestNotificationConsent()` | Yes | No; signs the user in if needed | `{ granted }`, what II recorded |
| `getNotificationConsentStatus()` | No | Yes | `{ granted }`, uncertified query |
| `revokeNotificationConsent()` | No | Yes | nothing; idempotent |

- All three answer a **record**, not a bare boolean. `const granted = await ...requestNotificationConsent()` type-checks and is always truthy.
- `granted: false` is the user's refusal, not a failure. Render it; do not throw.
- Asking a second time when consent is already held returns `{ granted: true }` without showing a screen, because the answer is read back from the canister rather than reported from the ceremony.
- `getNotificationConsentStatus` is a query, so the answer is uncertified. Paint a toggle from it; do not gate anything on it.
- Ask from a click. The ceremony renders, so it cannot run under `prompt: 'none'`.
- Consent is recorded against the identity, and the browser the user answered on is the one registered for delivery. Someone who wants your notifications on a second machine answers again there. The status call reports the consent alone and does not speak for the device in the user's hand.

### Asking with the sign-in

The sign-in button is already a click, so that is the cheapest place to ask. Run both from it and the user signs in and answers in one visit to II rather than two:

```javascript
const [identity, { granted }] = await Promise.all([
  authClient.signIn(),
  authClient.requestNotificationConsent(),
]);
```

Asking at any later moment needs a control of its own.

### A toggle, later

A settings toggle shows whether your app may notify the user, and turns it on or off. Handle `click`, not `change`: turning on opens Internet Identity, which needs the click itself. With your own service worker, use the setup button and switch in "In the page" instead.

```javascript
let granted = false;
authClient.getNotificationConsentStatus().then((status) => render((granted = status.granted)));

toggle.addEventListener('click', async () => {
  if (granted) {
    await authClient.revokeNotificationConsent();
    granted = false;
  } else {
    ({ granted } = await authClient.requestNotificationConsent()); // opens Internet Identity
  }
  render(granted);
});
```

Label it "On all your devices" and "Off": consent covers every device of the user.

Revoking is scoped to your app. It drops your origin's consent and whatever you still had queued for that user, and leaves their device subscriptions and every other app's consent alone. So dropping someone from your own recipient table revokes nothing, and revoking is not an unsubscribe.

Errors worth branching on:

| Error | Means | Remedy |
|---|---|---|
| `InteractionRequiredError` | Client built with `prompt: 'none'` | Ask again from a click |
| `NotificationsUnsupportedError` | That II deployment does not notify at all | Hide the control; nothing to retry |
| `SessionGoneError` | No live session (status and revoke only) | Sign in again |

## 2. The senders document

Serve from the **primary origin**, the same origin as `/.well-known/ii-app-metadata`:

```json
{ "senders": ["ryjl3-tyaaa-aaaaa-aaaba-cai"] }
```

- At most **10** canisters, shared by every app derived from that origin. A longer list is rejected whole, never truncated.
- II caches what it reads, so a canister added is not accepted instantly and one removed keeps working for a while afterwards.
- Without this document naming the sending canister, every send is refused. This is the most common cause of "nothing arrives and nothing errors".

## 3. Sending

Library: `identity-notifications`, same `send` in both languages, different wiring. Rust is on crates.io, Motoko on Mops (requires moc 2.0.0 or later).

**Rust** needs `endpoints!()` plus five stable `MemoryId`s handed to `init` (see "Upgrades"). **Motoko** needs no memory ids: the mixin brings the endpoints, and the app declares the library's state as a stable field and passes it to the mixin. Do not tell a Motoko user to pass memory ids; there are none.

```toml
identity-notifications = "0.2"
```

```rust
use identity_notifications as notifications;
use identity_notifications::{ErrorSeen, Memories, Notification};
use std::time::Duration;

notifications::endpoints!();          // the endpoints II calls back on

#[init]      fn init()         { init_notifications(); }
#[post_upgrade] fn post_upgrade() { init_notifications(); }

fn init_notifications() {
    MEMORIES.with_borrow(|manager| {
        notifications::init(manager, Memories {
            entries: MemoryId::new(10),
            content: MemoryId::new(11),
            metrics: MemoryId::new(12),
            state: MemoryId::new(13),
            pauses: MemoryId::new(14),
        }, Some(on_notification_error)) // or None
    });
}

// Called from the library's own timer, never inside send.
fn on_notification_error(error: &ErrorSeen) {
    ic_cdk::println!("notification {:?}: {}", error.kind, error.detail);
}

notifications::send(to, Notification {
    title: "New message".into(),
    body: Some(text),                          // optional; title is required
    url: Some(format!("/chats/{from}")),       // a path: the library puts notification_origin in front
    key: Some(format!("chat-{from}")),
    expires_in: Some(Duration::from_secs(24 * 60 * 60)),
    // Optional: data for the app's own service worker, read there as options.data.metadata.
    // metadata: Some(vec![("sender".into(), Value::Text(from.to_text()))]),
    ..Default::default()
});
```

```motoko
import Notifications "mo:identity-notifications";
import NotificationState "mo:identity-notifications/State";
import Types "mo:identity-notifications/Types";
import Debug "mo:core/Debug";

actor {
  let notificationState = NotificationState.initState();
  // The second argument is an error handler, or null. It is called from the
  // library's own timer, never inside send.
  include Notifications<system>(notificationState, ?(func(error : Types.ErrorSeen) {
    Debug.print(debug_show (error.kind) # ": " # error.detail)
  }));

  notifications.send<system>(to, {
    title = "New message";
    body = ?text;                           // optional; title is required
    url = ?("/chats/" # caller.toText());   // a path: the library puts notification_origin in front
    key = ?("chat-" # caller.toText());
    urgency = null;
    expiresIn = ?(#days 1);
    delay = null;
    funnel = null;
    metadata = null;
    // Optional: data for the app's own service worker, read there as options.data.metadata.
    // metadata = ?[("sender", #Text(caller.toText()))];
  })
}
```

Configuration is environment variables, not init arguments:

```yaml
canisters:
  - name: backend
    settings:
      environment_variables:
        notification_sender:            "rdmx6-jaaaa-aaaaa-aaadq-cai"   # the II canister
        notification_origin:            "https://your-app.icp.net"      # the frontend users open
        notification_derivation_origin: "https://your-suite.icp.net"    # optional
        notification_capacity_mb:       "1024"                          # optional
```

Set `notification_derivation_origin` only when the frontend signs in with a `derivationOrigin` (`user-sign-in` skill): set it to that origin. The senders document is then served there, and it must list the frontend in `/.well-known/ii-alternative-origins`. Leave it out when the frontend signs in as itself.

In a Motoko actor with an enhanced-migration chain, declare the state type-only, `let notificationState : NotificationState.State;`, and give it `NotificationState.initState()` in the migration that introduces it.

### What `send` does with its input

`send` never refuses a notification for what is in it. It fixes what does not fit and sends anyway:

| Field | Limit | Beyond it |
|---|---|---|
| `title` (required) | one line, 128 characters | Cut; line breaks and tabs become spaces. An empty title goes out blank. |
| `body` (optional) | 1024 characters | Cut; line breaks are kept. |
| `url` | 2048 characters | Dropped, so a tap opens the app's root. |
| `funnel` | 64 characters | Cut. An empty name is no funnel. |
| `metadata` | nested 8 deep | Dropped on its own; the rest of the notification is sent. |

Control characters and bidi overrides are removed from the text fields. A notification to the anonymous principal is dropped. Passing user input straight through is therefore safe: one large body cannot push other notifications out.

Give `url` as a path, such as `/chats/7`: the device receives it with `notification_origin` in front, so the canister never needs its own origin. An absolute url on `notification_origin` is kept as its path. An absolute `https://` url elsewhere is kept, for another frontend of the same derivation origin; any other scheme, or `//host`, is dropped.

Each fix is counted in `metrics()` (see "Errors in `metrics()`").

## The optional fields

| Field | Default | What it is for |
|---|---|---|
| `body` | none | The text under the title. `Option<String>` / `?Text`. |
| `url` | none | Where acting on it takes the user, for example the article, or the conversation. A path, such as `/chats/7`. An absolute `https://` url must be the sending origin or one of its alternative origins; II refuses anything else. |
| `key` | none | What the notification is *about*, for example the article or the conversation. A second send under the same key **updates** that notification instead of adding another, and it is what `dismiss(recipient, key)` names. |
| `urgency` | `Normal` | `VeryLow`, `Low`, `Normal`, `High`. Schedules this notification against the origin's other traffic. **Not a rendering hint**, and honoured on channels with no tray. |
| `expiresIn` (Rust: `expires_in`) | an hour | How long this is still worth sending, a duration from the send: Rust `std::time::Duration`, Motoko `Time.Duration` (`#minutes 5`, `#hours 6`, `#days 1`). Less than five minutes, zero included, is raised to five minutes; more than a day is cut to a day. Set past the default for anything that matters later; short for anything worthless once the moment passes. |
| `delay` | none | How long the library holds the notification in your canister before it goes out, for a recipient who may read the thing first: `dismiss(recipient, key)` deletes it while held. Rust `Option<Duration>`, Motoko `?Time.Duration`. More than an hour is cut to an hour. `expiresIn` counts from the send, so set it longer than the delay. See "Do not notify someone who is already looking". |
| `metadata` | none | Data for your own service worker, for example the sender's id: a map from text to `Value` (blob, text, nat, int, array or map). Only the recipient can read it, and Internet Identity never shows it. |
| `funnel` | none | Which funnel to count it in. A label per notification is an unbounded set of rows: use one per campaign or kind, not per send. |

## Choosing `urgency` and `expiresIn`

Different questions: `urgency` is where this sits against the origin's **other traffic**, `expiresIn` is whether it is still worth showing when it could be. Pick both together.

**Unset is an hour**, so anything still worth delivering later needs an explicit value, from five minutes to a day: anything outside is moved to the nearer bound. It is not a tray lifetime: a delivered notification stays until the user clears it. `expiresIn` bounds how long the notification is still worth sending at all.

| Sending | `urgency` | `expiresIn` | Why |
|---|---|---|---|
| Security alert, new sign-in | `High` | a day | Ahead of other traffic, and worth seeing late, so set past the hour default. |
| New chat message, one `key` per conversation | `Normal` | a day | The latest replaces the earlier ones, so it is still worth delivering late. |
| "Your driver is outside" | `High` | minutes | Ahead of everything, worthless once passed. |
| Campaign to the whole user base | `VeryLow` | a day | None is urgent and a large send must not push real notifications behind it, but each should still land. Give the campaign a `funnel` and its conversion rate is readable on its own. |
| Digest, nudge, streak reminder | `Low` | hours | Yields to anything else, and yesterday's is pointless. |

A short expiry does not make something urgent, and `High` does not make it last longer. `High` on everything removes the ordering it was reached for.

## `key`

The id is `hash(recipient, key)`, so a key reaches only that recipient's own entry: it cannot touch another user's notification or another app's. What it can do is collide with this app's other pending notification to the same recipient, and the later send wins. Derive `key` from the thing the notification is about, rather than from whatever a caller passed in. Some examples:

| Notification | `url` | `key` | Effect |
|---|---|---|---|
| A news site's new article | the article | `article-<article id>` | A corrected headline, sent again, updates it |
| A new message in a chat conversation | the conversation | `chat-<conversation id>` | A busy conversation shows one notification, its latest message, not one per message |
| Being mentioned in a chat conversation | the conversation, at the message (`/chats/<conversation id>#<message id>`) | `mention-<message id>` | Each mention stays its own notification, apart from the conversation's |

`dismiss` the key once the user has seen the thing in your app. Keep the user's read position in your canister, and dismiss in the same call that records it, for example dismissing `chat-<conversation id>` when the user reads the conversation's newest message. The notification, the in-app unread count and the app badge then agree on every device. The page reports reading only while the app has focus (`document.hasFocus()`), not while it is merely visible.

A dismissal reaches a device with its next wake-up, the next push that arrives there. On each wake-up, before anything is shown, the copies of the app's notifications still on screen that the app dismissed or that expired are closed. A wake-up for a notification already dismissed or expired shows nothing, except on Apple devices, where every wake-up must show a notification: a dismissed one is shown again, quietly, and an expired one as a generic notification. A live notification under the same key replaces the copy on screen.

**Do not notify someone who is already looking.** Decide at send time, in the canister. A check when the notification is displayed races the app's own read reporting: the push can arrive before the read does. Instead, key the decision to what a notification is about, the thing its `key` names (for example, a chat conversation):

- The page reports what it shows every 30 seconds, and at once when that thing is opened or the page regains focus, but only while that thing is open, the page is visible and focused (`document.visibilityState === 'visible'` and `document.hasFocus()`), and there was real user input (`pointerdown`, `keydown`, `touchstart` or `wheel`) in the last 60 seconds. It reports even with nothing new to read: the report is a heartbeat, not a read marker.
- Input, not focus alone: a focused page nobody sits at would silence the user's other devices.
- The report is a call of its own, made for this purpose, apart from the call that records what the person has read. Do not infer presence from the other signed calls the app makes: polling would count as someone looking.
- The report only records, per recipient and thing, the time it executed (`ic_cdk::api::time()` in Rust, `Time.now()` in Motoko). It does not dismiss: `dismiss` stays in the call that records what the person has read, as above.
- When the recipient's last report of that thing executed within the last 40 seconds of canister time, the canister still sends, with `delay` set to 30 seconds. The library holds the notification that long; if the person reads the thing in time, the read call's `dismiss(recipient, key)` deletes it before it goes out. Otherwise it reaches their devices once the delay ends. Notifications about anything else, and to anyone not looking, go out at once.

Nobody looking is interrupted, and someone who stops looking is notified at most 30 seconds late. These are values for a chat; pick your own from what each one trades:

| Value | For a chat | Why |
|---|---|---|
| Report interval | 30 seconds | Each report is an update call. Shorter learns sooner that someone is looking and costs more calls. The report at once on opening and on focus covers the start, so the interval only keeps presence alive. |
| Presence window | 40 seconds | The interval, about 2 seconds for an update call to land, and slack for a late report. Shorter lets one slow report notify someone who is looking at once. Longer only means the delay still applies a little while after they leave. |
| `delay` | 30 seconds | How long someone can look away before their other devices are notified. It must exceed the time the page takes to show a new message and record it read (its poll interval plus a call), or a message they saw notifies anyway. |

`expires_in` (Motoko `expiresIn`) counts from the send, not from the end of the delay: keep it longer than the delay.

`metrics()` reports the pipeline hour by hour, and is the only place a notification's fate shows up, since `send` returns nothing.

### Users who stop receiving notifications

When Internet Identity can't deliver to a user because they have no device set up for your app (`NoChannel`, `NoSuchRecipient`), the library pauses that user's notifications for a while, so you don't keep paying for deliveries that can't land. The pause starts at 10 minutes and grows to at most a day for someone who has been unreachable for about a month. It ends early the moment a notification to them is accepted. While a user is paused, notifications you send them are not sent and are counted as `paused` in `metrics()`, and in no other counter.

When you know a user is back, for example in the endpoint your app calls after sign-in, call `resume` so they get the next notification instead of waiting out the pause:

```rust
notifications::resume(ic_cdk::api::msg_caller());
```

```motoko
notifications.resume(caller);
```

Calling it is optional. Without it, a returning user gets notifications again once their pause ends, which is up to a day after a long absence.

### Errors in `metrics()`

Each hour in `metrics()` has `errors`, how often each `ErrorKind` happened in it: input `send` fixed (`TitleTooLong`, `BodyCharacters`, `UrlInvalid`, `ExpiryTooFar`, `DelayTooLong`, `MetadataTooDeep` and so on), refusals and failed calls to Internet Identity (`NoSuchRecipient`, `NoChannel`, `CallFailed`), configuration problems (`OriginUnset`, `SenderUnset`, `NotAuthorizedSender`, `NotListedFrontend`), and notifications lost unseen (`ExpiredUnsent`, `ExpiredUnseen`, `Evicted`, `OverCapacity`, `AnonymousRecipient`). In Motoko the kinds are variants, such as `#titleTooLong`.

`metrics()` holds counts only. The errors themselves are apart, in `recent_errors()` (Motoko `notifications.recentErrors()`): the last 50 as `ErrorSeen`, newest first, with the kind, the field, **the value the app gave**, the recipient, the key and a detail. That is user data, such as a chat message given as a title. Keep it out of any public method; read it from a controller-only one.

The error handler passed to `init` (Rust) or the mixin (Motoko) is called with each `ErrorSeen` from the library's own timer, never inside `send`, so it cannot fail the call that sent. At most 100 reports wait for it. Pass `None` / `null` to read errors from `recent_errors()` only.

## What the app does and does not own

- **The app addresses a user, nothing finer.** II holds a queue per browser that identity has registered, so one `send` can surface on a laptop and a phone at once. Where and how a notification reaches them is II's and the user's to manage, and an app that reasons about it is coupling itself to something it cannot see.
- **II composes what is shown.** The user reads your app's name, then the title your canister sent. The name comes from `/.well-known/ii-app-metadata`, and falls back to your origin's hostname where you publish none, so do not put your app's name in `title` yourself: it arrives twice. Publishing that document is what brands the notifications as well as the sign-in screen: see "App metadata on the sign-in screen" in the `user-sign-in` skill.
- **Sending cannot fail the call it is made from.** `send` neither traps nor awaits, so a recipient who cannot be notified costs the endpoint nothing and returns nothing to branch on. What became of a notification is in `metrics()`.
- **iOS, when Internet Identity shows the notifications:** they appear in ICP Alerts, Internet Identity's Home Screen app, and the consent ceremony walks the user through adding it.

## Delivering through your own service worker

Needs `@icp-sdk/auth` 11.3.0 or later, `identity-notifications` 0.2.0 or later (Rust) or 0.4.0 or later (Motoko), and a service worker at the app's root (see the `pwa-ready-app` skill for serving one, installable or not).

### In the service worker

Build the `AuthClient` with the page's options:

```typescript
import { AuthClient } from '@icp-sdk/auth/client';

declare const self: ServiceWorkerGlobalScope;
const authClient = new AuthClient(authClientOptions); // the same options object as the page

self.addEventListener('push', (event) => {
  event.waitUntil((async () => {
    const { title, options } = await authClient.fetchNotificationPayload(event);
    if (options.data.dismissed) return; // dismissed or expired
    await self.registration.showNotification(title, {
      ...options,
      // Optional: an icon for what it is about, such as the sender's avatar, from the canister's metadata.
      // icon: avatarUrl(options.data.metadata?.sender),
      // Optional: your own badge, image, actions. For example, a chat app's inline reply:
      // actions: [{ action: 'reply', type: 'text', title: 'Reply', placeholder: 'Message' }],
    });
  })());
});

self.addEventListener('notificationclick', (event) => {
  // Always, and first: without it, metrics() never counts the notification as opened.
  const opened = authClient.markNotificationOpened(event).catch(() => undefined);
  event.waitUntil((async () => {
    // Optional, for the inline reply example above: where event.action is 'reply', don't close.
    // Send event.reply to your canister, then show the notification again under the same tag with
    // silent: true and the latest reply in its body (Android shows a spinner until then). If
    // sending fails, open the app with the reply in its composer.
    event.notification.close();
    const url = event.notification.data?.url ?? self.registration.scope;
    const [openTab] = await self.clients.matchAll({ type: 'window' });
    if (openTab) {
      await openTab.focus();
      if (openTab.url !== url) await openTab.navigate(url); // keeps what is typed on the same page
    } else {
      await self.clients.openWindow(url);
    }
    await opened;
  })());
});

self.addEventListener('pushsubscriptionchange', (event) => {
  event.waitUntil(authClient.subscribeToNotifications({ interactive: false }));
});
```

- **Every push shows a notification, unless `options.data.dismissed` is true.** It is true only for a notification the app dismissed or that expired, and never on Apple devices (WebKit): WebKit counts every push that shows nothing and, after a few, removes the subscription. There `fetchNotificationPayload` always answers something to show: a dismissed notification again, quietly under its own tag, and an expired one as a generic notification. On Chrome, a push answered with nothing while no tab of the app is visible spends a small allowance; a dismissal that lands before its push fits within it in almost every case, and only past it does Chrome show its own "updated in the background" notice. Spending it is the better experience than showing a dismissed notification again, so the app has nothing to do. A live notification is always answered as shown and reported received. To spare someone already looking at the app, the canister delays the send: see "Do not notify someone who is already looking" under "`key`". The worker needs no in-view check of its own. `dismissed` is advice: the payload still carries the title and options. Where the content cannot be read within 8 seconds, `fetchNotificationPayload` answers a generic one. Never return otherwise without calling `showNotification`, except where it throws `SessionGoneError`: the user signed out, and nothing is shown.
- **Every notification alerts**, an update under the same `key` too. Add `silent: true` to the options to show one quietly.
- **Spread `options` first** and keep its `tag` and `data`; add your own fields after. For other options, look them up as needed, with browser support per option: https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/showNotification.
- **`data.url` is set only for a URL on the service worker's origin**; any other falls back to `registration.scope`.
- **The worker can call your canister as the user**, for example to send an inline reply: build an agent from `await authClient.getIdentity()`, as in the page. Where the browser shows no text field, the click arrives as a plain click.
- **Type-check the worker with its own tsconfig** (`lib: ["ES2022", "WebWorker"]`), apart from the page's. The standard types lack `type: 'text'` actions and `event.reply`: declare small local types for them.
- **`fetchNotificationPayload` and `markNotificationOpened` belong in the `push` and `notificationclick` handlers only.** For an in-app list of notifications, implement separate data and methods in your canister.

### In the page

**1. At sign-in, they consent.** As in "Asking with the sign-in":

```javascript
const [identity, { granted }] = await Promise.all([
  authClient.signIn(),
  authClient.requestNotificationConsent(),
]);
```

This records consent only. The device is not on yet.

**2. In the app, they set up this device.** Notification settings show a setup button until this device is set up, then a switch about this app only. The setup button walks the steps one click at a time, because each step opens something and needs the click itself:

| Step | Button | A click |
|---|---|---|
| No consent | "Get notifications in this app" in an app installed from Safari, "Get richer notifications" elsewhere | Opens Internet Identity to consent |
| `'not-subscribed'` | The same | Subscribes this device, opening the notification permission prompt if needed |
| Subscribed, but ICP Alerts may still show this app's notifications (app installed from Safari) | "Only receive notifications in this app" | Opens Safari to confirm the link |

Before setup, the user may already get the app's notifications: Internet Identity delivers them to the browser, and on iOS to ICP Alerts, where tapping one opens the site in Safari rather than the installed app. Setting up makes them the app's own. The banner is the same button, so dismissing the banner leaves the button in the settings.

Once set up, the switch is about this app on this device: off calls `unsubscribeFromNotifications()`, on calls `subscribeToNotifications()`. Both leave the user's consent and their other devices as they are. Once linked, off also keeps ICP Alerts from showing them.

Without a service worker of its own (no Web Push in this browser), the app shows the account switch from "A toggle, later" instead.

```javascript
const canUseOwnServiceWorker = 'serviceWorker' in navigator && 'PushManager' in window;
const isSafariInstalledApp = navigator.standalone === true;

async function readNotifications() {
  if (!canUseOwnServiceWorker) return { show: 'account' }; // "A toggle, later"
  const consent = await authClient.getNotificationConsentStatus().catch((error) => {
    if (error instanceof NotificationsUnsupportedError) return undefined;
    throw error;
  });
  if (consent === undefined) return { show: 'nothing' };
  if (!consent.granted) return { show: 'setup', step: 'consent' };
  if (Notification.permission === 'denied') return { show: 'blocked' };
  const device = await authClient.getDeviceNotificationStatus();
  if (device === 'not-subscribed') {
    // Nothing to ask: subscribe without a click.
    if (Notification.permission !== 'granted') return { show: 'setup', step: 'subscribe' };
    await authClient.subscribeToNotifications();
    return readNotifications();
  }
  if (device === 'subscribed' && isSafariInstalledApp
      && (await authClient.getSameDeviceLinkStatus()) === 'other-path-may-deliver') {
    return { show: 'setup', step: 'link' };
  }
  return { show: 'switch', on: device === 'subscribed' };
}

let view;
readNotifications().then((read) => render((view = read)));

// The setup button's click handler, and the banner's:
setupButton.addEventListener('click', async () => {
  if (view.step === 'consent') await authClient.requestNotificationConsent();
  else if (view.step === 'subscribe') await authClient.subscribeToNotifications();
  else await authClient.requestSameDeviceLink();
  render((view = await readNotifications()));
});

toggle.addEventListener('click', async () => {
  if (view.on) await authClient.unsubscribeFromNotifications(); // this app, this device
  else await authClient.subscribeToNotifications();
  render((view = await readNotifications()));
});
```

- Handle `click`, not `change`, and read the state when rendering, not in the handler, so nothing is awaited before the call that opens something.
- `getDeviceNotificationStatus()` answers `'subscribed'`, `'disabled'` (the user turned this device off) or `'not-subscribed'` (neither), for the signed-in account, from Internet Identity.
- `'blocked'`: the switch shows off and disabled; point to the browser's site settings.
- `subscribeToNotifications()` **replaces any push subscription** the service worker holds: remove the app's own push code first.
- Sign-in, consent, sign-out and `pushsubscriptionchange` keep the subscription current. The page calls nothing else.
- A device turned off stays off, also after the app is uninstalled. If the user later signs in on that browser (the site after uninstalling on desktop or Android, or Safari after turning it off in the iPhone Home Screen app), Internet Identity's allow screen asks again. Nothing for the app to do.

| Error | Means | Remedy |
|---|---|---|
| `NotificationsUnsupportedError` | No Web Push in this browser, or `requestSameDeviceLink()` outside an app installed from Safari | Hide the control |
| `SessionGoneError` | No live session | In the page, sign in again. In the service worker, nothing to show: sign-out already removed the subscription |
| `"This application lists no frontend at this page's origin"` | The page's origin is neither the derivation origin nor in its `/.well-known/ii-alternative-origins` | List it there (`user-sign-in` skill) |
| `"This origin has no service worker registered to receive notifications"` | `subscribeToNotifications` ran before `navigator.serviceWorker.register` | Register first |

## Moving from your own push notifications

Move each user when they come back, so nobody goes without notifications in between:

1. Frontend: remove the app's `pushManager.subscribe` call and the upload of subscriptions.
2. Service worker: add `fetchNotificationPayload` beside the old payload parsing. A push whose data carries `inbox_notification_id` goes to `fetchNotificationPayload`, any other to the old handler. A browser can get the new worker before it switches, and old pushes still reach it until then. The old handler goes in step 6.
3. Users consent through Internet Identity (piece 1). A browser permission given to the old system is not consent.
4. Backend: send through the library's `send` to the user's principal, and keep the old web push send for each stored subscription that remains.
5. Once the page has consent and has subscribed, it tells the canister to delete the stored subscription of this browser only (read its endpoint with `pushManager.getSubscription()` before subscribing). The user's other browsers keep theirs until each switches. `subscribeToNotifications()` replaces the service worker's push subscription, so this browser's old one stops working then anyway.
6. Pick an end date: some browsers never come back, so waiting for the last stored subscription to go would keep the old system running forever. After that date, delete the remaining stored subscriptions, the VAPID keys, the old send and the old handler. A browser that had not switched gets nothing until the user opens the app there again.

Cutting over at once also works, but then existing subscribers get nothing until they reopen the app and consent.

## Upgrades

**Moving to Rust 0.2.0 or Motoko 0.4.0:** `Misconfigured` gains a variant and `Content` gains `dismissed`, so a canister that returns `metrics()` or `Content` from its own Candid method changes its interface in a breaking way, and `icp canister install` asks you to confirm. Code changes, in both languages:

- Rust: pass two more `MemoryId`s, ones nothing else in the canister uses, as `Memories.state` and `Memories.pauses`, and a third argument to `init`, `None` or an error handler. Motoko: declare `notificationState` and pass it, with `null` or an error handler, to `include Notifications<system>(notificationState, null)`.
- Make `body` optional: wrap it in `Some` / `?`.
- Replace `expires_at` / `expiresAt`, an instant, with `expires_in` / `expiresIn`, a duration from the send.
- Give `url` as a path where it is on the app's own frontend.
- Build `metadata` as a map from text to `Value`, and add `metadata = null` and `delay = null` to every Motoko notification that sets none.
- Handle the new `Misconfigured` variant (`NotListedFrontend` / `#notListedFrontend`) in any match that names every one.

Upgrading from Rust 0.1 or Motoko 0.3 starts the outbox and the metrics empty: notifications still queued are dropped, nothing is migrated. Later upgrades keep both.

**Motoko 0.3 to 0.4, once:** 0.3 kept its state in stable fields of the app's actor, which the upgrade must drop explicitly, or `moc` refuses it (M0169). Add the library's migration to the actor for that one upgrade, and remove it after:

```motoko
(with migration = NotificationState.drop03)
actor {
  let notificationState = NotificationState.initState();
  include Notifications<system>(notificationState, null);
  // ...
};
```

An actor that already has a migration function composes the two. 0.3 cannot be used in a project with an enhanced-migration chain (it does not compile there), so a 0.3 app has none.

**Motoko: nothing to do on later upgrades.** The state lives in the stable field the app declared; there is no post-upgrade call to make and no ids to pass back in.

**Rust: call `init` again from `post_upgrade`.** No timer survives a canister upgrade, so without that second call anything already queued stays queued and is never sent. It is not optional and it is not a no-op on a canister that was running a moment ago.

Pass the same `MemoryId`s every time. Renumbering them on a running canister points the library at empty memories instead of the ones holding the queue, and whatever was waiting is gone.

## Mistakes That Break Your Build

1. **Leaving the senders document out.** Without `/.well-known/ii-notification-senders` naming the sending canister, every send is refused and nothing anywhere reports it. See "2. The senders document".
2. **Putting your app's name in `title`.** II puts it in front of the title you sent, so the user reads it twice. See "What the app does and does not own".
3. **Deriving `key` from whatever a caller passed in.** Two of your own sends under one key collide in that recipient's tray and the later one wins. See "`key`".
4. **Skipping `init` in `post_upgrade`, in Rust.** Anything queued stays queued and is never sent. See "Upgrades".
5. **Expecting a Safari installed app to receive notifications without its own service worker.** Internet Identity's own delivery does not reach it. See "Delivering through your own service worker".
6. **Returning from the `push` handler without showing a notification.** iOS revokes the subscription after a few, and Chrome shows its own "updated in the background" notice. Always show what `fetchNotificationPayload` answers.
7. **Keeping the app's own push subscription next to Internet Identity's.** A service worker holds one push subscription, and `subscribeToNotifications` replaces it. See "Moving from your own push notifications".
8. **Returning `recent_errors()` from a public method.** It holds the values the app sent, such as message text, and who they were for. Keep it controller-only. See "Errors in `metrics()`".

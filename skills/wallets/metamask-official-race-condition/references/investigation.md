# Investigation

Diagnose a reported race: name both actors, reproduce the window, then hand the interleaving to
[runtime-repro.md](runtime-repro.md) as the guarantee the fix must prove.

## 1. Find the second actor first

A race needs two actors, and the report usually names one user doing one thing. Look for the
other before reading code: a stale side panel, another tab, the popup. In
[issue 44068](https://github.com/MetaMask/metamask-extension/issues/44068) ("Keyring not found"
on restore, an intermittent end-to-end failure) the second actor was a stale side panel with its
own Redux store, which ran into the onboarding lock during the export step. Nobody had mentioned
it. The author reproduced it locally against the CI error signature.

## 2. Reproduce with the reporter's knobs

Use the settings the report used, and record them beside the repro:

- [Issue 34974](https://github.com/MetaMask/metamask-extension/issues/34974) (wallet locked
  while changing the password) took a 20x CPU slowdown plus 3G network throttling to hit. Neither
  the old nor the new password worked afterwards, across restarts. The state was traced to a
  lock requested during `changePassword`.
- The send-flow race under step 4 reproduced as "start a send, change network, QUICKLY cancel
  send".

## 3. Bisect when users can see it

When the symptom is visible in the UI, bisect by release first, then by merge commit within it.
For [issue 32261](https://github.com/MetaMask/metamask-extension/issues/32261) (transaction N
shown as queued and N+1 as pending) QA narrowed it to 12.16.1 against 12.17.0, then to one pull
request by its merge commit.

## 4. Read Sentry reports as timing variants

Two Sentry reports can be one race at two timings.
[Issue 15401](https://github.com/MetaMask/metamask-extension/issues/15401) and
[issue 15403](https://github.com/MetaMask/metamask-extension/issues/15403) were different
`undefined` reads in the send flow, and both were `validateSendState` or
`initializeSendState.fulfilled` running after `resetSendState`. The reverse holds too: the mass
401s from one refresh endpoint behind [core#7989 (JWT token refresh race
conditions)](https://github.com/MetaMask/core/pull/7989) were three stacked races.

## 5. Treat a flaky end-to-end test as a candidate race

Two flaky end-to-end tests started from a wrong hypothesis:

- [Issue 28434](https://github.com/MetaMask/metamask-extension/issues/28434) (Blockaid malicious
  ERC20 transfer test): the first guess was that the test needed a USDC balance. The cause was a
  missing `await`.
- [Issue 24608](https://github.com/MetaMask/metamask-extension/issues/24608) ("Reveal secret
  recovery phrase" button not found): the maintainer wrote that "the problem was not resolved
  when we thought it was". The first fix was wrong.

## How long it takes

| Report | Opened to fix |
| --- | --- |
| [Issue 15403](https://github.com/MetaMask/metamask-extension/issues/15403) | 1 day |
| [Issue 43634](https://github.com/MetaMask/metamask-extension/issues/43634) (social import sync) | root cause 2 days after opening |
| [Issue 24608](https://github.com/MetaMask/metamask-extension/issues/24608) | 9 days |
| [Issue 44068](https://github.com/MetaMask/metamask-extension/issues/44068) | root cause at 8 days, merge at 12 |
| [Issue 32261](https://github.com/MetaMask/metamask-extension/issues/32261) | 12 days |
| [Issue 34974](https://github.com/MetaMask/metamask-extension/issues/34974) | 20 days |

From the introducing line to the fix took from about a day, for extension#38405 (useMultiPolling
effect cleanup) with no issue filed, to about 38 months.

## Service worker races

These steps hold no MV3 service-worker lifecycle case. For a race that involves service worker eviction or restart, also load `extension-lifecycle-decoupling`.

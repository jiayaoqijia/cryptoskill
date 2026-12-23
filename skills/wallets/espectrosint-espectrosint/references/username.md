# Username

## Order of work

1. `python3 scripts/probe.py username HANDLE` checks 23 sites that return profile data: name, biography, location, dates, linked accounts. Each "found" and "not_found" has been tested against a control.
2. `python3 scripts/dork.py username HANDLE`, then run the searches it prints. They reach sites that block scripts and pages where other people mention the handle.
3. `python3 scripts/probe.py sweep HANDLE --name "THEIR NAME"` checks about 580 more sites from the public [WhatsMyName](https://github.com/WebBreacher/WhatsMyName) list in half a minute. It gives existence and the page title, so every hit is a `candidate`. With `--name` it prints in full only the pages titled with that name, and beside `also` the email hash, names, accounts or picture each one carries. Open those, and leave the rest as "same handle, owner unknown". Use it when the question is "where else", or when the first two steps are thin. Measured on 21 December 2026: three invented handles gave no false hit on any site, and it recognised about half of the list's own example accounts. The other half is sites that refuse scripts, so an account missing here may well exist. The counts it prints belong in the report.
4. Find the person's own hub: their site, or the profile with the most links. Run `python3 scripts/probe.py links ADDRESS` on it. The accounts it lists are theirs, and they often live where step 1 didn't look: another Mastodon server, a Bluesky handle that is a domain, a different spelling on X.
5. Open the profiles that matter. Read [identity.md](identity.md) and grade each link.

Don't start with the sweep. A common handle returns over a hundred hits, most of them other people.

## Read the profile in this order

Links to other accounts and personal site, then real name, employer, city, email, join date, pinned post. A link the person placed is worth more than everything else on the page, so follow it first.

## Pivots that pay

| From | Get | How |
|---|---|---|
| GitHub | X, Mastodon, Bluesky and other accounts the owner listed | `api.github.com/users/HANDLE/social_accounts` |
| GitHub | Public email and name used in commits | Open a commit the person wrote in their own repository and add `.patch` to its address |
| GitHub | Signing keys that may appear elsewhere | `github.com/HANDLE.keys` and `github.com/HANDLE.gpg` |
| GitHub | Same account after a rename | `api.github.com/user/ID` with the numeric id |
| Bluesky | Every earlier handle, with dates | `plc.directory/DID/log/audit`, using the DID from the profile |
| Bluesky | Accounts whose handle is a domain | `probe.py` only tries `HANDLE.bsky.social`. Try the person's domain too |
| Mastodon | Accounts on any server, including the person's own domain; `probe.py` covers mastodon.social only | `SERVER/.well-known/webfinger?resource=acct:HANDLE@SERVER` |
| Keybase | Accounts the person proved cryptographically | The `proofs` field from `probe.py` |
| Hacker News | Comments, often with work history | `hn.algolia.com/api/v1/search_by_date?tags=comment,author_HANDLE` |
| npm, PyPI | Maintainer email | The package's JSON: `registry.npmjs.org/PACKAGE`, `pypi.org/pypi/PACKAGE/json`. PyPI user pages block scripts |
| Any profile | What it said before | `web.archive.org/web/*/PROFILE-ADDRESS*` |

An address that ends in `users.noreply.github.com` is GitHub's own mask. Report it as "no email exposed". Commit emails are typed by the author and can be false.

## What are they doing lately?

These give recent activity with dates, without a login:

| Where | Address |
|---|---|
| GitHub | `api.github.com/users/HANDLE/repos?sort=pushed` |
| Bluesky | `public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor=HANDLE` |
| Mastodon | `SERVER/@HANDLE.rss` |
| Hacker News | `hn.algolia.com/api/v1/search_by_date?tags=author_HANDLE` |
| YouTube | `www.youtube.com/feeds/videos.xml?channel_id=ID`. The ID starts with `UC` and is in the source of the channel page |
| A blog | Its feed, usually at `/feed`, `/rss` or `/index.xml` |

A YouTube page doesn't show its links to scripts. If a confirmed blog embeds a video, `www.youtube.com/oembed?url=VIDEO-ADDRESS&format=json` names the channel that published it.

## Dates hidden in IDs

Post and account IDs on several platforms contain the creation time, which exposes a claimed date as false.

- X posts, since late 2010: `(id >> 22) + 1288834974657` gives milliseconds since 1970.
- Discord users, servers and messages: `(id >> 22) + 1420070400000`, also milliseconds.
- TikTok videos: `id >> 32` gives seconds.

## Variations

Try variations after the exact handle, and only when you have a reason: the person's real name, a birth year they published, or a pattern seen on two confirmed accounts. A variation that exists is a `candidate`, however well it fits.

## Where scripts don't reach

X profiles can be read through a public mirror: `api.vxtwitter.com/HANDLE` returns the name, biography and creation date, and an error for a handle that doesn't exist. When tested on 21 December 2026, `api.fxtwitter.com/HANDLE` said "User not found" for every profile, real ones included. Try a well-known handle first, because these mirrors change without notice.

Instagram, X, Facebook, LinkedIn, Reddit and TikTok often block scripts or show a login wall. A search result with the right address shows that the page was indexed at some point. Ask the user to open the ones that matter, logged out.

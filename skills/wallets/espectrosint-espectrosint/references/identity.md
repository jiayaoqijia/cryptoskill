# Are these two accounts the same person?

One measured case shows the problem. A six-letter handle, a first name plus an initial, exists on 19 of the 23 sites that `probe.py username` checks, and those profiles carry at least five different people's names. A tool that lists hits would hand you 19 accounts for one person.

## What counts as evidence

**Strong.** One is enough for `confirmed`:

- The person's own site, or an account already `confirmed`, links to the new account.
- Two accounts link to each other.
- The platform made the link through a sign-in, as Lobsters and dev.to do with GitHub.
- A cryptographic proof: Keybase proofs, a verified link on Mastodon, a Bluesky handle that is the person's own domain.
- The same email, phone, PGP key, SSH key or wallet published on both. A Gravatar image address carries a hash of the account's email, so it counts when it equals the SHA-256 (or MD5, on older ones) of an address the person publishes.
- The person's own documentation, package or repository tells readers to use that account, such as `docker pull HANDLE/project`.

**Medium.** Two of these, independent of each other, make `confirmed`. One makes `probable`:

- The same photo of the person, after a reverse search shows it isn't a stock or stolen picture.
- The same name and the same employer, school or city, on a name that isn't common.
- An unusual biography line repeated word for word.
- Posts on both about the same private event on the same day.

**Weak.** Any number of these still makes a `candidate`:

- The same handle, or the same handle with digits added.
- The same common name, the same country, the same broad interest.
- Similar writing style or posting hours.

A one-way link is weaker than it looks. Anyone can put a famous person's site in their biography, so an unproven account linking to a famous site only proves what that account claims. The link has to come from the side you already trust. If an unproven account links to the person's site and its content fits them, grade it `probable`. Years of first-person posts about the person's own projects, which others answered as theirs, raise that to `confirmed`: say that the account is self-asserted.

If the linked account sits behind a login wall, the link still counts. Say that you didn't open the account.

## Evidence against

Look for it on purpose, because a search for support always finds some. Any of these moves the pair to `rejected` unless you can explain it:

- Different real names on the two profiles.
- Lives, languages or time zones that don't fit together.
- One account active before the other person could have used it.
- The person states somewhere that an account isn't theirs.

## Before you write "only the name matches"

That sentence is about the whole page, and a page's text is one part of it. In a test, one reply said it of four profiles that also carried the person's usual photo, the hash of their email or a link to their X account. `python3 scripts/probe.py links PROFILE` prints what the text leaves out:

- **Picture.** Save it and the one from a `confirmed` profile, and look at both. The same picture is medium evidence. You are comparing two files: never decide that two different pictures show the same face. A logo or a default avatar says nothing.
- **Email hash.** Compare it with the hash on a `confirmed` profile, or with the MD5 and SHA-256 of an address the person publishes. Equal hashes mean the same email, which is strong evidence.
- **Names and accounts in the page's data.** A site can keep the owner's full name there and show only the handle. But the data can also hold names and accounts of the site or of someone else the page mentions. Read the data around the address. A connection to a `confirmed` account counts like any other one-way link: `probable`.

The script doesn't see everything, so an empty list proves nothing. The same care applies to "their site doesn't link to it": name the pages you read, or run `site:` searches first.

## How distinctive is the handle?

A short handle, a first name or a dictionary word belongs to many people, and a match tells you almost nothing. A long invented string narrows the field but proves nothing on its own: handles get abandoned and picked up by others, and impersonators choose the exact handle of the person they copy.

Check dates when the handle matters to the conclusion. An account created last month under a ten-year-old handle deserves a second look.

## Writing it down

Give the reason with the link: "Mastodon `@x@site` is `confirmed`: the profile has a verified link to x.example, and x.example links back." If you can't finish that sentence, the grade is `candidate`.

When a search turns up namesakes, list them as `rejected` with the name on the profile. It saves the reader from finding them later and doubting the whole report.

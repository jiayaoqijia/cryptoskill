# Email address

## Order of work

1. `python3 scripts/probe.py email ADDRESS`: Gravatar profile, GitHub commits, OpenPGP key, public breach names.
2. `python3 scripts/probe.py domain DOMAIN` on the part after `@`, unless it is a mail provider such as gmail.com.
3. `python3 scripts/dork.py email ADDRESS`, then run the searches.
4. The part before `@` is often a handle. If it is distinctive, run [username.md](username.md) on it and treat the results as `candidate`.

## What each answer proves

| Answer | Proves | Doesn't prove |
|---|---|---|
| Gravatar profile | Someone who controls the mailbox made it | That the name on it is real |
| OpenPGP key at keys.openpgp.org | The owner confirmed the address by email | Who the owner is |
| Commits with the address | Somebody typed it into Git | That the owner wrote them. Prefer commits tied to a GitHub account |
| A breach lists it | The address was entered on that site before that date | That its owner did it, unless the site confirms addresses |
| Nothing anywhere | Nothing. Most private addresses leave no public trace | That it is fake or new |

An old address with years of traces is reassuring. The lack of traces is neutral on its own; say so when someone asks whether a buyer or a date is real.

Report breach names and years only when they help answer the question. Never look for the leaked password.

## The domain part

- **Business address:** does the domain belong to the company named? Compare it letter by letter with the official site. `rn` for `m`, an added hyphen, or `-support` at the end are the usual tricks.
- **Registration date:** a domain registered last month that claims a ten-year-old company is the strongest scam sign available here. `probe.py domain` gives the date.
- **No MX record:** the domain probably can't receive replies.
- **MX provider:** shows who hosts the mail, such as Google or Microsoft. It doesn't show that this mailbox exists.

Don't test mailboxes by connecting to the mail server. Many domains accept every address, so the answer is unreliable, and large providers block it.

## Variations

Gmail ignores dots and anything after `+`: `j.doe+shop@gmail.com` and `jdoe@gmail.com` reach the same person. Other providers don't all do this. Search the plain form as well.

If you infer an address from a company's pattern (`first.last@`), label it as a guess, and don't put it in the findings unless a page prints it.

## Headers of a message the user received

Ask for the full source of the message, not a forward. Read the `Received` lines from bottom to top, and trust only the ones added by the user's own provider; the sender can write the rest. Then check `Authentication-Results`: `spf`, `dkim` and `dmarc` passing means the domain sent it. A scammer's own domain passes too. When the message claims to come from an organisation, look up its policy at `dns.google/resolve?name=_dmarc.DOMAIN&type=TXT`: with `p=reject`, a message from that exact domain that shows `dmarc=fail`, or no result, deserves no trust. A pass points to the organisation's mail system, though the account may have been taken over. Compare `From` with `Reply-To`: a different address in `Reply-To` is a common sign of fraud.

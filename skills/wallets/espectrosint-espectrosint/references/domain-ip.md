# Domain or IP address

Everything here is passive: you read what others already recorded. Don't scan ports, guess directories or try logins on systems the user doesn't own.

## Order of work for a domain

1. `python3 scripts/probe.py domain DOMAIN`: registration dates, certificates, first archived copy, mail provider, TXT records, past scans.
2. `python3 scripts/dork.py domain DOMAIN`, then run the searches: who mentions it, staff emails, team pages, hosted documents.
3. Read the site's own words: imprint, terms, privacy policy, contact page. They often name the legal entity. Then open [company.md](company.md).
4. If the site refuses scripts, read the copy at `web.archive.org/web/2/ADDRESS` (the latest one). Cite the archived address and its date; the fact is `confirmed` as of that date. Space the requests out, because the archive refuses bursts.
5. Look at archived copies, especially the earliest and the last one before a change of design. Owners remove names; the archive keeps them.

## What each record means

| Record | Read it as |
|---|---|
| RDAP creation date | Start of the current registration. The domain may have had earlier owners |
| Owner "redacted" | Normal since 2018. Not a sign of fraud |
| Registrar (in the full record at `rdap.org/domain/DOMAIN`) and name servers | Shared by millions of domains. Never a link between two sites on their own |
| Certificates | Host names the owner once requested. Some no longer exist |
| TXT records | Services in use: `google-site-verification`, `MS=`, and mail senders in SPF |
| `security.txt`, `ads.txt` | Contacts, and advertising account numbers |

`probe.py` shows one certificate as a sample. For the full list open `crt.sh/?q=DOMAIN`, which fails often; retry once, later.

## Does this site belong to that organisation?

`confirmed` needs a source outside the site: a registry, regulator, tax or founding record that names the domain, an industry's own list of members or licensees, or the organisation's filing with an authority. If the site and the organisation only vouch for each other from the same pages, grade it `probable` and say which outside record would settle it. A clone can copy every word of the original, registration number included.

## Linking two sites to one owner

Strong: the same advertising or analytics account number in both pages' source (`pub-` with 16 digits, `UA-`, `G-`, `GTM-`), the same legal entity in the terms, or one certificate that lists both names and isn't from a shared host. Search the account number in quotes to find more sites.

An `ads.txt` line marked `RESELLER` belongs to an intermediary and links nothing. An agency that built both sites can also explain a shared tag.

Weak: the same IP address, host, registrar, template or WordPress theme. An IP behind Cloudflare or another delivery network belongs to the network.

## IP address

`python3 scripts/probe.py ip ADDRESS` gives open ports and host names seen by Shodan, plus the network that announces it.

- `rdap.org/ip/ADDRESS` names the organisation that holds the block.
- `stat.ripe.net/data/abuse-contact-finder/data.json?resource=ADDRESS` gives the abuse contact, which is where a victim should write.
- `check.torproject.org/torbulkexitlist` lists Tor exits. A hit means the operator of that address isn't the user behind it.
- `api.hackertarget.com/reverseiplookup/?q=ADDRESS` lists sites on the address, with a small daily quota.

Home connections change address and many share one address among customers. Without the exact time and the provider's logs, an IP doesn't identify a person, and only a court or the police can ask for those logs. City-level location is a guess.

Known vulnerabilities in the Shodan data are inferred from version numbers. Write "reported by Shodan, not tested".

## Is this site a scam?

Registration date against the age it claims, legal entity that exists in a registry, contact details that belong to it, text or photos copied from another site (search a distinctive sentence in quotes), and complaints with details. A padlock and a valid certificate mean nothing; they are free.

# Which searches pay

Every row was run on five public targets. "Confirmed on" counts the targets with at least one page that prints them. The last column covers only pages a script could open, PDFs included.

| Search | Confirmed on | Pages that print it | Use it for |
|---|---|---|---|
| `username.web` | 5 of 5 | 32 of 34 | first look at any handle |
| `username.at` | 5 of 5 | 34 of 35 | who tags or quotes the handle |
| `username.writing` | 5 of 5 | 36 of 42 | posts and comments, often with biographical detail |
| `username.social` | 3 of 5 | 9 of 24 | profiles a script can't open; 26 more matched by address only |
| `email.web` | 5 of 5 | 33 of 42 | contact pages, mailing lists |
| `email.docs` | 5 of 5 | 28 of 33 | papers, press kits, minutes |
| `phone.national` | 5 of 5 | 35 of 42 | best single form for a phone |
| `phone.international` | 4 of 5 | 29 of 39 | directories, press releases |
| `phone.e164` | 5 of 5 | 21 of 35 | profiles and machine-written pages |
| `phone.docs` | 3 of 5 | 19 of 22 | forms, brochures, tenders |
| `name.web` | 5 of 5 | 36 of 36 | how many people share the name |
| `name.talks` | 5 of 5 | 39 of 42 | biographies in the person's own words |
| `name.docs` | 5 of 5 | 28 of 33 | CVs, papers, filings |
| `name.social` | 4 of 5 | 22 of 26 | profiles; expect namesakes |
| `name.courts` | 3 of 5 | 6 of 8 | 38 of 46 results were blocked to scripts |
| `name.registry` | 2 of 5 | 5 of 20 | company directors: 4 of 5 when the target runs one |
| `company.web` | 5 of 5 | 23 of 26 | press, partners, complaints |
| `company.docs` | 5 of 5 | 39 of 39 | contracts, annual reports, tenders |
| `company.people` | 5 of 5 | 32 of 33 | founders; use the trading name |
| `company.registry` | 4 of 5 | 18 of 21 | officers and filings; use the legal name |
| `company.courts` | 1 of 5 | 1 of 5 | firms already known to litigate; open results in a browser |
| `domain.mentions` | 5 of 5 | 29 of 44 | who cites the site |
| `domain.emails` | 5 of 5 | 33 of 41 | staff addresses |
| `domain.pages` | 5 of 5 | all on the site | team and contact pages |
| `domain.docs` | 4 of 5 | all on the site | documents it hosts |
| `address.web` | 5 of 5 | 15 of 18 | wallets in reports and posts (tested on wallets only, not on IPs) |

Two searches failed and were removed: email addresses inside code sites (2 of 5) and review sites (no page a script could open).

## Typing searches into Google yourself

- Run one phone format per search. A long `OR` chain of formats can return nothing where a single format finds pages.
- Write `inurl:handle` without quotes; the quoted version tends to return nothing.
- When a quoted phrase has no match inside `site:`, Google may show the site's homepage instead of an empty page. Check for the phrase.
- Skip queries that hunt for passwords, exposed keys or open admin panels. They are outside this skill's scope.

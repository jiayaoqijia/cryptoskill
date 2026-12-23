# Person's name

A name on its own identifies nobody. The first job is to find out how many people share it, and the second is to pick the right one.

## Order of work

1. Collect at least one anchor from the user: city, employer, profession, school, approximate age, a photo's source, a handle. If there is none, ask.
2. `python3 scripts/probe.py name "FULL NAME"` checks Wikidata, OpenAlex and the global company-identifier index. These are name matches only.
3. `python3 scripts/dork.py name "FULL NAME" --with "ANCHOR"`, then run the searches. Run `name.web` once without the anchor to see how crowded the name is.
4. Build a short table of candidates before going deeper: name, anchor that fits, anchor that conflicts, link. Continue only with the ones that fit.
5. Every handle, email or site you confirm goes to its own reference.

## Name forms

Search the forms the person would use: with and without the middle name, initials, a maiden or married name, a nickname, and the original script (`Одри Тан` as well as `Audrey Tang`). In Spanish-speaking countries people carry two family names and often use the first. In Portuguese-speaking countries they often use the last. In Chinese, Japanese, Korean and Hungarian the family name comes first.

## Sources by kind of person

| Kind | Where |
|---|---|
| Researcher | OpenAlex, [ORCID](https://orcid.org), Google Scholar. ORCID is filled in by the researcher |
| Company director | The registry of the country, in [company.md](company.md) |
| Speaker, author, artist | `name.talks`. Event biographies are usually written by the person |
| Developer | `name.web` with `github`, then [username.md](username.md) |
| Licensed professional | The licensing board's public search: doctors, lawyers, engineers, teachers, brokers |
| Public official | Official gazettes, asset declarations, parliamentary sites |
| Party to a lawsuit | [CourtListener](https://www.courtlistener.com) for US federal courts, or the country's court site. Open it in a browser |
| Sanctioned or politically exposed | [OpenSanctions](https://www.opensanctions.org/search/) |

## Namesakes in serious records

Never attach a lawsuit, a criminal record, a sanction or a debt to someone on a name match. You need a second identifier printed in the record itself: birth date, address, employer, document number. Without it, write that a record exists for that name and you couldn't link it to the target. OpenSanctions shows similar names as well as exact ones, so read the birth date and country.

UK company records print the month and year of birth of each director. That is often enough to separate two people.

## Checking what someone claims

If they wrote to the user, the message is evidence too: see the headers section of [email.md](email.md). To make "no trace" mean something, search each source for a known person of the same kind, such as another researcher at that university, and say that you did.

Profiles age at different speeds. When two of them name different jobs, take the one with the newest date on it, say what the other one says, and call the current job self-declared unless the employer names the person.

Take one claim at a time and go to whoever would hold the record: the university for the degree, the registry for the company, the board for the licence, the publisher for the book. The person's LinkedIn is the claim. Look for the claim changing over time in archived copies.

People-search sites are useful for hints only. They merge namesakes and copy each other. Never cite one as the only source.

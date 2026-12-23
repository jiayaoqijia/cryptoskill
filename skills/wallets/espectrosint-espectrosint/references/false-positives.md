# How sources mislead

Each pattern here was measured on live sources. In a test of 26 public endpoints, 10 returned HTTP 200 for a name that doesn't exist, and 6 were blocked or failed. Reading only the status code would have produced 10 false accounts and 6 false absences.

## "Found" that isn't

| What you see | What happened | What to do |
|---|---|---|
| HTTP 200 for any name | The site serves its app shell or a "user not found" page with status 200 | Ask for an invented name. Compare the two pages |
| The page title has the handle in it | The site copies the address into the title | Look for something the address doesn't contain: a join date, a post, a photo |
| 200 at a different address | A redirect to the home page, a search page or a login form | Compare the final address with the one you asked for |
| `login`, `about`, `explore` exist as users | The handle collides with one of the site's own pages | Check that the page describes an account |
| The API returns a different name | It fell back to a search or read digits as a numeric ID | Compare the name returned with the name asked, ignoring case |
| A "display name" equal to the handle | The site fills in empty names | Don't record it as a real name |
| Empty profile, no posts, default photo | Reserved, squatted or bulk-registered | Record as an account that exists, with no known owner |
| An archive link with the year you asked for | `web.archive.org/web/2018/...` opens the nearest copy, which can be years away | Give the date in the address where you end up |
| A profile page for a deleted user | Status 200 with "profile does not exist" in the body | Read the page |

## "Not found" that isn't

| What you see | What happened | What to do |
|---|---|---|
| 403, 429, a CAPTCHA, "checking your browser" | You were blocked | `unverified`. Try a browser, later, once |
| 404 for a name you know exists | The site hides pages from scripts, or its address format changed | Test with a well-known account before believing any 404 |
| 404 in lowercase, found in the original case | A case-sensitive API | Use the exact spelling, then the site's own search |
| 403 with "rate limit exceeded" in the body | A quota, not a refusal | Wait. Don't repeat in a loop |
| An empty list | The query was malformed, or the quota ran out quietly | Run the same query for a target that must have results |
| 200 with an empty page | The content loads with JavaScript | Open it in a browser |

## Web search

- Search engines drop your quotation marks without telling you. [dorks.md](dorks.md) has the test and the fix.
- The paragraph a search tool writes under its links is a model's summary. It can join two people who share a name. Cite the page.
- Result snippets can be older than the page.

## Records that look authoritative

- **Commit authors.** Git accepts any name and email its user types. A commit signed with an address shows that someone typed it.
- **Breach listings.** An address in a breach shows that somebody entered it on that site. Many sites never confirmed it.
- **WHOIS dates.** The creation date belongs to the current registration. The domain may have had earlier owners.
- **IP location.** It points to where the provider registered the block, sometimes in another city or country. It is never a person's address.
- **People-search sites.** They merge records of different people with the same name and resell each other's mistakes.
- **Company registries.** Many accept what is filed without checking it.

## The quick test for any new source

1. Ask for a target that surely exists.
2. Ask for an invented one, in the format the site accepts.
3. If the answers differ, note what differs. That is your signal.
4. If they don't differ, or either one fails, the source can't answer today.

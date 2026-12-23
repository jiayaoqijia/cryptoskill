# Searches (dorks)

`scripts/dork.py` builds the searches and checks the pages they return.

```
python3 scripts/dork.py name "Ada Lovelace" --with "London" --exclude wikipedia.org
python3 scripts/dork.py check "+44 20 7887 8888" URL URL URL
```

## Your search tool may be ignoring the quotes

Claude's WebSearch drops quotes, `filetype:`, `site:` and `-word` when the call has no domain filter, and still returns a full page of links. Five published phone numbers were searched each way on 21 December 2026: without a filter, none of 54 readable pages printed the number; with `blocked_domains: ["pinterest.com"]`, 28 of 38 did.

The filter switches the operators on; which site it blocks hardly matters. Copy `blocked_domains` or `allowed_domains` from the script's output into every call that needs exact text, with `mode: standard`. An ordinary question, such as what a rule says, doesn't need it.

With any other search tool, `python3 scripts/dork.py calibrate` prints three queries and the answer each should get. If quotes don't hold, open the `google` link from `--json` in a browser, or ask the user to.

## Open the page before you believe it

A search result is a lead. The text a search tool writes under its links is a model's summary and can attach the target to the wrong page. `check` gives one of three answers:

- `confirmed`: the page prints the target, and the excerpt shows where. This doesn't prove who it belongs to.
- `not_seen`: the page opened and the target isn't in it. Drop the link.
- `unverified`: a block, a login wall, or a page that repeats whatever is in its address. Open it another way or report it as unverified. Never write "not found".

## Working rules

Search the open web first and restrict to sites second. Inside `allowed_domains` the engine fills the page with lookalikes when it runs out of matches: about half the readable pages didn't contain the target, against one in six on the open web. A search for one handle brought back similar handles belonging to strangers.

Exclude what you have already read. `--exclude` with the target's own site pushes that site out of the results and brings up what other people wrote.

For a phone, run all three written forms. The Louvre's number returned nothing in international form and the museum's own visitor page in the national one. `dork.py` keeps the spacing you type, so type it the way the country writes it.

For a common name, add a second identifier with `--with`: a city, an employer, a school. Without one, treat every result as a candidate.

If X takes over `username.social`, search `instagram.com` and `youtube.com` separately. Doing so turned up pages the combined search missed, some of them belonging to strangers with a similar handle.

One inaccessible site makes the whole call fail. `reddit.com` and `stackoverflow.com` refuse Claude's search, so an `allowed_domains` list containing either returns an error and no results. Search those by hand.

A search with no confirmed page means "nothing indexed that we could open". Report it that way.

Which search tends to pay, and how to type them into Google yourself: [dork-yields.md](dork-yields.md). Read it when the first searches come back thin.

---
name: sasan-world-libraries
description: "Sasan Skill. Find books, manuscripts, papers and archives in the world's great libraries: Library of Congress, Internet Archive, Open Library, HathiTrust, Gutenberg, Gallica, Europeana, WorldCat, British Library, OpenAlex and the National Library of Iran. Use for find a book, edition, manuscript or source."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# Sasan Skill: World Libraries Search

Reply in the user's language. Goal: find the right item, say where it is held, whether it can be read online legally, and give direct links.

## Hard rules
- Only legal sources. Never point to or fetch from shadow libraries (LibGen, Z-Library, Sci-Hub, Anna's Archive or mirrors), even if asked.
- Full text may be quoted or summarised freely only for public-domain works. For in-copyright books give metadata, short quotes within copyright limits, and links to the library, the publisher or a legal loan (Open Library / Internet Archive controlled lending, the user's own library).
- Never invent a call number, ISBN, shelfmark or holding. If not found, say so and say where you searched.

## 1. Pick the libraries for the question
| Need | Go to first |
|---|---|
| Any book, editions, ISBN | Open Library, WorldCat (holdings in 10,000+ libraries), Google Books |
| Public-domain full text | Project Gutenberg, Internet Archive, HathiTrust (full view), Wikisource, Gallica |
| US books, maps, photos, manuscripts, newspapers | Chronicling America, DPLA, Internet Archive. Library of Congress is **intermittent** — see the endpoint table below before relying on it |
| European heritage, art, manuscripts | Europeana, British Library, Deutsche Digitale Bibliothek. Gallica (BnF) returned **403 on every run** — Europeana indexes much BnF material |
| Old web pages, audio, video, software | Internet Archive (Wayback Machine, collections) |
| Scholarly papers and citations | OpenAlex, Crossref, Semantic Scholar, CORE, DOAJ, arXiv, PubMed |
| Persian books and manuscripts | National Library of Iran (nlai.ir, OPAC), Majlis Library digital library, Ganjoor for classical Persian poetry, Internet Archive and Gallica/British Library Persian manuscript collections |
| Natural history | Biodiversity Heritage Library |

Search several in parallel for important requests; one is not enough to say "it does not exist".

## 2. How to query (public endpoints)
No key needed unless noted. Fetch these URLs with your web-fetch tool; if the environment refuses a URL you built yourself, run a web search with `site:` (e.g. `site:archive.org shahnameh 1930`) and fetch the result links instead. Where a shell is available, `curl` works directly.
- Open Library: `https://openlibrary.org/search.json?q=TERMS&limit=20`; by ISBN `https://openlibrary.org/isbn/ISBN.json`; covers `https://covers.openlibrary.org/b/isbn/ISBN-M.jpg`.
- Internet Archive: `https://archive.org/advancedsearch.php?q=TERMS&fl[]=identifier&fl[]=title&fl[]=year&rows=50&output=json`; item `https://archive.org/metadata/IDENTIFIER`; reader `https://archive.org/details/IDENTIFIER`; Wayback `https://web.archive.org/web/*/URL`.
- Library of Congress: `https://www.loc.gov/search/?q=TERMS&fo=json` (also `/books/`, `/maps/`, `/photos/`, `/manuscripts/` with `fo=json`).
- HathiTrust: by ISBN/OCLC `https://catalog.hathitrust.org/api/volumes/brief/isbn/ISBN.json`; full-text search `https://babel.hathitrust.org/cgi/ls?q1=TERMS&anyall1=phrase`.
- Project Gutenberg: `https://www.gutenberg.org/ebooks/search/?query=TERMS` (or the Gutendex JSON API `https://gutendex.com/books?search=TERMS`).
- Gallica (BnF): SRU `https://gallica.bnf.fr/SRU?operation=searchRetrieve&version=1.2&query=gallica%20all%20%22TERMS%22`.
- Google Books: `https://www.googleapis.com/books/v1/volumes?q=TERMS` (snippets and preview links only).
- OpenAlex: `https://api.openalex.org/works?search=TERMS`; Crossref: `https://api.crossref.org/works?query=TERMS&rows=20`; arXiv: `http://export.arxiv.org/api/query?search_query=all:TERMS`.
- Need an API key from the user: Europeana (`api.europeana.eu`), DPLA (`api.dp.la`), WorldCat Search API (OCLC). Without a key, search their websites (search.worldcat.org, europeana.eu) via web search.
- National Library of Iran and Majlis Library: web catalogues only; search via web search (`site:nlai.ir`, `site:dlib.ical.ir`) and give the record link.

## 3. Search technique
- Search the title in the original language and in transliteration (e.g. شاهنامه / Shahnameh / Shāhnāmah / Šāhnāma); try author name variants and library romanisation (ALA-LC).
- Narrow with year, language, place, publisher, format (manuscript, map, audio). For editions, compare publisher, year, pages and translator.
- For a quote or idea, search full text (HathiTrust, Internet Archive, Google Books) with exact phrases.
- Verify each hit by opening its record page before reporting it.

## 4. Output
For each item: title (original + transliteration), author, year, edition/translator, holding library, identifier (ISBN, OCLC, call number, archive identifier), access status (full view / public domain / borrowable / snippet only / catalogue only), and a direct link. Group by "read online now" vs "catalogue only". End with where else to look and how to request it (interlibrary loan, the national library's reading room, purchase).

## Verified endpoints (re-derived on every run of `tools/libcheck.py`; the figures below are from 2026-11-29)
`tools/libcheck.py` calls every endpoint below and asserts the response contains the expected field. Re-run it before relying on this list; an endpoint documented without a successful call is a claim, not a fact.

**Stable — passed on every run of 2026-11-29 (11/15):** OpenAlex, Crossref, arXiv, Open Library, Internet Archive, HathiTrust Bib API, Wikidata SPARQL, Europeana, DOAJ, PubMed E-utilities, ClinicalTrials.gov v2.

**Intermittent — do not promise these; they changed verdict between runs on the same day:** Gutendex, Library of Congress, Semantic Scholar, Gallica.

**Why this section is written as variance rather than as a count.** It used to say "verified, 12/15" with a fixed membership list. Four runs on 2026-11-29 showed the total holding at 12/15 while the membership moved underneath it:

| Endpoint | What four runs on one day returned |
|---|---|
| Gutendex / Project Gutenberg | read timeout at 35.5 s, then 200 in 30.7 s, then 200 in 0.39 s, then 200 in 0.36 s |
| Library of Congress | 200 in 15.4 s, then 503, then 503 |
| Semantic Scholar | 429 Too Many Requests, unauthenticated throughout |
| Gallica (BnF) SRU | 403 Forbidden throughout |

So a single run cannot establish membership here, and the earlier table recorded one run as if it had. For the four above, use the alternative rather than the endpoint: Internet Archive or Open Library instead of Gutendex; Internet Archive instead of Library of Congress; OpenAlex and Crossref, which answered in under 0.7 s on every run, instead of Semantic Scholar; Europeana, which indexes much BnF material, instead of Gallica. Semantic Scholar needs an API key to be usable at all.

`tools/claimcheck.py` enforces this: it runs `libcheck.py`, compares the stable list above against what actually passed, and fails on any membership change — but it accepts a verdict change for an endpoint named in the intermittent list, because that list is the claim that it is unstable.
---
name: "deep-web-research"
description: "Research the deep web: databases, archives, catalogues and records that search engines don't index (court, patent, company, government, academic, Wayback), plus defensive dark-web OSINT such as checking whether your own data leaked. Use for hard-to-find sources."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# Deep Web Research

Reply in the user's language. The "deep web" is everything search engines don't index: content behind search forms, databases, archives and catalogues. Most of it is legal, public and extremely valuable. The "dark web" (Tor .onion sites) is a small separate part.

## Hard rules
- Claude has no Tor access and must not try to reach .onion sites, proxies or mirrors of them.
- Never search for, open, describe how to reach, or summarise illegal markets, stolen data dumps, child sexual abuse material, weapons, drugs, hacking-for-hire or extremist content. If a result leads there, drop it and say so in one line.
- Breach and exposure checks only for the user's own email, phone, domain or company, or with clear authorisation. Never compile a profile of a private individual, look up where someone lives, or use leaked personal data.
- Prefer primary sources; cite every finding with its link and date.

## Part A: the legal deep web (most requests)
Search engines see only the front door. Find the database that holds the answer, then query it.

| Need | Where |
|---|---|
| Books, manuscripts, library holdings | the sasan-world-libraries skill (WorldCat, Library of Congress, Internet Archive, HathiTrust, Gallica, National Library of Iran) |
| Scholarly papers, theses | OpenAlex, Crossref, Semantic Scholar, CORE, BASE (base-search.net), OATD and ProQuest for theses, arXiv, PubMed |
| Old or deleted web pages | Wayback Machine (`web.archive.org/web/*/URL`), archive.today, Common Crawl index |
| Patents and inventions | Google Patents, Espacenet (EPO), WIPO Patentscope, USPTO |
| Companies and ownership | OpenCorporates, national registers (UK Companies House, SEC EDGAR for US filings), GLEIF LEI lookup |
| Courts and law | CourtListener / RECAP (US), BAILII (UK), EUR-Lex (EU), national official gazettes |
| Government data and statistics | data.gov, data.europa.eu, World Bank, UN data, IMF, national statistics centres |
| News archives | Google News Archive, Chronicling America, national library newspaper archives |
| Datasets | Google Dataset Search, Kaggle, Zenodo, Figshare, Harvard Dataverse, Hugging Face datasets |
| Media and images | reverse image search (Google Lens, Bing, TinEye, Yandex) for verifying a photo's origin |
| Domains and infrastructure (your own or for security research) | WHOIS / RDAP, certificate transparency (crt.sh), DNS history services |

### Search technique
- Advanced operators: `site:`, `filetype:pdf|xlsx|csv`, `intitle:`, `inurl:`, exact phrases in quotes, `-exclude`, date ranges. Example: `site:gov.uk filetype:pdf "annual report" 2024`.
- Find the database first: search for "<topic> database", "<topic> registry", "<topic> archive", "<country> official gazette".
- Many databases have APIs; fetch their JSON endpoints when the environment allows, otherwise search them via `site:` and open the result pages.
- Search in the source's own language and script (for Iran: Persian terms, official sites such as the Official Gazette rrk.ir, the Statistical Centre amar.org.ir, Iranian Research Institute for Information Science and Technology irandoc.ac.ir for theses).
- Verify: cross-check each key fact in two independent sources; note the date and whether the source is primary.

## Part B: defensive dark-web OSINT (only via clearnet services)
Purpose: protect the user or their organisation, never access hidden services.
- **Has my data leaked?** Have I Been Pwned (haveibeenpwned.com) for emails and passwords (Pwned Passwords uses k-anonymity, so the password never leaves the device in full); Firefox Monitor; the user's password manager breach reports.
- **Is my company mentioned in leaks or ransomware listings?** Use commercial threat-intelligence services the user's organisation subscribes to, and public reporting by CERTs and security vendors; summarise their published reports rather than visiting leak sites.
- **Research about the dark web** (journalism, academia): rely on published research, court documents and security-vendor reports; Ahmia (ahmia.fi) is a clearnet index of onion services that filters abuse content, usable for statistics and research summaries only.
- If a leak is found: change affected passwords, enable 2FA, check for reused passwords, alert the bank if financial data is involved, and report to the national CERT if it is an organisation.

## Output
For each finding: what it is, source name, direct link, date, whether primary or secondary, and confidence. End with sources searched that returned nothing, so the user knows the coverage.

## Verified tooling
**Runnable:** `python3 tools/srcsearch.py "query"` queries OpenAlex, Crossref, PubMed, ClinicalTrials.gov, Open Library and Semantic Scholar in parallel. **7/7 properties verified against the live endpoints**: at least three independent families answered, unreachable sources are reported rather than hidden, every record carries an identifier or title, and a nonsense query returns nothing rather than inventing records. **An empty result from a reachable source means it found nothing for that phrasing, not that nothing exists.**

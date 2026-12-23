#!/usr/bin/env python3
"""Build searches for a target, then prove that the results mention it.

A search tool that ignores quotes still returns ten confident links. So every
search here comes with the filter that makes operators work, and every result
goes through "check", which opens the page and looks for the target itself.

Usage:
  dork.py username torvalds
  dork.py name "Ada Lovelace" --with "Analytical Engine" --exclude wikipedia.org
  dork.py phone "+44 20 7887 8888" --json
  dork.py check "+44 20 7887 8888" https://example.com/contact https://...
  dork.py calibrate

Standard library only. Python 3.9+.
"""
import argparse
import html
import http.client
import json
import re
import sys
import unicodedata
import urllib.parse

from probe import fetch, in_parallel, invent

# Claude's WebSearch obeys quotes, filetype: and site: only when the call carries
# a domain filter. Blocking one irrelevant site is enough to switch that on.
SWITCH = "pinterest.com"

SOCIAL = ["instagram.com", "tiktok.com", "facebook.com", "x.com", "youtube.com", "linkedin.com"]
WRITING = ["medium.com", "substack.com", "news.ycombinator.com", "dev.to"]
REGISTRY = ["opencorporates.com", "sec.gov", "company-information.service.gov.uk",
            "northdata.com", "pappers.fr", "cnpj.biz"]
COURTS = ["courtlistener.com", "law.justia.com", "bailii.org", "canlii.org", "jusbrasil.com.br"]

# id: (query, domains to search in, what it is for)
DORKS = {
    "username": {
        "web": ('"{t}"', None, "profiles, mentions and archives anywhere"),
        "at": ('"@{t}"', None, "posts and bios that tag the handle"),
        "social": ('"{t}"', SOCIAL, "social profiles a script cannot open"),
        "writing": ('"{t}"', WRITING, "posts and comments signed with the handle"),
    },
    "email": {
        "web": ('"{t}"', None, "any page that prints the address"),
        "docs": ('"{t}" filetype:pdf', None, "address inside a document"),
    },
    "phone": {
        "international": ('"{intl}"', None, "contact pages and directories"),
        "e164": ('"{e164}"', None, "machine-written pages and profiles"),
        "national": ('"{national}"', None, "local pages, which drop the country code"),
        "docs": ('"{national}" filetype:pdf', None, "number inside a document"),
    },
    "name": {
        "web": ('"{t}"', None, "who shares this name, before anything else"),
        "social": ('"{t}"', SOCIAL, "social profiles under the name"),
        "docs": ('"{t}" filetype:pdf', None, "CVs, minutes, papers, filings"),
        "registry": ('"{t}"', REGISTRY, "directorships and filings"),
        "courts": ('"{t}"', COURTS, "court decisions that print the name"),
        "talks": ('"{t}" (speaker OR interview OR podcast)', None, "biographies in their own words"),
    },
    "company": {
        "web": ('"{t}"', None, "what others say about it"),
        "registry": ('"{t}"', REGISTRY, "registration number, officers, filings"),
        "people": ('"{t}" (founder OR CEO)', ["linkedin.com"], "who runs it; use the trading name"),
        "docs": ('"{t}" filetype:pdf', None, "contracts, reports, tenders"),
        "courts": ('"{t}"', COURTS, "litigation"),
    },
    "domain": {
        "mentions": ('"{t}"', None, "other sites that cite the domain"),
        "emails": ('"@{t}"', None, "addresses at the domain"),
        "pages": ("about contact team", ["{t}"], "people and contacts on its own pages"),
        "docs": ("filetype:pdf", ["{t}"], "documents it hosts"),
    },
    "address": {
        "web": ('"{t}"', None, "posts, reports and lists that print the wallet or IP"),
    },
}

# ---------- phone numbers ----------

TWO_DIGIT_CODES = set("20 27 30 31 32 33 34 36 39 40 41 43 44 45 46 47 48 49 51 52 53 54 55 56 57 "
                      "58 60 61 62 63 64 65 66 81 82 84 86 90 91 92 93 94 95 98".split())
NO_TRUNK_ZERO = set("1 7 30 34 36 39 45 47 48 51 52 53 55 56 57 65 351 352 420".split())


def split_phone(text):
    """'+44 (0)20 7887 8888' -> ('44', ['20', '7887', '8888'])."""
    text = re.sub(r"\(0\)", " ", text.strip())
    if not text.startswith("+"):
        sys.exit("write the phone with its country code, for example +44 20 7887 8888")
    digits = re.sub(r"\D", "", text)
    size = 1 if digits[:1] in "17" else 2 if digits[:2] in TWO_DIGIT_CODES else 3
    code, rest = digits[:size], digits[size:]
    if not 6 <= len(rest) <= 13:
        sys.exit("that phone number is incomplete")
    groups = re.findall(r"\d+", text)
    if groups[0] == code and len(groups) > 2:
        return code, groups[1:]
    return code, [rest]


def phone_forms(text):
    code, groups = split_phone(text)
    joined = "".join(groups)
    if code == "1" and len(joined) == 10:
        groups = [joined[:3], joined[3:6], joined[6:]]
        national = "({}) {}-{}".format(*groups)
    elif code == "55" and len(joined) in (10, 11):
        groups = [joined[:2], joined[2:-4], joined[-4:]]
        national = "({}) {}-{}".format(*groups)
    else:
        national = ("" if code in NO_TRUNK_ZERO else "0") + " ".join(groups)
    return {"e164": "+" + code + joined, "intl": "+%s %s" % (code, " ".join(groups)),
            "national": national}


# ---------- building ----------

def build(kind, target, context="", exclude=()):
    """List of searches. Each one is ready for a tool with a domain filter."""
    values = {"t": target}
    if kind == "phone":
        values = phone_forms(target)
    out = []
    for name, (query, domains, gives) in DORKS[kind].items():
        query = query.format(**values)
        if context:
            query += ' "%s"' % context
        search = {"id": "%s.%s" % (kind, name), "query": query, "gives": gives}
        if domains:
            search["allowed_domains"] = [d.format(**values) for d in domains]
            sites = " OR ".join("site:" + d for d in search["allowed_domains"])
            typed = "%s (%s)" % (query, sites) if len(domains) > 1 else "%s %s" % (query, sites)
        else:
            blocked = list(exclude) + ([target] if kind == "domain" else [])
            search["blocked_domains"] = blocked or [SWITCH]
            typed = " ".join([query] + ["-site:" + d for d in blocked])
        search["google"] = "https://www.google.com/search?" + urllib.parse.urlencode({"q": typed})
        out.append(search)
    return out


# ---------- checking ----------

def plain(text):
    text = unicodedata.normalize("NFKD", html.unescape(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text)


def pattern(target):
    """Regex that finds the target written any usual way, and nothing longer."""
    if target.strip().startswith("+") and not re.search(r"[A-Za-z]", target):
        code, groups = split_phone(target)
        gap = r"[\s().\-/\u2010-\u2015]*"
        number = gap.join("".join(groups))
        return re.compile(r"(?<![\d.])(?<!\d[ \-])(?:(?:\+|00)?%s%s)?(?:\(?0\)?%s)?%s(?!\d)"
                          % (code, gap, gap, number))
    words = [re.escape(w) for w in plain(target).split()]
    return re.compile(r"(?<![\w@.-])@?" + r"[\s_-]+".join(words) + r"(?![\w@-])", re.I)


def look(target, url):
    """Open one page and report whether it prints the target."""
    out = {"url": url, "verdict": "unverified", "reason": ""}
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        return dict(out, reason="not a web address")

    def get(address):
        try:
            return fetch({"url": urllib.parse.quote(address, safe="%/:=&?~#+!$,;'@()*[]")}, "")
        except http.client.HTTPException as e:
            return None, type(e).__name__

    status, body = get(url)
    if status != 200:
        return dict(out, reason="HTTP %d" % status if status else body)
    if body.startswith("%PDF"):
        return dict(out, reason="PDF: open it with a PDF reader")
    wanted = pattern(target)
    visible = plain(re.sub(r"(?s)<(script|style)\b.*?</\1>|<[^>]+>", " ", body))
    hit = wanted.search(visible)
    text = visible if hit else plain(body)
    hit = hit or wanted.search(text)
    if not hit:
        if wanted.search(re.sub(r"[/?=&#]", " ", urllib.parse.unquote(url))):
            return dict(out, reason="only the address names it: open the page in a browser")
        return dict(out, verdict="not_seen", reason="page opened, target not in it")

    # A page that repeats whatever is in its address proves nothing.
    typed = next((t for t in (target, urllib.parse.quote(target), re.sub(r"\D", "", target) or target)
                  if t in url), None)
    if typed:
        fake = "7" * len(typed) if typed.isdigit() else invent("username")
        status, echo = get(url.replace(typed, fake))
        if status == 200 and echo.count(fake) >= len(wanted.findall(plain(body))):
            return dict(out, reason="page repeats any target placed in its address")
    if "@" in target and re.match(r"\s?[:;|]\s?\S", text[hit.end():]):
        return dict(out, verdict="confirmed", excerpt="[withheld: this looks like a list of leaked passwords]")
    start = max(0, hit.start() - 70)
    return dict(out, verdict="confirmed", excerpt=text[start:hit.end() + 70].strip())


# ---------- commands ----------

def calibrate():
    fake = invent("username")
    return [
        {"query": '"%s"' % fake, "expect": "nothing: any result means quotes are ignored"},
        {"query": '"%s"' % fake, "blocked_domains": [SWITCH],
         "expect": "nothing, or a few pages that do not contain it"},
        {"query": '"annual report" filetype:pdf', "blocked_domains": [SWITCH],
         "expect": "PDF links only: anything else means operators are ignored"},
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("kind", choices=[*DORKS, "check", "calibrate"])
    parser.add_argument("target", nargs="?")
    parser.add_argument("urls", nargs="*", help="pages to open, for check")
    parser.add_argument("--with", dest="context", default="", help="second identifier: city, employer")
    parser.add_argument("--exclude", default="", help="comma-separated sites you already read")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.kind == "calibrate":
        print(json.dumps(calibrate(), ensure_ascii=False, indent=2))
        return 0
    if not args.target:
        parser.error("a target is required")
    if args.kind == "check":
        results = in_parallel(lambda u: look(args.target, u), args.urls)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
            return 0
        for r in sorted(results, key=lambda r: r["verdict"]):
            print("%-11s %s\n%s%s" % (r["verdict"], r["url"], " " * 12, r.get("excerpt") or r["reason"]))
        return 0

    target = args.target.strip()
    if args.kind == "username":
        target = target.lstrip("@")
    searches = build(args.kind, target, args.context, [d for d in args.exclude.split(",") if d])
    if args.json:
        print(json.dumps(searches, ensure_ascii=False, indent=2))
        return 0
    for s in searches:
        where = "allowed_domains: " + ", ".join(s["allowed_domains"]) if "allowed_domains" in s else \
            "blocked_domains: " + ", ".join(s["blocked_domains"])
        print("%-20s %s\n%s%s\n%s%s" % (s["id"], s["query"], " " * 21, where, " " * 21, s["gives"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

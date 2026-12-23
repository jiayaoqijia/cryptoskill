#!/usr/bin/env python3
"""Check a selector against keyless public sources, and prove each answer.

A source is only believed when it can also say the opposite:
  * "found" is kept if the same source says "not found" for an invented target;
  * "not found" is kept if the same source says "found" for a known target.
Anything else (block, rate limit, timeout, odd page) is "unverified", never
"not found".

Usage:
  probe.py username torvalds
  probe.py email someone@example.com --json
  probe.py domain example.com --only rdap,wayback
  probe.py sweep torvalds --name "Linus Torvalds"    (hundreds more sites, from WhatsMyName)
  probe.py links https://example.com/about     (where a page points)
  probe.py text URL URL            (what the pages say)
  probe.py text URL --find "director|appointed"    (only the lines that match, with their neighbours)
  probe.py list
  probe.py selftest [--only github,gitlab]

Standard library only. Python 3.9+.
"""
import argparse
import concurrent.futures
import hashlib
import html
import json
import os
import random
import re
import shutil
import string
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "sources.json")
USER_AGENT = "Mozilla/5.0 (compatible; source-probe/0.1)"
WHATSMYNAME = "https://raw.githubusercontent.com/WebBreacher/WhatsMyName/main/wmn-data.json"
TIMEOUT = 12
MAX_BYTES = 2_000_000
MAX_PDF = 20_000_000
FIELD_CHARS = 300

VALID = {
    "username": r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,62}[A-Za-z0-9_-])?|_[A-Za-z0-9._-]{1,62}",
    "email": r"[^@\s/]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
    "domain": r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
    "ip": r"\d{1,3}(?:\.\d{1,3}){3}|[0-9A-Fa-f:]*:[0-9A-Fa-f:]+",
    "name": r"[^\x00-\x1f]{2,120}",
    "btc": r"[13][1-9A-HJ-NP-Za-km-z]{25,34}|bc1[a-z0-9]{25,87}",
    "eth": r"0x[0-9A-Fa-f]{40}",
}


# ---------- invented targets ----------

def _letters(n):
    return "".join(random.choice(string.ascii_lowercase) for _ in range(n))


def _btc_address():
    raw = b"\x00" + os.urandom(20)
    raw += hashlib.sha256(hashlib.sha256(raw).digest()).digest()[:4]
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n, out = int.from_bytes(raw, "big"), ""
    while n:
        n, r = divmod(n, 58)
        out = alphabet[r] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\x00"))) + out


def invent(kind, like=""):
    """A target of the same shape that should not exist anywhere."""
    if kind == "username":
        return "zq" + _letters(10) + str(random.randint(10, 99))
    if kind == "email":  # same domain, so catch-all behaviour shows up
        return "zq" + _letters(12) + "@" + (like.partition("@")[2] or "gmail.com")
    if kind == "domain":  # same TLD, so the same registry answers
        return "zq" + _letters(14) + "." + (like.rpartition(".")[2] or "com")
    if kind == "ip":  # TEST-NET-1, never routed
        return "192.0.2." + str(random.randint(1, 254))
    if kind == "name":
        return "Zq" + _letters(8) + " Xv" + _letters(9)
    if kind == "btc":
        return _btc_address()
    if kind == "eth":
        return "0x" + os.urandom(20).hex()
    raise ValueError(kind)


# ---------- fetching and rules ----------

class Redirects(urllib.request.HTTPRedirectHandler):
    http_error_308 = urllib.request.HTTPRedirectHandler.http_error_302  # Python < 3.11

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if code == 308:
            code = 307
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(Redirects)


def pdf_text(data):
    """Text of a PDF through pdftotext or pypdf, whichever is installed. Without either, the raw file."""
    if shutil.which("pdftotext"):
        done = subprocess.run(["pdftotext", "-layout", "-", "-"], input=data, capture_output=True, timeout=60)
        text = done.stdout.decode("utf-8", "replace")
    else:
        try:
            import io
            import pypdf
            text = "\n".join(page.extract_text() or "" for page in pypdf.PdfReader(io.BytesIO(data)).pages)
        except Exception:  # not installed, encrypted or damaged
            text = ""
    return html.escape(text, quote=False).replace("\n", "<br>") if text.strip() else "%PDF"


def fetch(source, target):
    """Return (status, text). Status is None on a network failure."""
    for char in source.get("drop", ""):  # characters the source's query syntax would misread
        target = target.replace(char, "")
    values = {
        "{target}": urllib.parse.quote(target, safe=""),
        "{sha256}": hashlib.sha256(target.strip().lower().encode()).hexdigest(),
    }
    url = source["url"]
    for key, value in values.items():
        url = url.replace(key, value)
    headers = {"User-Agent": USER_AGENT, **source.get("headers", {})}
    body = None
    if "post" in source:
        body = json.dumps(source["post"]).replace('"{target}"', json.dumps(target)).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers)
    for retry in (True, False):
        try:
            with OPENER.open(request, timeout=source.get("timeout", TIMEOUT)) as r:
                data = r.read(MAX_BYTES)
                if data.startswith(b"%PDF"):
                    return r.status, pdf_text(data + r.read(MAX_PDF))
                return r.status, data.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if retry and source.get("retry", True) and e.code in (429, 502, 503):
                wait = e.headers.get("Retry-After", "")
                wait = int(wait) if wait.isdigit() else 3
                if wait <= 10:
                    time.sleep(wait)
                    continue
            return e.code, e.read(MAX_BYTES).decode("utf-8", "replace")
        except (OSError, ValueError) as e:
            reason = getattr(e, "reason", e)
            return None, "timeout" if "timed out" in str(reason) else type(e).__name__


def dig(data, path):
    """Walk 'a.0.b' through dicts and lists. None when a step is missing.
    'a.*.b' collects b from every item, without repeats."""
    head, star, rest = path.partition("*")
    if star:
        found = []
        for item in dig(data, head) or []:
            value = dig(item, rest)
            found += value if isinstance(value, list) else [value]
        return sorted({str(v) for v in found if v})
    for step in [s for s in path.split(".") if s]:
        if isinstance(data, list) and step.isdigit() and int(step) < len(data):
            data = data[int(step)]
        elif isinstance(data, dict):
            data = data.get(step)
        else:
            return None
    return data


def matches(rule, status, text, data, target):
    """True when every condition in the rule holds."""
    for key, want in rule.items():
        if key == "status":
            ok = status == want
        elif key == "has":
            ok = data is not None and dig(data, want) not in (None, "", [], {}, 0)
        elif key == "empty":
            ok = data is not _NOT_JSON and dig(data, want) in (None, "", [], {}, 0)
        elif key == "is":
            ok = str(dig(data, want)).casefold() == target.casefold()
        elif key == "text":
            ok = re.search(want.replace("{target}", re.escape(target)), text, re.I) is not None
        else:
            raise ValueError("unknown rule: " + key)
        if not ok:
            return False
    return True


_NOT_JSON = object()


def judge(source, target, status, text):
    """Return (verdict, reason, data)."""
    try:
        data = json.loads(text)
    except ValueError:
        data = _NOT_JSON
    if status is not None:
        if matches(source["exists"], status, text, data, target):
            return "found", "", data
        if matches(source["absent"], status, text, data, target):
            return "not_found", "", data
    if status is None:
        reason = text
    elif status == 429:
        reason = "rate limited"
    elif status in (401, 403):
        reason = "blocked (HTTP %d)" % status
    else:
        reason = "unexpected response (HTTP %d)" % status
    return "unverified", reason, data


def ask(source, target):
    status, text = fetch(source, target)
    verdict, reason, data = judge(source, target, status, text)
    return verdict, reason, data, text


def extract(source, data, text):
    out = {}
    for label, path in source.get("fields", {}).items():
        if path.startswith("re:"):
            m = re.search(path[3:], text, re.S)
            value = m.group(1) if m else None
        else:
            value = dig(data, path)
        if value in (None, "", [], {}):
            continue
        value = value if isinstance(value, (int, float)) else (
            value if isinstance(value, str) else ", ".join(value) if "*" in path and value
            else json.dumps(value, ensure_ascii=False))
        if isinstance(value, str):
            value = re.sub(r"</?(?:br|p)\b[^>]*>", " ", value)
            value = re.sub(r"</?[a-z][^>]*>", "", value)
            value = re.sub(r"\s+", " ", html.unescape(value)).strip()
            if len(value) > FIELD_CHARS:
                value = value[:FIELD_CHARS - 6] + " [cut]"
        out[label] = value
    return out


def probe(source, target):
    kind = source["type"]
    result = {"source": source["id"], "target": target, "verdict": "unverified", "reason": "",
              "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if not re.fullmatch(source.get("pattern", VALID[kind]), target):
        result.update(verdict="skipped", reason="not a valid %s for this source" % kind)
        return result

    verdict, reason, data, text = ask(source, target)
    if verdict == "unverified":
        result["reason"] = reason
        return result

    if verdict == "not_found" and source.get("sweep"):  # too many sites to cross-check a "no"
        result["reason"] = "no match, not cross-checked"
        return result

    # The control: can this source say the opposite right now?
    if verdict == "found":
        control, expected = invent(kind, target), "not_found"
    else:
        control, expected = source["known"][0], "found"
    got, why, _, _ = ask(source, control)
    if source.get("sweep") and re.search(r"HTTP 4(?:04|10)\)", why):
        got = "not_found"  # the list's wording for "no such user" is out of date, but the status says it
    result["control"] = {"target": control, "expected": expected, "got": got}
    if got == expected:
        result["verdict"] = verdict
    elif got == "unverified":
        result["reason"] = "answered %s, but its control test failed (%s), so don't rely on it" % (verdict, why)
    else:
        result["reason"] = "source says %s for everything, so its answer means nothing" % verdict

    if verdict == "found" and got != "found":
        result["fields"] = extract(source, data, text)
        page = source.get("page", "")
        if page:
            result["url"] = page.replace("{target}", urllib.parse.quote(target, safe="@"))
    if source.get("candidates"):
        result["note"] = "name match only: these are candidates, not an identification"
    return result


# ---------- commands ----------

def load(only=None, kind=None):
    with open(SOURCES, encoding="utf-8") as f:
        sources = json.load(f)["sources"]
    if only:
        wanted = set(only.split(","))
        missing = wanted - {s["id"] for s in sources}
        if missing:
            sys.exit("unknown source: " + ", ".join(sorted(missing)))
        sources = [s for s in sources if s["id"] in wanted]
    return [s for s in sources if kind in (None, s["type"])]


def whatsmyname():
    """The public WhatsMyName list (CC BY-SA 4.0, Micah Hoffman), as sources."""
    status, text = fetch({"url": WHATSMYNAME}, "")
    if status != 200:
        sys.exit("could not download the WhatsMyName list: %s" % (status or text))
    out, seen = [], set()
    covered = {urllib.parse.urlsplit(s.get("page", "")).netloc for s in load(kind="username")}
    for s in json.loads(text)["sites"]:
        same_answer = (s["e_code"], s["e_string"]) == (s["m_code"], s["m_string"])
        page = s.get("uri_pretty", s["uri_check"])
        search_page = re.search("search|hudsonrock|web.archive", page)  # mentions, not accounts
        repeated = page in seen or urllib.parse.urlsplit(page).netloc in covered
        unusable = "post_body" in s or s.get("valid") is False or same_answer
        if repeated or unusable or search_page or "NSFW" in s["cat"]:
            continue
        seen.add(page)
        out.append({
            "id": s["name"], "type": "username", "sweep": True,
            "fields": {"title": r"re:<title[^>]*>\s*([^<]{1,120})"}, "retry": False, "timeout": 8,
            "url": s["uri_check"].replace("{account}", "{target}"),
            "page": page.replace("{account}", "{target}"),
            "headers": s.get("headers", {}), "drop": s.get("strip_bad_char", ""),
            "exists": {"status": s["e_code"], "text": re.escape(s["e_string"])},
            "absent": {"status": s["m_code"], "text": re.escape(s["m_string"])},
        })
    return out


# What the page served in place of the real one says.
WALL = re.compile(r"not a bot|not a robot|are you a robot|captcha|just a moment|attention required|access denied"
                  r"|verify you are human|client challenge|security check|checking your browser|incapsula incident", re.I)


SOCIAL = re.compile(r"https?://(?:www\.)?((?:twitter|x|instagram|facebook|github|gitlab|twitch|reddit|t|youtube|tiktok"
                    r"|linkedin|bsky)\.(?:com|tv|me|app)/(?:(?:in|user|u|c|channel|profile)/)?@?([\w.-]{2,60}))", re.I)
EMAIL_HASH = re.compile(r"avatar[^\s\"'<>]{0,20}/([0-9a-f]{64}|[0-9a-f]{32})(?![0-9a-f])")
NAME_FIELD = re.compile(r'"(?:full_?name|real_?name|display_?name)"\s*:\s*"([^"]{2,60})"', re.I)
NOT_A_HANDLE = {"share", "sharer", "sharer.php", "intent", "home", "search", "hashtag", "watch", "embed", "login", "tr",
                "plugins", "dialog", "explore", "sharearticle", "iframe_api", "company", "in", "p", "js", "help", "ig_xsite_user_info"}


def beyond_text(body, url):
    """What a page carries that its text doesn't show: [(kind, value)].
    A name or an account can be the site's own, or that of someone else the page mentions."""
    out = []
    tag = next((t for t in re.findall(r"<meta\b[^>]*>", body, re.I) if re.search(r"(?:og|twitter):image[\"']", t, re.I)), "")
    content = re.search(r"content\s*=\s*[\"']([^\"']+)", tag, re.I)
    picture = urllib.parse.urljoin(url, html.unescape(content.group(1))) if content else ""
    if picture:
        out.append(("picture", picture))
    hashes = EMAIL_HASH.findall(picture) or list(set(EMAIL_HASH.findall(body)))
    if len(hashes) == 1:  # several are the people who commented
        out.append(("email hash", hashes[0]))
    plain = re.sub(r"\\u002f", "/", body, flags=re.I).replace("\\/", "/")
    shown = html.unescape(re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1>|<[^>]+>", " ", body))
    names = {" ".join(n.split()) for n in NAME_FIELD.findall(plain.replace('\\"', '"'))}
    if len(names) < 4:  # more are a list of people or of languages
        out += [("name", n) for n in sorted(names) if " " in n and n not in shown]
    linked = " ".join(re.findall(r"<a\b[^>]*>", plain, re.I)).lower()
    site = urllib.parse.urlsplit(url).netloc.lower().replace("www.", "")
    for address, handle in SOCIAL.findall(plain):
        address, name = address.rstrip("."), handle.lower().rstrip(".")
        own = address.lower().startswith(site) or any(len(part) > 2 and part in name for part in site.split("."))
        if not own and name not in NOT_A_HANDLE and address.lower() not in linked:
            out.append(("account", address))
    return list(dict.fromkeys(out))


def in_short(beyond):
    return ", ".join("a picture" if kind == "picture" else "%s %s" % (kind, value) for kind, value in beyond[:6])


def open_page(url):
    """Return the page's source, or stop and say why it could not be read."""
    if not re.match(r"https?://", url):
        sys.exit("a full web address is required")
    status, text = fetch({"url": url}, "")
    if status != 200 or text.startswith("%PDF"):
        sys.exit("unverified  %s" % (text if status is None else "HTTP %d" % status if status != 200
                                     else "PDF: open it with a PDF reader"))
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", text)
    if WALL.search(html.unescape(title.group(1)) if title else text[:2000]):
        sys.exit("unverified  bot check: open it in a browser")
    return text


def page_text(url, find=""):
    """Print what a page says, one block per line. With find, only matching lines and their neighbours."""
    body = open_page(url)
    text = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1>|<!--.*?-->", " ", body)
    text = re.sub(r"(?i)<(?:br|/?(?:p|div|li|tr|h[1-6]|section|article|dt|dd|title)\b)[^>]*>", "\n", text)
    lines = [" ".join(line.split()) for line in html.unescape(re.sub(r"<[^>]+>", " ", text)).split("\n")]
    lines = [line for line in lines if line]
    if find and lines:
        hits = [i for i, line in enumerate(lines) if re.search(find, line, re.I)]
        near = sorted({j for i in hits for j in (i - 1, i, i + 1) if 0 <= j < len(lines)})
        lines = [lines[i][:600] for i in near] or ["no line matches; the page has %d lines" % len(lines)]
    print("\n".join(lines) or "empty: the page builds its text with JavaScript")
    beyond = beyond_text(body, url)
    if beyond:
        print("[not in this text, but on the page: %s]" % in_short(beyond))


def links(url):
    """Print a page's title and every address it points to outside its own site."""
    text = open_page(url)
    title = extract({"fields": {"title": r"re:<title[^>]*>([^<]+)"}}, _NOT_JSON, text).get("title", "")
    print("title: %s\n" % title)
    own, seen = urllib.parse.urlsplit(url).netloc, set()
    for tag in re.findall(r"<(?:a|link)\b[^>]*>", text, re.I):
        href = re.search(r"href\s*=\s*[\"']?([^\"'\s>]+)", tag, re.I)
        to = urllib.parse.urljoin(url, html.unescape(href.group(1))) if href else ""
        me = re.search(r"rel\s*=\s*[\"']?[^\"'>]*\bme\b", tag, re.I)
        asset = tag[:5].lower() == "<link" and not me
        if asset or to in seen or urllib.parse.urlsplit(to).netloc == own:
            continue
        if re.match(r"(?:https?|mailto):", to):
            seen.add(to)
            print("%-8s %s" % ("rel=me" if me else "", to))
    print("\n%d links out. None on a social site can mean the page loads them with JavaScript." % len(seen))
    beyond = beyond_text(text, url)
    if beyond:
        print("\nOn the page, but not as a link (a name or an account here may be the site's or someone else's):")
        for kind, value in beyond:
            print("%-11s %s" % (kind, value))
    return 0


def in_parallel(fn, items, workers=16):
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        return list(pool.map(fn, items))


def show(results):
    order = {"found": 0, "candidate": 0, "unverified": 1, "not_found": 2, "skipped": 3}
    for r in sorted(results, key=lambda r: (order[r["verdict"]], r["source"])):
        print("%-11s %-16s %s" % (r["verdict"], r["source"], r.get("url") or r["reason"]))
        if r["verdict"] == "unverified" and r.get("url"):
            print(" " * 12 + r["reason"])
        for label, value in r.get("fields", {}).items():
            print("%s%s: %s" % (" " * 14, label, value))
        if r.get("note") and r["verdict"] == "found":
            print(" " * 14 + "! " + r["note"])
    counts = {v: sum(r["verdict"] == v for r in results) for v in order}
    print("\n" + ", ".join("%d %s" % (n, v) for v, n in counts.items() if n))


def selftest(sources):
    """Every source: three known targets and three invented ones."""
    def run(source):
        bad = []
        for i in range(3):
            for target, want in ((source["known"][i], "found"),
                                 (invent(source["type"], source["known"][i]), "not_found")):
                got, why, _, _ = ask(source, target)
                if got != want:
                    bad.append("%s: wanted %s, got %s %s" % (target, want, got, why))
                time.sleep(source.get("pause", 0.3))
        return source["id"], bad

    results = in_parallel(run, sources)
    for name, bad in results:
        print("%s %-16s %s" % ("FAIL" if bad else "ok  ", name, " | ".join(bad)))
    failed = sum(bool(bad) for _, bad in results)
    print("\n%d of %d sources pass" % (len(results) - failed, len(results)))
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("kind", choices=[*VALID, "sweep", "links", "text", "list", "selftest"])
    parser.add_argument("target", nargs="?")
    parser.add_argument("more", nargs="*", help="further pages, for text")
    parser.add_argument("--only", help="comma-separated source ids")
    parser.add_argument("--find", default="", help="pattern to look for, for text")
    parser.add_argument("--name", default="", help="the person's name, to sort the hits of a sweep")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.kind == "list":
        for s in load():
            print("%-9s %-16s %s" % (s["type"], s["id"], s["gives"]))
        return 0
    if args.kind == "selftest":
        return selftest(load(args.only))
    if not args.target:
        parser.error("a target is required")
    target = args.target.strip()
    if args.kind == "links":
        return links(target)
    if args.kind == "text":
        for url in [target, *args.more]:
            if args.more:
                print("\n== " + url)
            try:
                page_text(url, args.find)
            except SystemExit as why:  # one page that fails doesn't hide the others
                print(why)
        return 0
    if args.kind in ("username", "sweep"):
        target = target.lstrip("@")
    if args.kind == "sweep":
        results = in_parallel(lambda s: probe(s, target), whatsmyname(), 60)
        silent = [r for r in results if r["verdict"] != "found"]
        if not args.json:
            results = [dict(r, verdict="candidate") for r in results if r["verdict"] == "found"]
        no_match = sum(r["reason"].startswith("no match") for r in silent)
        print("%d sites said no (not cross-checked), %d could not be verified (--json lists them)\n"
              % (no_match, len(silent) - no_match), file=sys.stderr)
        if args.name and not args.json:
            words = args.name.casefold().split()
            named = [r for r in results if all(w in str(r["fields"].get("title", "")).casefold() for w in words)]
            print("Only the title was compared. \"also\" is what else each page carries: compare it before you say what matches.\n")
            for r, (status, body) in zip(named, in_parallel(lambda r: fetch({"url": r["url"], "retry": False}, ""), named)):
                also = in_short(beyond_text(body, r["url"])) if status == 200 else "page not read"
                if also:
                    r["fields"]["also"] = also
            show(named)
            print("\nSame handle, title without that name (someone else, or a page that shows no name):\n"
                  + ", ".join(sorted(r["source"] for r in results if r not in named)))
            return 0
    else:
        results = in_parallel(lambda s: probe(s, target), load(args.only, args.kind))
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        show(results)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # the reader, such as head, had enough
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())

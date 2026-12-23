#!/usr/bin/env python3
"""Check every link in a draft against the sentence it supports.

For each link it opens the page and looks for the specifics of that sentence:
quotations, dates, numbers and names. It also names strong words ("whole",
"first") the page never uses, and sentences that say only a name matches, or
that nothing tells who the owner is, when the page also carries a picture, an
email hash, a name or other accounts. It cannot judge meaning, so "ok" says only that the specifics are on the page.

Exit status is 1 while a sentence is "missing" something. With --cut those
sentences are taken out and the reply that is left is printed, ready to send.

Usage:
  cite.py draft.md
  cite.py draft.md --cut --keep "4: worked out" --keep "7: exact words from the page"

Standard library only. Python 3.9+.
"""
import argparse
import re
import sys

from dork import plain
from probe import WALL, beyond_text, fetch, in_parallel, in_short

URL = r"https?://[^\s()<>\]|]+(?:\([^\s()]*\)[^\s()<>\]|]*)*"
LINK = re.compile(r"\[([^\]]*)\]\(<?(%s)>?[^)]*\)|(%s)" % (URL, URL))
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]
MONTH = r"(%s)\.?" % "|".join(m + "|" + m[:3] for m in MONTHS)
DATES = [re.compile(r"\b(?P<d>\d{1,2})(?:st|nd|rd|th)?\s+%s,?\s+(?P<y>\d{4})\b" % MONTH.replace("(", "(?P<m>", 1), re.I),
         re.compile(r"\b%s\s+(?P<d>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<y>\d{4})\b" % MONTH.replace("(", "(?P<m>", 1), re.I),
         re.compile(r"\b(?P<y>\d{4})-(?P<m>\d\d)-(?P<d>\d\d)(?!\d)")]
QUOTE = re.compile(r"[\"\u201c]([^\"\u201c\u201d]{4,300})[\"\u201d]")
NUMBER = re.compile(r"(?<![\w.])\d[\d,.]*\d|(?<![\w.,])\d(?![\w.,])")
WORD = r"[A-Z][\w&'\u2019-]+"
NAME = re.compile(r"\b%s(?:\s+(?:of|the|de|da|do|von|van)\s+%s|\s+%s)+" % (WORD, WORD, WORD))
STRONG = re.compile(r"\b(whole|entire|entirely|entirety|only|first|never|always|every|sole|largest|oldest|none)\b")

ONLY_NAME = re.compile(r"\bnothing (?:else|more)\b|\b(?:only|just)\b[^.;|]{0,30}\b(?:name|initials|handle)\b"
                       r"|\b(?:name|initials|handle)\b[^.;|]{0,12}\bonly\b", re.I)

NO_OWNER = re.compile(r"\bnothing to (?:identify|go on|say who)|\bowner unknown\b|\bunknown owner\b"
                      r"|\bno (?:real |full |owner )?name\b", re.I)
ORIGIN = ("given", "worked out", "looked up")
PICTURE = re.compile(r"\b(?:pictures?|photos?|avatars?|images?)\b", re.I)


def simple(text):
    """Lower case, no accents, straight quotes, digits without separators."""
    text = plain(text).lower().replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"[\u201c\u201d]", '"', re.sub(r"[\u2010-\u2015]", "-", text))
    return re.sub(r"(?<=\d)[,\s](?=\d{3}\b)", "", text)


def day(match):
    month = match["m"].lower()
    number = int(month) if month.isdigit() else [m[:3] for m in MONTHS].index(month[:3]) + 1
    return int(match["d"]), number, int(match["y"])


def dates(text):
    found = []
    for form in DATES:
        found += [(day(m), m.group(0)) for m in form.finditer(text) if m["m"] != "00" and int(m["d"]) < 32
                  and (not m["m"].isdigit() or int(m["m"]) < 13)]
    return found


def specifics(sentence):
    """What a page has to show for this sentence: list of (kind, text)."""
    out = [("quote", q.strip(" .,;")) for q in QUOTE.findall(sentence)]
    rest = QUOTE.sub(" ", sentence)
    for _, text in dates(rest):
        if not re.search(r"(?i)\bchecked (?:on )?" + re.escape(text), rest):  # when the agent looked, not what the page says
            out.append(("date", text))
        rest = rest.replace(text, " ")
    out += [("number", n) for n in NUMBER.findall(re.sub(r"(?<=\d) (?=\d{3}\b)", "", rest))]  # as simple() joins them
    out += [("name", n) for n in NAME.findall(re.sub(r"^\W*\w+", lambda m: m.group(0).lower(), rest))]
    out += [("strong word", w) for w in STRONG.findall(ONLY_NAME.sub(" ", rest))]
    return list(dict.fromkeys(out))


def shown(kind, text, page, page_dates):
    if kind == "date":
        (d, m, y), _ = dates(text)[0]
        return (d, m, y) in page_dates or any(
            re.search(r"(?<!\d)%s(?!\d)" % form, page) for form in
            (r"0?%d[/.]0?%d[/.]%d" % (d, m, y), r"0?%d[/.]0?%d[/.]%d" % (m, d, y)))
    if kind == "number":
        return re.search(r"(?<![\d.])%s(?!\d|\.\d)" % re.escape(simple(text).rstrip(".,")), page) is not None
    if kind == "name":
        return all(re.search(r"\b%s" % re.escape(re.sub(r"'s?$", "", w)), page) for w in simple(text).split()
                   if len(w) > 3)
    if kind == "quote":
        return all(part.strip(" .,") in page for part in re.split(r"\.\.\.|\[[^\]]*\]", simple(text)))
    return re.search(r"\b%s\b" % text.lower(), page) is not None


def flat(block):
    """The block without markup, each link as \\0number\\0, the place in the block of every character, and the links."""
    chars, urls, at = [], [], 0
    for match in [*LINK.finditer(block), None]:
        chars += [(c, i) for i, c in enumerate(block[at:match.start() if match else None], at)]
        if match:
            url = match.group(2) or match.group(3).rstrip(".,;:*_`")
            label, at = match.group(1) or "", match.end() if match.group(2) else match.start() + len(url)
            chars += [(c, match.start() + (i and i + 1)) for i, c in enumerate(label)]
            token = "\x00%d\x00" % len(urls)
            chars += [(c, match.start() if i == 0 and not label else at - 1) for i, c in enumerate(token)]
            urls.append(url)
    kept = []
    for c, i in chars:
        c = " " if c.isspace() else c
        if c not in "*_`#>" and not (c == " " and (not kept or kept[-1][0] == " ")):
            kept.append((c, i))
    return "".join(c for c, _ in kept), [i for _, i in kept], urls


def sentences(draft):
    """Yield (sentence without markup, its links, whether they are its own, where it is in the draft).
    A link alone belongs to what comes before it, unless that has a link too. "Only the name matches" is about the row's or the last links."""
    starts = [0] + [m.end() for m in re.finditer(r"\n\s*\n|\n(?=\s*(?:[-*|#>]|\d+[.)]\s))", draft)]
    end = re.compile(r"\s*\|\s*|(?<=[.!?])(?<![\s(\"\u201c][A-Z]\.)[)\"\u201d]*\s+(?=[\"\u201c(]?[A-Z0-9\x00])")  # a table cell counts as a sentence
    for offset, stop in zip(starts, starts[1:] + [len(draft)]):
        text, places, urls = flat(draft[offset:stop].rstrip())
        before, last, first, linked = "", list(dict.fromkeys(urls)) if text.startswith("|") else [], 0, False
        cuts = [(m.start(), m.end()) for m in end.finditer(text)]
        for a, b in zip([0] + [e for _, e in cuts], [b for b, _ in cuts] + [len(text)]):
            part = text[a:b]
            own = list(dict.fromkeys(urls[int(i)] for i in re.findall(r"\x00(\d+)\x00", part)))
            words, start = re.sub(r"\x00\d+\x00", "", part), a
            if own and not linked and not specifics(words):
                words, start = before + " " + words, first
            if own or last and (ONLY_NAME.search(words) or NO_OWNER.search(words)):
                close = re.match(r"[)\"\u201d]*", text[b:]).end()
                yield (words.strip(" |()"), own or last, bool(own),
                       (offset + places[start], offset + places[min(b + close, len(text)) - 1] + 1))
            before, last, first, linked = words, own or last, start, bool(own)


def read(url):
    """(why it could not be read, its text, its dates, what else it carries)"""
    status, body = fetch({"url": url, "headers": {"Accept": "text/html,*/*;q=0.8"}}, "")  # crates.io says 404 without it
    if status != 200:
        return "HTTP %d" % status if status else body, "", set(), []
    if body.startswith("%PDF"):
        return "PDF: open it with a PDF reader", "", set(), []
    visible = plain(re.sub(r"(?s)<(script|style)\b.*?</\1>|<[^>]+>", " ", body))
    if WALL.search(visible[:2000]) and len(visible) < 3000:
        return "bot check: open it in a browser", "", set(), []
    raw = plain(re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), body))
    beyond = beyond_text(body, url)
    if len(visible) < 400 and len(raw) < 20000:
        return "almost no text: the page needs a browser", "", set(), beyond
    return "", simple(visible + " " + raw), {d for d, _ in dates(visible + " " + raw)}, beyond


def check(draft):
    """One result per sentence that carries links. Its links may share the specifics."""
    claims = list(sentences(draft))
    urls = list(dict.fromkeys(u for _, links, _, _ in claims for u in links))
    pages = dict(zip(urls, in_parallel(read, urls)))
    out = []
    for sentence, links, own, span in claims:
        opened = [u for u in links if not pages[u][0]]
        dead = [("dead link", u) for u in links if pages[u][0] in ("HTTP 404", "HTTP 410")] if own else []
        missing = [(k, t) for k, t in specifics(sentence)
                   if not any(shown(k, t, pages[u][1], pages[u][2]) for u in opened)] if opened and own else []
        more = []
        for u in links if ONLY_NAME.search(sentence) or NO_OWNER.search(sentence) else []:
            seen = NO_OWNER.search(sentence) or any(PICTURE.search(line.replace(u, "")) for line in draft.split("\n") if u in line)
            beyond = [(kind, value) for kind, value in pages[u][3] if not (seen and kind == "picture")]
            if beyond:
                more.append((u, in_short(beyond)))
        verdict = "missing" if more or dead or missing and len(opened) == len(links) else "ok"
        if verdict == "ok" and len(opened) < len(links):
            verdict = "unverified"
        out.append({"verdict": verdict, "sentence": sentence, "missing": missing + dead, "more": more,
                    "links": [(u, pages[u][0]) for u in links], "span": span, "pages": [pages[u][1] for u in opened]})
    return out


def settle(results, keep):
    """Accept what the agent proves. keep: {number of the sentence: words from the page, or one of ORIGIN}."""
    for number, basis in keep.items():
        result, words = results[number - 1], simple(basis).strip(" .,")
        quoted = len(words.split()) > 2 and any(words in page for page in result["pages"])
        left = [(kind, text) for kind, text in result["missing"] if not (
            kind == "number" and words in ORIGIN or kind == "dead link" and words == "absent"
            or kind in ("number", "name", "strong word") and quoted)]
        if not left and not result["more"] and result["verdict"] == "missing":
            result["verdict"] = "kept"


def cut(draft, results):
    """The draft without its "missing" sentences. A table row goes whole, since its cells lean on each other, and so does
    a list item that says only a name matches."""
    spans = []
    for (start, end), whole in sorted((r["span"], bool(r["more"])) for r in results if r["verdict"] == "missing"):
        line, stop = draft.rfind("\n", 0, start) + 1, (draft + "\n").index("\n", end)
        if re.match(r"\s*\|" if not whole else r"\s*(?:[-*|]|\d+[.)])\s", draft[line:]):
            start, end = line, stop
        if spans and start <= spans[-1][1]:
            spans[-1][1] = max(end, spans[-1][1])
        else:
            spans.append([start, end])
    if not spans:
        return draft
    for start, end in reversed(spans):
        head, tail = draft[:start], draft[end:]
        line = head[head.rfind("\n") + 1:]
        if re.fullmatch(r"\s*(?:[-*>|#]+|\d+[.)])?[\s*_`]*", line) and re.match(r"[\s*_`]*(?:\n|$)", tail):
            head, tail = head[:len(head) - len(line)], re.sub(r"^[^\n]*\n?", "", tail)
        elif re.match(r"\s", tail) or not tail:
            head = head.rstrip(" ") if not re.match(r"[ \t]+\S", tail) else head
            tail = re.sub(r"^[ \t]+", "", tail)
        left, right = head.rfind("\n\n") + 1, tail.find("\n\n")
        block = head[left:] + (tail if right < 0 else tail[:right])
        if block.count("**") % 2 or "****" in block or re.search(r"(^|\s)\*\*(\s|$)", block):
            head = head[:left] + head[left:].replace("**", "")
            tail = (tail if right < 0 else tail[:right]).replace("**", "") + ("" if right < 0 else tail[right:])
        draft = head + tail
    draft = re.sub(r"(?m)^\|.*\n\|[-:| ]+\|[ \t]*(?:\n(?!\|)|\Z)", "", draft)  # a table with no rows left
    return re.sub(r"\n{3,}", "\n\n", draft).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("draft", help="file with the reply, or - to read it from the input")
    parser.add_argument("--cut", action="store_true", help="take out what is still missing and print the reply to send")
    parser.add_argument("--keep", action="append", default=[], metavar="N: BASIS",
                        help="keep sentence N: three or more words copied from its page; for a number also given, worked out"
                             " or looked up; for a dead link, absent. Dates, quotations and 'only the name' can't be kept")
    args = parser.parse_args()
    keep = {}
    for item in args.keep:
        number, _, basis = item.partition(":")
        if not number.strip().isdigit():
            parser.error('--keep takes "NUMBER: BASIS", not %r' % item)
        keep[int(number)] = basis
    if args.draft == "-":
        draft = sys.stdin.read()
    else:
        with open(args.draft, encoding="utf-8") as f:
            draft = f.read()
    results = check(draft)
    if any(not 0 < n <= len(results) for n in keep):
        parser.error("--keep names a sentence that isn't in the list")
    settle(results, keep)
    def say(text):  # with --cut the output holds the reply alone, so it can go straight into a file
        print(text, file=sys.stderr if args.cut else sys.stdout)

    wrong = [r for r in results if r["verdict"] == "missing"]
    for r in wrong + [r for r in results if r["verdict"] == "unverified" and r["missing"]]:
        say("%-11s %d: %s" % ("cut" if args.cut and r in wrong else r["verdict"], results.index(r) + 1, r["sentence"][:220]))
        for url, problem in r["links"]:
            say("%s%s%s" % (" " * 12, url, "  (%s)" % problem if problem else ""))
        if r["missing"]:
            say("%snot on the page: %s" % (" " * 12, "; ".join("%s %s" % m for m in r["missing"])))
        for url, more in r["more"]:
            say("%s%s also carries: %s" % (" " * 12, url if len(r["links"]) > 1 else "the page", more))
    closed = dict.fromkeys("%s (%s)" % link for r in results for link in r["links"] if link[1])
    if closed:
        say("could not read, so nothing about them was checked: " + ", ".join(closed))
    say("%d of %d linked sentences ok" % (sum(r["verdict"] == "ok" for r in results), len(results)))
    for number, basis in keep.items():
        if results[number - 1]["verdict"] != "missing":
            say("%d kept: %s" % (number, basis.strip()))
    if args.cut:
        opening = re.search(r"(?m)^(?!#)\s*\S(?:.|\n(?!\s*\n))*", draft)
        if any(r["span"][0] < opening.end() for r in wrong):
            say("Nothing was cut: a sentence without proof is in the opening paragraph, which carries the answer."
                  " Correct it or say how sure you are, then rerun.")
            return 1
        say("Send what follows and nothing else. If the answer no longer stands without what was cut, write it again"
              " and rerun." if wrong else "Nothing to cut. Send what follows.")
        print(cut(draft, results).strip())
        return 0
    if wrong:
        say("%d without proof. Correct the sentence or change the link, then run this with --cut: it removes what is still"
              " unproven and prints the reply to send. See --help for --keep." % len(wrong))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())

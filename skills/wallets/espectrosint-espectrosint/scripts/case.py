#!/usr/bin/env python3
"""Keep the notebook of an investigation: each finding with its source, date,
grade, reason and a saved copy of the page.

Usage:
  case.py new FOLDER --target torvalds --question "Who runs this account?"
  case.py add FOLDER < findings.json     (one finding or a list)
  case.py remove FOLDER "exact text of a finding or a next step"
  case.py answer FOLDER "Linus Torvalds runs it." --grade confirmed --about "He wrote Linux..."
  case.py show FOLDER

A finding, as JSON:
  {"fact": "GitHub profile names Linus Torvalds",  what is true
   "grade": "confirmed",                           see SKILL.md
   "why": "kernel.org links to this account",      the reason for the grade
   "source": "https://github.com/torvalds",        the page that shows it
   "self_declared": true,                          optional: the target says so about itself
   "group": "Accounts",                            optional: heading in the report
   "when": "2011-09",                              optional: puts it on the timeline
   "link": ["torvalds", "kernel.org"]}             optional: two things it connects
  {"next": "Order the registry extract"}           something the reader can do

Adding the same fact again corrects it. The file keeps every version.
The folder holds personal data: keep it out of public repositories.

Standard library only. Python 3.9+.
"""
import argparse
import datetime
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request

from probe import OPENER, TIMEOUT, USER_AGENT, WALL, in_parallel

GRADES = ("confirmed", "probable", "candidate", "absent", "rejected", "unverified")
FIELDS = {"fact", "grade", "why", "source", "self_declared", "group", "when", "link"}
MAX_COPY = 20_000_000


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def problem(entry):
    """Say what is wrong with a finding, or return None."""
    if not isinstance(entry, dict):
        return "not a JSON object"
    if set(entry) == {"next"}:
        return None if isinstance(entry["next"], str) and entry["next"].strip() else "next is empty"
    if set(entry) - FIELDS:
        return "unknown field: " + ", ".join(sorted(set(entry) - FIELDS))
    for field in ("fact", "why"):
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            return field + " is missing"
    if entry.get("grade") not in GRADES:
        return "grade must be one of " + ", ".join(GRADES)
    source = entry.get("source")
    if entry.get("self_declared", True) is not True:
        return "self_declared must be true, or left out"
    if "group" in entry and not (isinstance(entry["group"], str) and entry["group"].strip()):
        return "group is empty"
    if source is None and entry["grade"] in ("confirmed", "probable"):
        return entry["grade"] + " needs a source"
    if source is not None and not re.match(r"https?://[^\s/]", str(source)):
        return "source must be a web address"
    if "when" in entry and not re.fullmatch(r"\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?", str(entry["when"])):
        return "when must look like 2024, 2024-05 or 2024-05-31"
    link = entry.get("link")
    if link is not None:
        names = isinstance(link, list) and [n for n in link if isinstance(n, str) and n.strip()]
        if not names or len(link) != 2 or len(set(names)) != 2:
            return "link must be a list of two different names"
    return None


def download(url):
    """Return (bytes, "") or (None, reason)."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with OPENER.open(request, timeout=TIMEOUT) as r:
            data = r.read(MAX_COPY + 1)
    except urllib.error.HTTPError as e:
        return None, "HTTP %d" % e.code
    except (OSError, ValueError) as e:
        return None, "timeout" if "timed out" in str(e) else type(e).__name__
    return (None, "over 20 MB") if len(data) > MAX_COPY else (data, "")


def capture(folder, url):
    """Save the page as it is now. The file is named after its own SHA-256."""
    data, reason = download(url)
    if data is None:
        return {"no_copy": reason}
    title = re.search(rb"<title[^>]*>([^<]*)", data, re.I)
    title = html.unescape(title.group(1).decode("utf-8", "replace")).strip() if title else ""
    if data.startswith(b"%PDF"):
        title = "PDF"
    elif not title and data[:1] in (b"{", b"["):
        title = "JSON"
    if WALL.search(title):
        return {"no_copy": "bot check"}
    digest = hashlib.sha256(data).hexdigest()
    os.makedirs(os.path.join(folder, "pages"), exist_ok=True)
    with open(os.path.join(folder, "pages", digest), "wb") as f:
        f.write(data)
    return {"sha256": digest, "title": title}


def write(folder, entries):
    with open(os.path.join(folder, "case.jsonl"), "a", encoding="utf-8") as f:
        f.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries))


def add(folder, entries):
    """Check every entry first, so a bad one leaves the notebook untouched."""
    wrong = ["%d: %s" % (i, problem(e)) for i, e in enumerate(entries, 1) if problem(e)]
    if wrong:
        sys.exit("Nothing was added.\n" + "\n".join(wrong))
    urls = sorted({e["source"] for e in entries if e.get("source") and e["grade"] != "unverified"})
    copies = dict(zip(urls, in_parallel(lambda u: capture(folder, u), urls)))
    entries = [dict(e, checked=now(), **copies.get(e.get("source"), {})) for e in entries]
    write(folder, entries)
    return entries


def read(folder):
    """Return the case with the latest version of each finding."""
    case, findings, steps = {}, {}, {}
    try:
        with open(os.path.join(folder, "case.jsonl"), encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        sys.exit("No case in %s. Start one with: case.py new %s --target ..." % (folder, folder))
    for line in lines:
        if "fact" in line:
            findings[line["fact"].strip().casefold()] = line
        elif "removed" in line:
            findings.pop(line["removed"], None)
            steps.pop(line["removed"], None)
        elif "next" in line:
            steps[line["next"].strip().casefold()] = line["next"]
        else:
            case.update(line)
    return dict(case, findings=list(findings.values()), next=list(steps.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["new", "add", "remove", "answer", "show"])
    parser.add_argument("folder")
    parser.add_argument("text", nargs="?")
    parser.add_argument("--target")
    parser.add_argument("--question")
    parser.add_argument("--grade", choices=GRADES)
    parser.add_argument("--about", help="a short paragraph on who or what the target is")
    args = parser.parse_args()

    if args.action == "new":
        if not args.target or not args.question:
            parser.error("new needs --target and --question")
        if os.path.exists(os.path.join(args.folder, "case.jsonl")):
            sys.exit("There is already a case in " + args.folder)
        os.makedirs(args.folder, exist_ok=True)
        write(args.folder, [{"target": args.target, "question": args.question, "opened": now()}])
        return 0

    case = read(args.folder)
    if args.action == "answer":
        if not args.text or not args.grade:
            parser.error("answer needs the text and --grade")
        write(args.folder, [{"answer": args.text, "grade": args.grade, "about": args.about or case.get("about", "")}])
    elif args.action == "remove":
        gone = (args.text or "").strip().casefold()
        if gone not in [t.strip().casefold() for t in [e["fact"] for e in case["findings"]] + case["next"]]:
            sys.exit("Nothing has exactly that text. See: case.py show " + args.folder)
        write(args.folder, [{"removed": gone}])
    elif args.action == "add":
        try:
            entries = json.load(sys.stdin)
        except ValueError as e:
            sys.exit("Not valid JSON: %s" % e)
        added = add(args.folder, entries if isinstance(entries, list) else [entries])
        steps = sum("next" in e for e in added)
        print("%d findings and %d next steps added" % (len(added) - steps, steps))
        for e in {e.get("source"): e for e in added}.values():
            if "sha256" in e:
                print("saved %s: %s" % (e["source"], e["title"] or "no title"))
            elif "no_copy" in e:
                print("no copy of %s (%s). Open it yourself before you rely on it." % (e["source"], e["no_copy"]))
        links = [e["link"] for e in read(args.folder)["findings"] if "link" in e]
        if links and case["target"].casefold() not in [n.casefold() for pair in links for n in pair]:
            print('No link names the target, so the map has no centre. Use "%s" in one of them.' % case["target"])
    else:
        print("%s\n%s\n%s\n" % (case["target"], case["question"], case.get("answer", "no answer yet")))
        for grade in GRADES:
            for e in case["findings"]:
                if e["grade"] == grade:
                    print("%-11s %s | %s | %s" % (grade, e["fact"], e["why"], e.get("source", "")))
        for step in case["next"]:
            print("%-11s %s" % ("next", step))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""pqapply - apply the mechanical quantum-readiness fixes from a pqscan run.

Safety rails:
  * dry run by default: prints the diff, changes nothing. --write to edit.
  * --write refuses to run on the default branch: pass --branch NAME to create
    and switch to a new branch first (it never commits and never pushes).
  * refuses files with uncommitted changes, and re-checks every finding still
    matches before editing (stale findings are skipped, not forced).
  * applies only findings classed "auto", plus "approval" findings whose IDs
    you pass explicitly with --approve after a human said yes.
Fixes only unpin or extend key-exchange group lists. Every change keeps the
classical groups working, so old peers still connect.

usage: pqapply.py REPO FINDINGS_JSON [--write --branch pqe/hybrid-kex] [--approve ID,ID]
"""
import argparse, difflib, json, os, re, subprocess, sys

NOTE = "pqe: unpinned so the library default (hybrid PQ where supported) applies; was: "


def fix_line(line, finding):
    fx = finding.get("fix")
    if fx == "go-curves":
        return re.sub(r"(\[\]tls\.CurveID\s*\{\s*)(?!tls\.X25519MLKEM768)", r"\1tls.X25519MLKEM768, ", line, count=1)
    if fx == "node-ecdh":
        return re.sub(r"(ecdhCurve\s*:\s*)(['\"`])[^'\"`]*\2", r"\1\2auto\2", line, count=1)
    if fx == "nginx-curve":
        m = re.match(r"(\s*)ssl_ecdh_curve\s+([^;]+);(.*)$", line.rstrip("\n"))
        if m:
            return "%sssl_ecdh_curve auto;  # %s%s\n" % (m.group(1), NOTE, m.group(2).strip())
    if fx == "cargo-tls-ring":   # e.g. axum-server "tls-rustls-ring" -> "tls-rustls" (rustls with aws-lc-rs)
        return re.sub(r'"(tls-rustls|rustls)-ring"', r'"\1"', line, count=1)
    if fx == "comment-line":
        if not line.lstrip().startswith("#"):
            ind = line[: len(line) - len(line.lstrip())]
            return "%s# pqe: unpinned so the library default (hybrid where supported) applies; was:\n%s# %s" % (ind, ind, line.lstrip())
    return line


def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    if check and r.returncode:
        sys.exit("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout.strip()


def default_branch(repo):
    ref = git(repo, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", check=False)
    if ref:
        return ref.rsplit("/", 1)[-1]
    return "main" if git(repo, "rev-parse", "--verify", "--quiet", "main", check=False) else "master"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("findings")
    ap.add_argument("--write", action="store_true", help="edit files (default: dry run)")
    ap.add_argument("--branch", help="create and switch to this branch before writing")
    ap.add_argument("--approve", default="", help="comma-separated approval IDs a human signed off")
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)
    data = json.load(open(a.findings))
    if os.path.abspath(data["repo"]) != repo:
        sys.exit("findings.json was produced for %s, not %s" % (data["repo"], repo))
    approved = {x.strip() for x in a.approve.split(",") if x.strip()}
    todo = [f for f in data["findings"] if f.get("fix") and not f.get("test") and
            (f["action"] == "auto" or (f["action"] == "approval" and f["id"] in approved))]
    unknown = approved - {f["id"] for f in data["findings"]}
    if unknown:
        print("warning: unknown IDs ignored: " + ", ".join(sorted(unknown)))
    if not todo:
        print("Nothing to apply mechanically. Approval items without a fixer follow references/recipes.md.")
        return

    if a.write:
        if git(repo, "rev-parse", "--is-inside-work-tree", check=False) != "true":
            sys.exit("--write needs a git repository (so every change is reviewable and revertible)")
        cur = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
        if a.branch:
            if git(repo, "rev-parse", "--verify", "--quiet", a.branch, check=False):
                sys.exit("branch %s already exists; pick a new name" % a.branch)
            git(repo, "switch", "-c", a.branch)
            cur = a.branch
        if cur in (default_branch(repo), "main", "master", "HEAD"):
            sys.exit("refusing to edit on '%s'. Re-run with --branch pqe/<name>." % cur)
        dirty = set(git(repo, "status", "--porcelain", check=False).splitlines())
        dirty = {d[3:] for d in dirty}
        clash = sorted({f["file"] for f in todo} & dirty)
        if clash:
            sys.exit("uncommitted changes in files to edit: %s. Commit or stash first." % ", ".join(clash))

    by_file = {}
    for f in todo:
        by_file.setdefault(f["file"], []).append(f)
    applied, skipped = [], []
    for rel, fs in sorted(by_file.items()):
        path = os.path.join(repo, rel)
        lines = open(path, encoding="utf-8").read().splitlines(keepends=True)
        new = list(lines)
        for f in sorted(fs, key=lambda x: -x["line"]):
            i = f["line"] - 1
            if i >= len(new) or not re.search(re.escape(f["symbol"].split("…")[0][:20]), new[i]):
                skipped.append((f, "line changed since scan; re-run pqscan"))
                continue
            out = fix_line(new[i], f)
            if out == new[i]:
                skipped.append((f, "no mechanical change possible"))
                continue
            new[i] = out
            applied.append(f)
        if new != lines:
            sys.stdout.writelines(difflib.unified_diff(lines, new, "a/" + rel, "b/" + rel))
            if a.write:
                open(path, "w", encoding="utf-8").write("".join(new))
    print("\n%s %d change(s); skipped %d." % ("Applied" if a.write else "Would apply", len(applied), len(skipped)))
    for f, why in skipped:
        print("  skipped %s %s:%s (%s)" % (f["id"], f["file"], f["line"], why))
    if a.write and applied:
        print("Next: run the repo's tests, review `git diff`, commit on this branch. Nothing was committed or pushed.")
    elif applied:
        print("Dry run. Re-run with --write --branch pqe/<name> to edit.")


if __name__ == "__main__":
    main()

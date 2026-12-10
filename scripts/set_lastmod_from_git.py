#!/usr/bin/env python3
"""Give every content page the date of the last commit that changed it.

The build checks the product content out inside the site repo, so Hugo's own
enableGitInfo cannot see that history and the sitemaps had no <lastmod>. This writes
`lastmod:` into the front matter of the checked-out copy before Hugo runs; nothing is
committed. A page that already sets lastmod keeps it.

Usage: set_lastmod_from_git.py <content checkout>   (needs the full git history)
"""
import re
import subprocess
import sys
from pathlib import Path


def last_commit_dates(repo):
    """{path relative to the repo: ISO date of the newest commit touching it}."""
    log = subprocess.Popen(
        ["git", "-C", str(repo), "-c", "core.quotePath=false", "log", "--no-renames", "--format=%x01%cI", "--name-only"],
        stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
    )
    dates, current = {}, ""
    for line in log.stdout:
        line = line.rstrip("\n")
        if line.startswith("\x01"):
            current = line[1:]
        elif line.endswith(".md"):
            dates.setdefault(line, current)  # newest commit comes first
    if log.wait() != 0:
        raise SystemExit("git log failed")
    return dates


def add_lastmod(path, date):
    """Insert lastmod after the opening front matter fence; False if left alone."""
    text = path.read_bytes()
    match = re.match(rb"(\xef\xbb\xbf)?(---|\+\+\+)[ \t]*(\r?\n)", text)
    if not match:
        return False
    fence, newline = match.group(2), match.group(3)
    end = text.find(newline + fence, match.end() - len(newline))
    if end < 0 or re.search(rb"(?m)^lastmod[ \t]*[:=]", text[match.end():end]):
        return False
    key = b"lastmod: " if fence == b"---" else b"lastmod = "
    path.write_bytes(text[:match.end()] + key + date.encode() + newline + text[match.end():])
    return True


def main(repo):
    repo = Path(repo)
    changed = 0
    for relative, date in last_commit_dates(repo).items():
        path = repo / relative
        if path.is_file() and add_lastmod(path, date):
            changed += 1
    print(f"lastmod set on {changed} pages")
    if not changed:
        raise SystemExit("no page got a lastmod: is the content checked out with its history?")


if __name__ == "__main__":
    main(sys.argv[1])

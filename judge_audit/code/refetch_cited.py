#!/usr/bin/env python3
"""Re-fetch every source file cited in results/repos/*.md that is missing from the snapshot
(agents sometimes fetched a file to quote it and then deleted it). Every fetch is pinned to
the repo's tree_sha, so the snapshot becomes self-verifying for all quotes.

Usage:  python3 -I refetch_cited.py
"""
import json
import os
import re
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPOS_MD = os.path.join(os.path.dirname(HERE), "results", "repos")
REPOS = os.path.join(os.path.dirname(HERE), "repos")
PATH_RE = re.compile(r"(?:[\w.\-]+/)*[\w.\-]+\.(?:py|ts|js|yaml|yml|jinja2)")


def repo_dir(md_name):
    for cand in (md_name[:-3], md_name[:-3].replace(".", "_")):
        if os.path.isdir(os.path.join(REPOS, cand)):
            return os.path.join(REPOS, cand), cand
    return None, None


def main():
    fetched = skipped = 0
    for fn in sorted(os.listdir(REPOS_MD)):
        if not fn.endswith(".md"):
            continue
        text = open(os.path.join(REPOS_MD, fn), encoding="utf-8").read()
        rd, dirname = repo_dir(fn)
        if not rd:
            print(f"no repo dir for {fn}")
            continue
        manifest = json.load(open(os.path.join(rd, ".audit_manifest.json"), encoding="utf-8"))
        repo, sha = manifest["repo"], manifest["tree_sha"]
        for m in PATH_RE.finditer(text):
            path = m.group(0)
            if os.path.exists(os.path.join(rd, path)):
                continue
            dest = os.path.join(rd, path)
            try:
                os.makedirs(os.path.dirname(dest) or rd, exist_ok=True)
            except (FileExistsError, NotADirectoryError):
                continue                      # a cited path collides with an existing file
            url = f"https://raw.githubusercontent.com/{repo}/{sha}/{path}"
            out = subprocess.run(["curl", "-sL", "-m", "30", url], capture_output=True)
            body = out.stdout
            if out.returncode == 0 and body and not body.startswith(b"404"):
                open(dest, "wb").write(body)
                fetched += 1
                print(f"  {fn[:-3]}: + {path} ({len(body)} b)")
            else:
                skipped += 1
            time.sleep(0.3)
    print(f"fetched {fetched} cited files, {skipped} not retrievable")


if __name__ == "__main__":
    main()

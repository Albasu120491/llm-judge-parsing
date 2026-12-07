#!/usr/bin/env python3
"""Fetch the judge-related source files of each S1 repo via the GitHub tree + raw CDN.

github.com (git clone) is unreachable from this Mac; api.github.com and raw.githubusercontent.com
are fast. For every repo: get the recursive git tree (pinned to the default branch), pick the
files that plausibly contain the judge-reply handling (path score below, capped), and download
them through raw.githubusercontent.com, preserving paths. A .audit_manifest.json records the
branch, tree sha and every fetched file so the audit is reproducible.

Usage:  python3 -I fetch_files.py papers/s1_repos.txt repos/
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

REPO_LIST, REPO_ROOT = sys.argv[1], sys.argv[2]
UA = {"User-Agent": "judge-extraction-audit"}


def curl_json(url, retries=5):
    for attempt in range(retries):
        out = subprocess.run(["curl", "-s", "-m", "60", url], capture_output=True, text=True)
        try:
            d = json.loads(out.stdout)
        except ValueError:
            time.sleep(10 * (attempt + 1))
            continue
        msg = d.get("message") or ""
        if "rate limit" in msg.lower():
            print(f"rate-limited on {url}; sleeping 90 s")
            time.sleep(90)
            continue
        if "Not Found" in msg:                      # wrong ref: caller can try another branch
            return d
        return d
    raise RuntimeError(f"could not fetch {url}")


def branch_of(repo, cached):
    if repo in cached:
        return cached[repo]
    d = curl_json(f"https://api.github.com/repos/{repo}")
    return d.get("default_branch", "main")


def pick(tree):
    """Score paths; keep the plausible judge/eval-handling files."""
    scored = {}
    for entry in tree:
        path = entry.get("path", "")
        if entry.get("type") != "blob" or entry.get("size", 0) > 500_000:
            continue
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".py", ".js", ".ts", ".tsx", ".sh", ".jinja", ".yaml", ".yml", ".md"):
            continue
        low = path.lower()
        s = 0
        for kw, w in (("judge", 4), ("annotat", 3), ("metric", 3), ("grade", 3), ("eval", 1),
                      ("reward", 2), ("prometheus", 4), ("alpaca", 3), ("pairwise", 3), ("scor", 2),
                      ("assess", 3), ("verdict", 4), ("critiqu", 3), ("prefer", 2), ("llm_", 1), ("auto", 1)):
            if kw in low:
                s += w
        name = os.path.basename(low)
        if name in ("readme.md", "readme") or name.startswith("readme."):
            s += 2
        if ext == ".md" and "readme" not in name:
            continue                      # docs other than README are not worth the bytes
        if ext in (".yaml", ".yml", ".sh", ".jinja"):
            s = max(s, 2) if any(k in low for k in ("judge", "eval", "annotat", "metric", "prompt")) else 0
        if s == 0:
            if "/" not in path and ext == ".py":      # top-level helpers
                s = 1
            else:
                continue
        scored[path] = (s, entry["sha"], entry.get("size", 0))
    best = sorted(scored.items(), key=lambda kv: -kv[1][0])[:160]
    return {p: v for p, v in best}


def fetch_file(repo, ref, path, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    url = f"https://raw.githubusercontent.com/{repo}/{ref}/{path}"
    for attempt in range(3):
        out = subprocess.run(["curl", "-sL", "-m", "60", url], capture_output=True)
        if out.returncode == 0 and out.stdout:
            with open(dest, "wb") as f:
                f.write(out.stdout)
            return len(out.stdout)
        time.sleep(5 * (attempt + 1))
    return 0


def main():
    cached = {}
    for fn in sorted(os.listdir(os.path.dirname(REPO_LIST))):
        if fn.startswith("s1_search_") and fn.endswith(".json"):
            for item in json.load(open(os.path.join(os.path.dirname(REPO_LIST), fn))).get("items", []):
                cached[item["full_name"]] = item.get("default_branch")
    repos = [l.strip() for l in open(REPO_LIST) if l.strip()]
    for repo in repos:
        name = repo.replace("/", "_")
        dest_dir = os.path.join(REPO_ROOT, name)
        manifest_path = os.path.join(dest_dir, ".audit_manifest.json")
        if os.path.exists(manifest_path):
            print(f"skip {repo} (manifest present)")
            continue
        branch = branch_of(repo, cached)
        tree = curl_json(f"https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1")
        if "tree" not in tree:
            for alt in ("main", "master", "develop"):
                if alt != branch:
                    tree = curl_json(f"https://api.github.com/repos/{repo}/git/trees/{alt}?recursive=1")
                    if "tree" in tree:
                        branch = alt
                        print(f"NOTE {repo}: used branch {alt}")
                        break
        if "sha" not in tree:
            print(f"MISS {repo}: no tree ({(tree.get('message') or 'unknown')[:80]})")
            continue
        entries = tree.get("tree", [])
        if tree.get("truncated"):
            print(f"NOTE {repo}: tree truncated")
        chosen = pick(entries)
        os.makedirs(dest_dir, exist_ok=True)
        with ThreadPoolExecutor(max_workers=8) as ex:
            sizes = list(ex.map(lambda p: fetch_file(repo, tree["sha"], p, os.path.join(dest_dir, p)), chosen))
        got = sum(1 for s in sizes if s)
        manifest = {"repo": repo, "branch": branch, "tree_sha": tree["sha"], "n_tree_entries": len(entries),
                    "n_chosen": len(chosen), "n_fetched": got, "fetched_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "files": [{"path": p, "blob_sha": v[1], "bytes": v[2]} for p, v in chosen.items()]}
        json.dump(manifest, open(manifest_path, "w"), indent=1)
        print(f"OK {repo}: tree {len(entries)} entries, fetched {got}/{len(chosen)} files "
              f"({sum(sizes) // 1024} KiB, branch {branch}@{tree['sha'][:8]})")
        time.sleep(1)


if __name__ == "__main__":
    main()

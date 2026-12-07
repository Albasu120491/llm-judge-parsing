#!/usr/bin/env python3
"""Turn the S2 paper lists (papers/s2_openreview.json, papers/s2_acl.json) into the deterministic
repo sample of PROTOCOL.md §1: dedupe against S1, sort by (paper_id), keep the first N=40.

Usage:  python3 -I build_s2_repos.py            (writes papers/s2_repos.txt + papers/s2_sample.json)
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PAPERS = os.path.join(os.path.dirname(HERE), "papers")
N = 40

entries = []
for fn, key in (("s2_openreview.json", "openreview"), ("s2_acl.json", "acl")):
    path = os.path.join(PAPERS, fn)
    if not os.path.exists(path):
        continue
    for p in json.load(open(path, encoding="utf-8")):
        urls = p.get("code_urls") or ([p["code_url"]] if p.get("code_url") else [])
        repo = None
        for u in urls:
            m = re.match(r"https?://github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)", u or "")
            if m:
                repo = f"{m.group(1)}/{m.group(2)}"
                break
        if not repo:
            continue
        pid = p.get("anthology_id") or p.get("id") or p.get("title")
        entries.append({"paper_id": pid, "title": p.get("title"), "venue": p.get("venue"),
                        "source": key, "repo": repo, "url": urls[0]})
s1 = {l.strip().lower() for l in open(os.path.join(PAPERS, "s1_repos.txt"), encoding="utf-8") if l.strip()}
seen, sample = set(), []
for e in sorted(entries, key=lambda x: (str(x["paper_id"]), x["repo"])):
    if e["repo"].lower() in s1 or e["repo"].lower() in seen:
        continue
    seen.add(e["repo"].lower())
    sample.append(e)
kept = sample[:N]
with open(os.path.join(PAPERS, "s2_repos.txt"), "w", encoding="utf-8") as f:
    for e in kept:
        f.write(e["repo"] + "\n")
json.dump(kept, open(os.path.join(PAPERS, "s2_sample.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(entries)} paper-repo pairs, {len(sample)} after dedupe against S1/duplicates, kept {len(kept)} (N={N})")
for e in kept[:12]:
    print(f"  {e['paper_id']:<28} {e['repo']:<45} {e['venue']}")

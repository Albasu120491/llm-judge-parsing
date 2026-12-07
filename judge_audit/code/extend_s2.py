#!/usr/bin/env python3
"""Extend the S2 sample to N=40 (PROTOCOL.md §5): the union of the OpenReview and ACL frames,
sorted by paper_id, adding the first entries not already in papers/s2_repos.txt."""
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
        if repo:
            entries.append({"paper_id": p.get("anthology_id") or p.get("id") or p.get("title"),
                            "title": p.get("title"), "venue": p.get("venue"), "repo": repo})
have = {l.strip().lower() for l in open(os.path.join(PAPERS, "s2_repos.txt"), encoding="utf-8") if l.strip()}
seen, add = set(), []
for e in sorted(entries, key=lambda x: str(x["paper_id"])):
    if e["repo"].lower() in have or e["repo"].lower() in seen:
        continue
    seen.add(e["repo"].lower())
    add.append(e)
    if len(have) + len(add) >= N:
        break
with open(os.path.join(PAPERS, "s2_repos.txt"), "a", encoding="utf-8") as f:
    for e in add:
        f.write(e["repo"] + "\n")
json.dump(add, open(os.path.join(PAPERS, "s2_extension.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"sample now {len(have) + len(add)}; added:")
for e in add:
    print(f"  {e['paper_id']:<28} {e['repo']:<40} {e['venue']}")

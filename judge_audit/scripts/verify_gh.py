#!/usr/bin/env python3
"""Strictly re-verify GitHub repo hits from gh_search: README must contain the
paper's arXiv ID, a distinctive mid-title phrase, or the anthology ID."""
import json
import re
import time
import urllib.request

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"
UA = {"User-Agent": "judge-audit/0.1"}


def get(url, tries=2):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(2)
    return None


def title_words(title):
    return re.sub(r"[^a-z0-9 ]", " ", title.lower()).split()


def main():
    cands = {p["anthology_id"]: p for p in json.load(open(f"{BASE}/papers/candidates_judge.json"))}
    arxiv = json.load(open(f"{BASE}/papers/arxiv_map.json"))
    hits = json.load(open(f"{BASE}/papers/gh_search_results.json"))
    out = {}
    for pid, rec in hits.items():
        repo = rec.get("verified")
        if not repo:
            continue
        p = cands[pid]
        tw = title_words(p["title"])
        ax = (arxiv.get(pid, {}).get("arxiv_id") or "").split("v")[0]
        frags = [" ".join(tw[2:10]), " ".join(tw[-7:])]
        rm = None
        for br in ("main", "master"):
            rm = get(f"https://raw.githubusercontent.com/{repo}/{br}/README.md", tries=1)
            if rm:
                break
        if not rm:
            out[pid] = {"repo": repo, "verified": False, "reason": "no README"}
            continue
        rm_l = rm.lower()
        why = None
        if ax and ax in rm:
            why = f"arXiv id {ax} in README"
        elif any(f and f in rm_l for f in frags if len(f.split()) >= 6):
            why = "distinctive title fragment in README"
        elif p["anthology_id"] in rm:
            why = "anthology id in README"
        out[pid] = {"repo": repo, "verified": bool(why), "reason": why}
        print(f"{pid} {repo} -> {why or 'UNVERIFIED'}", flush=True)
    json.dump(out, open(f"{BASE}/papers/gh_verified.json", "w"), indent=1)
    print(f"verified strictly: {sum(1 for v in out.values() if v['verified'])}/{len(out)}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Final patch: verify 3 guessed repos, patch outputs, print stats."""
import json
import time
import urllib.request

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"
UA = {"User-Agent": "judge-audit/0.1"}

GUESSES = [
    ("2025.findings-acl.547", "QwenLM/Process-Reward-Models", "2501.07301"),
    ("2024.emnlp-main.427", "syr-cn/uni_attack", "2402.14016"),
    ("2025.acl-long.34", "maybelthy/JuStRank", "2412.09569"),
]


def get(url):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return None


def main():
    raw = json.load(open(f"{BASE}/papers/s2_acl_raw.json"))
    filt = json.load(open(f"{BASE}/papers/s2_acl.json"))
    byid = {e["anthology_id"]: e for e in raw}
    added = []
    for pid, repo, ax in GUESSES:
        rm = None
        for br in ("main", "master"):
            rm = get(f"https://raw.githubusercontent.com/{repo}/{br}/README.md")
            if rm:
                break
        if rm and ax in rm:
            e = byid.get(pid)
            if e and not e.get("code_url"):
                e["code_url"] = f"https://github.com/{repo}"
                e["code_source"] = "guessed known repo, verified via README arXiv-id match"
                added.append(pid)
                print(f"VERIFIED {pid} -> {repo} (arXiv {ax} in README)")
        else:
            print(f"NOT VERIFIED {pid} -> {repo} (no README match)")
    if added:
        fids = {e["anthology_id"] for e in filt}
        for pid in added:
            if pid not in fids:
                filt.append(byid[pid])
        json.dump(raw, open(f"{BASE}/papers/s2_acl_raw.json", "w"), indent=1)
        json.dump(filt, open(f"{BASE}/papers/s2_acl.json", "w"), indent=1)
    # stats
    print(f"\nraw: {len(raw)}  with code: {sum(1 for e in raw if e['code_url'])}")
    print(f"filtered: {len(filt)}")
    from collections import Counter
    cv = Counter(e["venue"] for e in filt)
    for k, v in sorted(cv.items()):
        print(f"  {k}: {v}")
    csrc = Counter((e.get('code_source') or 'none').split(' (')[0].split(':')[0] for e in filt)
    print("code sources:", dict(csrc))
    print("\nTop 12 filtered by S2 citations:")
    for e in sorted(filt, key=lambda x: -(x.get("citations_s2") or 0))[:12]:
        print(f"  {(e.get('citations_s2') or 0):>5}  {e['anthology_id']}  {e['title'][:75]}")


if __name__ == "__main__":
    main()

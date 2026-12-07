#!/usr/bin/env python3
"""Find GitHub repos for candidate papers lacking code URLs, using the GitHub
search API (repo name/description), then verify via README content match."""
import json
import os
import re
import time
import urllib.parse
import urllib.request

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"
UA = {"User-Agent": "judge-audit/0.1", "Accept": "application/vnd.github+json"}
JUDGE_FALSE = {"2024.findings-emnlp.210", "2025.acl-long.361",
               "2025.emnlp-main.417", "2025.findings-naacl.80"}
MANUAL_CODE = {"2024.acl-long.776", "2025.findings-acl.1161"}
OUT = f"{BASE}/papers/gh_search_results.json"


def get(url, tries=2):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(3)
    return None


def search_repos(q):
    url = ("https://api.github.com/search/repositories?q="
           + urllib.parse.quote(q) + "&per_page=5")
    data = get(url)
    if not data:
        return []
    try:
        items = json.loads(data).get("items", [])
    except Exception:
        return []
    return [(it["full_name"], it.get("description") or "") for it in items]


def fetch_readme(full_name):
    for br in ("main", "master"):
        d = get(f"https://raw.githubusercontent.com/{full_name}/{br}/README.md", tries=1)
        if d:
            return d
    return None


def valid_lp_urls(page):
    out = []
    for u in (page.get("github_urls") or []):
        u2 = u.rstrip("/.,;)")
        parts = u2.split("github.com/")[1].split("/")
        if len(parts) >= 2 and parts[1]:
            out.append(u2)
    return out


def title_words(title):
    return re.sub(r"[^a-z0-9 ]", " ", title.lower()).split()


def main():
    cands = {p["anthology_id"]: p for p in json.load(open(f"{BASE}/papers/candidates_judge.json"))}
    pages = {r["anthology_id"]: r for r in json.load(open(f"{BASE}/papers/pages_parsed.json"))}
    arxiv = json.load(open(f"{BASE}/papers/arxiv_map.json"))
    done = {}
    if os.path.exists(OUT):
        done = json.load(open(OUT))

    def has_code(pid):
        if valid_lp_urls(pages.get(pid, {})):
            return True
        if pid in MANUAL_CODE:
            return True
        if arxiv.get(pid, {}).get("github_urls"):
            return True
        return False

    no_code = [pid for pid, p in cands.items()
               if pid not in JUDGE_FALSE and not has_code(pid)]
    print(f"papers without code: {len(no_code)}", flush=True)
    results = done
    for i, pid in enumerate(no_code):
        if pid in results and results[pid].get("tried"):
            continue
        title = cands[pid]["title"]
        tw = title_words(title)
        frag = " ".join(tw[:6])
        queries = [f'"{frag}"']
        m = re.match(r'^["\u201c\u201d\']*([^:\u201c\u201d"]{2,40})["\u201c\u201d\']*\s*:', title)
        if m:
            name = m.group(1).strip()
            if 2 <= len(name) <= 40:
                queries.append(name)
        rec = {"queries": [], "verified": None, "search_hits": [], "tried": True}
        for q in queries:
            hits = search_repos(q)
            rec["queries"].append(q)
            rec["search_hits"] += [h[0] for h in hits]
            ax = (arxiv.get(pid, {}).get("arxiv_id") or "").split("v")[0]
            for full_name, desc in hits[:4]:
                rm = fetch_readme(full_name)
                if rm:
                    rm_l = rm.lower()
                    if (ax and ax in rm) or (frag and frag in rm_l):
                        rec["verified"] = full_name
                        break
                # fallback: description contains 5+ title words
                dl = (desc or "").lower()
                if sum(1 for w in tw[:8] if w in dl) >= 5:
                    rec["verified"] = full_name
                    rec["via"] = "description match"
                    break
            if rec["verified"]:
                break
            time.sleep(7)
        results[pid] = rec
        status = rec["verified"] or "-"
        print(f"{i+1}/{len(no_code)} {pid} {status}", flush=True)
        if (i + 1) % 10 == 0:
            json.dump(results, open(OUT, "w"), indent=1)
    json.dump(results, open(OUT, "w"), indent=1)
    nv = sum(1 for v in results.values() if v.get("verified"))
    print(f"DONE verified={nv}")


if __name__ == "__main__":
    main()

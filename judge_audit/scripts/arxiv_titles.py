#!/usr/bin/env python3
"""Query arXiv API by paper title for each candidate; record arXiv id, comment,
abstract, and any github URLs found in the arXiv abstract/comment."""
import difflib
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"
NS = {"a": "http://www.w3.org/2005/Atom", "ax": "http://arxiv.org/schemas/atom"}
GH = re.compile(r'https?://github\.com/[A-Za-z0-9_.\-/]+')


def norm(t):
    t = re.sub(r"[^a-z0-9 ]", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()


def fetch(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "judge-audit/0.1"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(5)
    return None


def query_arxiv(title):
    q = 'ti:"%s"' % title
    url = ("https://export.arxiv.org/api/query?search_query="
           + urllib.parse.quote(q) + "&max_results=8")
    data = fetch(url)
    if not data:
        return []
    root = ET.fromstring(data)
    out = []
    for e in root.findall("a:entry", NS):
        t = "".join(e.find("a:title", NS).itertext())
        aid = e.find("a:id", NS).text.split("/abs/")[-1]
        c = e.find("ax:comment", NS)
        s = e.find("a:summary", NS)
        out.append({
            "arxiv_id": aid,
            "arxiv_title": re.sub(r"\s+", " ", t).strip(),
            "comment": re.sub(r"\s+", " ", c.text).strip() if c is not None and c.text else None,
            "summary": re.sub(r"\s+", " ", s.text).strip() if s is not None and s.text else None,
        })
    return out


def main():
    cands = json.load(open(f"{BASE}/papers/candidates_judge.json"))
    results = {}
    for i, p in enumerate(cands):
        pid, title = p["anthology_id"], p["title"]
        entries = query_arxiv(title)
        best, ratio = None, 0.0
        nt = norm(title)
        for e in entries:
            r = difflib.SequenceMatcher(None, nt, norm(e["arxiv_title"])).ratio()
            if r > ratio:
                best, ratio = e, r
        if best and ratio >= 0.85:
            ghs = GH.findall((best.get("summary") or "") + " " + (best.get("comment") or ""))
            ghs = [g.rstrip(".,;)") for g in ghs
                   if "acl-org" not in g and len(g.split("github.com/")[1].split("/")) >= 2]
            results[pid] = {
                "matched": True, "ratio": round(ratio, 3),
                "arxiv_id": best["arxiv_id"], "arxiv_title": best["arxiv_title"],
                "comment": best["comment"],
                "github_urls": sorted(set(ghs)),
            }
            status = f"HIT {best['arxiv_id']}" + (f" GH:{sorted(set(ghs))}" if ghs else "")
        else:
            results[pid] = {"matched": False, "ratio": round(ratio, 3)}
            status = "MISS"
        print(f"{i+1}/{len(cands)} {pid} {status}", flush=True)
        time.sleep(3.2)
        if (i + 1) % 25 == 0:
            json.dump(results, open(f"{BASE}/papers/arxiv_map.json", "w"), indent=1)
    json.dump(results, open(f"{BASE}/papers/arxiv_map.json", "w"), indent=1)
    n_match = sum(1 for v in results.values() if v.get("matched"))
    n_gh = sum(1 for v in results.values() if v.get("github_urls"))
    print(f"DONE matched={n_match} with_github={n_gh}")


if __name__ == "__main__":
    main()

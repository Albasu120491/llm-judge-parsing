#!/usr/bin/env python3
"""RSI-related paper notes from the OpenReview search API, tabulated by venue status.

Usage: openreview_venues.py <out.json>   (writes raw-ish records + per-term venue tallies)
Endpoint is the same one judge_audit/fetch_openreview.py used; it 429s under load,
so requests are spaced and limited to two pages per term.
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter

TERMS = [
    "recursive self-improvement",
    "self-improving agent",
    "self-improving language model",
    "self-evolving agent",
    "self-modifying agent",
    "AI scientist",
    "automated AI research",
    "Godel Machine",
]
BASE = "https://api2.openreview.net/notes/search"
MAIN = re.compile(r"(ICLR|NeurIPS|ICML)\.cc/(\d{4})/Conference")
REVIEW_MARKERS = {"rating", "confidence", "summary", "strengths", "weaknesses", "questions",
                  "soundness", "presentation", "contribution"}


def val(content, key):
    v = content.get(key)
    return v.get("value") if isinstance(v, dict) else v


def fetch(term, offset):
    url = BASE + "?" + urllib.parse.urlencode({"term": term, "limit": 1000, "offset": offset})
    req = urllib.request.Request(url, headers={"User-Agent": "topic-screen/0.1"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                raise
            print(f"  retry {term!r} offset={offset}: {e!r}", file=sys.stderr)
            time.sleep(15 * (attempt + 1))


def status(venue, venueid):
    v = (venue or "").lower()
    vid = venueid or ""
    if any(k in v for k in ("withdrawn", "desk rejected", "rejected")):
        return "rejected/withdrawn"
    if "submission" in v or "submitted to" in v:
        return "submission (not accepted)"
    if MAIN.match(vid):
        m = MAIN.match(vid)
        return f"ACCEPTED main {m.group(1)} {m.group(2)}"
    if "workshop" in vid.lower() or "workshop" in v:
        return "accepted workshop"
    if not v or "corr" in v or "arxiv" in v:
        return "preprint/none"
    return "other venue"


def main():
    out = {"source": BASE, "terms": {}}
    seen = {}
    for term in TERMS:
        notes, count = [], None
        for page in range(2):
            data = fetch(term, page * 1000)
            count = data.get("count")
            batch = data.get("notes", [])
            notes += batch
            if len(batch) < 1000 or (page + 1) * 1000 >= (count or 0):
                break
            time.sleep(4)
        time.sleep(4)
        papers = []
        for n in notes:
            c = n.get("content") or {}
            title = val(c, "title")
            if not isinstance(title, str) or val(c, "abstract") is None:
                continue
            if REVIEW_MARKERS & set(c.keys()):
                continue
            venue, vid = val(c, "venue"), val(c, "venueid")
            rec = {"id": n.get("id"), "forum": n.get("forum"), "title": title, "venue": venue,
                   "venueid": vid, "status": status(venue, vid), "cdate": n.get("cdate"),
                   "keywords": val(c, "keywords"), "abstract": val(c, "abstract")}
            papers.append(rec)
            seen[n.get("id")] = rec
        tallies = Counter(p["status"] for p in papers)
        out["terms"][term] = {"api_count": count, "fetched_notes": len(notes),
                              "paper_notes": len(papers), "status_tally": dict(tallies)}
        print(f"{term!r}: api_count={count} paper_notes={len(papers)} -> {dict(tallies)}", flush=True)
    out["unique_papers"] = list(seen.values())
    main_acc = sorted([p for p in seen.values() if p["status"].startswith("ACCEPTED main")],
                      key=lambda p: (p["status"], p["title"]))
    out["accepted_main_list"] = main_acc
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print("\nunique paper notes:", len(seen), "| accepted main-conference:", len(main_acc))


if __name__ == "__main__":
    main()

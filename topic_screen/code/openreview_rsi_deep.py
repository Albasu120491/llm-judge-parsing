#!/usr/bin/env python3
"""Deeper pages for the single term 'recursive self-improvement' (the openreview_venues.py
run only took the first 2,000 relevance-ranked notes). Keeps paper-type notes whose title or
abstract contains the phrase. Stops early on HTTP 429.
Usage: openreview_rsi_deep.py <out.json>
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter

TERM = "recursive self-improvement"
PAGES = 12           # up to 12,000 notes
BASE = "https://api2.openreview.net/notes/search"
PHRASE = re.compile(r"recursiv\w*\s+self[-\s]?improv", re.I)
REVIEW_MARKERS = {"rating", "confidence", "summary", "strengths", "weaknesses", "questions",
                  "soundness", "presentation", "contribution"}


def val(content, key):
    v = content.get(key)
    return v.get("value") if isinstance(v, dict) else v


def fetch(offset):
    url = BASE + "?" + urllib.parse.urlencode({"term": TERM, "limit": 1000, "offset": offset})
    req = urllib.request.Request(url, headers={"User-Agent": "topic-screen/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main():
    seen, per_page, stopped = {}, [], None
    for page in range(PAGES):
        try:
            data = fetch(page * 1000)
        except Exception as e:  # noqa: BLE001
            stopped = f"page {page}: {e!r}"
            break
        notes = data.get("notes", [])
        kept = 0
        for n in notes:
            c = n.get("content") or {}
            title = val(c, "title")
            if not isinstance(title, str) or val(c, "abstract") is None or REVIEW_MARKERS & set(c):
                continue
            if not PHRASE.search(title + "\n" + (val(c, "abstract") or "")):
                continue
            seen[n["id"]] = {"id": n["id"], "title": title, "venue": val(c, "venue"),
                             "venueid": val(c, "venueid"), "keywords": val(c, "keywords"),
                             "abstract": val(c, "abstract")}
            kept += 1
        per_page.append({"offset": page * 1000, "notes": len(notes), "strict_new_ids_total": len(seen)})
        print(f"page {page}: notes={len(notes)} cumulative strict={len(seen)}", flush=True)
        if len(notes) < 1000 or (page + 1) * 1000 >= (data.get("count") or 0):
            break
        time.sleep(4)
    tally = Counter((p["venue"] or "")[:48] for p in seen.values())
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump({"term": TERM, "pages": per_page, "stopped_early": stopped,
                   "venue_tally": dict(tally), "papers": list(seen.values())}, f,
                  indent=2, ensure_ascii=False)
    print("\nstopped_early:", stopped, "| strict-matching papers:", len(seen))
    for k, v in tally.most_common(20):
        print(f"  {v:4d}  {k}")


if __name__ == "__main__":
    main()

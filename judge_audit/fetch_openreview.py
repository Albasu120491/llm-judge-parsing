#!/usr/bin/env python3
"""Fetch OpenReview search results for LLM-as-a-judge terms, parse into structured records."""
import json, re, urllib.request, urllib.parse, sys

TERMS = [
    "llm-as-a-judge",
    "LLM judge",
    "judge evaluation",
]
PAGES = 3  # pages per term
LIMIT = 1000

def fetch(term, limit=LIMIT, offset=0):
    url = "https://api2.openreview.net/notes/search?" + urllib.parse.urlencode(
        {"term": term, "limit": limit, "offset": offset})
    req = urllib.request.Request(url, headers={"User-Agent": "judge-audit/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def val(content, key):
    """OpenReview v2 content values are dicts like {'value': ...}; v1 plain."""
    v = content.get(key)
    if isinstance(v, dict):
        return v.get("value")
    return v

GITHUB_RE = re.compile(r"https?://(?:www\.)?(?:github\.com|gitlab\.com)/[^\s\)\]\"'<>]+", re.I)

def extract_code(note):
    """Find code URLs in content fields and abstract."""
    urls = []
    content = note.get("content") or {}
    for key in ("code", "rep_code", "reproducibility_code", "code_url"):
        v = val(content, key)
        if isinstance(v, str):
            urls += GITHUB_RE.findall(v)
    abstr = val(content, "abstract") or ""
    if isinstance(abstr, str):
        urls += GITHUB_RE.findall(abstr)
    # also scan other string content fields for github links
    for k, v in content.items():
        if k in ("abstract",):
            continue
        raw = val(content, k)
        if isinstance(raw, str) and len(raw) < 3000:
            for u in GITHUB_RE.findall(raw):
                if "github.com" in u or "gitlab.com" in u:
                    urls.append(u)
    # dedup, strip trailing punctuation
    out = []
    seen = set()
    for u in urls:
        u = u.rstrip(".,;)")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out

def is_paper_note(note):
    """Paper submission notes have a title + abstract and an invitation like .../Submission or .../Blind_Submission."""
    content = note.get("content") or {}
    title = val(content, "title")
    abstr = val(content, "abstract")
    inv = note.get("invitations") or []
    inv_s = " ".join(inv) if isinstance(inv, list) else str(inv)
    if not title or not isinstance(title, str):
        return False
    # reviews have title too ("A rigorous study...") — distinguish via fields
    review_markers = {"rating", "confidence", "summary", "strengths", "weaknesses",
                      "questions", "soundness", "presentation", "contribution"}
    if review_markers & set(content.keys()):
        return False
    if abstr is None:
        return False
    return True

def venue_info(note):
    content = note.get("content") or {}
    v = val(content, "venue")
    vid = val(content, "venueid")
    if v is None or vid is None:
        v = v or note.get("venue")
        vid = vid or note.get("venueid")
    return v, vid

def main():
    all_notes = {}  # id -> note
    term_counts = {}
    for t in TERMS:
        got = 0
        for page in range(PAGES):
            try:
                data = fetch(t, offset=page * LIMIT)
            except Exception as e:
                print(f"ERROR fetching {t} offset={page*100}: {e}", file=sys.stderr)
                break
            notes = data.get("notes", [])
            got += len(notes)
            for n in notes:
                all_notes[n.get("id")] = n
            if not notes:
                break
        term_counts[t] = {"api_count": data.get("count"), "fetched": got} if got else None
        print(f"term={t!r}: api count={data.get('count')} fetched={got} total_unique={len(all_notes)}")

    records = []
    for nid, n in all_notes.items():
        content = n.get("content") or {}
        title = val(content, "title")
        if not is_paper_note(n):
            continue
        v, vid = venue_info(n)
        abstr = val(content, "abstract") or ""
        invs = n.get("invitations") or []
        records.append({
            "id": nid,
            "title": title,
            "venue": v,
            "venueid": vid,
            "invitations": invs,
            "forum": n.get("forum"),
            "forum_url": f"https://openreview.net/forum?id={n.get('forum')}" if n.get("forum") else
                          (f"https://openreview.net/forum?id={nid}" if nid else None),
            "abstract_snippet": (abstr[:300] if isinstance(abstr, str) else None),
            "code_urls": extract_code(n),
            "keywords": val(content, "keywords"),
            "cdate": n.get("cdate"),
            "mdate": n.get("mdate"),
        })

    with open(sys.argv[1], "w") as f:
        json.dump(records, f, indent=2)
    with open(sys.argv[2], "w") as f:
        json.dump({"date": "2026-12-04", "api": "https://api2.openreview.net/notes/search",
                   "terms": term_counts, "unique_notes": len(all_notes),
                   "paper_like": len(records)}, f, indent=2)
    print(f"paper-like notes: {len(records)} (of {len(all_notes)} unique notes)")
    from collections import Counter
    print(Counter([r["venue"] for r in records]).most_common(40))

if __name__ == "__main__":
    main()

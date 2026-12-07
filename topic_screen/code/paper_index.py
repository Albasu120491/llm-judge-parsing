#!/usr/bin/env python3
"""Compact title index over Paper Copilot paper lists (no abstracts, no authors).

Usage: paper_index.py <out.json> <paperlist1.json> [<paperlist2.json> ...]
Then query it with titles_by_keyword.py.
"""
import json
import os
import re
import sys

FILE_RE = re.compile(r"^(iclr|nips|neuripsis|neurips|icml)(\d{4})\.json$", re.I)


def norm_status(raw):
    s = (raw or "").lower()
    if "desk" in s:
        return "desk-rejected"
    if "withdraw" in s:
        return "withdrawn"
    if "reject" in s:
        return "rejected"
    if "accept" in s or s in ("poster", "oral", "spotlight", "yes"):
        if "oral" in s and "poster" not in s:
            return "oral"
        if "spotlight" in s and "poster" not in s:
            return "spotlight"
        return "poster"
    return "unresolved"


def mean_rating(r):
    v = r.get("rating_avg")
    if isinstance(v, str) and v.startswith("["):
        try:
            x = json.loads(v)[0]
            return float(x) if isinstance(x, (int, float)) else None
        except Exception:  # noqa: BLE001
            return None
    return None


def main():
    out, files = [], sys.argv[2:]
    for path in files:
        m = FILE_RE.match(os.path.basename(path))
        if not m:
            continue
        venue = {"nips": "NeurIPS"}.get(m.group(1).lower(), m.group(1).upper())
        key = f"{venue} {m.group(2)}"
        for r in json.load(open(path, encoding="utf-8")):
            if not isinstance(r, dict) or not r.get("title") or not str(r.get("track", "main")).startswith("main"):
                continue
            out.append({"v": key, "s": norm_status(str(r.get("status", ""))), "t": r["title"],
                        "k": re.sub(r"\s+", " ", str(r.get("keywords") or "").lower()),
                        "a": re.sub(r"\s+", " ", (r.get("primary_area") or "").lower()),
                        "r": mean_rating(r), "i": r.get("id")})
        print("indexed", key, flush=True)
    json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
    print("records:", len(out))


if __name__ == "__main__":
    main()

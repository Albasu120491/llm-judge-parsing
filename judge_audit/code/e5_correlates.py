#!/usr/bin/env python3
"""E5: correlates of fragile verdict extraction (audit.csv + sampling metadata).

Fragility (binary: main-path extraction in the fragile family) against venue year (S2),
stratum, and stars (S1/S2 where known from the GitHub search caches). Fisher exact /
Mann-Whitney; nothing fancier is justified at n=62.

Usage:  python3 -I e5_correlates.py
"""
import csv
import json
import math
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FRAGILE = {"whole_substring", "first_json", "prefix", "prefix_exact", "whole_regex"}


def head(v):
    m = re.match(r"^([a-z_:0-9\-]+)", v or "")
    return (m.group(1) if m else (v or "").split("（")[0].split("(")[0].strip()) or "n/a"


def stars_of():
    out = {}
    papers = os.path.join(ROOT, "papers")
    for fn in os.listdir(papers):
        if fn.startswith("s1_search_") and fn.endswith(".json"):
            for it in json.load(open(os.path.join(papers, fn))).get("items", []):
                out[it["full_name"]] = it.get("stargazers_count")
    for fn in ("s2_sample.json", "s2_extension.json"):
        p = os.path.join(papers, fn)
        if os.path.exists(p):
            for e in json.load(open(p)):
                out[e["repo"]] = None
    return out


def years_of():
    out = {}
    papers = os.path.join(ROOT, "papers")
    for fn in ("s2_sample.json", "s2_extension.json"):
        p = os.path.join(papers, fn)
        if os.path.exists(p):
            for e in json.load(open(p)):
                m = re.search(r"(20\d\d)", str(e.get("venue") or ""))
                out[e["repo"]] = int(m.group(1)) if m else None
    return out


def rates(rows):
    n = len(rows)
    f = sum(1 for r in rows if head(r.get("extraction_class") or "") in FRAGILE or head(r.get("extraction_class") or "") == "multiple")
    return n, f, (f / n if n else float("nan"))


def main():
    rows = list(csv.DictReader(open(os.path.join(ROOT, "results", "audit.csv"), encoding="utf-8")))
    years = years_of()
    stars = stars_of()
    print(f"n={len(rows)} repos")
    for label, group in (("S1 (influential)", [r for r in rows if r["stratum"] == "S1"]),
                         ("S2 (papers)", [r for r in rows if r["stratum"] == "S2"])):
        n, f, rate = rates(group)
        print(f"{label}: {f}/{n} fragile ({100 * rate:.0f}%)")
    # venue year within S2
    by_year = {}
    for r in rows:
        if r["stratum"] != "S2":
            continue
        y = years.get(r.get("repo", "").replace("_", "/", 1).rstrip(".md"))
        if y:
            by_year.setdefault(y, []).append(r)
    for y in sorted(by_year):
        n, f, rate = rates(by_year[y])
        print(f"S2 venue year {y}: {f}/{n} fragile ({100 * rate:.0f}%)")
    # stars (where known)
    known = [(r, stars.get(r.get("repo", "").replace("_", "/", 1))) for r in rows]
    known = [(r, s) for r, s in known if s]
    if known:
        known.sort(key=lambda rs: rs[1])
        half = len(known) // 2
        for label, part in ((f"fewer stars (<= {known[half - 1][1]}★)", known[:half]),
                            (f"more stars (>= {known[half][1]}★)", known[half:])):
            n, f, rate = rates([r for r, _ in part])
            print(f"{label}: {f}/{n} fragile ({100 * rate:.0f}%)")


if __name__ == "__main__":
    main()

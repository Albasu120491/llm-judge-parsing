#!/usr/bin/env python3
"""Consolidate the per-repo coding files (results/repos/*.md) into results/audit.csv and the
headline counts. The .md files follow code/CODING_GUIDE.md, so the fields are parsed, not
re-typed: the CSV cannot drift from the evidence files.

Usage:  python3 -I consolidate.py          (writes results/audit.csv, prints the summary)
"""
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPOS = os.path.join(os.path.dirname(HERE), "results", "repos")
OUT = os.path.join(os.path.dirname(HERE), "results", "audit.csv")
FIELDS = ["repo", "stratum", "paper_or_purpose", "judge_model_default", "extraction_class",
          "failure_behavior", "logs_raw", "extraction_tests", "notes"]
FRAGILE = {"whole_substring", "first_json", "prefix", "prefix_exact", "whole_regex"}
SILENT = {"default", "default:0", "default:count-as-wrong", "skip", "mixed"}


def parse_md(path):
    text = open(path, encoding="utf-8").read()
    rec = {"file": os.path.basename(path)}
    for line in text.splitlines():
        m = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if m and m.group(1) in [f for f in FIELDS if f != "notes"] + ["evidence"]:
            rec[m.group(1)] = m.group(2).strip()
    notes = re.search(r"^notes: >-\n((?:    .*\n?)*)", text, re.M)
    if notes:
        rec["notes"] = " ".join(l.strip() for l in notes.group(1).splitlines())
    return rec


def main():
    rows = []
    for fn in sorted(os.listdir(REPOS)):
        if fn.endswith(".md"):
            rows.append(parse_md(os.path.join(REPOS, fn)))
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file"] + FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    n = len(rows)
    by = lambda k: {}  # noqa: E731
    def bucket(key):
        """Canonical bucket of a coding value: the leading code word, or its Chinese-free head."""
        out = []
        for r in rows:
            v = r.get(key) or "n/a"
            m = re.match(r"^([a-z_:0-9\-]+)", v)
            out.append(m.group(1) if m else v.split("（")[0].split("(")[0].strip() or "n/a")
        return out

    def counts(key):
        c = {}
        for v in bucket(key):
            c[v] = c.get(v, 0) + 1
        return dict(sorted(c.items(), key=lambda kv: -kv[1]))

    print(f"{n} repos coded (details in {os.path.relpath(OUT, os.path.dirname(HERE))})\n")
    print("extraction_class:")
    for k, v in counts("extraction_class").items():
        print(f"  {v:>3}  {k}")
    print("\nfailure_behavior:")
    for k, v in counts("failure_behavior").items():
        print(f"  {v:>3}  {k}")
    print("\nlogs_raw:")
    for k, v in counts("logs_raw").items():
        print(f"  {v:>3}  {k}")
    print("\nextraction_tests:")
    for k, v in counts("extraction_tests").items():
        print(f"  {v:>3}  {k}")
    classes = bucket("extraction_class")
    fragile = sum(1 for v in classes if v in FRAGILE)
    behs = bucket("failure_behavior")
    silent = sum(1 for v in behs if v.startswith("default") or v in ("skip", "mixed", "none"))
    logs = bucket("logs_raw")
    nolog = sum(1 for v in logs if v in ("no", "n/a"))
    notest = sum(1 for v in bucket("extraction_tests") if v != "yes")
    print(f"\nHEADLINE (n={n}): fragile text extraction {fragile} ({100 * fragile / n:.0f}%); "
          f"silent default/skip on parse failure {silent} ({100 * silent / n:.0f}%); "
          f"raw judge replies not logged {nolog} ({100 * nolog / n:.0f}%); "
          f"no extraction tests {notest} ({100 * notest / n:.0f}%)")


if __name__ == "__main__":
    main()

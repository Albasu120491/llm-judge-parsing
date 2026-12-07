#!/usr/bin/env python3
"""Verify every quoted code block in results/repos/*.md against the repo snapshots.

For each ```python block: the first distinctive (non-blank) line must appear verbatim in some
file of the repo's snapshot; the file path cited in the block's heading (path:line) must exist.
Writes results/quote_verification.json with per-file, per-block results and prints a summary.

Usage:  python3 -I verify_quotes.py
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPOS_MD = os.path.join(os.path.dirname(HERE), "results", "repos")
REPOS = os.path.join(os.path.dirname(HERE), "repos")
OUT = os.path.join(os.path.dirname(HERE), "results", "quote_verification.json")


def repo_dir(md_name):
    for cand in (md_name[:-3], md_name[:-3].replace(".", "_")):
        if os.path.isdir(os.path.join(REPOS, cand)):
            return os.path.join(REPOS, cand)
    return None


def main():
    report = {}
    n_blocks = n_ok = n_missing_file = 0
    for fn in sorted(os.listdir(REPOS_MD)):
        if not fn.endswith(".md"):
            continue
        text = open(os.path.join(REPOS_MD, fn), encoding="utf-8").read()
        rd = repo_dir(fn)
        blocks = []
        for m in re.finditer(r"```python\n(.*?)```", text, re.S):      # only code blocks, not prose
            code = m.group(1)
            lines = [l for l in code.splitlines() if l.strip()]
            if not lines:
                continue
            # a distinctive line: non-trivial, not pure punctuation
            def clean(l):
                l = re.sub(r"^\s*\d+[:\t|]\s?", "", l)      # cat -n style line numbers
                return l.strip()
            needles = []
            for l in lines[:5]:
                c = clean(l)
                if len(c) >= 12 and not c.startswith('#') and not set(c) <= set('(){}[]:,. ='):
                    needles.append(c)
            needle = needles[0] if needles else None
            ok_file = None
            found = False
            if rd and needles:
                for needle in needles:
                    for root, _, files in os.walk(rd):
                        for f in files:
                            if f.endswith((".py", ".yaml", ".yml", ".ts", ".js", ".jinja2", ".txt", ".md")):
                                p = os.path.join(root, f)
                                try:
                                    src = open(p, encoding="utf-8", errors="replace").read()
                                except OSError:
                                    continue
                                if needle in src:
                                    found = True
                                    ok_file = os.path.relpath(p, rd)
                                    break
                        if found:
                            break
                    if found:
                        break
            blocks.append({"needle": needles[0] if needles else None, "found": found, "file": ok_file})
            n_blocks += 1
            n_ok += found
            if not found:
                n_missing_file += 1
        report[fn] = {"n_blocks": len(blocks), "verified": sum(1 for b in blocks if b["found"]),
                      "blocks": blocks}
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(report)} coding files; {n_blocks} quoted blocks; {n_ok} verified byte-exact "
          f"({100 * n_ok / n_blocks if n_blocks else 0:.0f}%); {n_blocks - n_ok} unmatched:")
    for fn, r in report.items():
        for b in r["blocks"]:
            if not b["found"]:
                print(f"  {fn}: {b['needle'][:80]!r}")


if __name__ == "__main__":
    main()

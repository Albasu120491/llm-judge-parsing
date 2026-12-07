#!/usr/bin/env python3
"""Print the primary-area table from keyword_table.py output (compact form).

Usage: area_table.py <keyword_table.json>
ICLR 2025/2026: valid main-track submissions (accepted + rejected + withdrawn) / acceptance % of valid.
ICLR 2027: under review (withdrawn in brackets). ICML / NeurIPS: accepted main-track papers only.
"""
import json
import sys

ACC = ("accepted-poster", "accepted-oral", "accepted-spotlight")
OTHER = ["NeurIPS 2025", "ICML 2025", "ICML 2026"]


def main():
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    rows = []
    for a, cols in d["areas"].items():
        valid = lambda y: sum(n for s, n in cols.get(y, {}).items() if s in ACC or s in ("rejected", "withdrawn"))
        acc = lambda y: sum(cols.get(y, {}).get(s, 0) for s in ACC)
        if valid("ICLR 2026") < 300 and acc("ICML 2026") < 25 and acc("NeurIPS 2025") < 150:
            continue
        c27 = cols.get("ICLR 2027", {})
        cells = [f"{valid(y)}/{100*acc(y)/valid(y):.0f}%" if valid(y) else "-" for y in ("ICLR 2025", "ICLR 2026")]
        cells.append(f"{c27.get('unresolved', 0)} (+{c27.get('withdrawn', 0)} wd)" if c27 else "-")
        cells += [str(acc(y)) if acc(y) else "-" for y in OTHER]
        rows.append((valid("ICLR 2026") + acc("ICML 2026") * 12 + acc("NeurIPS 2025") * 8, a, cells))
    print(f"{'primary area':66s}" + "".join(f"{y:>22s}" for y in ("ICLR 2025", "ICLR 2026", "ICLR 2027", *OTHER)))
    for _, a, cells in sorted(rows, reverse=True):
        print(f"{a[:66]:66s}" + "".join(f"{x:>22s}" for x in cells))


if __name__ == "__main__":
    main()

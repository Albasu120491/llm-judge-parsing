#!/usr/bin/env python3
"""Strict (title/abstract) keyword tally over openreview_rsi.json, plus accepted-paper titles.

Usage: analyze_openreview.py <openreview_rsi.json> [<mode>]
mode = "tally" (default) | "titles" | "safety"
"""
import json
import re
import sys
from collections import Counter, defaultdict

FAMILIES = {
    "rsi_phrase": r"recursiv\w*\s+self[-\s]?improv",
    "self_improving": r"self[-\s]?improving|self[-\s]?improvement",
    "self_evolving": r"self[-\s]?evolv",
    "self_modifying": r"self[-\s]?modif\w*",
    "automated_research": (r"AI\s+scientist|automated\s+(AI\s+)?research|autonomous\s+research|AI\s+R&D"
                           r"|AI\s+research\s+agent|automated\s+(scientific\s+)?discovery|autoresearch"),
    "godel_evolve": r"G[öo]del\s+machine|AlphaEvolve|OpenEvolve|Darwin\s+G",
}
SAFETY = re.compile(r"safety|alignment|misalignment|reward hack|oversight|monitor|corrigib|scheming|"
                    r"loss of control|sandbagging|deceptiv|sabotag|control eval|interpret", re.I)
RX = {k: re.compile(v, re.I) for k, v in FAMILIES.items()}
CONF = re.compile(r"(ICLR|NeurIPS|ICML)\.cc/(\d{4})/Conference")


def conf_year(p):
    m = CONF.match(p.get("venueid") or "")
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"(ICLR|NeurIPS|ICML)\s+(\d{4})", p.get("venue") or "")
    return (m.group(1), m.group(2)) if m else (None, None)


def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    papers = data["unique_papers"]
    mode = sys.argv[2] if len(sys.argv) > 2 else "tally"
    hits = defaultdict(list)
    for p in papers:
        text = (p["title"] or "") + "\n" + (p["abstract"] or "")
        for fam, rx in RX.items():
            if rx.search(text):
                hits[fam].append(p)
    if mode == "tally":
        print("strict = family regex found in title or abstract; counts are papers, by venue status")
        print(f"{'family':20s} {'all':>5s} {'acc_main':>8s} {'workshop':>8s} {'subm':>6s} {'rej/wd':>7s} {'safety%':>8s}")
        for fam, ps in hits.items():
            st = Counter(p["status"] for p in ps)
            acc = sum(v for k, v in st.items() if k.startswith("ACCEPTED main"))
            sub = st["submission (not accepted)"]
            rej = st["rejected/withdrawn"]
            sf = sum(1 for p in ps if SAFETY.search((p["title"] or "") + "\n" + (p["abstract"] or "")))
            print(f"{fam:20s} {len(ps):5d} {acc:8d} {st['accepted workshop']:8d} {sub:6d} {rej:7d} {100*sf/len(ps):7.0f}%")
        print("\nper family x conference-year: accepted_main / visible submissions / rejected|withdrawn")
        for fam, ps in hits.items():
            cells = defaultdict(lambda: [0, 0, 0])
            for p in ps:
                c, y = conf_year(p)
                if not c:
                    continue
                key = f"{c} {y}"
                if p["status"].startswith("ACCEPTED main"):
                    cells[key][0] += 1
                elif p["status"] == "submission (not accepted)":
                    cells[key][1] += 1
                elif p["status"] == "rejected/withdrawn":
                    cells[key][2] += 1
            row = "  ".join(f"{k}:{v[0]}/{v[1]}/{v[2]}" for k, v in sorted(cells.items(), key=lambda kv: (kv[0].split()[1], kv[0])) if k.split()[1] in ("2025", "2026"))
            print(f"  {fam:18s} {row}")
    elif mode == "titles":
        want = sys.argv[3] if len(sys.argv) > 3 else None
        safety_only = len(sys.argv) > 4 and sys.argv[4] == "safety"
        rows = []
        for fam, ps in hits.items():
            if want and fam != want:
                continue
            for p in ps:
                if not p["status"].startswith("ACCEPTED main"):
                    continue
                if safety_only and not SAFETY.search((p["title"] or "") + "\n" + (p["abstract"] or "")):
                    continue
                rows.append((fam, p["status"].replace("ACCEPTED main ", ""), p["title"], p["id"]))
        seen = set()
        for fam, cy, title, pid in sorted(rows, key=lambda r: (r[1], r[0])):
            if pid in seen:
                continue
            seen.add(pid)
            print(f"[{cy}] ({fam}) {title}  <{pid}>")
        print("unique accepted main-conference papers:", len(seen))


if __name__ == "__main__":
    main()

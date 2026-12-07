#!/usr/bin/env python3
"""Author-assigned primary areas and keywords per venue-year, from Paper Copilot paper lists.

Cleaner than abstract regex: both fields are chosen by the authors. Only keywords that
mention a safety-ish term are kept (KEEP below) so the output stays small.

Usage: keyword_table.py <out.json> <paperlist1.json> [<paperlist2.json> ...]
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

FILE_RE = re.compile(r"^(iclr|nips|neurips|icml)(\d{4})\.json$", re.I)
KEEP = re.compile(
    r"safety|safe\b|align|oversight|control|monitor|interpret|jailbr|hack|red.?team|decept|sandbag|corrigib"
    r"|schem|existential|catastroph|govern|guardrail|refus|harm|risk|trust|responsib|ethic|fairness|privacy"
    r"|backdoor|poison|steer|probe|circuit|persona|sabotag|shutdown|malicious|adversarial|injection|agent"
    r"|unlearn|hallucinat|truthful|sycophan|human feedback|RLHF|reward model|weak-to-strong|scaling law|forecast"
    r"|benchmark|evaluation|LLM-as-a-judge|watermark|deepfake|robust", re.I)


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
            return "accepted-oral"
        if "spotlight" in s and "poster" not in s:
            return "accepted-spotlight"
        return "accepted-poster"
    return "unresolved"


def main():
    out_path, files = sys.argv[1], sys.argv[2:]
    areas = defaultdict(lambda: defaultdict(Counter))
    kws = defaultdict(lambda: defaultdict(Counter))
    for path in files:
        m = FILE_RE.match(os.path.basename(path))
        if not m:
            continue
        venue = {"nips": "NeurIPS"}.get(m.group(1).lower(), m.group(1).upper())
        key = f"{venue} {m.group(2)}"
        for r in json.load(open(path, encoding="utf-8")):
            if not isinstance(r, dict) or not r.get("title") or not str(r.get("track", "main")).startswith("main"):
                continue
            st = norm_status(str(r.get("status", "")))
            pa = re.sub(r"\s+", " ", (r.get("primary_area") or "").strip().lower()) or "(none)"
            areas[pa][key][st] += 1
            seen = set()
            for k in re.split(r"[;,]", str(r.get("keywords") or "")):
                k = re.sub(r"\s+", " ", k).strip().lower()
                if k and k not in seen and KEEP.search(k):
                    seen.add(k)
                    kws[k][key][st] += 1
        print("done", key, flush=True)
    json.dump({"areas": {a: {k: dict(v) for k, v in c.items()} for a, c in areas.items()},
               "keywords": {k: {y: dict(v) for y, v in c.items()} for k, c in kws.items()}},
              open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

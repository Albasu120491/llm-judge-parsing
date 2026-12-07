#!/usr/bin/env python3
"""Parse ACL Anthology event XML files; extract main+findings papers for
2024-2025 ACL/EMNLP/NAACL; flag abstracts mentioning LLM-as-a-judge."""
import json
import re
import sys
import xml.etree.ElementTree as ET

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"

FILES = [
    "2024.acl", "2024.emnlp", "2024.naacl", "2024.findings",
    "2025.acl", "2025.emnlp", "2025.naacl", "2025.findings",
]

# (collection, volume) in scope -> human venue label
IN_SCOPE = {
    ("2024.acl", "long"): "ACL 2024 main (long papers)",
    ("2024.acl", "short"): "ACL 2024 main (short papers)",
    ("2024.emnlp", "main"): "EMNLP 2024 main",
    ("2024.naacl", "long"): "NAACL 2024 main (long papers)",
    ("2024.naacl", "short"): "NAACL 2024 main (short papers)",
    ("2024.findings", "acl"): "Findings of ACL 2024",
    ("2024.findings", "emnlp"): "Findings of EMNLP 2024",
    ("2024.findings", "naacl"): "Findings of NAACL 2024",
    ("2025.acl", "long"): "ACL 2025 main (long papers)",
    ("2025.acl", "short"): "ACL 2025 main (short papers)",
    ("2025.emnlp", "main"): "EMNLP 2025 main",
    ("2025.naacl", "long"): "NAACL 2025 main (long papers)",
    ("2025.naacl", "short"): "NAACL 2025 main (short papers)",
    ("2025.findings", "acl"): "Findings of ACL 2025",
    ("2025.findings", "emnlp"): "Findings of EMNLP 2025",
    ("2025.findings", "naacl"): "Findings of NAACL 2025",
}

JUDGE_PATTERNS = [
    r'llm[-\s]?as[-\s]?a[-\s]?judge',
    r'llms?\s+as\s+judges?',
    r'as\s+an?\s+(?:llm|gpt|large language model|lm)\s+(?:judge|evaluator|annotator)',
    r'(?:gpt-?4o?|chatgpt|claude|gemini|strong(?:er)?\s+llms?|large language models?|lms?)\s+as\s+(?:the\s+)?(?:judge|evaluator|annotator)',
    r'llm[-\s]judges?',
    r'judge\s+(?:llms?|models?|model)',
    r'judg(?:e|es|ed|ing)\s+(?:by|with|using)\s+(?:an?\s+)?(?:llm|gpt|large language|lm)',
    r'llm[-\s]based\s+evaluator',
    r'llm\s+evaluators?',
    r'llms?\s+as\s+evaluators',
    r'as\s+a\s+judge',
    r'auto(?:matic|mated)\s+(?:[^.]{0,50})?(?:judge|judges)',
    r'judg\w*\s+(?:the\s+)?(?:quality|evaluation|evaluat)',
    r'(?:meta|peer)\s+judg',
]
JUDGE_RE = re.compile("|".join(JUDGE_PATTERNS), re.IGNORECASE)


def text_of(el):
    return "".join(el.itertext()).strip() if el is not None else ""


def main():
    papers = []
    per_vol = {}
    for f in FILES:
        tree = ET.parse(f"{BASE}/papers/xml_{f}.xml")
        root = tree.getroot()
        coll = root.get("id")
        for vol in root.findall("volume"):
            vid = vol.get("id")
            key = (coll, vid)
            per_vol[f"{coll}-{vid}"] = 0
            if key not in IN_SCOPE:
                continue
            vol_label = IN_SCOPE[key]
            vol_id_full = f"{coll}-{vid}"
            for p in vol.findall("paper"):
                pid = p.get("id")
                full_id = pid if ("." in pid) else f"{vol_id_full}.{pid}"
                title = text_of(p.find("title"))
                abstract = text_of(p.find("abstract"))
                per_vol[vol_id_full] += 1
                m = JUDGE_RE.search(abstract) if abstract else None
                papers.append({
                    "anthology_id": full_id,
                    "title": title,
                    "venue": vol_label,
                    "volume_id": vol_id_full,
                    "abstract": abstract,
                    "judge_match": m.group(0) if m else None,
                })
    flagged = [p for p in papers if p["judge_match"]]
    print(f"total in-scope papers: {len(papers)}")
    for k in sorted(per_vol):
        print(f"  {k}: {per_vol[k]} papers")
    print(f"flagged (judge mention in abstract): {len(flagged)}")
    with open(f"{BASE}/papers/candidates_dump.json", "w") as fh:
        json.dump(papers, fh, indent=1)
    # review list: id \t title \t matched phrase
    with open(f"{BASE}/papers/candidates_judge.txt", "w") as fh:
        for p in flagged:
            fh.write(f"{p['anthology_id']}\t{p['title'][:95]}\t{p['judge_match']}\n")
    json.dump(flagged, open(f"{BASE}/papers/candidates_judge.json", "w"), indent=1)
    print("wrote candidates_dump.json, candidates_judge.txt, candidates_judge.json")


if __name__ == "__main__":
    main()

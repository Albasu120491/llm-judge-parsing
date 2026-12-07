#!/usr/bin/env python3
"""Build s2_acl_raw.json and s2_acl.json from all collected data."""
import json
import re

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"

# Manual determinations from abstract review (overrides for regex matches)
JUDGE_FALSE = {
    "2024.findings-emnlp.210": "judging refers to summary quality assessment by trained NLI detector, no LLM judge",
    "2025.acl-long.361": "judge = legal judgment prediction task domain, not LLM-as-a-judge evaluation",
    "2025.emnlp-main.417": "judgments are human preference judgments; VLMs are the evaluated subject",
    "2025.findings-naacl.80": "automatic and human judgements not stated to be LLM judges",
}
# Papers that only mention/survey LLM-judging without using it in their own experiments
NOT_MAIN_METRIC = {
    "2025.findings-acl.664": "meta-science survey; measures rise of LLMs-as-evaluators as a trend, does not use one",
    "2025.emnlp-main.138": "position/survey paper on LLM-as-a-judge, no judge-based experiments of its own",
    "2024.findings-emnlp.969": "survey of role-playing/personalization; LLM-as-a-judge mentioned only in passing",
}
# Manually verified repos (verified via README fetch, title match)
MANUAL_CODE = {
    "2024.acl-long.776": {"url": "https://github.com/OpenLMLab/LEval",
                          "source": "known repo verified via raw README (title match)"},
    "2025.findings-acl.1161": {"url": "https://github.com/anaryegen/counter-argument-generation",
                               "source": "landing page abstract (URL split by space); verified via raw README"},
}
# normalize: strip trailing slash
VOLUME_TO_VENUE = {
    "2024.acl-long": "ACL 2024 main (long papers)",
    "2024.acl-short": "ACL 2024 main (short papers)",
    "2024.emnlp-main": "EMNLP 2024 main",
    "2024.naacl-long": "NAACL 2024 main (long papers)",
    "2024.naacl-short": "NAACL 2024 main (short papers)",
    "2024.findings-acl": "Findings of ACL 2024",
    "2024.findings-emnlp": "Findings of EMNLP 2024",
    "2024.findings-naacl": "Findings of NAACL 2024",
    "2025.acl-long": "ACL 2025 main (long papers)",
    "2025.acl-short": "ACL 2025 main (short papers)",
    "2025.emnlp-main": "EMNLP 2025 main",
    "2025.naacl-long": "NAACL 2025 main (long papers)",
    "2025.naacl-short": "NAACL 2025 main (short papers)",
    "2025.findings-acl": "Findings of ACL 2025",
    "2025.findings-emnlp": "Findings of EMNLP 2025",
    "2025.findings-naacl": "Findings of NAACL 2025",
}


def norm_url(u):
    u = u.rstrip("/.,;)")
    return u


def main():
    cands = json.load(open(f"{BASE}/papers/candidates_judge.json"))
    pages = {r["anthology_id"]: r for r in json.load(open(f"{BASE}/papers/pages_parsed.json"))}
    try:
        arxiv = json.load(open(f"{BASE}/papers/arxiv_map.json"))
    except FileNotFoundError:
        arxiv = {}
    try:
        s2 = json.load(open(f"{BASE}/papers/s2_map.json"))
    except FileNotFoundError:
        s2 = {}
    try:
        ghv = json.load(open(f"{BASE}/papers/gh_verified.json"))
    except FileNotFoundError:
        ghv = {}

    raw = []
    for p in cands:
        pid = p["anthology_id"]
        vol = p["volume_id"]
        page = pages.get(pid, {})
        venue = VOLUME_TO_VENUE.get(vol, vol)
        # judge_in_abstract determination
        if pid in JUDGE_FALSE:
            jib = False
        elif p.get("judge_match"):
            jib = True
        else:
            jib = None
        # code url
        code_url, code_source = None, None
        lp_urls = []
        for u in (page.get("github_urls") or []):
            u2 = norm_url(u)
            parts = u2.split("github.com/")[1].split("/")
            if len(parts) >= 2 and parts[1]:
                lp_urls.append(u2)
        if lp_urls:
            code_url, code_source = lp_urls[0], "anthology landing page abstract"
        elif pid in MANUAL_CODE:
            code_url = MANUAL_CODE[pid]["url"]
            code_source = MANUAL_CODE[pid]["source"]
        else:
            a = arxiv.get(pid, {})
            gh = [norm_url(u) for u in (a.get("github_urls") or [])]
            if gh:
                code_url, code_source = gh[0], "arXiv page (comment/abstract)"
            elif ghv.get(pid, {}).get("verified"):
                code_url = "https://github.com/" + ghv[pid]["repo"]
                code_source = "GitHub repo search + README verification (" + ghv[pid]["reason"] + ")"
        entry = {
            "anthology_id": pid,
            "title": p["title"],
            "venue": venue,
            "judge_in_abstract": jib,
            "code_url": code_url,
            "source_how_found": "ACL Anthology per-event metadata XML (2024/2025), abstract regex flag for LLM-judge terms; landing page fetched to confirm venue",
            "code_source": code_source,
            "arxiv_id": (arxiv.get(pid, {}).get("arxiv_id") or s2.get(pid, {}).get("arxiv")),
            "citations_s2": (s2.get(pid, {}) or {}).get("citations"),
        }
        if pid in JUDGE_FALSE:
            entry["note"] = JUDGE_FALSE[pid]
        raw.append(entry)

    # filtered subset
    filtered = []
    for e in raw:
        if not e["judge_in_abstract"]:
            continue
        if not e["code_url"]:
            continue
        if e["anthology_id"] in NOT_MAIN_METRIC:
            e.setdefault("note", NOT_MAIN_METRIC[e["anthology_id"]])
            continue
        filtered.append(e)

    json.dump(raw, open(f"{BASE}/papers/s2_acl_raw.json", "w"), indent=1)
    json.dump(filtered, open(f"{BASE}/papers/s2_acl.json", "w"), indent=1)
    print(f"raw: {len(raw)} entries")
    print(f"judge_in_abstract true: {sum(1 for e in raw if e['judge_in_abstract'])}")
    print(f"with code_url: {sum(1 for e in raw if e['code_url'])}")
    print(f"filtered (s2_acl.json): {len(filtered)}")
    no_code = [e for e in raw if e["judge_in_abstract"] and not e["code_url"]]
    print(f"judge=true, no code yet: {len(no_code)}")
    for e in sorted(no_code, key=lambda x: -(x.get('citations_s2') or 0))[:40]:
        print(f"  {e['anthology_id']}\t{e['title'][:70]}\t{e.get('arxiv_id')}")


if __name__ == "__main__":
    main()

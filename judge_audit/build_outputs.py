#!/usr/bin/env python3
"""Assemble papers/s2_openreview_raw.json, papers/s2_openreview.json from fetched data."""
import json, re

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"
recs = json.load(open('/tmp/or_stage4.json'))
full_abs = json.load(open('/tmp/or_full_abs.json'))

# ---------- raw file ----------
raw_fields = ["id", "title", "venue", "venueid", "venue_year", "venue_status",
              "invitations", "forum", "forum_url", "abstract_snippet", "code_urls", "keywords"]
raw_out = []
for r in recs:
    raw_out.append({k: r.get(k) for k in raw_fields})
raw_out.sort(key=lambda r: (r.get("venue_status") or "", r.get("venue") or "", r.get("title") or ""))
with open(f"{BASE}/papers/s2_openreview_raw.json", "w") as f:
    json.dump(raw_out, f, indent=2, ensure_ascii=False)
print("raw records:", len(raw_out))

# ---------- filtered file ----------
# Papers hand-reviewed (title + full abstract + code link) that plausibly use an
# LLM as an automatic judge for a MAIN evaluation metric.
INCLUDE = {
    "EvraGsaDEp": "GPT4-Judge adopted as automatic metric for instruction-following decline after watermarking",
    "83MHhk3lny": "LLM-as-a-judge multi-agent framework for MT evaluation (M-MAD)",
    "l2W0q7f9JI": "key-point-based LLM evaluation (LLM-as-a-judge) to score benchmark responses",
    "T9emQxBOnX": "generative LLM evaluator built on the LLM-as-a-judge paradigm (Praetor)",
    "dCk8nJ7Uw8": "benchmarks 8 LLMs as judges; LLMs-as-the-Judge is the evaluation method",
    "dLLAFt81Q0": "automated LLM debate judge (Debatrix)",
    "dLc3jVZ7QP": "LLM-based MD-Judge used as evaluator for attack-enhanced QA pairs",
    "CI4f9L2FzS": "trains LLMs to judge RAG outputs (judge-consistency, ConsJudge)",
    "SlRtFwBdzP": "empirical study of LLM-as-a-judge biases of large reasoning models",
    "drdrFhKYjP": "benchmark testing whether LLM evaluators can judge role-play (PersonaEval)",
    "nScmo8x3yZ": "ranks adversarial prompts with reward-model / Llama Guard / LLM-as-a-judge scoring",
    "RfUzQ0tixj": "meta-evaluation of metrics; LLM-as-a-Judge used to evaluate systems on the benchmark",
    "9WjoHI44Gf": "evaluation pipeline uses multiple LLM-as-a-judge setups and prompts (medical chatbots)",
    "gtkFw6sZGS": "Auto-J: 13B generative judge for evaluating alignment",
    "HZVIQE1MsJ": "trains an LLM-as-a-Judge with contrastive judgment pairs (Con-J)",
    "E8gYIrbP00": "measures effectiveness of automatic evaluation incl. LLM-as-a-Judge vs human labels",
    "J4xLuCt2kg": "empirical analysis of uncertainty of LLM evaluators (LLM-as-a-Judge paradigm)",
    "zJjzNj6QUe": "lightweight LLM as the judge for automated evaluation (RocketEval)",
    "G0dksFayVq": "benchmark for evaluating LLM-based judges (JudgeBench)",
    "bqwh9DQVlA": "tests LLM-as-a-Judge qualification; LLM-judge semantic-similarity scoring",
    "ovxjoJvPCg": "LLMs as automated evaluators; mitigating self-preference bias",
    "6BpKATZQd8": "tailored LLM-as-a-Judge strategies to evaluate open-ended outputs",
    "iYLOh41doC": "LLM-as-a-judge predictions used as one of the evaluated similarity measurements",
    "t8Okk2PRWU": "LLM-judged innovation measured and contrasted with objective metrics",
    "AUaW6DS9si": "Agent-as-a-Judge framework automatically assessing answer correctness/attribution",
    "P3JBBnh10z": "model-as-a-judge: Large Audio Language Model assesses TTS speech quality",
    "nEvQ95xgaR": "RJScore: LLM-based metric using judge models with confidence and threshold calibration",
    "woQKlen8EI": "benchmark evaluating multimodal judges (incl. LLM-as-judges) for T2I generation",
    "fAjbYBmonr": "LLM-as-a-Judge pipeline used for scalable failure annotation of multi-agent systems",
    "GjqowJ5fSu": "arena evaluation coupled with LLM-as-a-judge; surrogate judge trained to predict it",
    "gcAGeE8Cch": "MLLM jury-and-judge chain-of-thought identifies toxic data (Refer-Judge)",
    "2KKqp7MWJM": "LLM-evaluator framework for human-level safety/security evaluation of agents",
    "qXiTFAgEx4": "novel LLM-as-a-judge workflow for evaluating visualizations (AstroVisBench)",
    "t5CKY0oUgZ": "rubricized LLM judging with dual-judge scoring for world-model evaluation items",
    "gzX840IFM4": "LLM-as-a-Judge composite is one of the main evaluation metrics for moral steering",
    "HK2BZhqEjg": "StrongREJECT-style LLM-as-judge scores jailbreak attack success",
    "dUHRkgPMej": "multiple LLM judges classify REFUSAL/NON-REFUSAL; judge fidelity validated on human labels",
}

JUDGE_PAT = re.compile(r'(LLMs?[- ]as[- ]a[- ]?[Jj]udge|LLMs?[- ]as[- ]the[- ][Jj]udge|LLM ?[Jj]udg\w*|[Mm]odel[- ]as[- ]a[- ]?[Jj]udge|[Aa]gent[- ]as[- ]a[- ]?[Jj]udge|automated judge|LLM(?:-based)? (?:evaluator|evaluation|grader|assessor)|GPT[- ]?\d?[- ]?[Jj]udg|judge model|reward model)', re.I)

def evidence(r):
    ab = full_abs.get(r['id']) or r.get('abstract_snippet') or ''
    ab = ab.replace('\u2011', '-').replace('\u2010', '-')
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', ab) if s.strip()]
    judg = [s for s in sents if re.search(r'judg', s, re.I)]
    if judg:
        return judg[:2]
    other = [s for s in sents if JUDGE_PAT.search(s)]
    return other[:2]

filtered = []
for r in recs:
    if r['id'] not in INCLUDE:
        continue
    assert r.get('code_urls'), f"no code for {r['id']}"
    primary = r['code_urls'][0].rstrip('.,;)}')
    urls = [u.rstrip('.,;)}') for u in r['code_urls']]
    filtered.append({
        "id": r["id"],
        "title": r["title"],
        "venue": r["venue"],
        "venueid": r["venueid"],
        "venue_year": r["venue_year"],
        "venue_status": r["venue_status"],
        "forum_id": r["forum"],
        "forum_url": r["forum_url"],
        "abstract_snippet": r["abstract_snippet"],
        "code_url": primary,
        "code_urls": urls,
        "llm_judge_evidence": evidence(r),
        "llm_judge_note": INCLUDE[r["id"]],
        "keywords": r.get("keywords"),
    })
filtered.sort(key=lambda r: (r["venue_year"], r["venue"] or "", r["title"] or ""))
with open(f"{BASE}/papers/s2_openreview.json", "w") as f:
    json.dump(filtered, f, indent=2, ensure_ascii=False)
print("filtered records:", len(filtered))
from collections import Counter
print(Counter(r["venue"] for r in filtered).most_common())
noev = [r["title"] for r in filtered if not r["llm_judge_evidence"]]
print("filtered without auto-extracted evidence:", noev)

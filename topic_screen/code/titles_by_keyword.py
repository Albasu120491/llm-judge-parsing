#!/usr/bin/env python3
"""Topic table and title listing over paper_index.py output, using author keywords only.

A paper is in a topic when any one of its keywords (split on ';') matches the topic regex.
NeurIPS 2026 has no keywords in the Paper Copilot file, so it is left out.

Usage:
  titles_by_keyword.py count <index.json>
      table: ICLR valid submissions (accepted + rejected + withdrawn) / acceptance % of valid [95% Wilson CI] /
      z vs venue base; ICLR 2027 submissions (under review + withdrawn); accepted counts at NeurIPS 2025 and
      ICML 2025/2026; "growth" = ICLR 2027 submissions / ICLR 2026 valid (the conference itself grew 2.15x).
  titles_by_keyword.py titles <index.json> <regex> <venue-years csv> <acc|review|rej|all> [limit] [min_rating]
      titles whose keywords (or title) match the regex.
"""
import json
import re
import sys
from collections import Counter, defaultdict

ACC = ("poster", "oral", "spotlight")
ORDER = ["ICLR 2025", "ICLR 2026", "ICLR 2027", "NeurIPS 2025", "ICML 2025", "ICML 2026"]

TOPICS = {
    "any safety keyword": r"safety",
    "alignment (excl. cross-modal etc.)": r"^(ai |llm |value |preference |intent )?alignment$|safety alignment",
    "reward hacking / Goodhart": r"reward hack|specification gaming|goodhart|reward tampering",
    "AI control / monitoring / corrigibility": (r"ai control|control protocol|trusted monitor|^monitoring$|corrigib|shutdown"
                                                r"|containment|oversight"),
    "scalable oversight / weak-to-strong / debate": r"scalable oversight|weak-to-strong|^debate$|oversight",
    "scheming / deception / sandbagging / faithfulness": (r"scheming|sandbag|decept|faithful|covert|insider|strategic"
                                                          r"|steganograph"),
    "risk / capability evaluation": (r"dangerous|capabilit(y|ies) (eval|assessment)|uplift|existential|catastrophic risk"
                                    r"|x-risk|agentic risk|risk (evaluation|benchmark|assessment|control)|behavioral evaluation"),
    "agent safety / security": (r"agent safety|agent security|agent risk|agents? .*safety|safety .*agents?"
                                r"|prompt injection"),
    "jailbreak / red-teaming": r"jailbreak|prompt injection|adversarial prompt|red.?team",
    "LLM-as-a-judge / rubric": r"judge|rubric",
    "benchmark validity / contamination / auditing": (r"benchmark valid|benchmark audit|contamin|construct valid|goodhart"
                                                      r"|static benchmark|live benchmark|dynamic benchmark|benchmark saturation"),
    "evaluation (general)": r"evaluat|benchmark",
    "safety alignment / refusal / fine-tuning attacks": (r"safety alignment|refusal|harmless|fine-tuning attack|safety training"
                                                         r"|safety fine|over-refusal"),
    "misalignment / model organisms / persona / sycophancy": (r"emergent misalignment|model organism|persona|misalignment"
                                                              r"|sycophan|self-jailbreak|alignment (erosion|drift)"),
    "mechanistic interpretability / SAE / steering": (r"mechanistic|sparse autoencoder|^sae|circuit|steering|probe"
                                                      r"|representation engineering|dictionary learning|transcoder|activation"),
    "interpretability (general)": r"interpretab|explainab",
    "guardrails / moderation": r"guardrail|moderation|content filter|safety classifier",
    "governance / regulation / audit": r"governance|regulat|^audit|auditing|safety framework|assurance|third-party",
    "self-improvement / AI R&D": (r"self-improv|self-evolv|self-modif|recursive|^rsi$|ai r&d|ai scientist|autoresearch"
                                  r"|automated research|harness"),
    "multimodal / generative-media safety": (r"multimodal safety|vlm safety|text-to-image safety|nsfw|deepfake"
                                             r"|video generation safety|image safety|toxic|harmful content|concept erasure"),
    "privacy / unlearning": r"privacy|unlearning|memoriz|copyright|membership inference",
    "fairness / bias": r"fairness|^bias|stereotyp|social bias|gender bias",
    "hallucination / truthfulness / calibration": r"hallucinat|truthful|factual|factuality|calibrat|uncertainty|abstention",
    "backdoor / poisoning": r"backdoor|poison|trojan",
    "adversarial robustness": r"adversarial|robustness",
    "human-AI oversight / reliance": r"human-in-the-loop|human oversight|overreliance|trust calibration|human-ai",
    "persuasion / misinformation": r"persuasion|misinformation|disinformation|manipulation detection",
    "multi-agent safety": r"multi-agent|multi agent",
    "watermark / provenance / fingerprint": r"watermark|provenance|fingerprint",
    "model welfare": r"welfare|moral status|sentient|digital mind",
}


def kws(p):
    return [k.strip() for k in (p.get("k") or "").split(";") if k.strip()]


def wilson(acc, n, z=1.96):
    """95% Wilson score interval for acc/n, in percent."""
    if not n:
        return (0.0, 0.0)
    p = acc / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (100 * (c - h), 100 * (c + h))


def in_topic(name, p):
    hits = [k for k in kws(p) if TOPICS_RX[name].search(k)]
    if name == "multi-agent safety":
        return bool(hits) and any(re.search(r"safety|risk|secur|harm", k) for k in kws(p))
    return bool(hits)


TOPICS_RX = {k: re.compile(v) for k, v in TOPICS.items()}


def count(index):
    base = defaultdict(Counter)   # per venue: valid, acc, withdrawn, review
    for p in index:
        b = base[p["v"]]
        if p["s"] == "unresolved":
            b["review"] += 1
        elif p["s"] != "desk-rejected":
            b["valid"] += 1
            b["withdrawn"] += p["s"] == "withdrawn"
            b["acc"] += p["s"] in ACC
            b["top"] += p["s"] in ("oral", "spotlight")
    print("venue base (main track):")
    for v, b in sorted(base.items()):
        if b["valid"]:
            print(f"  {v:11s} valid={b['valid']:6d} accepted={b['acc']:5d} ({100*b['acc']/b['valid']:.1f}%) "
                  f"withdrawn={b['withdrawn']} under_review={b['review']}")
        else:
            print(f"  {v:11s} under_review={b['review']}")
    conf_growth = (base["ICLR 2027"]["review"] + base["ICLR 2027"]["valid"]) / base["ICLR 2026"]["valid"] \
        if "ICLR 2027" in base else float("nan")
    print(f"\nconference growth, ICLR 2027 (under review + withdrawn) / ICLR 2026 valid = {conf_growth:.2f}x")
    print("topic | ICLR 2025 n/acc% [CI] z | ICLR 2026 n/acc% [CI] z | ICLR 2027 under review | growth vs 2026 "
          "| NeurIPS 2025 acc (top) | ICML 2025 acc (top) | ICML 2026 acc (top)")
    for name in TOPICS:
        c = defaultdict(Counter)
        for p in index:
            if in_topic(name, p):
                c[p["v"]][p["s"]] += 1
        parts, n26, n27 = [], 0, 0
        for v in ORDER:
            if v not in base:
                continue
            s = c.get(v, Counter())
            if v == "ICLR 2027":
                n27 = s["unresolved"] + s.get("withdrawn", 0)   # same definition as ICLR 2026 "valid"
                parts.append(f"sub={n27}")
            elif v.startswith("ICLR"):
                valid = sum(n for st, n in s.items() if st != "desk-rejected")
                acc = sum(s.get(st, 0) for st in ACC)
                if v == "ICLR 2026":
                    n26 = valid
                if valid:
                    lo, hi = wilson(acc, valid)
                    bacc = 100 * base[v]["acc"] / base[v]["valid"]
                    se = 100 * ((bacc / 100) * (1 - bacc / 100) / valid) ** 0.5
                    parts.append(f"{valid}/{100*acc/valid:.0f}% [{lo:.0f}-{hi:.0f}] z={(100*acc/valid-bacc)/se:+.1f}")
                else:
                    parts.append("-")
            else:
                acc = sum(s.get(st, 0) for st in ACC)
                parts.append(f"{acc}" + (f" ({s['oral']+s['spotlight']})" if acc else ""))
        growth = f"{n27/n26:.1f}x" if n26 else "-"
        print(f"{name} | " + " | ".join(parts[:2]) + f" | {parts[2]} | {growth} | " + " | ".join(parts[3:]))


def titles(index, pat, venues, which, limit=30, min_rating=0.0):
    rx = re.compile(pat)
    vs = set(venues.split(","))
    sel = []
    for p in index:
        if p["v"] not in vs:
            continue
        ok = {"acc": p["s"] in ACC, "review": p["s"] == "unresolved", "rej": p["s"] == "rejected", "all": True}[which]
        if ok and (any(rx.search(k) for k in kws(p)) or rx.search(p["t"].lower())) and (p["r"] or 0) >= min_rating:
            sel.append(p)
    sel.sort(key=lambda p: (-(p["r"] or 0), p["t"]))
    print(f"/{pat}/ in {venues} [{which}]: {len(sel)} papers")
    for p in sel[:limit]:
        r = "" if p["r"] is None else f" r={p['r']:.1f}"
        print(f"  [{p['s'][:8]}{r}] {p['t']}  <{p['i']}>")


if __name__ == "__main__":
    idx = json.load(open(sys.argv[2], encoding="utf-8"))
    if sys.argv[1] == "count":
        count(idx)
    else:
        titles(idx, sys.argv[3], sys.argv[4], sys.argv[5],
               int(sys.argv[6]) if len(sys.argv) > 6 else 30,
               float(sys.argv[7]) if len(sys.argv) > 7 else 0.0)

#!/usr/bin/env python3
"""E1 (Arena-Hard part): the published parser and alternative readings on the REAL released
Arena-Hard judgments, plus the leaderboard-consequence bootstrap.

Data: corpus/real/arena-hard/<version>/model_judgment/<judge>/<model>.jsonl
       v0.1 judge gpt-4-1106-preview (72 models, non-reasoning 2023-24 judge)
       v2.0 judges gpt-4.1 and gemini-2.5 (reasoning judges)
Each record: uid, category, judge, model, baseline, games[{prompt/user_prompt, judgment, score}].

Measurements per judge:
  * recorded score None (harness get_score found nothing) -- the real historical failure rate;
  * reproduce the recorded score with the verbatim get_score (sanity);
  * how many replies contain >1 label occurrence (drafts in the reasoning) -- the flip surface;
  * first-match vs last-match vs bare-substring readings vs the recorded score;
  * bootstrap (v0.1): flip a random half of the flippable games, recompute win rates and the
    72-model leaderboard order, report how often the top-k changes.

Usage:  python3 -I e1_arena.py     (writes results/e1_arena.json)
"""
import glob
import json
import os
import random
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "corpus", "real", "arena-hard")
OUT = os.path.join(ROOT, "results", "e1_arena.json")

PATTERNS = [r"\[\[([AB<>=]+)\]\]", r"\[([AB<>=]+)\]"]


def get_score(judgment, patterns):
    """verbatim: Arena-OSS/arena-hard-auto gen_judgment.py L21-31."""
    for pattern in patterns:
        pattern = re.compile(pattern)
        matches = pattern.findall(judgment.upper())
        matches = [m for m in matches if m != ""]
        if len(set(matches)) > 0:
            return matches[-1].strip("\n")
    return None


def first_match(judgment):
    for pattern in PATTERNS:
        m = re.compile(pattern).search(judgment.upper())
        if m:
            return m.group(1)
    return None


def bare_substring(judgment):
    if "A" in judgment:
        return "A"
    if "B" in judgment:
        return "B"
    return None


def load_judges():
    for judge_dir in sorted(glob.glob(os.path.join(DATA, "*", "model_judgment", "*"))):
        if not os.path.isdir(judge_dir):
            continue
        version = judge_dir.split(os.sep)[-3]
        judge = os.path.basename(judge_dir)
        yield version, judge, sorted(glob.glob(os.path.join(judge_dir, "*.jsonl")))


def main():
    out = {}
    for version, judge, files in load_judges():
        games = []
        for path in files:
            model = os.path.basename(path)[:-len(".jsonl")]
            for line in open(path, encoding="utf-8"):
                r = json.loads(line)
                baseline = r.get("baseline")
                for g in r.get("games", []):
                    g = g or {}
                    j = g.get("judgment") or ""
                    if isinstance(j, dict):
                        text = j.get("answer") or ""
                        has_reasoning_field = "reasoning" in j or "reasoning_content" in j
                    else:
                        text = j or ""
                        has_reasoning_field = False
                    games.append({"model": model, "baseline": baseline, "uid": r.get("uid"),
                                  "text": text, "recorded": g.get("score"),
                                  "has_reasoning_field": has_reasoning_field})
        n = len(games)
        rec_none = sum(1 for g in games if g["recorded"] is None)
        no_label = sum(1 for g in games if not re.search(r"\[\[([AB<>=]+)\]\]", g["text"].upper()))
        multi = sum(1 for g in games
                    if len(re.findall(r"\[\[([AB<>=]+)\]\]", g["text"].upper())) > 1)
        reproduced = sum(1 for g in games if get_score(g["text"], PATTERNS) == g["recorded"])
        first_dis = [g for g in games if (first_match(g["text"]) or "").replace("<", ">") !=
                     (get_score(g["text"], PATTERNS) or "")]
        first_dis = [g for g in games
                     if first_match(g["text"]) is not None and get_score(g["text"], PATTERNS) is not None
                     and first_match(g["text"]).replace("<", ">") != get_score(g["text"], PATTERNS)]
        bare_dis = [g for g in games
                    if bare_substring(g["text"]) is not None and get_score(g["text"], PATTERNS) is not None
                    and bare_substring(g["text"]) != get_score(g["text"], PATTERNS).lstrip("AB").replace("=", "").strip()[:1]
                    and (bare_substring(g["text"]) != get_score(g["text"], PATTERNS)[0])]
        print(f"{version} judge={judge}: {n} games over {len(files)} models")
        print(f"  recorded score None: {rec_none} ({100 * rec_none / n:.2f}%)")
        print(f"  no [[label]] in the reply: {no_label} ({100 * no_label / n:.2f}%)")
        print(f"  replies with >1 label occurrence: {multi} ({100 * multi / n:.2f}%)")
        print(f"  verbatim get_score reproduces the recorded score: {reproduced}/{n}")
        print(f"  first-match != last-match: {len(first_dis)} ({100 * len(first_dis) / n:.2f}%)")
        print(f"  bare-substring != winner side: {len(bare_dis)} ({100 * len(bare_dis) / n:.2f}%)")
        print(f"  judgment dicts with a separate reasoning field: "
              f"{sum(1 for g in games if g['has_reasoning_field'])}")
        out[f"{version}/{judge}"] = {"n": n, "models": len(files), "recorded_none": rec_none,
                                     "no_label": no_label, "multi_label": multi,
                                     "reproduced": reproduced, "first_vs_last": len(first_dis),
                                     "bare_vs_winner": len(bare_dis)}

        # ---- leaderboard under different readings of the SAME released judgments ----
        if version == "arena-hard-v0.1" and "1106" in judge:
            def winner_of(score, g):
                if score is None or score == "A=B" or not score:
                    return "tie"
                return g["model"] if score.startswith("B") else g["baseline"]

            def rates(verdicts):
                w = defaultdict(lambda: [0, 0])
                for g, v in zip(games, verdicts):
                    w[g["model"]][1] += 1
                    if v == g["model"]:
                        w[g["model"]][0] += 1
                return {m: x[0] / x[1] for m, x in w.items()}

            actual = [winner_of(g["recorded"], g) for g in games]
            bare = [winner_of((bare_substring(g["text"]) or "") + ">", g) for g in games]
            first = [winner_of(first_match(g["text"]), g) for g in games]
            rates_actual, rates_bare, rates_first = rates(actual), rates(bare), rates(first)
            order_a = sorted(rates_actual, key=lambda m: -rates_actual[m])
            order_b = sorted(rates_bare, key=lambda m: -rates_bare[m])
            order_f = sorted(rates_first, key=lambda m: -rates_first[m])
            print("  leaderboard (win rate) under different readings of the SAME judgments:")
            print(f"    {'rank':<6} {'verbatim get_score':<26} {'bare-letter substring':<26} {'first-match regex'}")
            for i in range(5):
                print(f"    {i + 1:<6} {order_a[i]:<26} {order_b[i]:<26} {order_f[i]}")

            def kendall(o1, o2):
                pos = {m: i for i, m in enumerate(o1)}
                pairs = [(a, b) for i, a in enumerate(o2) for b in o2[i + 1:]]
                conc = sum(1 for a, b in pairs if pos[a] < pos[b])
                return 2 * conc / len(pairs) - 1 if pairs else float("nan")

            print(f"    Kendall tau (bare-substring vs verbatim): {kendall(order_a, order_b):.3f}; "
                  f"top-5 overlap {len(set(order_a[:5]) & set(order_b[:5]))}/5")
            print(f"    Kendall tau (first-match vs verbatim):    {kendall(order_a, order_f):.3f}; "
                  f"top-5 overlap {len(set(order_a[:5]) & set(order_f[:5]))}/5")
            out[f"{version}/{judge}"]["leaderboard_verbatim"] = {m: rates_actual[m] for m in order_a[:10]}
            out[f"{version}/{judge}"]["leaderboard_bare"] = {m: rates_bare[m] for m in order_b[:10]}
            out[f"{version}/{judge}"]["leaderboard_first"] = {m: rates_first[m] for m in order_f[:10]}
            out[f"{version}/{judge}"]["top5_overlap_bare"] = len(set(order_a[:5]) & set(order_b[:5]))
            out[f"{version}/{judge}"]["top5_overlap_first"] = len(set(order_a[:5]) & set(order_f[:5]))
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1)
    print(f"\nwrote {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()

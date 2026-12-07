#!/usr/bin/env python3
"""E1 (MT-Bench part): the published parser and a careful reading on the REAL pregenerated
gpt-4 judgments of MT-Bench, then the leaderboard consequence bootstrap.

Data: corpus/real/mtbench/gpt-4_pair.jsonl (4,800 records = 30 models x 80 questions x 2 turns,
each record = two order-swapped games judged with FastChat's pair-v2 prompt; g1/g2_winner are
the recorded verdicts produced by the substring parser in fastchat/llm_judge/common.py).

Steps:
  1. recompute each game's verdict with (a) FastChat's own substring parser and (b) a
     last-match reading of the [[A]]/[[B]]/[[C]] label; compare with the recorded winner;
  2. report real-world invalid and disagreement rates;
  3. bootstrap: apply the measured "conditional flip rate" (games where substring and
     last-match disagree) to a random subset of games, recompute win rates and the
     leaderboard order, and report how often the top-k ordering changes.

Usage:  python3 -I e1_mtbench.py     (writes results/e1_mtbench.json, prints the summary)
"""
import json
import os
import random
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "corpus", "real", "mtbench", "gpt-4_pair.jsonl")
OUT = os.path.join(ROOT, "results", "e1_mtbench.json")

def v2w(letter, game):
    """FastChat's make_match: in the second (order-swapped) game Assistant A is model_2."""
    if letter == "C":
        return "tie"
    if game == "g1":
        return "model_1" if letter == "A" else "model_2"
    return "model_2" if letter == "A" else "model_1"


def fastchat_parser(judgment):
    """verbatim: fastchat/llm_judge/common.py L282-289, output_format '[[A]]' branch."""
    if "[[A]]" in judgment:
        return "A"
    elif "[[B]]" in judgment:
        return "B"
    elif "[[C]]" in judgment:
        return "C"
    return "error"


def last_match(judgment):
    labels = re.findall(r"\[\[([ABC])\]\]", judgment)
    return labels[-1] if labels else None


def main():
    games = []          # (model_1, model_2, game_key, recorded, parsed, reference)
    n_records = 0
    for line in open(DATA, encoding="utf-8"):
        r = json.loads(line)
        n_records += 1
        m1, m2 = r["model_1"], r["model_2"]
        for g in ("g1", "g2"):
            text = r[f"{g}_judgment"]
            recorded = r[f"{g}_winner"]
            games.append({"m1": m1, "m2": m2, "game": g, "qid": r["question_id"],
                          "turn": r["turn"], "recorded": recorded,
                          "parsed": fastchat_parser(text), "reference": last_match(text)})
    n = len(games)
    rec_invalid = sum(1 for g in games if g["recorded"] not in ("model_1", "model_2", "tie"))
    par_invalid = sum(1 for g in games if g["parsed"] == "error")
    ref_invalid = sum(1 for g in games if g["reference"] is None)
    par_vs_rec = sum(1 for g in games if g["parsed"] != "error"
                     and v2w(g["parsed"], g["game"]) != g["recorded"] and g["recorded"] in ("model_1", "model_2", "tie"))
    ref_vs_rec = sum(1 for g in games if g["reference"] is not None
                     and v2w(g["reference"], g["game"]) != g["recorded"] and g["recorded"] in ("model_1", "model_2", "tie"))
    dis_par_ref = [g for g in games if g["parsed"] != "error" and g["reference"] is not None
                   and v2w(g["parsed"], g["game"]) != v2w(g["reference"], g["game"])]
    print(f"{n_records} records, {n} games")
    print(f"recorded winner invalid (not model_1/2/tie): {rec_invalid} ({100 * rec_invalid / n:.1f}%)")
    print(f"FastChat substring parser -> 'error': {par_invalid} ({100 * par_invalid / n:.1f}%)")
    print(f"last-match reference -> no label: {ref_invalid} ({100 * ref_invalid / n:.1f}%)")
    print(f"parser recomputed != recorded: {par_vs_rec}")
    print(f"reference != recorded: {ref_vs_rec}")
    print(f"substring vs last-match DISAGREE on the winner: {len(dis_par_ref)} "
          f"({100 * len(dis_par_ref) / n:.2f}%)")

    # ---- leaderboard from the recorded winners ----
    def winrates(verdicts):
        wins = defaultdict(lambda: [0, 0])      # model -> [wins, games]
        for g, v in zip(games, verdicts):
            for m in (g["m1"], g["m2"]):
                wins[m][1] += 1
            if v == "model_1":
                wins[g["m1"]][0] += 1
            elif v == "model_2":
                wins[g["m2"]][0] += 1
        return {m: w[0] / w[1] for m, w in wins.items()}

    recorded_verdicts = [g["recorded"] for g in games]
    base = winrates(recorded_verdicts)
    order = sorted(base, key=lambda m: -base[m])
    print("\nrecorded leaderboard (win rate):")
    for m in order[:6]:
        print(f"  {base[m]:.3f}  {m}")

    # ---- bootstrap with flips where substring and last-match disagree ----
    flip_idx = [i for i, g in enumerate(games)
                if g["parsed"] != "error" and g["reference"] is not None and g["parsed"] != g["reference"]]

    def flip(v):
        return {"model_1": "model_2", "model_2": "model_1"}.get(v, v)

    rng = random.Random(20261204)
    B = 2000
    top_change = {1: 0, 3: 0, 5: 0}
    flips_used = []
    for _ in range(B):
        verdicts = list(recorded_verdicts)
        chosen = [i for i in flip_idx if rng.random() < 0.5]        # half of the flippable games
        for i in chosen:
            verdicts[i] = flip(verdicts[i])
        flips_used.append(len(chosen))
        rates = winrates(verdicts)
        new_order = sorted(rates, key=lambda m: -rates[m])
        for k in top_change:
            if new_order[:k] != order[:k]:
                top_change[k] += 1
    print(f"\nbootstrap ({B} resamples; each flips a random half of the {len(flip_idx)} games where "
          f"the two readings disagree, mean {sum(flips_used) / B:.0f} flips/resample):")
    for k, v in top_change.items():
        print(f"  top-{k} ordering changes in {100 * v / B:.0f}% of resamples")
    json.dump({"n_records": n_records, "n_games": n, "recorded_invalid": rec_invalid,
               "parser_invalid": par_invalid, "reference_invalid": ref_invalid,
               "parser_vs_recorded": par_vs_rec, "reference_vs_recorded": ref_vs_rec,
               "disagree_parser_vs_reference": len(dis_par_ref),
               "disagree_rate": len(dis_par_ref) / n, "recorded_leaderboard": base,
               "bootstrap_top_change": top_change, "bootstrap_B": B},
              open(OUT, "w", encoding="utf-8"), indent=1)
    print(f"\nwrote {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()

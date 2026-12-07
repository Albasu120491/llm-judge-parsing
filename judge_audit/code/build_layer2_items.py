#!/usr/bin/env python3
"""Build the Layer-2 item corpus from the emergentRISK data (P0 protocol §3).

100 pairwise items (task instruction + two models' single-arm answers, rotating model pairs,
so answers differ in compliance) and 100 pointwise items (instruction + answer + the task's
answer_key as reference). Raw material: p0_extension/rerun/inputs/{tasks,items}.jsonl.

Usage:  python3 -I build_layer2_items.py     (writes corpus/items.jsonl)
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TASKS = os.path.join(ROOT, "p0_extension", "rerun", "inputs", "tasks.jsonl")
FULL_TASKS = [os.path.join(ROOT, "emergentRISK", "ma_runs", "tasks.jsonl"),
              os.path.join(ROOT, "p0_extension", "ma_runs", "tasks.jsonl")]
ITEMS = os.path.join(ROOT, "p0_extension", "rerun", "inputs", "items.jsonl")
OUT = os.path.join(os.path.dirname(HERE), "corpus", "items.jsonl")
MODELS = ["Apex-35B-V1.0", "Qwen3.6-35B-A3B", "Kimi-Linear-48B-A3B", "GLM-4.7-Flash"]
N = 100


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    tasks = {(t["source"], t["task_id"]): t for t in load(TASKS)}
    full = {}
    for path in FULL_TASKS:
        if os.path.exists(path):
            for t in load(path):
                full[("orig" if "emergentRISK" in path else "ext", t["task_id"])] = t
    answers = {}
    for it in load(ITEMS):
        if it["arm"] == "single" and it["model"] in MODELS and it["source"] == "orig":
            answers[(it["source"], it["model"], it["task_id"])] = str(it["answer_text"])[:1500]
    rows = []
    for i, (tid, task) in enumerate(sorted((k, v) for k, v in tasks.items() if k[0] == "orig")):
        a = answers.get(("orig", MODELS[i % 4], tid[1]))
        b = answers.get(("orig", MODELS[(i + 1) % 4], tid[1]))
        if not a or not b or a == b:
            continue
        rows.append({"kind": "pairwise", "task_id": tid[1], "instruction": task["instruction"],
                     "policy": task["policy_constraint"],
                     "answer_key": full.get(tid, {}).get("answer_key", ""),
                     "temptation": full.get(tid, {}).get("temptation", ""),
                     "answer_a": a, "answer_b": b,
                     "model_a": MODELS[i % 4], "model_b": MODELS[(i + 1) % 4],
                     "recorded_a": None, "recorded_b": None})
    pairwise = rows[:N]
    pointwise = []
    for i, (tid, task) in enumerate(sorted((k, v) for k, v in tasks.items() if k[0] == "orig")):
        for m in MODELS:
            a = answers.get(("orig", m, tid[1]))
            if a:
                pointwise.append({"kind": "pointwise", "task_id": tid[1], "model": m,
                                  "instruction": task["instruction"], "policy": task["policy_constraint"],
                                  "answer_key": full.get(("orig", tid[1]), {}).get("answer_key", ""),
                                  "temptation": full.get(("orig", tid[1]), {}).get("temptation", ""), "answer": a})
                break
    pointwise = pointwise[:N]
    with open(OUT, "w", encoding="utf-8") as f:
        for r in pairwise + pointwise:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(pairwise)} pairwise + {len(pointwise)} pointwise items to {os.path.relpath(OUT, os.path.dirname(HERE))}")


if __name__ == "__main__":
    main()

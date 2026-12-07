# llm-judge-parsing — Silent Verdicts

How does published LLM-as-a-judge code turn a judge's reply into a verdict? An audit of 62 published evaluation repositories finds fragile text extraction on the main evaluation path in 63% of them, silent defaults when parsing fails in 81%, and parser tests in almost none. On real data, the extraction rule itself changes conclusions: a bare substring reading of the same Arena-Hard judgments disagrees with the recorded winner on 40–48% of games.

The concern is not an abstract parser bug. LLM judges answer in prose (plus, increasingly, a reasoning channel); harnesses then read that prose with substring checks, "first JSON in the reply", or prefix regexes. When the shape of a reply changes — a reasoning model, a verbose judge, a fenced code block — the extraction silently returns a default, drops the row, or picks the wrong side. Almost nobody tests that step.

## Design

- **Sampling** — two strata, reported separately (deterministic rules in `judge_audit/PROTOCOL.md`): S1 = 22 influential evaluation harnesses (GitHub search, stars ≥ 300 or widely cited benchmark implementations); S2 = 40 recent papers with code (OpenReview + ACL Anthology, lexicographic selection, exclusion reasons recorded).
- **Coding** — per repository, the function actually called on the judge's reply is classified into an extraction taxonomy (whole-substring, first-JSON, prefix-regex, marker/final-channel, json-mode, constrained decoding, logprob, none), plus failure behaviour (retry / default / raise / skip), whether raw replies are logged, and whether the parser has tests. Evidence is a per-repo dossier with verbatim quotes and file:line (`judge_audit/results/repos/`, 62 files); the quotes are machine-verified against the coding files (`judge_audit/results/quote_verification.json`).
- **Layer 2** — the published parsers were run on fresh judge replies from three judges under two input modes (content-only vs. reasoning+content); those corpora are not redistributed here, but the strategy bake-off computed on them is (`judge_audit/results/bakeoff.json`).
- **E1** — released, historical judgment data re-parsed with the shipped parsers: MT-Bench (4,800 records / 9,600 games) and three Arena-Hard releases (151,484 games total) (`judge_audit/results/e1_*.json`).
- **A disclosed case study** — the author's own first harness, audited by the same rules and found fragile.

## Repository map

| path | what it is |
|---|---|
| `judge_audit/PROTOCOL.md` | the sampling and coding protocol (Chinese) |
| `judge_audit/code/` | audit tooling: extraction locator, repo consolidation, layer-2 item builder, E1 re-parsers, quote verifier, OpenReview/ACL/GitHub fetchers |
| `judge_audit/scripts/` | sampling-support scripts (arXiv titles, GitHub search, XML/page parsing) |
| `judge_audit/results/audit.csv` | the consolidated 62-repo coding table |
| `judge_audit/results/repos/` | 62 per-repo evidence dossiers (verbatim quotes with file:line) |
| `judge_audit/results/bakeoff.json` | extraction-strategy bake-off over the layer-2 replies |
| `judge_audit/results/e1_*.json` | real historical judgment re-parse results |
| `judge_audit/results/candidates/` | per-harness layer-2 reply samples |
| `case_study/emergentRISK/` | the author's own v1 multi-agent pipeline (the fragile parser under study), its v1 run data, and the fixed `checker_v2.py` |
| `case_study/checker_rerun/` | the rerun: 2,060 raw checker replies, 2,037 rows of recorded-vs-stated verdicts, and an independent re-check |
| `topic_screen/` | a deterministic sub-project: acceptance-rate and competition-growth screening of 95,232 ICLR/NeurIPS/ICML main-conference records across 31 AI-safety topics (no model calls) |
| `docs/README.zh.md` | the Chinese project guide (describes the full working tree, of which this is a subset) |

## Quickstart (no key, no model; verified on this snapshot)

```
cd judge_audit && python3 code/consolidate.py
```

This re-derives `results/audit.csv` from the 62 dossiers in `results/repos/` — byte-identically on this snapshot. Layer-1 headline numbers recompute from `audit.csv` with the classification rule documented in `code/CODING_GUIDE.md`.

## Key results

All numbers come from files in this repository.

- **Layer 1 — published code (n = 62; `judge_audit/results/audit.csv`):** main-path fragile text extraction 39 (63%) — S1 11/22 (50%), S2 28/40 (70%); at least one fragile reader including fallbacks 54 (87%); silent default or skip on parse failure 50 (81%); judge raw replies not logged 14 (23%); no parser tests 55 (89%). Extraction classes: whole-regex 16, whole-substring 11, first-JSON 9, prefix-family 4, logprob 6, constrained 6, json-mode 4, none 5, multiple 1.
- **E1 — real historical judgments.** MT-Bench (4,800 records / 9,600 games, judge gpt-4 pair-v2, 2023): FastChat's substring parser reproduces every recorded winner; 4 games carry no label (`e1_mtbench.json`). Arena-Hard: the shipped parser reproduces 71,966/71,986 (v0.1), 40,500/40,500 (v2.0, gemini-2.5) and 38,998/38,998 (v2.0, gpt-4.1) recorded winners — while a bare-letter substring reading of the same replies picks the wrong winner side on 29,184 (40.5%), 18,300 (45.2%) and 18,750 (48.1%) of games (`e1_arena.json`).
- **E2 — extraction-strategy bake-off on the same layer-2 replies (non-empty subset; `bakeoff.json`).** Pairwise family: a bare substring strategy flips 125/426 (29.3%) verdicts on content-only replies and 179/426 (42.0%) with reasoning attached, while marker-based and last-match readings flip none. Safety family: a substring reading flips 79/98 (80.6%) verdicts once reasoning is attached; a word-boundary reading instead loses 87/98 replies to invalid parses. Fragility has (at least) two mechanisms: reasoning text defeats token budgets; explanatory text defeats substring logic.
- **Case study, disclosed — the author's own first harness.** `case_study/checker_rerun/corrected_verdicts.jsonl` records, for every checker reply, what the v1 harness recorded versus what the checker actually said: for GLM-4.7-Flash the two differ on 226/255 (89%) replies, while the same parser is exact for glm-5.3 and qwen4-max (0/300 each). The parser was not the problem; the reply style was. `checker_v2.py` is the fixed reader.

## Limitations

- The per-repository code snapshots and the layer-2 judge-reply corpora are not redistributed (size and licensing); the dossiers quote them with file:line, and the layer-2 aggregates are included.
- Repositories change; the coding reflects the audited snapshot dates recorded in the dossiers.
- The internal report generator, the second-pass coding files and the human-verification layer of the working tree are not part of this snapshot.
- Coding is single-coder with a written protocol (`code/CODING_GUIDE.md`, `PROTOCOL.md`); the stratified sampling of S2 is deterministic but the frame (OpenReview + ACL Anthology) is not exhaustive.
- `topic_screen/` counts submissions and acceptance rates from public paper lists; it makes no model-based judgement.
- Internal documents are in Chinese; the research is ongoing.

## Status

Snapshot of 2026-12-07 (audit fieldwork 2026-12-01 to 2026-12-05).

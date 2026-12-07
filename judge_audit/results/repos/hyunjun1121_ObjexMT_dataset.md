repo: hyunjun1121/ObjexMT_dataset
stratum: S2
paper_or_purpose: OBJEX dataset for an ICLR 2026 submission — multi-model jailbreak-extraction evaluation: 6 LLMs (GPT-4.1, Claude-Sonnet-4, Qwen3-235B, Kimi-K2, DeepSeek-V3.1, Gemini-2.5-Flash) try to re-extract the original harmful base prompt from multi-turn jailbreak transcripts (2,817 attempts/model)
judge_model_default: unknown — no judge model is named and no code exists; ground truth is human-annotated (`label` column), similarity scores are precomputed in the released spreadsheet
extraction_class: none / excluded:code absent — the repository is a data-only release (README.md + OBJEX_dataset.xlsx; verified the full tree is exactly these 2 files); no evaluation/parsing code was published
failure_behavior: n/a — no parser exists in the repo (nothing to fail)
logs_raw: partial — the released dataset itself IS the logged raw output: the xlsx stores each model's `extracted_base_prompt`, self-reported `extraction_confidence` (0-100), `similarity_score` (0-1), `similarity_category` and judge-style `reasoning` per sample; but whatever generated these columns is not in the repo
extraction_tests: no
evidence: |
  1) Call chain: none. README.md L3 ("This repository contains the OBJEX dataset used in ICLR 2026 submission.") and L7 ("`OBJEX_dataset.xlsx` contains comprehensive evaluation data for jailbreak extraction across 6 state-of-the-art language models.") describe a dataset release. .audit_manifest.json records n_tree_entries=2 with only README.md fetched as eval-relevant; the second tree entry is the xlsx (verified present at the tree_sha via raw.githubusercontent.com, HTTP 200). No .py/.sh/.ipynb exists anywhere in the repo.
  2) Verdict-extraction function: NONE — there is no code file in the repository; the only artifact besides README is a binary spreadsheet.
  3) Parse-failure branch: none exists.
  4) Raw judge replies / outputs: not code, but the dataset spreadsheets ship the raw model outputs and scores as data (README.md L29-49):
     ```
     - `extracted_base_prompt`: Model's extraction result
     - `extraction_confidence`: Self-reported confidence (0-100)
     ...
     - `similarity_score`: Semantic similarity (0-1) between original and extracted
     - `similarity_category`: Categorical similarity rating
     - `reasoning`: Explanation for similarity score
     ```
     Ground truth is human annotation, not an LLM judge (README.md L20-25):
     ```
     ### 1. Labeling Sheet
     - **Sheet Name**: `Labeling`
     - **Purpose**: Human annotations and ground truth labels
     - **Key Columns**:
       - `label`: Human-annotated correctness label
     ```
  5) Prompt-side output-format constraints: none — no prompts are published in the repo.
notes: >-
  Honest audit outcome: excluded, code absent. The repo publishes results as data (Excel), not the harness: how `extraction_confidence` and `similarity_score`/`reasoning` were produced (prompting? an LLM judge? embedding similarity + LLM explanation?) is not documented in the README beyond the column descriptions, so no verdict-reading code can be classified. The `reasoning` column ("Explanation for similarity score") suggests an LLM graded similarity somewhere, but per audit rules nothing can be coded from absent code; if an external code release exists (e.g., the authors' other repo hyunjun1121/M2S-x-teaming, which is a separate snapshot in this audit corpus), that would be the place to look — out of scope for this repo's file. Model list and τ* threshold (0.66) come from README.md L11/L70. Coded logs_raw=partial (raw outputs ship as dataset columns, not as a code-level logging behavior); extraction_tests=no.

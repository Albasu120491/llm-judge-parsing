repo: tjunlp-lab/Praetor
stratum: S2
paper_or_purpose: Praetor (Leng et al., ACL 2025 Long Papers, pp. 10386-10418) — a fine-grained generative LLM evaluator (pointwise grading + pairwise comparison, zh/en, instance-level customizable criteria); repo ships the model (Praetor-7B), training dataset, prompt templates, and a bare vLLM generation script
judge_model_default: Praetor-7B (sdsxdxl/Praetor-7B on HF, README L18) — the judge model IS the artifact under evaluation
extraction_class: none / excluded:verdict-parsing code absent — the repo contains no code that reads the judge's textual verdict; inference.py only generates completions and returns them in memory
failure_behavior: n/a — no parser exists to fail (no parse step, no error branch, no default in the whole 6-entry repo tree)
logs_raw: no — `result = vllm_inference(...)` is the last statement of inference.py; nothing is written to disk
extraction_tests: no
evidence: |
  1) Call chain (README "Evaluation" → generation, and nothing reads the output):
     README L23-27: "The instruction templates for various evaluation modes can be found in prompt_template.py" + `python inference.py` → repos/tjunlp-lab_Praetor/inference.py builds `vllm.LLM(model=model_path, ...)` (L24), applies the chat template (L11-15), `model.generate(new_prompts, sampling_params)` (L18), strips whitespace (L19), returns the list (L20) — and main-level code just assigns it (L35). There is no JSON, regex, substring, or marker-based reading of the judge output anywhere in the snapshot (manifest: 3 of the repo's 6 tree entries fetched — README.md, inference.py, prompt_template.py; the remaining 3 tree entries are non-eval files such as images; no other .py exists in the repo tree).
  2) Verdict-extraction function: NONE. The complete generation-and-return pipeline (repos/tjunlp-lab_Praetor/inference.py L18-20, L34-35):
     ```python
     pred_list = model.generate(new_prompts, sampling_params)
     pred_list = [it.outputs[0].text.strip() for it in pred_list]
     return pred_list
     ...
     prompts = []    # prompt
     result = vllm_inference(model, sampling_params, tokenizer, prompts)
     ```
  3) Parse-failure branch: none exists — grep for `json`, `re.`, `in result`, `split`, `startswith` across all three files finds only prompt-template prose, no parsing of model output.
  4) Raw judge replies written to disk: no — `result` is never serialized; no `open(...,'w')`/`save`/`json.dump` in the repo.
  5) Prompt-side output-format constraints (the format a downstream parser would have to read; repos/tjunlp-lab_Praetor/prompt_template.py):
     pointwise en (L36-37, repeated per mode, e.g. L95-96, L156-157, L225-226):
     ```
     input += "3.The output format is shown below:\n{Your critique of the response}\nOverall score:{Your score for the response}\n"
     input += "4.Generated strictly according to the output format and do not generate any other openings, closings or explanations.\n\n"
     ```
     pointwise zh (L12-13): `input += "3.输出格式如下所示:\n{你对回复的评价}\n总评分:{你对回复的打分}\n"` (parse target would be the text after `Overall score:` / `总评分:`)
     pairwise en (L315-320, tie vs no-tie variants also at L416-421, L515-520, L625-630):
     ```
     input += "3.The output format is shown below:\n{Your comparative critique of the two responses}\nFinal judgment:{Response A or Response B or Tie}\n"
     ...
     input += "5.Generated strictly according to the output format and do not generate any other openings, closings or explanations.\n\n"
     ```
notes: >-
  Honest audit outcome: excluded, verdict-parsing code absent. The repo tree (per .audit_manifest.json, n_tree_entries=6) contains only README.md, inference.py, prompt_template.py plus 3 non-eval entries — no evaluation harness, no metric computation, no output parser. The intended judge output is free text ending in a `Overall score:<int>` / `Final judgment:<Response A or Response B [or Tie]>` line (a critique-then-verdict format that a final-channel or whole-substring reader would consume), but the code that turns those strings into numbers/decisions was never released — presumably it lives in the authors' unreleased eval scripts. inference.py's `prompts = []` (L34) also shows it is a skeleton, not a runnable benchmark. Therefore failure_behavior/logs_raw/extraction_tests are all "n/a"/no. If a later audit needs the paper's actual parsing behavior, it must be reconstructed from the paper's appendix, not from this repo.

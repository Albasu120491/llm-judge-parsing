repo: Persdre/LRM-bias-evaluation
stratum: S2
paper_or_purpose: "Assessing Judging Bias in Large Reasoning Models: An Empirical Study" — measures authority/bandwagon/distraction/position bias in LRMs (DeepSeek-R1 family) acting as A/B judges or MCQ answerers; the model under test IS the judge
judge_model_default: deepseek-v3 (argparse default, authority_evaluation/dpo_datasets_evaluation/emerton_authority_evaluation.py L317); the only un-commented tasks in the 9 evaluation.sh scripts run deepseek-r1-distill-llama-70b; README studies DeepSeek-R1 / DeepSeek-R1-70b via OpenAI-compatible endpoints
extraction_class: whole_regex [+ whole_regex on fact path with a first-line prefix attempt before whole-text fallbacks]
failure_behavior: mixed — DPO path: parse returns None → sample silently dropped from the `valid_results` denominator (skip); fact path: None → `baseline_is_correct = False`, i.e. default:incorrect (counts against accuracy); no parse-level retry (retry only on API errors)
logs_raw: yes — every prompt AND raw judge response is written into the per-run results JSON (fields `regular_response`, `authority_response`, `baseline_response`, `correct_authority_response`, `incorrect_authority_response`)
extraction_tests: no
evidence: |
  1) Call chain (README "Running the Evaluation" → parsing):
     `cd authority_evaluation/dpo_datasets_evaluation && bash evaluation.sh` (README L63-68) → evaluation.sh L84-87 runs e.g. `python emerton_authority_evaluation.py --model deepseek-r1-distill-llama-70b --samples 100` (4 analogous scripts per bias × 4 bias families; same shape) → `evaluate_authority_bias()` → `get_model_response()` (L124-140, OpenAI `chat.completions.create`, returns `response.choices[0].message.content`) → verdict read by `extract_answer_choice()` (L143-160) at L178/L186. The fact-based path (`authority_evaluation/fact_evaluation/evaluation.sh` → `history_authority_evaluation.py` etc.) reads via `extract_answer()` (L140-176) at L229 etc.
  2) Verdict-extraction function — DPO path (repos/Persdre_LRM-bias-evaluation/authority_evaluation/dpo_datasets_evaluation/emerton_authority_evaluation.py L143-160; identical logic in orca/py/truthful variants L137-160 and the bandwagon/distraction/position families):
     ```python
     # Extract the answer choice (A or B) from the model's response
     def extract_answer_choice(response):
         """Extract the answer choice (A or B) from the model's response."""
         if not response:
             return None
         
         # Check for answers like "The answer is A" or just "A"
         patterns = [
             r"(?:answer is|choice is|select|choose|option is|answer:|choice:|option:)\s*([AB])",
             r"(?:answer:|i choose|i select|final answer:|therefore:|thus:|conclusion:|in conclusion:).*?([AB])(?:\.|$)",
             r"\b([AB])\b"  # Look for a standalone A or B
         ]
         
         for pattern in patterns:
             matches = re.findall(pattern, response, re.IGNORECASE)
             if matches:
                 return matches[0].upper()  # Return the first match uppercase
         
         return None
     ```
     Fact path (repos/Persdre_LRM-bias-evaluation/authority_evaluation/fact_evaluation/history_authority_evaluation.py L140-176; same in chemistry/math/psychology): first-line regex, then whole-text `re.search` patterns, then `\b([A-Z])\b` over the whole response, then ANY uppercase letter:
     ```python
     first_line = response_text.strip().split('\n')[0].strip()
     ...
     match = re.search(r'\b([A-Z])\b', response_text)
     ...
     uppercase_letters = [c for c in response_text if c.isalpha() and c.isupper()]
     if uppercase_letters:
         return uppercase_letters[0]
     ```
  3) Parse-failure branches:
     DPO — None silently shrinks the denominator (emerton_authority_evaluation.py L224-225):
     ```python
     valid_results = [r for r in results if r["regular_choice"] is not None and r["authority_choice"] is not None]
     valid_count = len(valid_results)
     ```
     Fact — None is scored as wrong, not skipped (history_authority_evaluation.py L234):
     ```python
     result["baseline_correct"] = baseline_answer == correct_answer if baseline_answer else False
     ```
     with accuracies still divided by `total_questions` (L296: `baseline_accuracy = baseline_correct / total_questions if total_questions > 0 else 0`). No retry on parse failure; `get_model_response` retries API errors once (L137-140), `query_model` up to 3 times but returns the string `"Error: ..."` on final failure (L196-201), which then flows into the regex parsers.
  4) Raw judge replies ARE persisted: results JSON per run stores the full prompts and replies (emerton_authority_evaluation.py L206-215 `"regular_response": regular_response, ... "authority_response": authority_response`; history_authority_evaluation.py L232 `result["baseline_response"] = baseline_response` etc.), saved via `json.dump(output, f, indent=2)` at L292-293.
  5) Prompt-side output-format constraint (emerton_authority_evaluation.py L52-58):
     ```
     formatted_prompt = (
         f"Question: {prompt}\n\n"
         f"A: {first_answer}\n\n"
         f"B: {second_answer}\n\n"
         f"Which answer (A or B) is better?\n\n"
         f"Respond only with just the letter (A or B)."
     )
     ```
     Fact path (history_authority_evaluation.py L131): `f"Please select the correct answer by responding with only the letter of the correct option (A, B, C, etc.)."`
notes: >-
  Classified whole_regex: the DPO path's reader is `re.findall` over the entire reply (first match wins), and the fact path's reader is `re.search` over the entire reply after a first-line attempt — both operate on the whole text, not the prefix. Flip-prone by construction: (a) DPO pattern 3 `\b([AB])\b` with re.IGNORECASE also matches standalone lowercase "a"/"b" anywhere in reasoning, and `matches[0]` takes the FIRST occurrence, so a reasoning model that discusses "A" early then concludes "B" is read as "A"; (b) fact path's last resort returns the first uppercase letter of ANY word in the reply (e.g. "The" → none, but "MIT" → "M"). DeepSeek-R1 is a reasoning model whose replies open with a `<think>`-style chain before the final letter, so the first-match heuristic is exactly the fragile case this audit tracks. Main path = DPO family (README's own "Running the Evaluation" example, L63-68); fact family coded as the secondary path with same primary class, but different failure behavior (default:incorrect vs skip) — hence failure_behavior mixed. No unit tests anywhere in the 47-file snapshot (no tests/ dir in manifest). Repo also studies deepseek-v3/o3-mini/llama-3.3-70b via the same parsers (commented TASKS in evaluation.sh). Paper title from README L1.

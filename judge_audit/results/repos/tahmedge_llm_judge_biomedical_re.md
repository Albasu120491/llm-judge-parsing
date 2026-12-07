repo: tahmedge/llm_judge_biomedical_re
stratum: S2
paper_or_purpose: "Improving Automatic Evaluation of LLMs in Biomedical Relation Extraction via LLMs-as-the-Judge" (Laskar et al., ACL 2025 Main, pp. 25483-25497) — benchmarks 8 LLM-judges on biomedical RE responses (3 datasets) against human gold labels via Exact Match + RMSE; repo's only code is the metric script that parses the stored judge replies
judge_model_default: 8 judges — GPT-4o-Mini, Gemini-1.5-Flash, Claude-3-Haiku, LLaMA-3.1-8B, Qwen-2.5-7B, Phi-3.5-Mini, DeepSeek-R1-Distill-Qwen-7B, DeepSeek-R1-Distill-LLaMA-8B (README L48-58); eval.py default is `--model all`, usage example `--model Claude-3-haiku` (eval.py L8); headline judge is GPT-4o-Mini (README L94)
extraction_class: first_json [+ whole_regex]
failure_behavior: default:(0, 0) — after 6 parse strategies fail, `return 0, 0`, and that (0, 0) is then silently INCLUDED in EM/accuracy/RMSE as if it were a real judgment ("now including parsing failures which are (0, 0)"); a separate parsing_successes/failures counter is reported but does not remove defaults from metrics
logs_raw: yes (input-side) — judge raw replies are persisted as the `response` column of `scripts/llm_judge_data/{structured,unstructured}/<model>/<dataset>.csv` (hosted on Google Drive per data/README.md L3, read back by eval.py L364-366); the code that WROTE them (the judge-calling collection script) is not in the repo
extraction_tests: no
evidence: |
  1) Call chain (README → judge verdict → parsing):
     README L5/L27 (paper + released 32K LLM-annotated judgments) → entry point is `python eval.py --model <model> --dataset <dataset>` (README usage; eval.py docstring L6-9) → `main()` (L448) reads stored judge CSVs `llm_base/args.approach/model/<dataset>.csv` (L515, requires a `response` column, L342-343) → `evaluate_model_dataset()` (L325) loops rows (L364) → verdict read by `parse_json_response(row['response'])` (L366) → values feed EM/RMSE (L392-407). The judge-prompting/collection code is NOT in the repo (manifest: only README.md, data/README.md, scripts/eval.py; eval.py L202 references a sibling "parse_llm_responses.py" that is also absent).
  2) Verdict-extraction function — repos/tahmedge_llm_judge_biomedical_re/scripts/eval.py L199-264 (strategy cascade; S1 `json.loads(整条)` → S2 first ```json markdown block → S3 first `{...}` via regex → S4 repair+slice → S5 whole-text regex):
     ```python
     def parse_json_response(response):
         """
         Parse LLM response to extract correctly_predicted_relations and total_predicted_relations.
         Uses multiple strategies to handle various formats - identical logic to parse_llm_responses.py

         Args:
             response: String containing JSON response

         Returns:
             Tuple (correctly_predicted, total_predicted) - returns (0, 0) if parsing fails
         """
         if pd.isna(response) or not response:
             return 0, 0

         response_text = str(response)

         # Strategy 1: Direct JSON parsing
         try:
             data = json.loads(response_text)
             correct, total = extract_values_from_json(data)

             if correct is not None and total is not None:
                 return int(correct), int(total)
         except (json.JSONDecodeError, ValueError, TypeError, AttributeError):
             pass

         # Strategy 2: Extract from markdown code blocks
         extracted = extract_json_from_markdown(response_text)
         ...
         # Strategy 3: Extract JSON object from text
         json_obj = extract_json_object(response_text)
         ...
         # Strategy 4: Repair JSON and try parsing
         repaired = repair_json(response_text)
         ...
         # Strategy 5: Regex extraction
         correct, total = extract_with_regex(response_text)
         if correct is not None and total is not None:
             return correct, total

         # Strategy 6: All strategies failed - return (0, 0)
         return 0, 0
     ```
     First-JSON-object picker (L46-68, prefers the first match mentioning the target keys):
     ```python
     json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
     matches = re.findall(json_pattern, text, re.DOTALL)

     if matches:
         # Return the first match that looks like it has our keys
         for match in matches:
             if 'predicted' in match.lower() or 'relations' in match.lower():
                 return match
         # If no match has our keywords, return the first one
         return matches[0]
     ```
     Whole-text regex fallback (L125-137, `re.search` over the entire reply):
     ```python
     correct_patterns = [
         r'"correctly_predicted_relations"\s*:\s*(\d+)',
         r'"correctly_predicted"\s*:\s*(\d+)',
         r'correctly_predicted_relations["\s:]+(\d+)',
         r'correct[ly]*\s*predicted[^:]*:\s*(\d+)',
     ]
     ```
  3) Parse-failure branch (default (0,0), silently scored as a judgment; eval.py L391-397):
     ```python
     # Count exact matches (now including parsing failures which are (0, 0))
     correct_matches = np.sum(llm_correct == human_correct)
     total_matches = np.sum(llm_total == human_total)
     em_matches = np.sum((llm_correct == human_correct) & (llm_total == human_total))

     # Calculate accuracy (over total rows, including parsing failures as (0, 0))
     total_rows = len(llm_df)
     ```
     RMSE likewise (L404-407: `# Calculate RMSE (including parsing failures as (0, 0))`). A failure is only visible in the separate `parsing_successes/parsing_failures` counters (L372-384) — which re-parse with a STRICTER parser (`json.loads(whole)` or a regex requiring BOTH keys, L377) than the one that produced the values, so replies salvaged by strategies 2-5 still count as "failed to parse" in the reported rate while their values stay in the metrics.
  4) Raw judge replies: persisted upstream as data — `llm_judge_data/structured/<model>/<dataset>.csv` files with the `response` column (data/README.md L3: "Response generated by different LLM Judges can be found here: [LLM Judge Response]"); eval.py re-reads them at L364-366. No logging code in-repo (collection script absent).
  5) Prompt-side output-format constraint (README.md L64-68 — the only surviving statement of the judge's required output; no prompt file in repo):
     ```
     The judge receives the task description, biomedical text, gold relations, and AI-predicted relations, and must output a JSON with:
     - `correctly_predicted_relations`
     - `total_predicted_relations`
     ```
     (verbatim as rendered in README.md L66-68; no JSON schema / response_format is used anywhere in the released code)
notes: >-
  Primary class first_json: the main reader `parse_json_response` tries `json.loads(whole reply)` first, then takes the FIRST JSON object in the text (markdown-block regex, `{...}` regex, or first-{ -to-last-} slicing in `repair_json` L93-109) — all "first JSON object" reads; secondary whole_regex for strategy 5's `re.search('"correctly_predicted_relations"\s*:\s*(\d+)")` over the whole reply. This is the canonical silent-default pattern: (0, 0) defaults flow into EM/RMSE (comments at L391/L396 say so explicitly), so an unparsed reply counts as a wrong judgment (or a LUCKY exact match when the human label is also 0 — dataset has many zero-relation rows), and judge ranking can shift without any error being raised. Notable: the failure statistic itself uses a stricter parser than the value extractor, so "parsing_success_rate" underestimates how many values were actually recovered by the cascade. The judge-collection code and the referenced parse_llm_responses.py are not in the repo (manifest: 3 files), so this audit covers the released metric path only. DeepSeek-R1-Distill judges (README L57-58) are reasoning models — their replies would open with a reasoning chain, exactly the case where "first JSON object in text" picks a wrong/premature object; the repo has no `</think>`-style handling. No unit tests. logs_raw marked yes because raw judge replies ship (Google Drive CSVs, `response` column) even though the writing code is absent.

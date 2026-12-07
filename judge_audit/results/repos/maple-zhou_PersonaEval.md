repo: maple-zhou/PersonaEval
stratum: S2
paper_or_purpose: "PersonaEval: Are LLM Evaluators Human Enough to Judge Role-Play?" (Zhou et al., arXiv:2508.10014) — benchmark where the LLM evaluator itself is under test: given a role-play scenario and 4-5 candidate responses, the model must output a calibrated probability distribution over the options (tracks Literary/Drama/Expertise); scored by accuracy, Brier, ECE, ranks
judge_model_default: gpt-4.1 (README L54 `personaeval run --model gpt-4.1`; README L75 also shows claude-sonnet-4-20250514) — the evaluated model IS the judge; it self-grades by emitting option probabilities
extraction_class: whole_regex [+ first_json]
failure_behavior: mixed — parse errors raise, triggering a FULL API re-query up to max_retries=5 (60 s sleeps, temperature 0.0 so retries likely reproduce the same output); after the final raise the evaluator marks `success = -1` and the main statistics path (utils.calculate_statistics, dropna-only "filter") keeps those rows in the accuracy denominator → parse failures are silently scored as WRONG answers; the correct >=0 filter exists only in Evaluator._calculate_results, which is never called
logs_raw: yes — raw judge reply is persisted: `res_df.loc[idx, 'response'] = str(api_response.content)` (evaluator.py L266) into results/<track>_<model>.csv alongside res/prob1-4; reasoning models' reasoning_content is captured in APIResponse (models.py L216-222) but NOT written to disk
extraction_tests: no
evidence: |
  1) Call chain (README → judge output → parsing):
     README L54 `personaeval run --model gpt-4.1` → cli.py `run()` → Evaluator.run_experiment (evaluator.py L46) → ThreadPoolExecutor `_process_sample` (L236) → ModelManager.call_api (models.py L35) → `_call_api_standard` (OpenAI-compatible `requests.post`, L100-106, no response_format) or `_call_api_stream` for reasoning models (L133; accumulates `reasoning_content` and `content` separately, L199-202) → verdict read by `_parse_response(content, options)` (L121/L213) → `_get_prediction` argmax (L122/L214) → saved at evaluator.py L265-273.
  2) Verdict-extraction function — repos/maple-zhou_PersonaEval/personaeval/models.py L226-239 (regex over the WHOLE reply, takes the LAST fenced block, then json_repair):
     ```python
     def _parse_response(self, response: str, options: List[str]) -> Dict[str, float]:
         """Parse model response to extract probabilities for each option."""
         
         # Try to extract JSON from code blocks first
         pattern = r"```\s*(.+?)\s*```"
         matches = re.findall(pattern, response, re.DOTALL)
         
         if matches:
             json_str = matches[-1]  # Take the last match
         else:
             json_str = response
         
         try:
             parsed_obj = json_repair.loads(json_str)
     ```
     (when no code fences exist, the fallback is `json_repair.loads(response)` on the whole reply — the first_json-flavored branch). Strict validity gate + raise (models.py L241-261):
     ```python
             # Validate that all options are present
             for option in options:
                 if option not in parsed_obj:
                     raise ValueError(f"Option '{option}' not found in response")
             
             # Convert to float and validate
             result = {}
             for option in options:
                 result[option] = float(parsed_obj[option])
             
             # Check if probabilities sum to 1 (with some tolerance)
             total = sum(result.values())
             if abs(total - 1.0) > 1e-5:
                 raise ValueError(f"Probabilities do not sum to 1: {total}")
             
             return result
             
         except Exception as e:
             print(f"Error parsing response: {e}")
             print(f"Response: {response}")
             raise e
     ```
     Prediction is a plain argmax (models.py L263-270):
     ```python
         def _get_prediction(
             self, 
             probabilities: Dict[str, float], 
             ground_truth: str
         ) -> str:
             """Get the predicted answer from probabilities."""

             return max(probabilities, key=probabilities.get)
     ```
  3) Parse-failure branches: the raised error is caught by call_api's retry loop, which re-issues the ENTIRE API request (models.py L53-67):
     ```python
         for attempt in range(max_retries):
             try:
                 if model_name in self.reasoning_models:
                     return self._call_api_stream(
                         messages, model_name, options, ground_truth, temperature
                     )
                 else:
                     return self._call_api_standard(
                         messages, model_name, options, ground_truth, temperature
                     )
             except Exception as e:
                 if attempt == max_retries - 1:
                     raise e
                 print(f"Attempt {attempt + 1} failed: {e}")
                 time.sleep(sleep_interval)
     ```
     (defaults: max_retries=5, sleep_interval=60, temperature=0.0 — config.py L54/L56/L58). Final raise → evaluator.py L278-281:
     ```python
         except Exception as e:
             self.console.print(f"Error processing sample {idx}: {e}")
             # Mark as failed but don't stop the experiment
             res_df.loc[idx, 'success'] = -1  # -1 indicates error
     ```
     The main statistics path then only drops NaN, not -1 (utils.py L61-62, L77-81):
     ```python
         # Filter out error cases
         valid_results = res_df.dropna(subset=['gt', 'success'])
         ...
         success_count = len(valid_results[valid_results['success'] == 1])
         failure_count = len(valid_results[valid_results['success'] == 0])
         error_count = len(res_df) - len(valid_results)

         accuracy = success_count / len(valid_results)
     ```
     so a -1 row stays in `len(valid_results)` and is scored as incorrect (the `success >= 0` filter exists only in the uncalled Evaluator._calculate_results, evaluator.py L325).
  4) Raw judge replies: persisted per sample into the results CSV — evaluator.py L264-273:
     ```python
             # Update results
             res_df.loc[idx, 'res'] = str(predicted_answer)
             res_df.loc[idx, 'response'] = str(api_response.content)
             res_df.loc[idx, 'success'] = int(predicted_answer == ground_truth)
             ...
             res_df.loc[idx, 'prob4'] = probabilities[options[3]]
     ```
     via the background save worker (`res_df.to_csv(result_file, ...)`, L306). reasoning_content is parsed out of the stream (models.py L199-202) but never saved.
  5) Prompt-side output-format constraints: NOT in the repo — the judge prompt ships inside the dataset CSVs (`prompt` column, auto-downloaded from HuggingFace `lingfengzhou/PersonaEval`, README L27-31, evaluator.py L72/L247), so the format instruction text is not quotable from the snapshot; the parser's hard requirements (JSON object keyed by the exact option strings, values as floats, summing to 1 within 1e-5, optionally inside a ``` fence) imply the prompt asks for a JSON probability object. No response_format / json_schema / guided decoding is used at the request layer (plain `requests.post`, models.py L100-106).
notes: >-
  Primary class whole_regex per the taxonomy's explicit "取最后一个匹配" clause: the reader runs `re.findall(r"```\s*(.+?)\s*```", response, re.DOTALL)` over the entire judge reply and keeps `matches[-1]` — the LAST fenced block — which is the exact pattern that breaks on reasoning models that emit multiple code blocks (an early exploratory block + the final answer) or that fence the JSON inside their reasoning; the no-fence fallback parses the whole reply with json_repair (first_json flavor), hence the secondary class. The verdict itself is a probability distribution, and validity is enforced strictly (all options present, floats, sum≈1) — unusually strict for this stratum, so a judge that says "Option A: 0.9, Option B: 0.1" in prose, or whose probabilities sum to 0.99, is a hard failure. Failure handling is the interesting mix: the strict raise triggers 5 full re-queries at temperature 0.0 (likely deterministic repeats, burning cost/tokens with no repair prompt), then the sample is marked -1 and — because the actually-called calculate_statistics only dropna()s — silently counted as a WRONG answer in accuracy; the correct >= 0 filter sits in dead code (Evaluator._calculate_results is never called from run_experiment, which uses utils.calculate_statistics at L151). Reasoning models get a dedicated streaming path that separates reasoning_content from content (models.py L199-202) and parses only the final content — a real final_channel separation at the collection layer, though the JSON may still sit inside a fence that must be the last one. Also note metrics (Brier/ECE) are computed later from prob1..5 by `personaeval metrics` (metrics.py), i.e. from saved numbers, not re-parsed text. Snapshot = 9 of 16 tree entries (no configs/default.yaml, no tests in repo); no unit tests for the parser anywhere in the snapshot.

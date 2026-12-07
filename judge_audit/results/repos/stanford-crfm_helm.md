repo: stanford-crfm/helm
stratum: S1
paper_or_purpose: Holistic Evaluation of Language Models (Liang et al., arXiv:2211.09110) — this snapshot is HELM v2 (`helm` package): model-graded evaluation happens via the annotator suite (MedHELM/Omni-MATH/WildBench/AirBench/Arabic benchmarks, `model_as_judge.py` LLMAsJury) and the critique metrics (summarization/instruction-following/reka-vibe/GPT-4v critiques)
judge_model_default: openai/gpt-4o-2024-05-13 — hard-coded in score_with_reasoning_with_gpt_and_llama (src/helm/benchmark/annotation/model_as_judge.py:35), omni_math_annotator.py:60, financebench_annotator.py:57; newer Arabic annotators hard-code "openai/gpt-5.4-2026-03-05" (arabic_finance_calculation_annotator.py:61); MedHELM judges.yaml also lists meta/llama-3.3-70b-instruct and anthropic/claude-3-7-sonnet-20250219 (src/helm/benchmark/scenarios/medhelm/judges.yaml:5-14)
extraction_class: whole_regex [+ first_json (financebench `{...}` brace-slice, LLMAsJury `re.search(r"\{.*\}")` with a "+"}" repair), whole_substring on the parsed field (Omni-MATH "TRUE"/"FALSE"), structured multiple-choice critique answers for the critique metrics]
failure_behavior: mixed — alrage defaults to 0.0; LLMJuryMetric defaults to default_score=0.0 when no annotation parsed; empty model output defaults `empty_output_equivalence_judgement` to False; WildBench/Omni-MATH/RekaVibe/LLMAsJury return None (annotation recorded as None and skipped); air_bench/financebench/autobencher/arabic_* raise (AnnotatorResponseParseFailure / Exception, propagated by AnnotationExecutor as AnnotationExecutorError)
logs_raw: partial — the judge's raw reply is stored in the annotations ONLY on parse failure (`result[f"{short_name}_response_text"] = e.response_text`, model_as_judge.py:57); `prompt_text` is always stored; on success only extracted fields are kept; the critique-client cache (where raw critiques would live) is outside the snapshot
extraction_tests: no — tests in the snapshot cover the annotator factory wiring and dummy annotator (test_annotator_factory.py, test_dummy_annotator.py) and programmatic reference metrics (test_evaluate_reference_metrics.py); no test exercises any judge-reply parsing function
evidence: |
  1) MAIN PATH CALL CHAIN: `helm-run` (CLI entry not in the snapshot) → Runner → AnnotationExecutor.execute (src/helm/benchmark/annotation_executor.py:83-126) → AnnotatorFactory.get_annotator → concrete annotators (model_as_judge.LLMAsJuryAnnotator, omni_math, wildbench, alrage, ...) whose `annotate()` calls `auto_client.make_request(Request(...))` and reads `annotator_response.completions[0].text`; annotations are attached to request states (annotation_executor.py:130-137) and later turned into metrics by AnnotationLabelMetric / AnnotationNumericMetric (src/helm/benchmark/metrics/annotation_metrics.py:11-71, which read `request_state.annotations[...]` — AnnotationLabelMetric RAISES on an unrecognized label, annotation_metrics.py:35-41). The critique metrics go through `metric_service.make_critique_request(...)` (summarization_critique_metrics.py:79) whose client (helm.common.critique_request / critique clients) is NOT in the snapshot. `basic_metrics.py` is purely programmatic (exact match etc., no LLM) — the LLM-graded paths are the annotation suite and critique metrics.

  2) VERDICT EXTRACTION (verbatim). The dominant pattern in the annotation suite is a fuzzy regex over the WHOLE reply for <reasoning>/<score> markup:
     `src/helm/benchmark/annotation/model_as_judge.py:85-102`:
     ```
         # fuzzy match regex check, allows for different casing, or forgetting / in end tag
         reasoning_match = re.search(
             r"<\s*reasoning\s*>(.*?)<\/?\s*reasoning\s*>", annotator_response_text, re.DOTALL | re.IGNORECASE
         )
         score_match = re.search(r"<\s*score\s*>(.*?)<\/?\s*score\s*>", annotator_response_text, re.DOTALL | re.IGNORECASE)
         if not reasoning_match or not score_match:
             raise AnnotatorResponseParseFailure(
                 message=f"Could not parse markup in raw response: '{annotator_response_text}'",
                 response_text=annotator_response_text,
             )
         reasoning = reasoning_match.group(1).strip()
         try:
             score = float(score_match.group(1).strip())
         except ValueError:
             raise AnnotatorResponseParseFailure(
                 message=f"Could not parse score as float from raw request: '{annotator_response_text}'",
                 response_text=annotator_response_text,
             )
     ```
     (same pattern in air_bench_annotator.py, autobencher_{safety,capabilities}_annotator.py, arabic_{legal,content_generation,finance_calculation}_annotator.py.)

     alrage takes the FIRST number anywhere in the reply:
     `src/helm/benchmark/annotation/alrage_annotator.py:50-59`:
     ```
         def _parse_annotator_response(self, response: str) -> float:
             """Process the judge's response to extract the score"""
             try:
                 # Extract the first number from the response content
                 score = float(next(num for num in response.split() if num.replace(".", "", 1).isdigit()))
                 return min(max(score / 10.0, 0.0), 1.0)
     
             except Exception as e:
                 hwarn(f"Error while processing judge response: {e}")
                 return 0.0
     ```

     financebench slices the outermost braces and json.loads:
     `src/helm/benchmark/annotation/financebench_annotator.py:68-78`:
     ```
             # OpenAI models like to surround JSON objects with ```json and ``` Markdown formatting.
             # This strips everything outside the outermost {} brackets.
             json_start_index = annotator_response_text.find("{")
             json_end_index = annotator_response_text.rfind("}")
             if json_start_index < 0 or json_end_index < 0:
                 raise Exception(f"Malformed annotator response: {annotator_response_text}")
             annotator_response_json = annotator_response_text[json_start_index : json_end_index + 1]
             try:
                 annotator_response_parsed = json.loads(annotator_response_json)
             except JSONDecodeError:
                 raise Exception(f"Malformed annotator response: {annotator_response_text}")
     ```

     LLMAsJury sanitizes the reply with a greedy brace regex, then json.loads with a "}"-append repair:
     `src/helm/benchmark/annotation/model_as_judge.py:143-151`:
     ```
         def _sanitize_model_response(self, model_response: str) -> str:
             """
             Sanitize the model response to extract JSON.
     
             :param model_response: Raw model response
             :return: Extracted JSON string
             """
             json_match = re.search(r"\{.*\}", model_response, re.DOTALL)
             return json_match.group(0) if json_match else model_response
     ```
     `src/helm/benchmark/annotation/model_as_judge.py:279-299`:
     ```
                 try:
                     annotator_criteria = json.loads(annotator_output)
                 except json.JSONDecodeError as e:
                     if e.msg == "Expecting ',' delimiter":
                         # Attempt to fix incomplete JSON by adding a closing brace
                         annotator_output = annotator_output + "}"
                         try:
                             annotator_criteria = json.loads(annotator_output)
                         except Exception as ex:
                             hwarn(
                                 f"Error parsing response from {model_info.model_name} "
                                 f"after adding closing brace: {ex}. "
                                 f"Model output: {annotator_output}"
                             )
                             return None
                     else:
                         # For other JSON decoding errors
                         hwarn(
                             f"JSON decoding error from {model_info.model_name}: {e}. " f"Model output: {annotator_output}"
                         )
                         return None
     ```

     RekaVibe critique metric: regex for "Rating:" then skip on miss:
     `src/helm/benchmark/metrics/reka_vibe_critique_metrics.py:49-58`:
     ```
         def _extract_score_from_reka_output(self, evaluator_response: str):
             """
             Extract the score from the evaluator response. Refer to the official Vibe-Eval implementation:
             https://github.com/reka-ai/reka-vibe-eval/blob/3852d4712da172a7b85dddeffc4f9c3482a6f4c9/evaluate.py#L159-#L164
             """
             re_match = re.search(r"Rating:\s*([1-5])", evaluator_response)
             if re_match is None:
                 hlog(f"Error parsing answer: {evaluator_response}. Skipping question (and so the respondent entirely)")
                 return None
             return int(re_match.group(1))
     ```

     Omni-MATH (the math-equivalence judge) parses a "## "-sectioned report and compares the field to a keyword:
     `src/helm/benchmark/annotation/omni_math_annotator.py:118-128`:
     ```
                     try:
                         equivalence_judgement_str = report_parts["Equivalence Judgement"].strip().upper()
                         if equivalence_judgement_str == "TRUE":
                             equivalence_judgement = True
                         elif equivalence_judgement_str == "FALSE":
                             equivalence_judgement = False
                         else:
                             hwarn(
                                 "OmniMATHAnnotator got a non-boolean Equivalence Judgement from annotation from "
                                 f"{annotator_model_info.model_name}: {equivalence_judgement_str}"
                             )
     ```

  3) FAILURE BRANCHES:
     - Default 0.0 when the judge reply cannot be parsed (alrage, quoted above: `return 0.0`).
     - Default score for unparsed jury annotations:
       `src/helm/benchmark/metrics/llm_jury_metrics.py:20-25,36-43`:
       ```
               default_score: float = 0.0,
       ```
       ```
               scores: List[int] = []
               score = self.default_score
               for annotation_key, annotation_dict in annotations.items():
                   if annotation_key in self.annotator_models.keys() and annotation_dict is not None:
                       for val in annotation_dict.values():
                           scores.append(int(val["score"]))
               if scores:
                   score = sum(scores) / len(scores)
       ```
     - Empty model output short-circuits to a FALSE equivalence verdict without judging the model:
       `src/helm/benchmark/annotation/model_as_judge.py:217-224`:
       ```
               # Check for empty model output
               model_output_text = request_state.result.completions[0].text
               if not model_output_text.strip():
                   hwarn("Annotator skipped sending requests because the model response was empty")
                   return {
                       "prompt_text": None,
                       "empty_output_equivalence_judgement": False,
                   }
       ```
     - WildBench leaves score None on malformed reply (wildbench_annotator.py:103-121: regex miss or
       float() failure → hwarn with the raw reply, `score` stays None).
     - air_bench/financebench/autobencher/arabic_* raise (quoted above), which the executor converts
       into a run-level `AnnotationExecutorError` (annotation_executor.py:130-137).

  4) RAW REPLY ON DISK: only the failed-parse path keeps the raw reply, inside the annotation dict:
     `src/helm/benchmark/annotation/model_as_judge.py:54-57`:
     ```
             except AnnotatorResponseParseFailure as e:
                 result[f"{short_name}_score"] = None
                 result[f"{short_name}_reasoning"] = None
                 result[f"{short_name}_response_text"] = e.response_text
     ```

  5) OUTPUT-FORMAT CONSTRAINTS IN THE PROMPTS (in-snapshot):
     - Reka vibe (src/helm/benchmark/metrics/reka_vibe_critique_metrics.py:37-40):
     ```
     The rating should be 1-5, where 1 is incorrect and 5 is correct.
     Your response should be in the format:
     Short Explanation: (explanation in only one sentence)
     Rating: (int)"""
     ```
     - alrage (src/helm/benchmark/annotation/alrage_annotator.py:46): "اكتب رقماً فقط من 0 إلى 10 بدون أي نص إضافي:" ("write only a number from 0 to 10, no additional text")
     - LLMAsJury reformat (model_as_judge.py internal) and med_dialog prompt embed a JSON example with
       `"score": 0, "explanation": "Brief explanation of why this score was given."`
       (src/helm/benchmark/annotation/med_dialog_annotator.py:46-55).
notes: |
  Snapshot has 151 of 160 listed files (missing ones are empty __init__.py files). The whole `helm.common.critique_request` / critique-client layer that executes CritiqueRequests (used by summarization/instruction-following/gpt4v/image critique metrics) is NOT in the snapshot, so for those metrics I could only quote the metric side: answers arrive as structured multiple-choice strings and unknown answers raise ValueError (summarization_critique_metrics.py:95-103). The annotator templates (e.g. omni_math gpt_evaluation_zero_shot_template.txt) are also absent.
  Classification: the annotation suite is the main HELM LLM-judge path today and its dominant reader is the fuzzy `<score>` whole-reply regex (6+ annotators) → primary `whole_regex`; secondary `first_json` (financebench brace slice; LLMAsJury `{.*}` + "}" repair). alrage's first-number-in-reply is also whole_regex-family (grep found no re.match/startswith judge parsing; `evaluate_reference_metrics.py:110` `startswith` is programmatic gold-vs-pred, and gpqa_chain_of_thought_metric.py's `re.search(r"answer is ...")` parses the MODEL's answer, not a judge's).
  Mixed failure behavior is real and per-annotator: 0.0 default (alrage), default_score=0.0 (LLMJuryMetric), False default for empty outputs (model_as_judge/omni_math), None-and-skip (wildbench/omni_math/reka/llmasjury), raise (air_bench/financebench/autobencher/arabic). No retries anywhere in the annotators — a parse failure is terminal for that instance.
  The alrage default is the sharpest silent flip: any unparseable judge reply becomes score 0.0 (a *wrong answer* verdict), only via hwarn.

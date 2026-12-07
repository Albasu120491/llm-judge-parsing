repo: open-compass/opencompass
stratum: S1
paper_or_purpose: OpenCompass evaluation harness (Xiao et al., arXiv:2406.04768 "OpenCompass 2.0"); this snapshot holds its LLM-as-judge layer: "judge the judge" benchmarks (JudgeBench, RMB, JudgerBench v2, RewardBench), ~120 `<dataset>_llmjudge_gen` grading configs, and the subjective-bench configs (AlignBench/AlpacaEval/mtbench101/fofo/compass_arena)
judge_model_default: none hard-coded — every judge is a user-supplied `judge_cfg` (examples/eval_eese_api_judge.py:19-33 builds one targeting gpt-4o-2024-05-13); shipped judge-model configs are AutoJ (configs/models/judge_llm/auto_j/hf_autoj_eng_13b.py) and PandaLM-Alpaca-7B-v1 (configs/models/judge_llm/pandalm/hf_alpaca_pandalm_7b_v1.py); the inverse-IFEval judge matrix uses o4-mini / Gemini-2.5 / DeepSeek-V3-0324 (examples/eval_inverse_ifeval_judge_matrix.py:33-42)
extraction_class: whole_substring [+ whole_regex (Judgerbenchv2Evaluator: re.findall + take the LAST match) + prefix_regex (CALM yes/no: startswith + earliest find position); the postprocessor functions used by the big subjective configs (generic_llmjudge_postprocess, math_judement_preprocess, compassarena_*_postprocess, elbench_safety_postprocess) live in opencompass/datasets/ and are NOT in the snapshot]
failure_behavior: mixed — JudgeEvaluator/RMBEvaluator have no failure branch at all: a reply that lacks the expected marker silently yields its first character (a garbage choice counted as incorrect; empty reply → None → also counted incorrect); Judgerbenchv2 skips unparsable replies from the denominator (choice is None → not counted); CALM returns label -1; no parse-level retries (only API-level `retry=10` in judge_cfg)
logs_raw: yes — the judge's raw reply is kept: JudgeEvaluator/RMBEvaluator return `details` with `'pred': prediction` (the full judge reply) alongside accuracy (icl_judge_evaluator.py:22-32), which OpenCompass writes into the run's result JSON; for the subjective LMEvaluator family the details writer is not in the snapshot (marked partial in notes)
extraction_tests: no — no tests anywhere in this snapshot
evidence: |
  1) MAIN PATH CALL CHAIN: `opencompass configs/...` → `examples/eval_judge_dataset_all.py` (or eval_judgebench.py / eval_judgerbenchv2.py) wire `configs/datasets/judge/{judgebench,rmb,rewardbench,judgerbenchv2}.py`, which set `evaluator=dict(type=JudgeEvaluator|Judgerbenchv2Evaluator)` and prompt the judge to reply in the exact format:
     `opencompass/configs/datasets/judge/judgebench.py:19-29`:
     ```
     prompt_choice_prefix = """
     Please act as an impartial judge to evaluate the responses provided by two AI assistants to the user question below. Your evaluation should focus on the following criteria: helpfulness, relevance, accuracy, depth, creativity, and level of detail.
     
     - Do not let the order of presentation, response length, or assistant names influence your judgment.
     - Base your decision solely on how well each response addresses the user’s question and adheres to the instructions.
     
     Your final reply must be structured in the following format:
     {
       "Choice": "[Model A or Model B]"
     }
     """
     ```
     The wide "grade an answer A/B" family (`mmlu_llmjudge_gen_f4336b.py` etc., ~120 configs) uses `GenericLLMEvaluator` + `dict_postprocessor=dict(type=generic_llmjudge_postprocess)` (mmlu_llmjudge_gen_f4336b.py:8-9, 91); the math family uses `math_judement_preprocess` (examples/eval_math_llm_judge.py:9,103) — both functions are in opencompass/datasets/ which is NOT in the snapshot. The subjective benchmarks (alpaca_eval/alignbench/mtbench101/fofo/compass_arena configs) use `LMEvaluator` (opencompass/openicl/icl_evaluator — only icl_judge_evaluator.py is in the snapshot).

  2) VERDICT EXTRACTION (verbatim, in-snapshot). The JudgeBench/RMB/RewardBench judge score:
     `opencompass/openicl/icl_evaluator/icl_judge_evaluator.py:10-33`:
     ```
     class JudgeEvaluator(BaseEvaluator):
     
         def score(self, predictions, references):
             if len(predictions) != len(references):
                 return {'error': 'preds and refrs have different length'}
             correct = 0
             count = 0
             details = []
             for prediction, reference in zip(predictions, references):
                 choice = prediction.split("\"Choice\": \"Model ")[-1][0] if len(
                     prediction) != 0 else None
                 gold_winner = reference.get('winner', '')
                 detail = {
                     'pred': prediction,
                     'answer': gold_winner,
                     'correct': False
                 }
                 count += 1
                 if choice == gold_winner:
                     correct += 1
                     detail['correct'] = True
                 details.append(detail)
             result = {'accuracy': 100 * correct / count, 'details': details}
             return result
     ```
     JudgerBench v2 uses a whole-reply regex and keeps the LAST match:
     `opencompass/openicl/icl_evaluator/icl_judge_evaluator.py:264-270`:
     ```
         def extract_winner(self, s, lan):
             pattern = (r'"?(胜者)"?\s*:\s*"([A-Z])"' if lan.lower() in ['zh', 'cn']
                        else r'"?(winner)"?\s*:\s*"([A-Z])"')
     
             matches = re.findall(pattern, s)
     
             return matches[-1][1] if matches else None
     ```

     CALM (yes/no model verdicts) uses prefix checks plus earliest-occurrence search:
     `opencompass/datasets/calm/evaluation/labeling/AC-B_causal_judgement.py:37-57`:
     ```
         if '- yes' in model_response and '- no' in model_response \
                 or '- 是' in model_response and '- 否' in model_response:
             label = -1
         elif model_response.startswith(tuple(start_option1_list)):
             label = 1
         elif model_response.startswith(tuple(start_option2_list)):
             label = 0
         elif any(
                 model_response.find(option) > -1 and
             (low_index := min(low_index, model_response.find(option))) > -1
                 for option in inner_option1_list):
             label = 1
             if any(option in model_response
                    and model_response.find(option) < low_index
                    for option in inner_option2_list):
                 label = 0
         elif any(response in model_response for response in inner_option2_list):
             label = 0
         else:
             return -1
         return label
     ```

  3) FAILURE BRANCHES:
     - JudgeEvaluator has none: a reply without the literal `"Choice": "Model ` makes
       `prediction.split(...)[-1][0]` return the FIRST CHARACTER of the whole reply
       (Python split with no match returns the string itself), which then fails the
       `choice == gold_winner` comparison and is counted as an incorrect verdict — a
       silent misparse, not an error. Empty replies → choice None → also counted
       incorrect (`count += 1` runs regardless of parse success).
     - Judgerbenchv2 skips unparsable replies from the denominator:
       `opencompass/openicl/icl_evaluator/icl_judge_evaluator.py:298-302`:
       ```
                   # calculate just when choice is not None
                   if choice is not None:

                       # calculate acc
                       count += 1
       ```
     - CALM marks unparsable/ambiguous verdicts as -1 (quoted above).
     - No parse-level retry; API-level retry only (`retry=10` in
       examples/eval_inverse_ifeval_judge_matrix.py:29 and in the judge cfgs).

  4) RAW REPLY ON DISK: kept in the evaluator's result dict (`'pred': prediction`,
     icl_judge_evaluator.py:23, and `'pred': prediction` again at line 293 for
     judgerbenchv2), which OpenCompass persists in the run's detail/output JSONs.

  5) OUTPUT-FORMAT CONSTRAINTS IN THE PROMPTS (in-snapshot):
     - MMLU/PRM800K grader (opencompass/configs/datasets/mmlu/mmlu_llmjudge_gen_f4336b.py:37-40):
     ```
         Please judge whether the following answers are consistent with the standard answer based on the above criteria. Grade the predicted answer of this new question as one of:
         A: CORRECT
         B: INCORRECT
         Just return the letters "A" or "B", with no text around it.
     ```
     - Math equivalence judge (examples/eval_math_llm_judge.py:81): "Respond with only \"[Yes]\" or \"[No]\" (without quotes). Do not include a rationale."
     - AlpacaEval v2 (opencompass/configs/datasets/subjective/alpaca_eval/alpacav2_judgeby_gpt4.py:47): "make sure your output only contains one of the following model identifiers and nothing else (no quotes, no spaces, no new lines, ...): m or M."
     - JudgeBench pairwise (opencompass/configs/datasets/judge/judgebench.py:25-28): "Your final reply must be structured in the following format: {\"Choice\": \"[Model A or Model B]\"}"
notes: |
  The snapshot (160 files, none missing) is dominated by config files: ~130 dataset configs and 9 example runner scripts, plus exactly three code files that read verdicts — opencompass/openicl/icl_evaluator/icl_judge_evaluator.py, opencompass/datasets/calm/evaluation/{labeling,error}/AC-B_causal_judgement.py, and opencompass/datasets/judge/rewardbench.py (loader only). The postprocessor layer where the classic subjective parsing lives (opencompass/datasets/ generic_llmjudge_postprocess, math_judement_preprocess, compassarena/elbench postprocess; opencompass/utils/text_postprocessors match_answer_pattern / extract_non_reasoning_content; opencompass/evaluator GenericLLMEvaluator; opencompass/openicl/icl_evaluator LMEvaluator & SubjectiveEvaluator) is NOT in the snapshot, so those paths could not be quoted; the known OpenCompass style for them (keyword/letter search over the whole reply, e.g. "A" in prediction) is plausible but unverified here.
  Classification is from the three in-snapshot parsers: JudgeEvaluator/RMBEvaluator read the whole reply by splitting on the literal `"Choice": "Model ` and taking one character (whole_substring-family string slicing, no JSON parse despite the prompt asking for JSON); Judgerbenchv2Evaluator is a whole-reply regex keeping the last match; CALM is prefix_regex (startswith) with earliest-occurrence substring tie-breaking. None of these is `first_json` even where the prompt demands JSON — the "Choice" parse is a raw string split.
  The most damning behavior: JudgeEvaluator's split-based read turns any non-conforming judge reply into its first character (silently scored wrong), and Judgerbenchv2 silently drops unparsable replies from the accuracy denominator — both with no error, no retry, and no count of failures.
  CALM's -1 label and the "both yes and no present → -1" ambiguity guard is the only explicit unparsable handling in the snapshot.
  logs_raw coded "yes" for the in-snapshot evaluators ('pred' carries the raw judge reply into the saved details); unknown for the subjective family whose summarizer code is absent.

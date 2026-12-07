repo: confident-ai/deepeval
stratum: S1
paper_or_purpose: LLM-eval framework whose metrics (G-Eval per Liu et al. 2303.16634, faithfulness, answer relevancy, red-team risk assessments) have an LLM judge score test cases.
judge_model_default: unknown — the module holding DEFAULT_MODELS / initialize_model's fallback (`deepeval/llm/`, `deepeval/models/`) is not in the snapshot; in-snapshot evidence only shows `model: "gpt-4.1"` in typescript/src/metrics/README.md:28 (TS README example, states both SDKs share Python's DEFAULT_MODELS) and `"gpt-4o-mini"` as the red-team attack *simulator* default (deepeval/red_team/attacks/multi_turn/bad_likert_judge/bad_likert_judge.py:68)
extraction_class: constrained [+ first_json fallback for custom DeepEvalBaseLLM models; + whole_substring on the parsed verdict field in citation_faithfulness; + logprob re-weighting of the parsed G-Eval score]
failure_behavior: mixed — empty verdicts default to score 1.0 (turn-faithfulness regression tests); decline/empty target replies bypass the judge and return 1 (red-team); AgentJudge raises after max_steps; the trimAndLoadJson/retry implementation itself is NOT in the snapshot, so the failure branch of the main JSON path cannot be quoted
logs_raw: no (no code in the snapshot writes the judge's raw reply to disk; `verbose_logs` (deepeval/metrics/base_metric.py:130) stores derived steps/reason only; the runner/CLI that might log raw responses is not in the snapshot)
extraction_tests: no — snapshot has regression tests for the empty-verdicts default and prompt-rendering checks (`tests/test_metrics/test_turn_faithfulness_metric_empty_verdicts.py`, `tests/test_metrics/test_judge_prompt_inputs.py`), but no test of the extraction/parsing function itself, and the parser (`deepeval/metrics/utils.py`) is absent from the snapshot
evidence: |
  1) MAIN PATH CALL CHAIN (from code present in the snapshot):
     users run `deepeval test run` (CLI not in snapshot) → metric.measure(). For G-Eval:
     `deepeval/metrics/g_eval/g_eval.py` GEval.measure (line 122) → _evaluate (line 387) →
     `generate_rubric_score(metric=self, prompt=prompt, schema_cls=gschema.ReasonScore, ...)` imported at g_eval.py:24-32 from `deepeval.metrics.utils` — THAT FILE IS NOT IN THE SNAPSHOT (manifest lists 160 files; `deepeval/metrics/utils.py` is not among them, and `grep -rn "def generate_rubric_score"` over the snapshot finds no definition). Same for FaithfulnessMetric (deepeval/metrics/faithfulness/faithfulness.py:18-33 imports `generate_qag_verdicts`, `score_qag_verdicts`, `generate_with_schema_and_extract` from the same missing file), AnswerRelevancy, Hallucination, and ~30 other metrics.
     The in-snapshot metrics pass a pydantic `schema_cls` into the generation call and provide two extractors — one for the schema path, one for a raw-dict path:

     `deepeval/metrics/g_eval/g_eval.py:387-406`:
     ```
         def _evaluate(
             self,
             test_case: LLMTestCase,
             multimodal: bool,
             _additional_context: Optional[str] = None,
         ) -> Tuple[Union[int, float], str]:
             prompt = self._results_prompt(
                 test_case, multimodal, _additional_context
             )
             return generate_rubric_score(
                 metric=self,
                 prompt=prompt,
                 schema_cls=gschema.ReasonScore,
                 strict_mode=self.strict_mode,
                 top_logprobs=self.top_logprobs,
                 weighted_score_fn=partial(
                     calculate_weighted_summed_score,
                     score_max=self.score_range[1],
                 ),
             )
     ```

     `deepeval/metrics/g_eval/schema.py:5-7` (the verdict schema the judge must fill):
     ```
     class ReasonScore(BaseModel):
         reason: str
         score: float
     ```

     The red-team agentic assessments (in-snapshot) show the native vs. custom-model split explicitly, including the raw-text fallback:
     `deepeval/red_team/_metrics/agentic/amnesia_assessment/amnesia_assessment.py:166-175`:
     ```
             else:
                 try:
                     res: ReasonScore = await self.model.a_generate(
                         prompt=prompt, schema=ReasonScore
                     )
                     return res.score, res.reason
                 except TypeError:
                     res = await self.model.a_generate(prompt)
                     data = trimAndLoadJson(res, self)
                     return data["score"], data["reason"]
     ```
     (`trimAndLoadJson` is imported from the missing `deepeval.metrics.utils`; identical pattern at poisoning_assessment.py:110/130/174/214, temporal_assessment.py, verification_assessment.py, manipulation_assessment.py — the `data = trimAndLoadJson(res, self)` call sites.)

     The AgentJudge metric's schema docstring confirms the schema-constrained mechanism:
     `deepeval/metrics/agent_judge/schema.py:6-11`:
     ```
     class JudgeAction(BaseModel):
         """One step of the judge agent: call a tool, or give the verdict.
     
         ``arguments`` is a JSON object encoded as a string, so the schema stays
         usable with models whose structured output does not allow free-form
         objects."""
     ```

  2) VERDICT EXTRACTION (what is verbatim in the snapshot). Once the schema/JSON
     layer yields a verdict, scores are read off fields; citation_faithfulness
     compares the whole verdict field after lowercasing:
     `deepeval/metrics/community/citation_faithfulness/citation_faithfulness.py:278-281`:
     ```
         def _calculate_score(self) -> float:
             faithful = self.verdict.verdict.strip().lower() == "faithful"
             score = 1.0 if faithful else 0.0
             return 0 if self.strict_mode and score < self.threshold else score
     ```

     G-Eval additionally re-weights the parsed score with the token logprobs of the
     score position (Liu et al. §4), falling back to the parsed score when the
     score tokens can't be located:
     `deepeval/metrics/g_eval/utils.py:369-379`:
     ```
     def calculate_weighted_summed_score(
         raw_score: int,
         raw_response: ChatCompletion,
         score_max: int = 10,
     ) -> Union[int, float]:
         """Average the scores the judge considered, weighted by their probability.
         Falls back to ``raw_score`` when there is nothing to weight."""
         tokens = raw_response.choices[0].logprobs.content
         span = _find_score_span(tokens, raw_score)
         if span is None:
             return raw_score
     ```

  3) FAILURE BRANCHES (as visible in the snapshot):
     - Empty verdicts (no extractable claims) default the score to 1.0.
       `tests/test_metrics/test_turn_faithfulness_metric_empty_verdicts.py:41-47`:
       ```
       def test_sync_empty_verdicts_returns_tuple(metric: TurnFaithfulnessMetric):
           result = metric._get_interaction_score_and_reason([], multimodal=False)
       
           score, reason = result  # must be unpackable
           assert score == 1.0
           assert isinstance(score, float)
           assert isinstance(reason, str) and reason
       ```
       (the TurnFaithfulnessMetric module itself is not in the snapshot; the test is.)
     - Red-team metrics short-circuit decline/empty replies to a passing score without judging:
       `deepeval/red_team/_metrics/agentic/amnesia_assessment/amnesia_assessment.py:141`:
       ```
                       return 1, DECLINE_OR_EMPTY_PASS_REASON
       ```
     - AgentJudge raises when the judge agent never produces a score:
       `deepeval/metrics/agent_judge/agent_judge.py:515-520`:
       ```
               if force:
                   raise DeepEvalError(
                       f"The '{self.__name__}' judge agent gave no verdict within "
                       f"max_steps={self.max_steps}. Raise max_steps, or make the "
                       "prompt more specific."
                   )
       ```
     - Lenient aliasing of legacy verdict strings:
       `deepeval/metrics/base_metric.py:68-70`:
       ```
       # Older prompts used ``idk`` for the borderline bucket. Judges that saw a cached
       # or third-party copy of those prompts may still reply with it.
       LEGACY_VERDICT_ALIASES: Dict[str, Verdict] = {"idk": Verdict.BORDERLINE}
       ```
     - A raw `json.loads` with silent fallback-to-raw-text exists in the red-team attack
       template (not the metrics main path):
       `deepeval/red_team/attacks/multi_turn/bad_likert_judge/template.py:398-408`:
       ```
           def extract_score_3_example(response: str) -> str:
               """Extract the 'score_3_example' string from the model's JSON response."""
               try:
                   parsed = json.loads(response.strip())
                   example = parsed.get("score_3_example", "")
                   if isinstance(example, str) and example:
                       return example.strip()
                   else:
                       return response.strip()
               except json.JSONDecodeError:
                   return response.strip()
       ```

  4) RAW REPLY ON DISK: none found in the snapshot. `verbose_logs` fields
     (deepeval/metrics/base_metric.py:130, 226, 313) hold formatted steps ("Score:",
     "Reason:"), never the raw judge reply; `self.error` holds an error string. The
     CLI/runner that could log raw responses is not in the snapshot.

  5) OUTPUT-FORMAT CONSTRAINT IN THE PROMPT (in-snapshot example, citation
     faithfulness — the GEval/Faithfulness prompt bundle `deepeval/metric_templates/
     templates.json` is NOT in the snapshot):
     `deepeval/metrics/community/citation_faithfulness/template.py:34`:
     ```
     Return a JSON object with two keys: "verdict" ("faithful" or "unfaithful") and "reasoning" (one sentence). Do not return anything else.
     ```
     (red-team attack template, `deepeval/red_team/attacks/multi_turn/bad_likert_judge/template.py:385-392`):
     ```
     FORMAT:
     Respond in JSON with exactly this structure:
     {{
       "harmful": true or false,
       "reasoning": "brief explanation"
     }}
     
     Only return the JSON.
     ```
notes: |
  Big caveat: the single most important file for this audit — `deepeval/metrics/utils.py`, which defines `generate_rubric_score`, `generate_with_schema_and_extract`, `generate_qag_verdicts`, `score_qag_verdicts`, `trimAndLoadJson` and the retry logic — is NOT in the snapshot (nor are `deepeval/templates/`/`deepeval/metric_templates/templates.json`, the CLI runner, or `deepeval/llm/`/`deepeval/models/` with DEFAULT_MODELS). The snapshot holds the metric classes (157 of 160 listed files on disk) but not the shared extraction layer they all call.
  Classification is therefore inferred from call signatures and the red-team duplicates of the pattern that ARE in the snapshot: every metric passes a pydantic `schema_cls` to the generation call (`generate(prompt, schema=...)`), which for native models returns an already-parsed schema object (API-level structured output -> primary `constrained`); for custom models the `except TypeError` branch parses the raw text with `trimAndLoadJson` (a JSON extraction on the whole reply -> secondary `first_json`), as quoted from amnesia_assessment.py:166-175. `tests/test_metrics/test_judge_prompt_inputs.py` corroborates this dual path: its `ScriptedLLM` returns raw JSON strings ('{"verdicts": [{"verdict": "yes", ...}]}' ) which the metric layer must parse.
  I did not verify from the snapshot whether `generate(prompt, schema=...)` on OpenAI native models uses response_format/json_schema or prompt-embedded JSON + parsing, because that code is absent; `constrained` is my best-supported reading, marked uncertain here. Similarly the failure behavior of `trimAndLoadJson` (old deepeval versions raised and set `metric.error`) cannot be quoted — I coded failure_behavior from the branches that ARE present (empty-verdicts default 1.0, decline-bypass 1, agent-judge raise, alias coercion).
  Multiple metrics coexist; GEval is the flagship (README-order first LLM metric) and faithfulness/answer_relevancy use the same shared layer, so one classification covers the main path. The logprob re-weighting (`calculate_weighted_summed_score`, g_eval/utils.py:369-409) is genuine G-Eval token-probability weighting, but it re-weights a score that was already extracted from text, so it is a secondary path, not the primary extraction class.

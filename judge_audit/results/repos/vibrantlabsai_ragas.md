repo: vibrantlabsai/ragas
stratum: S1
paper_or_purpose: RAG evaluation framework (ES et al., "Ragas: Automated Evaluation of Retrieval Augmented Generation", arXiv:2309.15217) whose faithfulness/answer-relevancy/aspect-critic metrics use an LLM judge.
judge_model_default: gpt-4o in the README quickstart (`llm_factory("gpt-4o", client=client)` — README.md:109); gpt-4o-mini in metric docstrings (src/ragas/metrics/discrete.py:44, src/ragas/metrics/collections/faithfulness/metric.py:45); NV metrics' docstring targets "nvidia/Llama-3_3-Nemotron-Super-49B-v1" (src/ragas/metrics/_nv_metrics.py:23); no hard-coded default in the snapshot — llm is always user-supplied
extraction_class: constrained [+ whole_substring on the raw reply in the NV metrics (in-snapshot, verbatim below); the legacy PydanticPrompt JSON-parse layer (src/ragas/prompt/base.py) is NOT in the snapshot]
failure_behavior: mixed — legacy/new pipeline metrics default to np.nan when no statements/verdicts are produced; NV metrics retry the full LLM call 5 times and then default to np.nan (and wrap everything in `except Exception` → np.nan); the instructor layer's validation-retry behavior is not in the snapshot
logs_raw: no (MetricResult.traces store only {"input": prompt, "output": parsed-model-dump} — src/ragas/metrics/base.py:879-887, 903-908 and src/ragas/metrics/result.py:27-39; the raw judge text is never persisted by the metric layer)
extraction_tests: no — snapshot tests cover save/load persistence, decorators and e2e legacy-vs-v2 score migration against real LLMs (tests/e2e/metrics_migration/, conftest.py uses gpt-3.5-turbo, skips without API keys); no unit test of any judge-output parsing function, and the classic parser file is absent
evidence: |
  1) MAIN PATH CALL CHAIN (from the snapshot):
     README quickstart (`ragas quickstart` / DiscreteMetric, README.md:103-109) →
     `DiscreteMetric.score/ascore` (SimpleLLMMetric, src/ragas/metrics/base.py:874-911) →
     `llm.agenerate(prompt_input, response_model=self._response_model)` — the instructor-
     based structured-output LLM. `llm_factory` itself (src/ragas/llms/) is NOT in the
     snapshot. Same for the new collections metrics (e.g. Faithfulness v2:
     src/ragas/metrics/collections/faithfulness/metric.py:132-146) and for the legacy
     metrics still exported by `ragas.metrics.__init__` (src/ragas/metrics/__init__.py:43-47
     exports `_faithfulness` etc.): the legacy `Faithfulness._create_verdicts` calls
     `self.nli_statements_prompt.generate(...)` (src/ragas/metrics/_faithfulness.py:152-164),
     i.e. `PydanticPrompt.generate` from `ragas.prompt` — `src/ragas/prompt/base.py` is NOT
     in the snapshot (only `src/ragas/prompt/metrics/` is), so the classic is_xml/is_json
     parsing cannot be quoted from this snapshot.

     `src/ragas/metrics/base.py:892-911`:
     ```
         async def ascore(self, **kwargs) -> "MetricResult":
             from ragas.metrics.result import MetricResult
     
             llm = kwargs.pop("llm")  # Extract llm from kwargs for compatibility
             traces = {}
     
             # get prompt
             if not self.prompt:
                 raise Exception("prompt not passed")
             prompt_input = self.prompt.format(**kwargs)
     
             traces["input"] = prompt_input
             response = await llm.agenerate(
                 prompt_input,
                 response_model=self._response_model,
             )
             traces["output"] = response.model_dump()
             result = MetricResult(**response.model_dump())  # Fixed missing parentheses
             result.traces = traces
             return result
     ```

     The new prompt classes embed the JSON schema in the prompt text (prompt-level
     constraint; the API-level constraint is whatever the instructor LLM applies —
     that layer is missing):
     `src/ragas/prompt/metrics/base_prompt.py:117-126`:
     ```
             return f"""{self.instruction}
     Please return the output in a JSON format that complies with the following schema as specified in JSON Schema:
     {output_schema}Do not use single quotes in your response but double quotes,properly escaped with a backslash.
     
     {examples_str}
     -----------------------------
     
     Now perform the same with the following input
     input: {input_json}
     Output: """
     ```

  2) VERDICT EXTRACTION (verbatim, in-snapshot). The NV (Nemotron-style) metrics parse
     the judge's raw free-text reply by substring search over the WHOLE reply —
     first digit found wins, checked in ascending order:
     `src/ragas/metrics/_nv_metrics.py:83-89`:
     ```
         retry = 5  # Number of retries if rating is not in the first 8 tokens.
     
         def process_score(self, response):
             for i in range(5):
                 if str(i) in response[:]:
                     return i / 4
             return np.nan
     ```
     (the ContextRelevance twin checks the whole reply in order 2,1,0:
     `src/ragas/metrics/_nv_metrics.py:220-224`:
     ```
         def process_score(self, response):
             for i in [2, 1, 0]:
                 if str(i) in response:
                     return i / 2
             return np.nan
     ```

     Structured-path metrics read the verdict off pydantic fields once parsed:
     `src/ragas/metrics/collections/multi_modal_relevance/metric.py:131-132`:
     ```
             # Return score based on relevance verdict
             score = 1.0 if result.relevant else 0.0
     ```

     Classic metrics that re-parse judge text fields with substring/equality checks:
     `src/ragas/metrics/_summarization.py:196`:
     ```
             correct = sum([1 for a in answers if a.lower() == "1"])
     ```
     `src/ragas/metrics/_topic_adherence.py:215-217`:
     ```
                         elif isinstance(item, str):
                             # String representations of booleans
                             bool_list.append(item.lower() in ["true", "1", "yes"])
     ```

  3) FAILURE BRANCHES:
     - NV metrics: retry the whole LLM call up to 5 times (NaN check via `x == x`),
       then keep np.nan; every exception is swallowed into np.nan:
       `src/ragas/metrics/_nv_metrics.py:124-130`:
       ```
                       resp0 = await req0
                       score_ref_gen = resp0.generations[0][0].text
                       score_ref_gen = self.process_score(score_ref_gen)
                       if score_ref_gen == score_ref_gen:
                           break
                       else:
                           logger.warning(f"Retry: {retry}")
       ```
       `src/ragas/metrics/_nv_metrics.py:157-161`:
       ```
               except Exception as e:
                   logger.warning(
                       f"An error occurred: {e}. Skipping a sample by assigning it nan score."
                   )
                   score = np.nan
       ```
     - Legacy pipeline metrics: no statements → np.nan default:
       `src/ragas/metrics/_faithfulness.py:182-192`:
       ```
           def _compute_score(self, answers: NLIStatementOutput):
               # check the verdicts and compute the score
               faithful_statements = sum(
                   1 if answer.verdict else 0 for answer in answers.statements
               )
               num_statements = len(answers.statements)
               if num_statements:
                   score = faithful_statements / num_statements
               else:
                   logger.warning("No statements were generated from the answer.")
                   score = np.nan
       ```
     - Same default in the v2 collections metric:
       `src/ragas/metrics/collections/faithfulness/metric.py:119-121`:
       ```
               if not statements:
                   # No statements generated - return NaN like legacy
                   return MetricResult(value=float("nan"))
       ```
     - Retry knobs exist but their implementation is not in the snapshot:
       `src/ragas/metrics/_faithfulness.py:150`:
       ```
           max_retries: int = 1
       ```
       (same field in _aspect_critic.py:102, _context_recall.py:112, _summarization.py:146,
       _goal_accuracy.py:121/163, _domain_specific_rubrics.py:95.)

  4) RAW REPLY ON DISK: none in the snapshot. Traces carry the rendered prompt and the
     PARSED output only (`traces["output"] = response.model_dump()`, base.py:887/908;
     MetricResult validates that traces keys are exactly {"input","output"},
     src/ragas/metrics/result.py:29-39). Examples persist judge_label/judge_critique —
     derived fields (examples/ragas_examples/judge_alignment/evals.py:153-161).

  5) OUTPUT-FORMAT CONSTRAINTS IN THE PROMPTS:
     - instructor-style new prompts: "Please return the output in a JSON format that
       complies with the following schema as specified in JSON Schema: ..." (quoted
       above, src/ragas/prompt/metrics/base_prompt.py:118-119).
     - classic aspect critic (src/ragas/metrics/_aspect_critic.py:130):
     ```
     instruction = f"Evaluate the Input based on the criterial defined. Use only 'Yes' (1) and 'No' (0) as verdict.\nCriteria Definition: {self._definition}"
     ```
     - NV judge prompt (src/ragas/metrics/_nv_metrics.py:65-69):
     ```
     "Do not explain or justify your rating. Your rating must be only 4, 2 or 0 according to the instructions above.\n"
     "### Question: {query}\n"
     "### {answer0}: {sentence_inference}\n"
     "### {answer1}: {sentence_true}\n"
     "The rating is:\n"
     ```
notes: |
  The snapshot (160 files, none missing) covers src/ragas/metrics + src/ragas/prompt/metrics + tests, but NOT `src/ragas/prompt/base.py` (PydanticPrompt.generate — the parser used by every legacy `ragas.metrics` metric), NOT `src/ragas/llms/` (BaseRagasLLM / instructor llm_factory / agenerate with response_model — where response_format vs function-calling vs plain-text+instructor-retry is decided), and NOT `src/ragas/evaluate.py` (the `evaluate()` entry). So the classification of the two big paths rests on the visible call signatures:
  - new path: every new metric calls `llm.agenerate(prompt, response_model=<pydantic model>)` (quoted), i.e. instructor structured output — coded `constrained` per the guide's function-calling/API-level rule; whether a given backend falls back to plain text + JSON repair inside instructor is not visible in the snapshot.
  - legacy path: `PydanticPrompt.generate(data, llm, callbacks)` — parser file absent; the task brief's is_xml/is_json description matches upstream ragas but I could not verify it here, so I did not code it as the primary; noted instead.
  - The NV metrics are fully quotable and are the clearest in-snapshot example of fragile reading (`str(i) in response[:]` — comment claims "first 8 tokens" but the code scans the entire reply, and the ascending 0→4 order means any reply containing the digit "0" anywhere scores 0.0 before "4" can match).
  failure_behavior "mixed" reflects: nan defaults (legacy + v2 metrics), 5x retry then nan + swallow-all-exceptions (NV metrics); instructor's own retry/raise behavior is invisible here.
  Published papers overwhelmingly use the legacy `ragas.evaluate()` path, which is exactly the part whose parser is missing from this snapshot — flag for re-fetch if the parser layer is needed for layer-2 (§3) testing.

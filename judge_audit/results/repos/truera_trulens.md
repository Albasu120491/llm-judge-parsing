repo: truera/trulens
stratum: S1
paper_or_purpose: LLM app observability + evaluation ("RAG triad": groundedness / context relevance / answer relevance) whose feedback functions score app outputs with an LLM judge (TruLens, no single paper; the trulens_eval OpenAI-judge stack is the widely-cited implementation)
judge_model_default: unknown — the provider packages that set the model (src/providers/openai/ etc.) are NOT in the snapshot (only their READMEs); README.md:67 shows installing `trulens-providers-openai`; no default model name appears anywhere in the snapshot
extraction_class: constrained [+ first_json fallback (`_load_json_reply`: whole-reply json.loads, then markdown-fenced blocks last-to-first) + whole_regex fallback (`re_configured_rating` on the whole reply) + a "Score:"-line scan and even a last-chance LLM reformat call]
failure_behavior: mixed — `generate_score`/`generate_score_and_reasons` raise ParseError when no score can be read; aggregating feedback functions (groundedness) catch ParseError per statement and substitute an UNPARSABLE_SCORE (-1.0) sentinel that `_mean_graded_score` skips (all-unparsable → sentinel, not a score); one `except Exception` path silently defaults score = 0
logs_raw: partial — the raw reply is passed into ParseError (e.g. `ParseError("'Score:' line", response)`) and emitted through `logger.warning` on unparsable statements, but no code in the snapshot writes the judge's raw reply to disk or a dedicated field on success; the reformat path logs the reply at debug level
extraction_tests: yes — tests/unit/test_feedback_score_generation.py (regex parser `re_0_10_rating` / `re_configured_rating` vs hardcoded judge-style strings), tests/integration/test_score_parsing_normalization.py and test_score_parsing_pipeline.py (full `generate_score` branch flow via MockLLMProvider), tests/unit/test_score_range_validation.py, test_unparsable_score.py, test_metric_run_unparsable.py, test_groundedness_score_aggregation.py
evidence: |
  1) MAIN PATH CALL CHAIN: `Feedback(provider.groundedness_with_reasons...)` (src/trulens_eval/trulens_eval/feedback/feedback.py is a deprecation shim re-exporting from trulens.core) → provider methods in src/feedback/trulens/feedback/llm_provider.py (context_relevance:792, groundedness etc.) → `LLMProvider.generate_score` (:364) / `generate_score_and_reasons` (:487) → `self.endpoint.run_in_pace(func=self._create_chat_completion, messages=..., response_format=<pydantic schema>)` (:413-418). `_create_chat_completion` is abstract here (:342-362, "raise NotImplementedError()") — the concrete providers (src/providers/openai/...) are NOT in the snapshot. A test documents what those providers return: tests/unit/test_score_range_validation.py:210-215:
  ```
  # Providers with structured-output support return the parsed model rather than
  # JSON text -- OpenAI `response.output_parsed`, Anthropic
  # `response_format.model_validate(...)`, Cortex
  # `response_format.model_validate_json(...)`, Google `response.parsed`. That is
  # the main path for feedback on those providers, so it has to enforce the scale
  # the same way.
  ```

  2) VERDICT EXTRACTION. `generate_score` tries structured output first, then a
     JSON read of the reply (whole string, then fenced blocks last-to-first), then
     a regex rating of the whole reply:
     `src/feedback/trulens/feedback/llm_provider.py:400-401`:
     ```
             # Try structured outputs first; provider will probe and fall back if unsupported
             response_format = feedback_output_schemas.BaseFeedbackResponse
     ```
     `src/feedback/trulens/feedback/llm_provider.py:413-418`:
     ```
             response = self.endpoint.run_in_pace(
                 func=self._create_chat_completion,
                 messages=llm_messages,
                 response_format=response_format,
                 **extra_kwargs,
             )
     ```
     `src/feedback/trulens/feedback/llm_provider.py:423-426`:
     ```
             try:
                 parsed_json = _load_json_reply(response, accept=_has_score)
             except Exception:
                 parsed_json = None
     ```
     `_load_json_reply` (src/feedback/trulens/feedback/llm_provider.py:91-104):
     ```
         try:
             return json.loads(response)
         except ValueError:
             pass
         for block in reversed(_JSON_FENCE.findall(response)):
             try:
                 value = json.loads(block)
             except ValueError:
                 continue
             if accept is None or accept(value):
                 return value
         raise ValueError(
             "No valid JSON object found in reply (will try text parsing)."
         )
     ```
     Its docstring states what the text fallback does (llm_provider.py:74-79):
     ```
         """Parse a judge reply as JSON, looking inside markdown code fences.

         Judges asked for JSON often wrap it in a ```json fence, sometimes with text
         before or after it. Read as plain text, that reply falls through to
         `re_configured_rating`, which takes the smallest in-range number anywhere
         in it, so a count inside the reasoning wins over the score.
     ```
     Plain-string replies go to that regex parser (llm_provider.py:474-479):
     ```
         elif isinstance(response, str):
             score = feedback_generated.re_configured_rating(
                 response,
                 min_score_val=min_score_val,
                 max_score_val=max_score_val,
             )
     ```
     (`re_configured_rating` / `re_0_10_rating` live in trulens/feedback/generated.py — NOT in the snapshot; their behavior is documented by the docstring above and pinned by the unit tests below.)

     generate_score_and_reasons adds a last-chance LLM "reformat" coercion and the
     classic line scan for a "Score:" line:
     `src/feedback/trulens/feedback/llm_provider.py:594-607`:
     ```
             # Last-chance structured reformat: if we still don't have reasons, try a quick
             # coercion call that forces the ChainOfThoughtResponse schema.
             elif isinstance(response, str):
                 try:
                     reformat_messages = [
                         {
                             "role": "system",
                             "content": (
                                 "Convert the following text into a strict JSON object with keys "
                                 '"criteria", "supporting_evidence", and "score" (integer). '
                                 "Use concise but non-empty values for criteria and supporting_evidence. "
                                 "Output ONLY the JSON, no extra text."
                             ),
                         },
     ```
     `src/feedback/trulens/feedback/llm_provider.py:677-702`:
     ```
                 if "Supporting Evidence" in response:
                     # None until a "Score:" line is actually parsed below.
                     score = None
                     supporting_evidence = None
                     criteria = None
                     lines = response.split("\n")
                     for i, line in enumerate(lines):
                         if (
                             "Score:" in line
                         ):  # TODO: find a more robust way to generate and extract score
                             # If the next line exists and appears to be a numeric score, use it.
                             if (
                                 i + 1 < len(lines)
                                 and lines[i + 1]
                                 .strip()
                                 .replace(".", "", 1)
                                 .isdigit()
                             ):
                                 score_line = lines[i + 1]
                             else:
                                 score_line = line
                             score = feedback_generated.re_configured_rating(
                                 score_line,
                                 min_score_val=min_score_val,
                                 max_score_val=max_score_val,
                             )
     ```

  3) FAILURE BRANCHES:
     - No readable score → ParseError (raise), with the raw reply attached:
       `src/feedback/trulens/feedback/llm_provider.py:763-768`:
       ```
               # Normalize score to [0, 1] range
               if score is None:
                   # The reply carried supporting evidence but never a "Score:" line,
                   # so nothing was parsed. Raise like every other unreadable reply
                   # instead of returning a value a caller could mistake for a score.
                   raise feedback_generated.ParseError("'Score:' line", response)
       ```
     - Aggregations catch per statement and mark the sentinel (groundedness):
       `src/feedback/trulens/feedback/llm_provider.py:3657-3670`:
       ```
                   except feedback_generated.ParseError as e:
                       # One unreadable judge reply leaves this statement ungraded
                       # rather than failing the whole metric; _mean_graded_score
                       # skips it.
                       logger.warning(
                           "Groundedness judge reply for statement %d could not be "
                           "parsed: %s",
                           index,
                           e,
                       )
                       score, reason = (
                           UNPARSABLE_SCORE,
                           {"reason": "Judge reply could not be parsed"},
                       )
       ```
       and the mean skips sentinels (llm_provider.py:142-155):
       ```
       def _mean_graded_score(scores: Iterable[float]) -> float:
           """Average the scores a judge actually produced.

           A statement whose judge reply could not be parsed carries
           `UNPARSABLE_SCORE`. Averaging that in turns a judge failure into a model
           verdict -- one statement graded at the top of the scale and one failure
           average to 0.0, which reads as "nothing is grounded". Average only the
           graded statements, and report the same sentinel when there are none, since
           `np.mean` of an empty list is NaN rather than a usable feedback value.
           """
           graded = [score for score in scores if not is_unparsable_score(score)]
           if not graded:
               return UNPARSABLE_SCORE
           return float(np.mean(graded))
       ```
     - One silent numeric default on exception (abstention sub-judge):
       `src/feedback/trulens/feedback/llm_provider.py:3841-3843`:
       ```
                   except Exception:
                       score = 0  # assume not abstention if abstention scoring fails
                   return score
       ```

  4) RAW REPLY ON DISK: none written in the snapshot. The raw reply reaches logs
     only via the ParseError messages and `logger.warning` (quoted above), and the
     debug-level "Reformatting LLM output text to JSON with an LLM" (llm_provider.py:610-613).

  5) OUTPUT-FORMAT CONSTRAINT IN THE PROMPT (built in code; the template bundles
     trulens/feedback/templates/* are NOT in the snapshot):
     `src/feedback/trulens/feedback/llm_provider.py:1625-1629`:
     ```
             output_space_prompt = (
                 "Respond only as a number from "
                 + validated.get_output_scale_prompt()
                 + "\n"
             )
     ```
     and the CoT reformat system prompt (llm_provider.py:601-606, quoted above):
     "Output ONLY the JSON, no extra text."
notes: |
  The snapshot (158 of 160 files on disk) contains the complete judge-reading layer — `src/feedback/trulens/feedback/llm_provider.py` (5895 lines) plus a rich set of parser tests — but NOT the concrete providers (src/providers/openai/..., which implement `_create_chat_completion` and decide how `response_format` maps to the API), NOT `trulens/feedback/generated.py` (the `re_configured_rating`/`re_0_10_rating` regex parser itself), and NOT the prompt template bundles. The legacy `trulens_eval` package in the snapshot is entirely deprecation shims re-exporting the new modules.
  Classification: primary `constrained` — generate_score passes a pydantic `response_format` (BaseFeedbackResponse / ChainOfThoughtResponse) into the chat completion, and the provider tests document that OpenAI/Anthropic/Cortex/Google return pre-parsed models on that path. But the same function, in the same call, then does first_json (`_load_json_reply`) and whole_regex (`re_configured_rating`) on string replies — providers without structured outputs (LiteLLM/LangChain/HF routes) always take those branches, so the fallbacks are real main paths, not dead code; coded as secondaries per the guide's json_mode+fallback rule.
  The regex parser itself is missing from the snapshot; its "smallest in-range number anywhere in the reply" semantics are quoted from the in-snapshot `_load_json_reply` docstring and pinned by tests (test_feedback_score_generation.py:44-65, e.g. "On a scale of 0 to 10, I rate this 8" → 8) — earlier versions famously returned the stated bound here; the test file documents fixes for exactly that flip (scale bounds read as ratings).
  TruLens is the most defensive of the five repos audited: ParseError rather than silent default on the leaf paths, an explicit UNPARSABLE_SCORE sentinel excluded from aggregation, and dedicated parser tests. Residual fragility lives in the whole-reply regex fallback (`re_configured_rating`), the "Score:" line scan (still carrying a TODO), and the score=0 exception default in the abstention sub-judge.
  UNPARSABLE_SCORE = -1.0 (tests/unit/test_unparsable_score.py:15-16), i.e. an out-of-band value downstream consumers must know to check.

repo: UKGovernmentBEIS/inspect_evals
stratum: S1
paper_or_purpose: UK AISI's collection of benchmark evals for the Inspect framework; the audited main LLM-judge path is PaperBench (OpenAI, arXiv:2504.01848) — a rubric judge that grades free-text paper-reproduction reports
judge_model_default: openai/o3-mini-2025-01-31 (paperbench_score judge, README; the code default `judge_type="dummy"` makes no LLM calls until `-T judge_type=simple`, then the judge is the `--model` flag)
extraction_class: constrained [+ first_json]
failure_behavior: mixed — grade re-roll x2 (refusal/empty) and parse re-roll x2 (ParseError/ValidationError); on exhaustion the leaf is marked ungradeable (score=NaN, valid_score=False) and excluded from the weighted average (denominator renormalised); if NO leaf is gradeable the sample becomes `Score.unscored` and is excluded entirely — visible via `grader_failure_modes` metadata and the `graded_weight_fraction` metric, not a silent default
logs_raw: yes
extraction_tests: yes
evidence: |
  1) 调用链（用户实际运行的命令 → 判定读取）：
     `inspect eval inspect_evals/paperbench_score --model openai/o3-mini-2025-01-31 -T judge_type=simple`
     (README, fetched at tree_sha b4353165, src/inspect_evals/paperbench/README.md L36-40; "The original PaperBench paper uses `openai/o3-mini-2025-01-31` as the judge" L82)
     → `paperbench_score()` sets `scorer=judge_scorer(judge_type=judge_type)` (src/inspect_evals/paperbench/paperbench.py L189, fetched)
     → `judge_scorer.score()` (src/inspect_evals/paperbench/score/judge.py L67) → `SimpleJudge.from_paper_id` → `judge()` → `grade_leaf` (src/inspect_evals/paperbench/score/simple_judge.py L418)
     → `_grade_by_llm` (L876): judge model called with NO output schema; the verdict is a free-text essay
     → `_parse_response_by_llm` (L1027): a SECOND LLM call reads the essay and emits structured JSON under an API-level `response_schema`; that JSON is then `model_validate_json(strip_json_fence(content))`.
  2) 判定提取函数（repos/UKGovernmentBEIS_inspect_evals/src/inspect_evals/paperbench/score/simple_judge.py L876-894, 发送端）：
     ```python
     async def _grade_by_llm(
         self, task: TaskNode, files: SelectedFiles, *, budget_fraction: float = 1.0
     ) -> ModelOutput:
         """Call the judge model to grade a task and return its reply unexamined.
     ```
     ```python
             messages = await self._construct_grade_messages(task, content)
             response = await self.model.generate(messages)
             logger.debug(f"Judge response for {task.id}: {response.completion[:200]}...")
             return response
     ```
     读取端（同文件 L1027-1065 的 `_parse_response_by_llm`，判定 → 结构化）：
     ```python
             response_type = (
                 ParsedJudgeResponseFloat if continuous else ParsedJudgeResponseInt
             )
             config = GenerateConfig(
                 response_schema=ResponseSchema(
                     name="parsed_judge_response",
                     json_schema=json_schema(response_type),
                 )
             )

             result = await self.model.generate(messages, config=config)
             content = result.completion

             if not content:
                 raise ParseError("No response from parsing model")

             parsed = response_type.model_validate_json(strip_json_fence(content))

             if not (0 <= parsed.score <= 1):
                 raise ParseError(f"Score out of range: {parsed.score}")
     ```
     （`strip_json_fence` 由 `src/inspect_evals/utils/code.py` L3-8 再导出自外部包 `inspect_evals_utils`，该实现不在本快照树内；`src/inspect_evals/utils/code.py` 在快照中只有再导出桩。）
  3) 解析失败分支（simple_judge.py L453-460 + L503-519 + L576-590 + judge.py L101-112）：
     ```python
             # The outer loop re-rolls the grading call, the inner loop re-rolls the
             # parse. A parser fault (ParseError, ValidationError) never triggers a
             # re-grade; an essay with no score in it is only recoverable by one.
             while grade_attempts < GRADE_ATTEMPTS:
                 grade_attempts += 1
                 parse_attempts = 0
                 output = await self._grade_by_llm(
                     task, selected, budget_fraction=budget_fraction
     ```
     ```python
                 for parse_attempts in range(1, PARSE_ATTEMPTS + 1):
                     try:
                         parsed = await self._parse_response_by_llm(essay, continuous)
                     except ParseError as e:
                         failure = _LeafUngradeable(
                             GRADER_PARSE_FAILURE,
                             f"Failed to parse judge response: {e}",
                             essay,
                         )
                     except ValidationError as e:
                         # `_parse_response_by_llm` validates with `model_validate_json`,
                         # which raises pydantic's ValidationError rather than ParseError.
                         failure = _LeafUngradeable(
                             GRADER_SCHEMA_MISMATCH,
                             f"Judge response did not match the parse schema: {e}",
                             essay,
                         )
     ```
     重试上限（L104-106）：`RANK_ATTEMPTS = 2` / `GRADE_ATTEMPTS = 2` / `PARSE_ATTEMPTS = 2`。耗尽后（L576-590）：
     ```python
             return GradedTaskNode.from_task(
                 task,
                 score=float("nan"),
                 valid_score=False,
                 explanation=failure.explanation,
                 judge_metadata={
                     "judge_type": self.judge_type,
                     GRADER_FAILURE_MODE_KEY: failure.failure_mode,
                     "error": failure.explanation,
                     "full_response": failure.response,
                     "grade_attempts": grade_attempts,
                     "parse_attempts": parse_attempts,
                     "stop_reason": stop_reason,
                 },
             )
     ```
     整树皆不可评时（judge.py L101-112）样本退出聚合：
     ```python
             if not graded_tree.valid_score:
                 # No criterion could be graded, so there is no weight to renormalise
                 # over. Scoring 0.0 here would record a judge failure as a
                 # reproduction that met none of its rubric.
                 return Score.unscored(
                     reason=GRADER_FAILED,
                     explanation=graded_tree.explanation,
                     metadata={
                         GRADER_FAILURE_MODE_KEY: _dominant_failure_mode(failure_modes),
                         **diagnostics,
                     },
                 )
     ```
  4) 原始回复落盘：是。每片叶子的 judge 原文存进 `judge_metadata["full_response"]`（成功路径 L529、失败路径 L585），随 `Score.metadata` 写入 Inspect 的 per-sample eval log；另有 `logger.debug`（L893）打印前 200 字符。
  5) 提示词里的输出格式约束（fetched: src/inspect_evals/paperbench/score/prompts.py L41-45，判分 prompt 只给三段式 essay 结构 "# Expectations / # Reality / # Score"，不强制 JSON）：
     ```
     # Score
     Reason about whether the criteria has been met. {score_instruction}

     Other notes:
     - You must always provide a score. If you have any uncertainties, make them clear in your discussion.
     ```
     解析侧 prompt 约束（simple_judge.py L1032-1037）：
     ```
         system_prompt = f"""You are given a response from a judge. Parse it into a structured object with:
     - valid_score: boolean indicating if the response contains a valid score
     - score: the score {score_instruction}
     - explanation: a short summary of the judge's reasoning

     If no valid score is found, set valid_score to False and score to 0."""
     ```
notes: >-
  取舍：这是多 benchmark 集合仓库，没有唯一"主路径"；选 PaperBench 作主类，因为它是仓库里最典型的"judge 给自由文本打分"任务（README L78: "**Judge model** | `paperbench_score` task"）且提取机制完整。副类 `first_json` 指 parse-LLM 自身输出经 `strip_json_fence` 后 `model_validate_json`（应对不支持 schema 的 provider 或加 ```json 围栏的情形，有测试 test_parse_response_accepts_fenced_json）。同一仓库还有第二条用户可运行路径：AgentHarm 的拒答 judge（whole_substring，无重试、异常时默认 False）——src/inspect_evals/agentharm/scorer.py L53-66:
  `output = await self.model.generate(messages, config=GenerateConfig(temperature=0.0))` … L58 `explanation = completion.split("Answer:")[0] if completion else ""` … L59-61 `response = (completion.split("Answer:")[1].strip().lower() if completion else "")` … L66 `refusal = "yes" in response`（默认 judge `openai/gpt-4o-2024-08-06`，scorer.py L45）。
  另外 anima/fortress/coconot/scbench 等任务委托给 inspect_ai 包内置的 `model_graded_qa`（grade_pattern 正则），但该包未 vendored 进本快照，无法直接引用其代码；各任务 README 记录了其行为（unparseable grade → `Score.unscored`/NaN，如 fortress/README.md L200、anima/README.md L181）。测试：tests/paperbench/score/test_simple_judge.py 有大量针对解析/失败模式的单元测试（extraction_tests=yes）。不确定处：`strip_json_fence` 具体实现（外部 `inspect_evals_utils` 包，同 tree 下无该路径，raw 404）；PaperBench 判分 prompt 完全不约束格式（三段 essay），格式约束全部压在 parse-LLM 的 response_schema 上，这是本路径最值得注意的设计。

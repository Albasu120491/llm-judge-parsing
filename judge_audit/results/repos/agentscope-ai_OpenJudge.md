repo: agentscope-ai/OpenJudge
stratum: S1
paper_or_purpose: AgentScope's OpenJudge — unified open-source LLM-judge framework: 50+ built-in graders (pointwise score / listwise rank), a grader benchmark runner, and judge-model training cookbooks (SFT/GRPO/Bradley-Terry)
judge_model_default: qwen3-32b (text/agent judge default in experiments/run_grader_evals.sh L12-13; qwen-vl-max for multimodal; run against DashScope's OpenAI-compatible endpoint, run_grader_evals.sh L86)
extraction_class: json_mode [+ first_json]
failure_behavior: mixed — unrepairable JSON raises ValueError (propagates out of the grader; the benchmark runner catches it per-sample and silently skips the sample), while JSON that parses but lacks the expected keys silently defaults score=0 via `parsed.pop("score", 0)`
logs_raw: no
extraction_tests: no
evidence: |
  1) 调用链（用户实际运行的命令 → 判定读取）：
     `bash experiments/run_grader_evals.sh`（默认 `--text-model qwen3-32b`，L12-13）→ `run_grader_evaluations.py --model <model>` → 各 grader 评估脚本（HF dataset `agentscope-ai/OpenJudge`）→ 本仓库安装包 `py-openjudge` 的 `LLMGrader.aevaluate()` → `_aevaluate`（openjudge/graders/llm_grader.py L331-338）调用 `self.model.achat(..., structured_model=self.structured_model)` → `OpenAIChatModel.achat`（openjudge/models/openai_chat_model.py L141-266，fetched at tree_sha a7c43f50）→ `_handle_non_streaming_response`（L268-344）读取 `choice.message.parsed` 或对整条 completion 跑 `repair_and_load_json`。
  2) 判定提取函数（repos/agentscope-ai_OpenJudge/openjudge/graders/llm_grader.py L331-346）：
     ```python
             params = {**self.kwargs}
             params.update(kwargs)
             messages = self.template.format(language=self.language, **params)
             chat_response = await self.model.achat(
                 messages=list(messages),
                 structured_model=self.structured_model,
                 callback=self.callback,
             )

             # Handle both streaming and non-streaming responses
             if hasattr(chat_response, "__aiter__"):
                 # Collect the last chunk from the async iterator
                 async for chunk in chat_response:  # type: ignore
                     chat_response = chunk  # Iterate through all chunks, keeping the last one

             parsed = getattr(chat_response, "parsed", {}) or {}
     ```
     得分默认值（同文件 L368-377，缺失键 → 0）：
     ```python
             elif self.mode == GraderMode.POINTWISE:
                 score = parsed.pop("score", 0)
                 reason = str(parsed.pop("reason", ""))
                 result = GraderScore(
                     name=self.name,
                     score=score,  # type: ignore
                     reason=reason,  # type: ignore
                     eval_feedback=eval_feedback,
                     metadata=parsed,  # type: ignore
                 )
     ```
     请求层 json_object（fetched: openjudge/models/openai_chat_model.py L240-252）：
     ```python
             if (
                 "qwen" in self.model.lower()
                 or "gemini" in self.model.lower()
                 or "pai-judge" in self.model.lower()
                 or "deepseek" in self.model.lower()
             ):
                 logger.info(
                     f"Model '{self.model}' detected: Automatically switching to "
                     "'json_object' response_format for compatibility"
                 )
                 structured_model = {"type": "json_object"}

             kwargs["response_format"] = structured_model
     ```
     整条文本的兜底读取（fetched: openai/models/openai_chat_model.py L299-316，SDK 无 `.parsed` 时对全文做修复式 JSON 解析）：
     ```python
                     if hasattr(choice.message, "parsed") and choice.message.parsed:
                         parsed = choice.message.parsed.model_dump()
                         # Ensure parsed is always a dict
                         if not isinstance(parsed, dict):
                             parsed = {"result": parsed} if parsed is not None else {}
                         parsed_response.parsed = parsed
                     else:
                         # Fallback to parsing content as JSON
                         content = choice.message.content
                         if content:
                             parsed = repair_and_load_json(content)
                             # Ensure parsed is always a dict
                             if not isinstance(parsed, dict):
                                 parsed = {"result": parsed} if parsed is not None else {}
                             parsed_response.parsed = parsed
                         else:
                             parsed_response.parsed = {}
     ```
     `repair_and_load_json`（fetched: openjudge/utils/utils.py L42-59）：
     ```python
         repaired = json_str
         try:
             repaired = repair_json(json_str)
         except (ValueError, TypeError):
             # repair_json may fail on malformed input, keep original string
             pass

         try:
             # RFC 8259 defines no NaN/Infinity literals, but Python's json module
             # parses them by default. Reject them so a malformed model response
             # fails parsing (and hits the existing error handling) instead of
             # feeding float('nan') into downstream scores and statistics.
             return json.loads(repaired, parse_constant=reject_non_finite)
         except ValueError as e:
             raise ValueError(
                 f"Failed to decode JSON string `{json_str}` after repairing it " f"into `{repaired}`. Error: {e}",
             ) from e
     ```
     思考模型处理（fetched: openai_chat_model.py L211-216 — 不解析 reasoning_content，直接关思考）：
     ```python
             if not stream and ("qwen" in self.model.lower() or "pai-judge" in self.model.lower()):
                 extra_body = kwargs.get("extra_body")
                 if extra_body is None:
                     extra_body = {}
                 if "enable_thinking" not in extra_body:
                     kwargs["extra_body"] = {**extra_body, "enable_thinking": False}
     ```
  3) 解析失败分支：`repair_and_load_json` 修复后仍非法 → 上面的 `raise ValueError(...)`（原样向上传播）；benchmark 运行器逐样本吞掉（openjudge/grader_benchmark/benchmark.py L199-207）：
     ```python
             if chosen_inputs is not None:
                 try:
                     result = await grader.aevaluate(**chosen_inputs)
                     if not isinstance(result, GraderError):
                         chosen_score = result.score
                 except Exception as e:
                     if verbose:
                         print(f"  [{i + 1}] Error evaluating chosen: {e}")
     ```
     两个 score 都缺失时该样本 `continue`（L218-220 附近，跳过）。JSON 合法但缺 "score" 键 → 静默 0 分（见 2 的 `parsed.pop("score", 0)`）。无重试逻辑。
  4) 原始回复落盘：没有。grader 只保留 `parsed` 出来的 {reason, score, ...}；benchmark 的 per-sample `results` 只存 chosen_score/rejected_score/is_correct（benchmark.py L230-235）；judge 原始 completion 不写盘（模型层也没有日志打印它）。
  5) 提示词里对输出格式的约束（openjudge/graders/llm_grader.py L63-70）：
     ```
     SYSTEM_PROMPT_EN = """
     You are an evaluation assistant. Output ONLY a valid JSON object with this exact structure:
     {{"reason":"<brief explanation for the assigned score>","score":<integer>}}
     """
     ```
     各 grader 模板同款（如 openjudge/graders/common/correctness.py L92-97）：
     ```
     <Output Schema>
     Provide your evaluation in the following structured JSON format:
     {{
         "reason": "<brief explanation for the assigned score, specifically mentioning how the response
                    aligns with or deviates from the reference response, citing specific text from the response>",
         "score": <integer between 1 and 5, where 5 means perfect match with reference response
                  and 1 means complete deviation from reference response>
     ```
notes: >-
  主类定为 json_mode：仓库默认 judge 全是 qwen 系（DashScope 兼容端点），`achat` 命中 L240-250 的分支把 Pydantic schema 换成 `{"type": "json_object"}`，此时 SDK `.parsed` 为空，实际读取全文走 `repair_and_load_json`（json-repair 库 + json.loads）→ 副类 first_json（对整条文本取修复后的 JSON，非子串）。OpenAI 直连分支（非 qwen/gemini/deepseek）用 `client.chat.completions.parse` + Pydantic `structured_model`，那才是 API 级 constrained；但默认路径不经过它。LISTWISE（pairwise A/B 排名，cookbooks/pairwise_evaluation/pairwise_evaluation.py）走同一条 achat 路径，`rank` 由 `parsed.pop("rank", [])` 取出并经 GraderRankCallback 的 field_validator 校验排列合法性（openjudge/graders/schema.py L186-231），校验失败抛 ValueError。全仓库 grep 不到 `reasoning_content`/``<\/think>`` 处理——思考模型的对策是默认 `enable_thinking: False`（qwen/pai-judge 非流式，openai_chat_model.py L211-216），而非解析最终通道。tests/ 快照只有 3 个无关解析的测试（trajectory raw score / score bounding / f1），extraction_tests=no。fetch 来源：openai_chat_model.py、base_chat_model.py、utils.py 从 manifest 的 tree_sha a7c43f50 拉取（快照未收录），行号即该 commit 的行号。不确定处：默认路径下 `chat.completions.parse(**kwargs)` 收到 dict 型 response_format 时 SDK 是否会抛错/忽略（SDK 行为，仓库内无测试覆盖）；若抛错则失败行为更偏 raise。

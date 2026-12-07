repo: QiyaoWei/semantic-kg
stratum: S2
paper_or_purpose: semantic-kg——用知识图谱（PrimeKG/Oregano/Codex 等）生成语义相似度基准数据集的 pipeline；LLM judge（gpt-4o）通过"从模型生成的自然语言 statement 重建知识三元组"做质量控制打分（KGReconstructionScorer）
judge_model_default: gpt-4o（config/generation/prime_kg.yaml scorer_model_config.entity/kg_extractor_model `model_id: gpt-4o`，`structured_output: true`）
extraction_class: json_mode + first_json
failure_behavior: mixed:retry 后 raise（structured_generation_helper 把报错拼回 prompt 重试 max_retries 次并每次 max_tokens+500；耗尽后 raise InvalidResponseError，generation.py 捕获后判该 response 质检不合格并重新生成，样本不丢）
logs_raw: partial（judge 原始 HTTP 响应经 hishel 缓存落盘 config 的 cache_dir: outputs/responses/，属缓存非专门日志；cache_dir 未配置则不落盘；最终数据集 CSV 只存分数与重构三元组）
extraction_tests: yes
evidence: |
  1) 调用链：README "Running the Code" → `python bin/create_semantic_kg.py --dataset_name=prime_kg` → `main()`（_fetched/create_semantic_kg.py L96-134）→ 按 config 加载 scorer 模型（gpt-4o, structured_output=true）→ `utils.build_default_qc_scorers(...)`（_fetched/semantic_kg_quality_control_utils.py：实例化 KGReconstructionScorer 与 RegexMatcherScorer）→ `NLGenerationPipeline.generate()` → `_qc_generate_with_retry`（_fetched/semantic_kg_generation.py L448-461 对每条生成回复调 `qc_checker["scorer"].score(response, triples)`）→ `KGReconstructionScorer.score`（semantic_kg/quality_control/scorer.py L120-175）→ `structured_generation_helper(self.llm, prompt, ...)`（semantic_kg/models/utils.py L10，快照缺失，按规则从 tree_sha 32bda97d0f58be0847b48d9a13e08f187a2df9b7 拉取到 semantic_kg/models/_fetched/utils.py）→ `ast.literal_eval(response[0])`。
  2) 判定提取函数（_fetched/semantic_kg/models/utils.py L22-33：请求层 json_object 模式 + 对整条回复做 literal_eval）：
     ```python
     while attempt < max_retries:
         _seed = prng.randint(0, int(1e12))
         response = model.generate(prompt, 1, max_tokens, seed=_seed)
         try:
             response = ast.literal_eval(response[0])  # type: ignore
             break
         except SyntaxError as err:
             print(f"Error {err}. Retries left: {max_retries - attempt - 1}")
             prompt = (
                 f"{prompt}\n. You got the following error: {err}."
                 f"Please try again with valid JSON"
             )
             attempt += 1
     ```
     请求层约束（_fetched/semantic_kg/models/llm.py L130-132）：`kwargs = {}` / `if self.structured_output:` / `kwargs["response_format"] = {"type": "json_object"}`；config/generation/prime_kg.yaml L15/L22 `structured_output: true`。
  3) 解析失败分支（同文件 L47-55，重试耗尽后抛出；上层 generation.py L450-458 捕获 InvalidResponseError 后 `passes_all_checks = False` 触发整条 response 重生成）：
     ```python
         except ValueError as err:
             print(f"Error {err}. Retries left: {max_retries - attempt - 1}")
             prompt = (
                 f"{prompt}\n. You got the following error: {err}."
                 f"Please ensure your response adheres to the schema"
             )
     if attempt == max_retries:
         raise llm.InvalidResponseError("Failed to parse response")

     return response  # type: ignore
     ```
  4) 原始回复落盘：无专门 judge 回复日志；config 的 `cache_dir: outputs/responses/` 传给 `get_hishel_http_client`（_fetched/semantic_kg/models/llm.py L32-45 create_azure_openai_client）做 HTTP 层磁盘缓存（复跑去重用）；`KGReconstructionScorer` 把 `self.reconstructed_triples = reconstructed_triples` 存实例属性供调试（semantic_kg/quality_control/scorer.py L169-170）。
  5) 提示词输出格式约束（semantic_kg/prompts/scorer.py L1-13，entity_extractor 系统提示；KG 提取同构 L22/L37）：
     ```
     entity_extractor_system_prompt_template = """You will be provided with a statement describing the relationship between various entities.

     The different entities described are of the following types: {node_types}.

     Please extract a list of all the entities of the types described above from the given passage.

     Please provide your response in valid JSON using the following response schema: {response_schema}
     ```
     注意 {response_schema} 只是提示内文本模板，实际请求层另有 response_format json_object。
extraction_tests 补充：tests/test_scorer.py L93-157 用 MockLLM（L59-69 返回 `str({"triples": ...})`）跑 KGReconstructionScorer.score 四个用例，literal_eval 解析链路被覆盖；L8-56 覆盖 RegexMatcherScorer。
notes: >-
  主类 json_mode 的依据：judge（scorer）模型在 config 中 `structured_output: true`，OpenAI/Gemini 请求都设置 `response_format: {"type": "json_object"}`；解析侧是对整条回复 `ast.literal_eval`（分类学中 eval(text) 类记为 first_json 副类——json_object 模式理论上保证单对象，literal_eval 又拒绝真 JSON 的 true/false 以外 Python 语法差异，如 `"a": True` 能过而 `"a": true` 报 SyntaxError，实际依赖 gpt-4o 输出 Python 风格字面量）。失败处理是该分类里较稳健的一档：报错原文拼回 prompt 定向重试、max_tokens 递增、耗尽后显式 raise 且上层降级为"该条不合格重生成"，无静默默认值。唯一静默点：`len(reconstructed_triples) != len(triples)` 直接 `return 0`（quality_control/scorer.py L164-165），重构数量不符按 0 分处理。build_default_qc_scorers 里第二个 scorer 是 QUOTE_REGEX 的 RegexMatcherScorer（not_exists 模式，对模型生成的 statement 而非 judge 回复），不计入 judge 判定提取。README 无论文链接，paper_or_purpose 按仓库自述记录。快照 manifest 仅 4 个文件，pipeline 相关文件均按规则从同一 tree_sha 拉取（存 _fetched/）并核对行号。

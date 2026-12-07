repo: sapienzaNLP/LiteraryQA
stratum: S2
paper_or_purpose: LiteraryQA: Towards Effective Evaluation of Long-document Narrative QA（EMNLP 2025 main，Bonomo et al.）—— NarrativeQA 高质量子集 + 指标 meta-evaluation：n-gram 指标与人工相关性低，LLM-as-a-Judge（Prometheus 2 绝对评分）与人工排序强一致；仓库用 prometheus-eval 库做 judge。
judge_model_default: prometheus-eval/prometheus-7b-v2.0（literaryqa/prometheus.py:42 `DEFAULT_MODEL`；scripts/evaluate_predictions.py:11 `_MODEL_MAPPING = {"prometheus": "prometheus-eval/prometheus-7b-v2.0"}`）
extraction_class: whole_regex（判定提取**完全委托**给 prometheus-eval 库：`judge.absolute_grade` 返回前在库内用 re.search 对整条 judge 回复找 "[RESULT] 1-5"（absolute 模式以 `(?:\s*$)` 锚定串尾）；本仓库内无任何解析代码）
failure_behavior: mixed —— 库内解析失败 -> 以同参数重新生成重试至多 10 次（retry）-> 仍失败则 `score=None`、feedback="Failed to generate feedback"，仅 warnings.warn；None 传回本仓库后 scripts/evaluate_predictions.py:88 `sum(prometheus_scores)` 遇 None 会抛 TypeError（未处理的 raise/崩溃）。
logs_raw: no（`_, scores = judge.absolute_grade(...)` 把 feedbacks——库解析成功时即 judge 整条原文——显式丢弃；仓库只把 `prometheus_score` 均值写进 metrics json）
extraction_tests: no（本仓库无测试；被委托的 prometheus-eval 库有 test_parser.py，属 S1 已审计仓库）
evidence: |
  1) 主评测路径调用链：README.md:170 `uv run scripts/evaluate_predictions.py --predictions_file <path_to_your_predictions_file>`（judge 为可选：scripts/evaluate_predictions.py:17 `judge_model: str | None = None  # Model name for judging (if needed). If None, no judging is performed.`，README.md:155-157 需 `uv sync --extra judging` 装 prometheus-eval）-> scripts/evaluate_predictions.py:68-87 `if args.judge_model is not None: ... prometheus_scores = evaluate_with_prometheus(...)` -> literaryqa/prometheus.py:178 `judge = get_judge(model_name=judge_model, ...)`（:77-78 `model = VLLM(model=model_name, ...); judge = PrometheusEval(model=model, absolute_grade_template=ABSOLUTE_PROMPT)`）-> 判定读取发生在库调用返回处 literaryqa/prometheus.py:194-206：
  ```python
  194	    _, scores = judge.absolute_grade(
  195	        instructions=instructions,
  196	        responses=predictions,
  197	        reference_answers=reference_answers,
  198	        rubric=rubric,
  199	        params={
  200	            "max_tokens": max_tokens,
  201	            "repetition_penalty": DEFAULT_REPETITION_PENALTY,
  202	            "best_of": DEFAULT_BEST_OF,
  203	            "temperature": temperature,
  204	            "seed": DEFAULT_SEED,
  205	        },
  206	    )
  ```
  解析代码不在本仓库（快照 4 个文件中 literaryqa/ngram_metrics.py 全是规则指标；prometheus.py 只组 prompt 与转发库调用）。

  2) 判定提取函数逐字引用（依赖库 prometheus-eval，快照路径 repos/prometheus-eval_prometheus-eval/libs/prometheus-eval/prometheus_eval/parser.py:22-30，_parse_output_absolute）：
  ```python
  22	    match = re.search(pattern, output, re.IGNORECASE | re.VERBOSE)
  23
  24	    if match:
  25	        result = int(match.group(1))
  26	        if 1 <= result <= 5:  # Ensure the result is within the valid range
  27	            feedback = output[: match.start()].strip()
  28	            return output, result
  29
  30	    return None, None
  ```
  （pattern 定义在 parser.py:5-21，匹配 `[RESULT]`/`[SCORE]`/`Score:`/`Result:`/`score of` 等前缀 + 数字，尾部 `(?:\s*$)` 要求匹配延伸到字符串末尾；成功时返回的 feedback 就是整条原始输出。）

  3) 解析失败分支逐字引用（依赖库，repos/prometheus-eval_prometheus-eval/libs/prometheus-eval/prometheus_eval/utils.py:67-77，重试后仍失败的终态）：
  ```python
  67	    feedbacks = []
  68	    scores = []
  69
  70	    for output in tqdm(batched_outputs, desc="Finalizing"):
  71	        feedback, score = parse_output(output, mode=mode)
  72	        if feedback is not None:
  73	            feedbacks.append(feedback)
  74	            scores.append(score)
  75	        else:
  76	            feedbacks.append("Failed to generate feedback")
  77	            scores.append(None)
  ```
  None 传回本仓库后的未处理分支（scripts/evaluate_predictions.py:88-89）：
  ```python
  88	        avg_prometheus_score = sum(prometheus_scores) / len(prometheus_scores)
  89	        metrics["prometheus_score"] = avg_prometheus_score
  ```
  （`sum([..., None])` 抛 TypeError: unsupported operand type(s) for +: 'int' and 'NoneType'，脚本崩溃，无 try/except 包裹。）

  4) 原始回复落盘：无。`_`（feedbacks）被丢弃；输出只有 metrics json（scripts/evaluate_predictions.py:92-94 `json.dump(metrics, f, indent=4)`，其中仅 `prometheus_score` 均值）。

  5) 提示词输出格式约束（依赖库 ABSOLUTE_PROMPT，repos/prometheus-eval_prometheus-eval/libs/prometheus-eval/prometheus_eval/prompts.py:9-10；本仓库 rubric/criteria 见 literaryqa/prometheus.py:19-26）：
  ```
  9	3. The output format should look as follows: "(write a feedback for criteria) [RESULT] (an integer number between 1 and 5)"
  10	4. Please do not generate any other opening, closing, and explanations.
  ```
notes: 1) 本仓库对 judge 文本的读取**完全委托**给 prometheus-eval 库（absolute_grade 内部 parse_output），仓库快照内零解析代码；按"主评测路径实际调用的读取方式"编码为 whole_regex（整条回复 re.search "[RESULT] N"，库 absolute 模式尾部锚定），引用取自同目录已审计的 prometheus-eval S1 快照（路径已在证据中标明）。2) judge 是可选路径（judge_model=None 时纯 n-gram 指标），但论文核心结论（LLM-judge 与人工排序强一致）即该路径，故按其编码。3) 潜在缺陷：库解析彻底失败返回 None 分数，本仓库 line 88 的 sum() 会直接 TypeError 崩溃（未捕获）；库的 warnings.warn 是唯一提示。4) logs_raw=no 的直接原因是 `_, scores = ...` 的下划线丢弃——库在解析成功时本可提供整条原文（parser.py:28 `return output, result`）。5) temperature 默认 0.0（prometheus.py:45），但库重试是重新生成（默认采样参数），与 0.0 之外的 best_of/seed 设置见 :199-205。6) prompts.py:18-37 的两套 rubric（references/summary）只改提示词内容，不影响解析方式。

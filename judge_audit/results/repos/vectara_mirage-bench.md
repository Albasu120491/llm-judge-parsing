repo: vectara/mirage-bench
stratum: S2
paper_or_purpose: MIRAGE-Bench: Automatic Multilingual Benchmark Arena for Retrieval-Augmented Generation Systems（NAACL 2025）—— 多语言 RAG 生成 + 启发式/自动评测 + LLM-as-a-Judge pairwise 竞技场（Bradley-Terry + bootstrap）+ 代理 judge。
judge_model_default: gpt-4o-mini（README §3 与 examples/arena_evals/pairwise_eval_openai.py:84 `--judge` 默认；论文发布的 pairwise judgments 数据集用 GPT-4o judge，README.md:57）
extraction_class: whole_substring
failure_behavior: skip —— `"[[A]]"/"[[B]]"/"[[C]]"` 都不在整条回复里时返回 `(None, True)`，该条判定**不进入**结果列表（`if not error:` 才 append），仅 `logger.warning`；无重试、无默认判定、失败样本不出现在落盘数据里。
logs_raw: yes（成功样本的原始 judge 回复存于记录的 `"output"` 字段并由 `PairwiseLLMJudgeEvaluator.save()` 写 jsonl；失败的原始回复只进 logger.warning，且随附示例脚本本身未调用 save()）
extraction_tests: no
evidence: |
  1) 主评测路径调用链：README.md:138-191「### 3. LLM-as-a-Judge Pairwise Evaluation」示例 `evaluator = PairwiseLLMJudgeEvaluator(client="azure_openai", model_name_or_path="gpt-4o-mini")` -> `scores = evaluator.evaluate(...)`；脚本入口 examples/arena_evals/pairwise_eval_openai.py:97-100 构造 `PairwiseLLMJudgeEvaluator(client=args.client, model_name_or_path=args.judge)`，:119-129 调 `evaluator.evaluate(...)`；回复在 mirage_bench/evaluate/pairwise_llm_judge.py:153-163 `outputs = self.client.batch_call(prompts=...)` 取回，逐条在 :165-166 进入 `self.postprocess(raw_prediction=output, regex=postprocess_regex)`。leaderboard 侧（mirage_bench/leaderboard/llm_judge.py:42-44）只消费已落盘的 pairwise judgments（`load_pairwise_judgments`），不解析文本。

  2) 判定提取函数逐字引用（mirage_bench/evaluate/pairwise_llm_judge.py:79-88）：
  ```python
  79	    def postprocess(self, raw_prediction: str, regex: str) -> tuple[str, bool]:
  80	        if "[[A]]" in raw_prediction:
  81	            return ("A", False)
  82	        elif "[[B]]" in raw_prediction:
  83	            return ("B", False)
  84	        elif "[[C]]" in raw_prediction:
  85	            return ("Tie", False)
  86	        else:
  87	            logger.warning(f"either [[A]], [[B]] or [[C]] are not found in answer: {raw_prediction}")
  88	            return (None, True)
  ```
  注意 `regex` 形参被**完全忽略**：evaluate() 的默认 `postprocess_regex: str = r"\[\[(.*?)\]\]"`（pairwise_llm_judge.py:107，注释 `# regex to extract the rating from the raw prediction`）是死参数。

  3) 解析失败分支逐字引用（mirage_bench/evaluate/pairwise_llm_judge.py:165-177）：
  ```python
  165	            for output, (model_idx, model_idy) in zip(outputs, model_combinations):
  166	                verdict, error = self.postprocess(raw_prediction=output, regex=postprocess_regex)
  167	                if not error:
  168	                    self.raw_predictions.append(
  169	                        {
  170	                            "query_id": query_id,
  171	                            "judge": self.judge_name,
  172	                            "model_A": model_idx,
  173	                            "model_B": model_idy,
  174	                            "output": output,
  175	                            "verdict": verdict,
  176	                        }
  177	                    )
  ```
  （`error=True` 的样本被静默丢弃：不 append、不计数、不打分。）

  4) 原始回复落盘：`self.raw_predictions` 每条含 `"output": output`（judge 原文）；类方法 pairwise_llm_judge.py:90-95：
  ```python
  90	    def save(self, output_file: str):
  91	        """Save the scores (and raw_output) to a file."""
  92	        os.makedirs(os.path.dirname(output_file), exist_ok=True)
  93	        with open(output_file, "w", encoding="utf-8") as fout:
  94	            for prediction in self.predictions:
  95	                fout.write(json.dumps(prediction, ensure_ascii=False) + "\n")
  ```
  但随附示例 pairwise_eval_openai.py 结束于 evaluate() 调用（:119-129），未调用 save()；发布的 HF 数据集 mirage-bench-pairwise-judgments 含 judge 输出。

  5) 提示词输出格式约束（mirage_bench/evaluate/pairwise_llm_judge.py:40-42，PAIRWISE_PROMPT_DEFAULT 末段；examples/arena_evals/pairwise_eval_openai.py:56-58 有同文副本）：
  ```
  40	After providing your explanation, output your final verdict by strictly following \
  41	this format: "[[A]]" if assistant A is better, "[[B]]" if assistant B is better, \
  42	and "[[C]]" for a tie.
  ```
notes: 1) 主类 whole_substring：对整条回复做 `in` 子串判断，且按 A→B→C 顺序短路——若 judge 在解释里先提到 [[A]] 相关字样、结论是 [[B]]，会判成 A（首个命中类别优先，与文本位置无关）。2) `postprocess` 的 regex 形参与 `postprocess_regex` 默认值是死代码（误导性注释），实际从未做正则提取。3) 失败样本从结果中整条删除（skip），唯一痕迹是 logger.warning；统计里无失败计数。4) `save()` 存在潜在 bug：它遍历 `self.predictions`（pairwise_llm_judge.py:94），但该属性从未赋值——数据实际存于 `self.raw_predictions`（:77,:168,:179），调用 save() 会 AttributeError。5) 双盲（model_A/B 随机互换，:130-138）与 random.seed(42)（:23）在类导入时固定。6) 快照不含 save() 的调用方与 Bradley-Terry/arena 训练脚本（surrogate/leaderboard 均消费已落盘 judgments），logs_raw 按 save() 机制与发布数据集记 yes。

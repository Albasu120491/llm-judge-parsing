repo: prometheus-eval/prometheus-eval
stratum: S1
paper_or_purpose: Prometheus 2 — 开源本地 judge（7B/8x7B）按绝对（1-5 分 rubric）或相对（A/B）评分；仓库同时含 prometheus-eval pip 库（libs/prometheus-eval）与 BiGGen-Bench 评测复现脚本（eval/）。
judge_model_default: prometheus-eval/prometheus-7b-v2.0（README.md:98 quickstart：`model = VLLM(model="prometheus-eval/prometheus-7b-v2.0")`）
extraction_class: whole_regex [lib 主路径：re.search 对整条 judge 回复找 "[RESULT] N / A|B"（absolute 分支的模式以 `(?:\s*$)` 锚定串尾）；副路径：eval/run_evaluate.py:22-32 用 `split("[RESULT]")` 的严格子串切分（近似 whole_substring），eval/parser.py:13 的宽松变体 re.search 取首个匹配]
failure_behavior: mixed —— lib 主路径：解析失败 -> 以同样 params 重新生成重试至多 10 次（async 5 次），仍失败 -> score=None、feedback="Failed to generate feedback"，仅 warnings.warn 提示；eval/run_evaluate.py 复现脚本：重试 5 次后仍失败 -> raise Exception。
logs_raw: partial
extraction_tests: yes
evidence: |
  1) 主评测路径调用链：`pip install prometheus-eval`（README.md:51）-> README.md:98-99 quickstart `judge = PrometheusEval(model=model, ...)` -> `judge.single_absolute_grade(...)`（README.md:117；judge.py:63-88 转发到 absolute_grade）-> PrometheusEval.absolute_grade（libs/prometheus-eval/prometheus_eval/judge.py:157-216）组装 rubric prompt（judge.py:183-192，system=ABS_SYSTEM_PROMPT）-> `batch_completions_with_retries(self.model, inputs, mode="absolute", params=params)`（judge.py:209-214）-> `model.completions(inputs, ...)`（vllm.py:36-47，返回原始文本）-> `parse_output(output, mode=mode)`（utils.py:34，即 libs/prometheus-eval/prometheus_eval/parser.py:59-71）。

  2) 判定提取函数逐字引用（libs/prometheus-eval/prometheus_eval/parser.py:22-30，absolute）：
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
  （pattern 定义在 parser.py:5-21，匹配 `[RESULT]`/`[SCORE]`/`Score:`/`Result:`/`score of` 等前缀后接数字，且尾部要求 `(?:\s*$)`——即匹配必须延伸到字符串末尾；成功时返回的 feedback 就是整条原始输出 `return output, result`。）
  relative（parser.py:47-56）：
  ```python
  47	    match = re.search(
  48	        explicit_pattern, output, re.IGNORECASE | re.VERBOSE | re.MULTILINE
  49	    )
  50	
  51	    if match:
  52	        result = match.group(1).upper()
  53	        feedback = output[: match.start()].strip()
  54	        return output, result
  55	
  56	    return None, None
  ```
  （explicit_pattern 见 parser.py:34-46，匹配 `[RESULT] A/B`、`[Response A/B]`、`[Result] Response A/B`、行首 `Result:` 等变体。）

  3) 失败分支逐字引用（libs/prometheus-eval/prometheus_eval/utils.py:41-43、67-77，重试与最终 None）：
  ```python
  41	    while to_retry_inputs and retries < max_retries:
  42	        retries += 1
  43	        print(f"Retrying failed batches: Attempt {retries}/{max_retries}")
  ```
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
  复现脚本的严格版+raise（eval/run_evaluate.py:22-32 与 122-125）：
  ```python
  22	def parse_output(outputs, mode: str):
  23	    parts = outputs.split("[RESULT]")
  24	    if len(parts) == 2:
  25	        feedback, result = parts[0].strip(), parts[1].strip()
  26	        if mode in ["a2a", "a2r"]:
  27	            if result.isdigit() and result in ["1", "2", "3", "4", "5"]:
  28	                return feedback, int(result)
  29	        elif mode in ["r2r"]:
  30	            if result in ["A", "B"]:
  31	                return feedback, result
  32	    return None, None
  ```
  ```python
  122	        else:
  123	            raise Exception(
  124	                f"Parsing failed for output: {output}. Feedback: {feedback}, Score: {score}"
  125	            )
  ```

  4) 原始回复落盘：lib 本身不写盘（VLLM.completions 只返回内存文本，judge 返回 feedbacks/scores；lib 解析器成功时 feedback=整条原始输出，见 parser.py:28）。BiGGen 复现脚本把 feedback/score 写入 json（eval/run_evaluate.py:443-447）：
  ```python
  443	        with output_path.open("w") as file:
  444	            for i, record in enumerate(records):
  445	                record["prometheus_output"] = feedbacks[i]
  446	                record["prometheus_score"] = scores[i]
  447	                file.write(json.dumps(record) + "\n")
  ```
  （prometheus_output 是 [RESULT] 之前的 feedback 段——run_evaluate.py:22-32 的 parse_output 只返回 parts[0]——不是完整原文，故记 partial。）

  5) 提示词输出格式约束原文（libs/prometheus-eval/prometheus_eval/prompts.py:9-10，ABSOLUTE_PROMPT；相对版见 prompts.py:51-52）：
  ```
  9	3. The output format should look as follows: "(write a feedback for criteria) [RESULT] (an integer number between 1 and 5)"
  10	4. Please do not generate any other opening, closing, and explanations.
  ```
  ```
  51	4. The output format should look as follows: "Feedback: (write a feedback for criteria) [RESULT] (Either "A" or "B")"
  ```
notes: 1) 主路径是 pip 库（libs/prometheus-eval），其 README/主 README 的 quickstart 均以 PrometheusEval API 为入口；extraction_class 主类 whole_regex：lib 解析器对整条回复 re.search（absolute 模式因 `(?:\s*$)` 实际锚定"串尾的 RESULT"，relative 模式为任意位置首个匹配+MULTILINE 行首）。2) 副路径两条且语义不同：eval/run_evaluate.py:22-32 严格 split（整串必须恰好含一个 "[RESULT]" 且尾段完全等于合法值）；eval/parser.py:13-14 的宽松正则 `re.search(r"""(?:\[RESULT\]|Score|\[SCORE\]|\[RESULT\]:|Score:|score:|Result:|\[Result\]|score of)\s*(?:\(\s*|\[\s*|)\s*(\d+)""", ...)` 取**首个**匹配——若 judge 在 feedback 里复述了 "Reference (Score 5)" 而 [RESULT] 在串尾，宽松版会取 5 而非真正的 RESULT（test_parser.py:9 的用例 "Reference (Score 5) two results [RESULT] 3" 正是为区分这一点，lib 版因串尾锚定返回 3）。eval/parser.py 在快照内没有任何调用方（grep 无 import），属未被执行的变体，按规则不作为主类。3) eval/run_evaluate.py 顶部 import `from src import CACHE_DIR` 等 src.* 模块不在快照中，该脚本在本快照内无法运行，其行为按文件内代码编码。4) 重试是"重新生成"（temperature=1.0 采样，utils.py:19-25 默认参数）而非重问解析；max_retries 同步版 10、异步版 5（utils.py:14、86）。5) logs_raw=partial：lib 成功时把整条原文当 feedback 返回给调用方但不落盘；复现脚本落盘的是 feedback 段+score。6) extraction_tests=yes：libs/prometheus-eval/tests/test_parser.py 为参数化 pytest（含期望 None 的失败用例）；eval/parser.py:70-126 也有内联 test_cases；另有 tests/test_judge.py。7) judge 默认模型按 README quickstart 记 prometheus-7b-v2.0（litellm 示例也用同名模型）。

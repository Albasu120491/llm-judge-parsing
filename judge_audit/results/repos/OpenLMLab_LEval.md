repo: OpenLMLab/LEval
stratum: S2
paper_or_purpose: L-Eval（"L-Eval: Instituting Standardized Evaluation for Long Context Language Models", ACL 2024, arXiv:2307.11088）——长上下文 LLM 评测套件（20 任务）；open-ended 组用 GPT-4/3.5 作 pairwise battle judge（与 turbo-16k 对打报 win-rate），代码为 FastChat MT-bench judge 的改写
judge_model_default: gpt-4（Evaluation/llm_eval.py L217 `parser.add_argument("--judge_model", ..., default="gpt-4", choices=["gpt-4", "gpt-3.5-turbo"])`；battle 对手默认 turbo-16k-0613）
extraction_class: whole_substring（对整条 judgment 依次 `in` 找 "[[A]]"/"[[B]]"/"[[C]]"）
failure_behavior: mixed：解析不中 → `winner = "error"`（L136）；聚合时 `calculate_win_rate` 直接 `statistics.pop("error")` 把 error 样本从分母剔除（skip，仅打印 "drop N error output"）；API 连续 16 次失败 → judgment 落为字面量 "$ERROR$"，同样走 error 分支
logs_raw: yes（`g1_judgment`/`g2_judgment` 原始回复连同 `g1_user_prompt`/`g2_user_prompt` json.dumps 追加写入 `<pred_file>.judge.jsonl`，llm_eval.py L84-96）
extraction_tests: no
evidence: |
  1) 调用链（README L130-134 "Automatic Metrics → GPT-4/3.5 Evaluation"）：
  `python Evaluation/llm_eval.py --pred_file Predictions/ngram_eval/<model>/<task>.pred.jsonl --judge_model gpt-4 --battle_with Predictions/ngram_eval/turbo-16k-0613/<task>.pred.jsonl`
  → `construct_pairs`（L177）拼样本 → 每样本 `play_a_match_pair`（L233-234）调 `run_judge_pair` 两次（A/B 换位，L65-71）→ `chat_compeletion_openai`（L124；openai.ChatCompletion.create，temperature=0，**无 response_format**）→ 返回 judgment 文本 → L128-136 提取 winner → 结果（含原始 judgment）写 `<pred_file>.replace("jsonl","judge.jsonl")`（L228, L93-96）→ `calculate_win_rate`（L248）。
  2) 判定提取（Evaluation/llm_eval.py L128-136，逐字）：
  ```python
      if judge["output_format"] == "[[A]]":
          if "[[A]]" in judgment:
              winner = "A"
          elif "[[B]]" in judgment:
              winner = "B"
          elif "[[C]]" in judgment:
              winner = "tie"
          else:
              winner = "error"
      else:
          raise ValueError(
              f"invalid output format: {judge['output_format']}"
          )
  ```
  3) 失败分支（L13-15、L147-164、L166-171）：
  ```python
  API_MAX_RETRY = 16
  API_RETRY_SLEEP = 0.8
  API_ERROR_OUTPUT = "$ERROR$"
  ...
      output = API_ERROR_OUTPUT
      for _ in range(API_MAX_RETRY):
          try:
              response = openai.ChatCompletion.create(...)
              output = response["choices"][0]["message"]["content"]
              break
          except openai.error.OpenAIError as e:
              print(type(e), e)
              time.sleep(API_RETRY_SLEEP)
  ...
  def calculate_win_rate():
      print("drop", statistics["error"], " error output")
      statistics.pop("error")
  ```
  "$ERROR$" 字面量进入 L129-136 后同样落到 `winner = "error"`；error 在 win-rate 分母中被剔除（不重试解析、不视为平局）。注意 `run_judge_pair` 只接受 `[[A]]/[[B]]/[[C]]` 三种子串，模型若输出 `[[A]]`之外任何格式（如 JSON、自然语言结论）一律 error。
  4) 原始回复落盘（L84-96）：`"g1_judgment": g1_judgment, "g2_user_prompt": ..., "g1_user_prompt": ...` 全部随 result 行写入 judge.jsonl；README L203-204 提交要求里也点名 "Judgements from turbo3.5 and gpt4 (The output file produced by `llm_eval.py`)"。
  5) 提示词输出格式约束（llm_eval.py L224，system_prompt 末段）：
  ```
  "Please act as an impartial judge and evaluate the quality of the responses provided by two AI assistants ... After providing your explanation, output your final verdict by strictly following this format: \"[[A]]\" if assistant A is better, \"[[B]]\" if assistant B is better, and \"[[C]]\" for a tie."
  ```
notes: >-
  主评测路径判定：L-Eval 的 closed-ended 组是 exact match/n-gram（Evaluation/auto_eval.py，无 judge 文本解析）；LLM-as-judge 是 open-ended 组的头部指标（README/leaderboard 的 "GPT-4/3.5 Evaluator" win-rate），故主类按 Evaluation/llm_eval.py 的 "[[A]]" 整条 substring 记 whole_substring，代码整体承袭 FastChat MT-bench（API_MAX_RETRY=16/$ERROR$/play_a_match_pair 同款）。
  任务提示里说 L-Eval 有 "SHOPEN metrics"：本快照（n_tree_entries=129，全量）grep -ri shopen 无任何命中，SHOPEN 不存在于代码中（疑为论文侧名词误记；代码侧可核实的 judge 类指标只有 llm_eval.py 的 GPT-4/3.5 pairwise judge 与 web_human_eval.py 的人工 flask 标注）。
  另一条会被调用的"verdict 文本解析"是 auto_eval.py 的 sci_fi 任务（SFiction，考 loyalty/fact）：被测模型（非 judge）被要求输出 loyalty/fact 判定，L348-371 `process_output_judge` 对其逐词 `if "true" in word`（whole_substring 式），失败补 "<error>"（L358-359/L368-369）后与人工 gt 做 exact match（error 恒不中=0 分）——记为次要路径，同类写法。位置换偏置控制靠双跑换位（L65-71 g1/g2），非解析层。

repo: Joinn99/RocketEval-ICLR
stratum: S2
paper_or_purpose: RocketEval（ICLR 2025，arXiv:2503.05142，OpenReview zJjzNj6QUe）——"高效自动 LLM 评测"：先让强模型为每条 query 生成 grading checklist，再让 judge 模型对每个 checklist 项回答 Yes/No，**不读判定文本，只取首 token 的 top-logprobs** 归一化成置信度，最后回归成 1-10 分/排名
judge_model_default: gpt-4o（process/judgment.py L20 `judge: str = 'gpt-4o'`、task.py L79 同；README Quick Start 示例 JUDGE=Qwen2.5-1.5B-Instruct、score/rank 默认 google/Gemma-2-2B-it）
extraction_class: logprob（API 模式：max_tokens=1 + logprobs/top_logprobs=5，verdict 由 Yes/No token 概率归一化得出，正文文本从不解析）[+ constrained（offline vLLM 模式：SamplingParams.allowed_token_ids 限定只能生成 Yes/No 两个 token id）]
failure_behavior: default:"Unsure"（top-5 logprobs 里没有 Yes/No token、或 response 结构异常 → 全部吞异常后 logprob=[] → NaN → get_judgment 判 "Unsure"；无重试。offline 模式下若 Yes/No 不是单 token，启动时 raise）
logs_raw: partial（batch 原始结果文件——含完整 response body 与 top_logprobs——会下载写盘，但 task.py 默认 keep_batch_files=False 在解析后即删除；持久化的 judgment jsonl 只含 norm_probability 与 judgment 字符串）
extraction_tests: no
evidence: |
  调用链（README Quick Start）：`python src/run.py --dataset … --judge … --mode api|offline`（或分步
  `python src/run_task.py judgment …`）→ task.py `judgment_task` L76-121 → `create_judgment`
  （process/judgment.py L16-87：把每条 query 的 checklist 炸开成逐项 yes/no 判定任务）→
  batch 请求构造（L70-79，逐字）：
  ```python
          batch_data = model_data.apply(
              lambda x: row_create(
                  model=judge,
                  custom_id=x["custom_id"],
                  messages=x["messages"],
                  temperature=0,
                  max_tokens=1,
                  logprobs=True,
                  top_logprobs=5
              ), axis=1)
  ```
  → tools/batch.py run_batch_openai/run_batch_instant_api（或 tools/offline.py run_batch_offline）→
  `parse_judgment`（judgment.py L89-127）→ L109-110
  `results["norm_probability"] = results.apply(get_confidence_score, axis=1)` /
  `results["judgment"] = results["norm_probability"].apply(get_judgment)`。

  判定提取函数（src/rocketeval/tools/utils.py L52-77 + L98-113，逐字，仅省略各函数的 docstring 行）：
  ```python
  def robust_logprobs(logprobs: list) -> dict:
      prob = {
          "Yes": float("-inf"),
          "No": float("-inf")
      }
      for lobprob in logprobs:
          if "token" in lobprob:
              word = lobprob['token'].strip().capitalize()
          else:
              word = lobprob['decoded_token'].strip().capitalize()
          if word in prob:
              prob[word] = max(prob[word], lobprob["logprob"])
      return prob

  def get_confidence(prob: dict, default: int | float = np.nan) -> str:
      if prob["Yes"] == prob["No"] == float("-inf"):
          return default
      else:
          confidence = np.exp(prob["Yes"]) / (np.exp(prob["Yes"]) + np.exp(prob["No"]))
          return confidence
  ```
  ```python
  def get_confidence_score(item: dict) -> float:
      try:
          if "body" in item["response"]:
              logprob = item["response"]["body"]["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
          elif "outputs" in item["response"]:
              logprob = list(item["response"]["outputs"][0]["logprobs"][0].values())
      except Exception as e:
          logprob = []

      choice = robust_logprobs(logprob)
      choice = get_confidence(choice)
      return choice
  ```

  失败/默认分支（utils.py L79-87，NaN 或 |p-0.5|<1e-3 都归 "Unsure"，无重试；省略 docstring 行）：
  ```python
  def get_judgment(score: float) -> str:
      if np.isnan(score) or abs(score - 0.5) < 1e-3:
          return "Unsure"
      else:
          judgment = "Yes" if score > 0.5 else "No"
          return f"{judgment} ({score * 100:.1f})%"
  ```
  offline 约束解码（tools/offline.py L27-29 + L55-56，逐字）：
  ```python
      choice_tokens = [tokenizer.encode(choice, add_special_tokens=False) for choice in choices]
      if max(len(token) for token in choice_tokens) > 1:
          raise ValueError("Choice tokens must be single tokens, please use another model or change the choices.")
  ```
  ```python
      if sampling_params.logprobs:
          sampling_params.allowed_token_ids = choice_token_ids
  ```
  （README："we recommend using the local models as they are more stable by introducing `allowed_token_ids`
  parameter to limit the answers LLM can generate."）

  原始回复落盘：tools/batch.py L77-79 把 OpenAI batch 输出整文件写回本地
  （`file_response = client.files.content(task.output_file_id)` → `f.write(file_response.content)`，
  含完整 body/logprobs）；但 task.py L119-121 `if not keep_batch_files: os.remove(...)` 默认解析完即删，
  长期留盘的只有 data/<dataset>/judgment/<judge>/<model>.jsonl（norm_probability + "Yes (70%)" 串）。

  提示词输出格式约束（config/template/grading.md，快照未含，从 raw.githubusercontent.com/Joinn99/RocketEval-ICLR/master
  补取=/tmp/rocketeval/grading.md；tree_sha 在 raw 上 404）：
  ```
  Please answer the given question based on the conversation history and the AI response. You can only answer 'Yes' or 'No'.

  Your answer (Yes/No):
  ```
notes: >-
  快照 13 个 src 文件齐全（不含 src/run.py、run_task.py 与 config/template/grading.md）。分类：这是 5 个
  仓库里唯一的非文本解析路径——verdict 完全来自单 token 概率（API 模式 top-5 logprobs；offline 模式甚至用
  allowed_token_ids 把生成约束到 Yes/No 两 token，属 constrained 解码），因此对"思考型 judge"天然免疫
  （不会去解析推理文本），也不会有子串翻转问题；代价是 failure 变成静默 NaN→"Unsure"，且 get_confidence_score
  吞掉一切结构异常。secondary 的 checklist 生成解析（utils.py match_questions L18-24，`split("##")[-1]`+
  正则找问句）只作用于"生成 checklist"环节而非 judge 判定，不另编码。logs_raw 记 partial 的原因：原始 batch
  结果确实落盘但默认删除（keep_batch_files=False），需显式开启才保留。

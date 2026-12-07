repo: SebaJoe/AstroVisBench
stratum: S2
paper_or_purpose: AstroVisBench（NeurIPS 2025 D&B，arXiv:2505.20538）——天文科学计算/可视化代码基准；processing 任务用确定性变量比对打分，visualization 任务用 Claude 视觉 LLM-as-a-judge 对比 ground-truth 图与生成图，输出 Rationale + No/Minor/Major Error 三分类
judge_model_default: claude-3-5-sonnet-20240620（vis_evaluation/vis_evaluation.py L21 硬编码，Anthropic Messages API，无 response_format）
extraction_class: whole_regex（对整条回复 re.search 一个形状固定的 {"Rationale": "...", "Errors": "..."} JSON 块；无第二条解析路径）
failure_behavior: default:<哨兵字符串>（regex 不中 → ("", ":x: No JSON block found")；json.loads 失败 → (":x: JSON parse error: {e}")；API/异常 → (":x: Exception: {e}")；不重试；哨兵串直接进入下游 error 分布统计）
logs_raw: no（输出 JSON 只存解析后的 rationale/errors 两个字段，judge 原文 raw_text 用完即弃）
extraction_tests: no
evidence: |
  调用链（README "Using the Benchmark"）：
  `python exec_bench.py <FILLED BENCHMARK> ...`（processing 确定性评测，无 LLM）→
  `python vis_evaluation/vis_evaluation.py <EXECUTED JSON> <OUTFILE>`（LLM-as-a-judge）→
  `do_vis_eval` L86-123：每条 query 调 `query_model`（L47-69 `client.messages.create`，自由文本，max_tokens=4096）→
  L112-113 取回文本并解析：
  ```python
              raw_text = response.content[0].text
              rationale, errors = safe_parse_json_from_claude(raw_text)
  ```
  → L117-122 只把 `rationale`/`errors` 两个字段 deepcopy 进输出 JSON。
  之后 `python aggregate_results.py <results> <out>` 聚合（aggregate_results.py L21 `vis_eval_agg = [q['visualization_llm_eval']['errors'] for q in all_res]`，L29 `vis_counts = Counter(vis_eval_agg)`）。

  判定提取函数（vis_evaluation/vis_evaluation.py L24-36，逐字）：
  ```python
  def safe_parse_json_from_claude(text):
      match = re.search(r'(\{\s*"Rationale"\s*:\s*".*?"\s*,\s*"Errors"\s*:\s*".*?"\s*\})', text, re.DOTALL)
      if not match:
          return "", ":x: No JSON block found"
      json_block = match.group(1)
      try:
          clean_block = re.sub(r'(?<!\\)[\x00-\x1F]', '', json_block)
          parsed = json.loads(clean_block)
          rationale = parsed.get("Rationale", "").replace("\n", " ").strip()
          errors = parsed.get("Errors", "").replace("\n", " ").strip()
          return rationale, errors
      except Exception as e:
          return "", f":x: JSON parse error: {e}"
  ```

  解析失败分支（L114-116，query_model/解析抛异常时同样只写哨兵串，不重试不落原始回复）：
  ```python
          except Exception as e:
              rationale = ""
              errors = f":x: Exception: {e}"
  ```
  失败后果（aggregate_results.py L21+L29-35）：哨兵串被当成一个"错误类别"计入 vis_distrib ——
  ```python
  vis_eval_agg = [q['visualization_llm_eval']['errors'] for q in all_res]
  ...
  vis_counts = Counter(vis_eval_agg)
  ```
  实测（用快照代码原样重放）：judge 若严格照抄提示词模板（模板 JSON 本身带尾逗号，见下），
  regex 要求 Errors 值后紧跟 `}`，匹配失败 → ":x: No JSON block found" 与 "No Error"/"Major Error" 并列进入分布。

  原始回复落盘：没有。vis_evaluation.py L117-122 仅存 `{"rationale":…, "errors":…}`；`raw_text`/`completion` 不写盘。

  提示词输出格式约束（vis_evaluation/viseval_prompts.csv "viseval new prompt" 列，快照未含此文件，
  已从 raw.githubusercontent.com/SebaJoe/AstroVisBench/main 补取（/tmp/avb_prompts2.csv；tree_sha 在 raw 上 404））：
  ```
  Please think carefully and provide your reasoning and score.

  {
    "Rationale": "a brief reason",
    "Errors": "No Error", "Minor Error", or "Major Error",
  }
  ```
  （模板 JSON 带尾逗号、Errors 枚举未加引号——照抄即触发解析失败。）
notes: >-
  快照 6 个文件（README/exec_bench/aggregate_results/split_queries/vis_evaluation/vis_evaluation.py+generate_code README），
  viseval_prompts.csv 不在快照内：manifest tree_sha f8de13d… 在 raw.githubusercontent.com 上 404（是 git tree sha
  非 commit sha），改用 main 分支取到（内容与 HEAD 一致，取回 8755 bytes）。exec_bench.py 是确定性 processing
  评测（变量比对），不涉及 judge 文本。README 称 "You will get three trials of error categorization"，但
  vis_evaluation.py 只对每条 query 调一次 judge（L104-113，无 trials 循环），疑为论文实验与发布代码不一致。
  分类取舍：regex 只认一种固定键序/键名的 JSON 形状，本质是 whole_regex（取唯一匹配），非 first_json
  （不是"取第一个 JSON 对象"）。最脆弱点已用原函数复现验证：模板尾逗号 → No JSON block found →
  哨兵串进 Counter。API key 从环境变量读（L22），无硬编码。

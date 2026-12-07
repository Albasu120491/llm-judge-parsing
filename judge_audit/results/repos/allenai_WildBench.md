repo: allenai/WildBench
stratum: S1
paper_or_purpose: WildBench（v2，真实用户查询的自动评测：gpt-4 打分/pairwise 判定）
judge_model_default: gpt-4o / gpt-4-turbo（--model）
extraction_class: json_mode + first_json（batch 模式请求 response_format:json_object；解析时 json.loads 整条 → 正则兜底 → 默认 N/A）
failure_behavior: default:N/A（{"N/A": "N/A"} / {"choice": "N/A"}；聚合时按 N/A 丢弃）
logs_raw: yes（eval_output_file 里存原始 result 与 parsed_result）
extraction_tests: no
evidence: |
  1) 调用链：`python src/eval.py --action eval_v2 …` → run_eval → 对每条发 judge 请求（batch 模式 L180 带 response_format）→ `parse_result(results[ind]["result"], ...)`（L243/L257）→ 全部连原始 result 写 `args.eval_output_file`（L287-290）。
  2) 解析（repos/allenai_WildBench/src/eval.py L101-118）：
     ```python
     def parse_result(result_str, mode="json", eval_mode="score"):
         ...
         try:
             try:
                 parsed_result = json.loads(result_str)
             except:
                 parsed_result = extract_values_from_json(result_str, keys=["score", "choice"])
         except Exception as e:
             print(result_str); print(e)
             parsed_result = {"N/A": "N/A"}
         return parsed_result
     ```
     兜底 `extract_values_from_json`（L70-99）对**整条回复**做 `re.search(f'"{key}"\\s*:\\s*"([^"]*?)"', json_string)`，即解析不了 JSON 时在整个回复里找 "score": "..." / "choice": "..." 字样（推理里的草稿 JSON 也会被读进来）。
  3) 失败默认：`{"N/A": "N/A"}`（L116）；pairwise 再兜一层 `{"choice": "N/A"}`（L281）。空回复等情形直接构造 choice（L368-372）。
  4) 请求约束：batch 模式 body 带 `"response_format": {"type": "json_object"}`（L180）。
  5) 原始回复落盘：`results[ind]["result"]`（judge 原文）与 `parsed_result` 一起 json.dump 到 eval_output_file。
notes: >-
  主类记 json_mode+first_json：请求层有 json_object（batch 路径），但解析层对整条文本 json.loads + 全文正则兜底，
  读不出静默默认 N/A。两层不一致（非 batch 路径快照里未见 response_format）。无解析单元测试。

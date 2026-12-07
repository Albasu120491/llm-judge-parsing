repo: OpenBMB/UltraFeedback
stratum: S1
paper_or_purpose: UltraFeedback 数据集构建（gpt-4 对每条回答按 aspect 打分/排序，64k 指令偏好数据来源）
judge_model_default: gpt-4
extraction_class: whole_regex（对整条回复按 "Rating: x\nRationale: ..." 正则抽取；另一处脚本用 eval() 取分）
failure_behavior: raise（process() 抛异常终止，代码里留着 "TODO: bug process when the response does not follow the format"）
logs_raw: partial（原始回复存于中间 json/缓存；但解析失败即崩，没有默认值路径）
extraction_tests: no
evidence: |
  1) 调用链：`src/data_annotation/annotate_preference.py` → `process(responses, aspect)`（L16-48）对 gpt-4 回复按 aspect 正则抽取。
  2) 提取（repos/OpenBMB_UltraFeedback/src/data_annotation/annotate_preference.py L18-45）：
     ```python
     if aspect in ["instruction_following", "honesty"]:
         pattern = r"Rating: (.+?)\nRationale: (.+)"
         for response in responses:
             matches = re.search(pattern, response, re.DOTALL)
             annotation.append({
                 "Rating": re.findall(r'\b\d+\b', matches.group(1))[0] if matches.group(1) != "N/A" else "N/A",
                 "Rationale": matches.group(2)
             })
     ```
     Rating 取该行里的**第一个数字**（`re.findall(r'\b\d+\b', ...)[0]`）。
  3) 失败分支（L40-46）：
     ```python
     except ValueError as e: # TODO: bug process when the response does not follow the format
         print(responses)
         raise ValueError(e)
     ```
     正则不匹配时 `matches.group()` 抛 AttributeError / ValueError 直接向上崩溃。
  4) 另一处（src/data_annotation/fix_overall_score_issue.py L94-96）：
     ```python
     if "/" in response:
         ...
     score = float(eval(response.strip()))
     ```
     对模型回复执行 Python `eval()`。
  5) 原始回复：存于 ultrafeedback 中间 json（responses 原文都在），但无统一解析落盘协议。
notes: >-
  "以正则读 gpt-4 结构化文本"的典型：格式漂移即崩溃（作者留有 TODO 自认）。修复脚本用 eval() 读分数是一级危险写法
  （恰好也是"取第一个能算的东西"）。整个 64k 偏好数据集的 aspect 分数都经过这两条路径。

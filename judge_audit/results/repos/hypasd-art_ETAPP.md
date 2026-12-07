repo: hypasd-art/ETAPP
stratum: S2
paper_or_purpose: "Evaluating Personalized Tool-Augmented LLMs from the Perspectives of Personalization and Proactivity"（ETAPP 基准，800 例个性化工具调用测试）——key-point-based LLM-as-a-judge：把人工标注的 key points 连同 output_format JSON 模板发给 judge，输出 Procedure/Personalization/Proactivity 三个 0-5 分
judge_model_default: gpt-4o-2024-11-20（evaluation/evaluate.py L188 `evaluation_models = ["gpt-4o-2024-11-20"]`）
extraction_class: first_json
failure_behavior: retry（evaluate.py L162-168 最多重试 20 次、异常仅 print；20 次耗尽后 evaluation_results 未绑定 → NameError 崩溃，无默认值；evaluate_reason_inference.py 重试上限 3）
logs_raw: yes（logging.info(x) 把完整 judge 响应对象写 .log；解析后的完整 evaluation_result 连同逐 key point 分析存 evaluate_result.json）
extraction_tests: no
evidence: |
  1) 调用链：README "Evaluation" → `python evaluate.py --result_file ../output/prompted_CHATGPT_gpt-4o_react`（README L161-166，在 evaluation/ 目录运行）→ main()（evaluate.py L184）逐 profile/逐条调 `evaluate_personalization_and_proactivity`（L92）→ 组装 EVALUATE_PERSONALIZATION_AND_PROACTIVITY 提示（evaluate_prompt.py L1-117，内嵌 output_format JSON 模板）→ `get_score(model_name, message)`（evaluate.py L56）→ `client.chat.completions.create(model=model_name, messages=message, temperature=0.0, max_tokens=8192)`（L64-69）→ 正则取第一个 ```json 代码块并 json.loads → L171-173 取 `evaluation_results["Procedure"]["Final Assessment"]["score"]` 等转 int 计分。推理模型变体 README L169 `python evaluate_reason_inference.py ...` 同构。
  2) 判定提取函数（evaluate.py L71-89：对整条回复 re.search 第一个 ```json(.*?)``` 块再 json.loads）：
     ```python
     logging.info(x)
     result = x.choices[0].message.content
     # print(result)
     pattern = r'```json(.*?)```'
     match = re.search(pattern, result, re.DOTALL)

     if match:
         # 获取匹配的JSON字符串
         json_str = match.group(1).strip().replace('\\', '\\\\').replace('\\"', '\\\\"')
         try:
             # 将JSON字符串解析为Python字典
             evaluation_results = json.loads(json_str)
         except json.JSONDecodeError as e:
             print("Error decoding JSON:", e)
             print(json_str)
             raise Exception
     else:
         print("No JSON block found.")
         raise Exception
     return evaluation_results
     ```
  3) 解析失败分支：块缺失/JSON 坏 → `raise Exception`，由外层重试循环吞掉（evaluate.py L160-169，上限 20；重试耗尽后循环自然退出，`evaluation_results` 未赋值，L171 取值时 NameError 崩溃而非默认值）：
     ```python
     for model_name in evaluation_models:
         error_time = 0
         while error_time < 20:
             try:
                 evaluation_results = get_score(model_name=model_name, message=message)
                 break
             except Exception as e:
                 print(e)
                 error_time += 1
                 # raise Exception
     ```
     evaluate_reason_inference.py 为同一逻辑但 `while error_time < 3`（L164）且不做反斜杠替换（L81 `json_str = match.group(1).strip()`）。
  4) 原始回复落盘：evaluate.py L70 `logging.info(x)` 把 OpenAI 响应对象（含 content 原文）写入 `evaluate_result_logging_<time>.log`（L291-296 logging.basicConfig filename）；L174 `scores[model_name]["evaluation_result"] = evaluation_results` 把解析后完整结构（每个 key point 的 analysis+score）随 L260/L263-264 `json.dump(all_evaluate_result...)` 写入 evaluate_result.json。
  5) 提示词输出格式约束（evaluation/evaluate_prompt.py L80-86 与 L107-110）：
     ```
     ### **Analysis Format:**

     Your analysis should follow this JSON structure:

     ```json
     {output_format}
     ```
     ```
     以及 L107-110："Using the provided inputs and guidelines, generate the following JSON analysis and results: ... 2. Assign a score (0~5) for each metric."
notes: >-
  分类为 first_json（正则取第一个 JSON 对象后 json.loads）；提示词示例本身包在 ```json 围栏里，因此模型大概率照抄围栏，re.search 取第一个 ```json``` 块是配套设计，但若模型输出多个 ```json``` 块只取第一个（含模型先写分析再给 JSON 时会拿到先出现的块）。`.replace('\\', '\\\\').replace('\\"', '\\\\"')` 的转义修复对合法 JSON 反而是破坏性的（对已转义引号双重转义会把 {"a":"x\"y"} 变非法），说明作者遇到过模型输出不规范。重试 20 次全失败时静默落到 NameError（若 evaluation_models 有多个模型则复用上一模型结果，更隐蔽；当前默认单模型）。原始回复有日志落盘（logging.info(x)）+ 解析结果全量落盘，可事后审计。主 README 提供的推理模型路径（evaluate_reason_inference.py）重试仅 3 次，是同一解析的第二条被调用路径（副类同为 first_json）。

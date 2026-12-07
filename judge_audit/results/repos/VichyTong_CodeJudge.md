repo: VichyTong/CodeJudge
stratum: S2
paper_or_purpose: CodeJudge（Tong & Zhang, "CodeJudge: Evaluating Code Generation with Large Language Models", EMNLP 2024 main, aclanthology 2024.emnlp-main.1118）——不用测试用例、由 LLM 判生成代码语义正确性（single/dual step；bool、0-4 分、mistake severity 等多种 return_type），在 HumanEval-X/CoNaLa/APPS/BigCodeBench 上与 pass 结果算相关/准确率
judge_model_default: gpt-3.5-turbo-1106（README "Run CodeJudge" 示例脚本与四个数据集 sample_scripts 全用之；code_score.py argparse 默认 "gpt-3.5-turbo"；也可选 CodeLlama-34b-Instruct / Meta-Llama-3-8B/70B-Instruct，本地 HF pipeline）
extraction_class: prefix_regex + first_json（--return_type 选解析器：主用 bool 模式只看回复第一行+最后一行的 "yes"/"no" 子串；error_level/inconsistency_level 模式对整条回复 re.search 取第一个 JSON 列表再 json.loads）
failure_behavior: mixed：各解析分支 print "Invalid answer" 后 default:-1（bool 为 -1.0）；-1 在 calculate_accuracy 里计入 invalid_cnt 且留在 accuracy 分母（等效按错计），在 calculate_single_correlation 里被 continue 剔除（skip）；API 请求层 5 次重试（timeout 1s / rate-limit 60s）后 raise Exception
logs_raw: yes（single-step 存 "comparison": code_gpt_answer 原文；dual-step 存 "comparison"（mistakes 分析原文）+"parsed_comparison"（最终判定原文），与分数一起 json.dump 到 output/<data>/<test_case>/<model>-<step>-<prompt>-<temp>*.json）
extraction_tests: no
evidence: |
  1) 调用链（README "🚀 Run CodeJudge" → `bash humaneval/sample_scripts/gpt-3.5-turbo-python.sh`）：
  `python ./humaneval/code_score.py --test_case python-small-test --model gpt-3.5-turbo-1106 --step 1 --compare_prompt 0 --return_type bool ...` → main（L268-324）按 step 选 prompt → router（L226）→ single_step_workflow / dual_step_workflow → `form_filling`（code_model_score/gpt_score.py L60-107：gpt* 走 `openai_request`，chat.completions.create 无 response_format；Llama 系走本地 pipeline）→ `answer_to_score(code_gpt_answer, return_type)`（code_score.py L117/L205）→ 结果（含原文）写 output json（L134-135）。其他三个数据集（apps/bigcodebench/conala）的 code_score.py 同构，都 import 同一个 `answer_to_score`（code_model_score/utils.py L100）。
  2) 判定提取——bool 主模式（code_model_score/utils.py L100-111，逐字）：
  ```python
  def answer_to_score(answer, return_type):
      lines = answer.split("\n")
      if return_type == "bool":
          last_line = lines[-1].strip()
          first_line = lines[0].strip()
          if "yes" in last_line.lower() or "yes" in first_line.lower():
              return True
          elif "no" in last_line.lower() or "no" in first_line.lower():
              return False
          else:
              print(f"Invalid answer: {answer}")
              return -1.0
  ```
  first_json 次模式（error_level，L144-166；inconsistency_level L200-221 与 parameter_sweep_search.py L46-70 各有一份同款拷贝）：
  ```python
      elif return_type == "error_level":
          def parse_json_list(s: str) -> list:
              json_list_match = re.search(r"\[\s*?\{.*?\}\s*?\]", s, re.DOTALL)
              if json_list_match:
                  json_list_str = json_list_match.group(0)
                  return json.loads(json_list_str)
              raise ValueError("Invalid JSON string")
          ...
          try:
              json_list = parse_json_list(answer)
          except:
              try:
                  json_list = [parse_json_dict(answer)]
              except:
                  print(f"Invalid answer: {answer}")
                  return -1
  ```
  （非贪婪 `\{.*?\}` 保证取**第一个** JSON 对象；severity 累减 100/50/5 出分，L168-188。）
  3) 失败分支：见上（-1 默认）；聚合侧（humaneval/calculate_accuracy.py L10-20，逐字）：
  ```python
      invalid_cnt = 0
      correct_cnt = 0
      for index, d in enumerate(data["data"]):
          if d["code_gpt_score"]["code_gpt_score"] == -1.0:
              invalid_cnt += 1
              continue
          if float(d["pass"]) == float(d["code_gpt_score"]["code_gpt_score"]):
              correct_cnt += 1
  ```
  accuracy = correct_cnt/total_cnt（L26，invalid 留在分母）；calculate_single_correlation.py L22-27 对 -1 同样 `invalid_cnt += 1; continue`（相关系数剔除）。API 层（utils.py L301-337）：5 次重试后 `raise Exception("Failed to get a response after multiple retries.")`。
  4) 原始回复落盘：code_score.py L118-127 `"code_gpt_score": {"code_gpt_score": float(code_gpt_score), "comparison": code_gpt_answer,}`；dual-step L210-216 另存 `"parsed_comparison": code_gpt_answer`（此时 answer 是 max_tokens=10 截断的最终判定，L202）；multi_agent.py 存完整 "history"（三轮 agent 原文）。
  5) 提示词输出格式约束（humaneval/prompts.py）：
  bool（L6/L14）：`Determine the correctness of the code snippet. Output Yes or No.` / `Answer (Yes or No only):`
  JSON 模式（L115-117, L135）：`3. Output your answer in a JSON format list.` / `a) If the code snippet is correct, output: [{"inconsistency": "None", "severity": "Negligible"}].` / `JSON output (a JSON list only):`
  dual-step 终判（L1269/L1283）：`If the analysis believes that the code snippet is correct, output: "Yes". Otherwise, output: "No".` / `Final Answer (Yes or No):`
notes: >-
  多解析器并存，主/副类取舍：README 复现脚本（humaneval/apps/bigcodebench/conala 四套 sample_scripts）里 --return_type 以 bool 出现最多（含全部 step-2 双步终判），error_level/inconsistency_level/0_to_4/helpful_score/classification 为并行的其它模式；paper/test_method.py（论文示例）也同时调 error_level、0_to_4 与 bool。
  bool 只查第一行和最后一行（不是整条回复），中间行的 yes/no 不算——按分类学记 prefix_regex（首+末行），是最接近的类；error_level 系记 first_json 副类。
  另有 0_to_4_score_functional_correctness 用 process_raw_content（utils.py L55-97，注明 adopted from ice-score）：lower 整条、找含 "score"/aspect 词的行、取数字做众数，"N/A"→0，空→float(content) 失败→-1（整条行扫描，接近 whole_regex）；"classification" 模式用 `re.search(r"\[ANSWER\](.*?)\[/ANSWER\]")`（L275-281）再 "correct"/"incorrect" 子串，失败 -1。
  dual-step 的终判请求 max_tokens=10 硬截断，客观上让 bool 解析很少失配——这是请求层防碎（非 response_format）。calculate_table.py 汇总表同 -1 处理。无解析单元测试（evaluation/humaneval/test.py 只是 print 一个 prompt）。

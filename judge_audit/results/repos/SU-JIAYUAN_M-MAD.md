repo: SU-JIAYUAN/M-MAD
stratum: S2
paper_or_purpose: M-MAD（arXiv:2412.20127）——多维多智能体辩论的 LLM-as-judge 机器翻译评测框架（MQM 式错误标注，最终由 judge agent 综合各维度辩论结果出最终判定）
judge_model_default: gpt-4o-mini（stage2_3.py L53 硬编码；stage1.py argparse 默认 gpt-3.5-turbo，L277）
extraction_class: whole_regex + whole_substring（一致性 judge 的 "yes"/"no" 整段子串）；另 stage1 路径为 first_json（eval）
failure_behavior: mixed：stage2_3 的 extract_annotations JSON 解析失败=default:{"annotations":[]}（视为零错误=最好分）；正则无匹配=default:None（仅打印）；API 异常=盲重试一次后 raise；stage1=重试 10 次后 default:整段 non-translation/major（最坏分）；stage1 主循环 bare except:continue 整条跳过
logs_raw: partial——stage1 把各 agent/judge 的完整对话 memory 写进 data/output_*/{id}_v1.json；stage2_3 的原始回复只 print 到控制台，落盘的 stage2_3_*/{i}_v1.json 只有解析后的 annotations
extraction_tests: no
evidence: |
  调用链：`sh run_stage2_3.sh` → `python code/stage2_3.py` → 每条样本：4 个维度 agent 各自辩论（L180-203，`generate_answer` L52-55 硬编码 `openai.ChatCompletion.create(model="gpt-4o-mini", ...)`）→ L200-201 `extract_annotations(agent_contexts[...][-1]['content'])` 解析辩论文本 → 一致性 judge（L206-216）→ 最终 judge（L219-234，`response = extract_annotations(response)`）→ L238 `json.dump(response_dict, f, ...)`。`sh run_stage1.sh` → `code/stage1.py`（单轮流水分维度标注 + judge 综合）。

  主判定提取（code/stage2_3.py L87-107，对整条回复 re.findall 取**最后一个**匹配，DOTALL 贪婪；失败时返回空标注）：
  ```python
  def extract_annotations(content):
      print("content: ", content)

      # pattern = r'\{\s*"annotations"\s*:\s*\[(.*?)\]\s*\}'
      # pattern = r'"annotations"\s*:\s*\[(.*?)\]'
      # pattern = r'"annotations"\s*:\s*\[(.+?)\]'
      pattern = r'"annotations"\s*:\s*\[(.*)\]'


      matches = re.findall(pattern, content, re.DOTALL)

      if matches:
          last_match = matches[-1]
          json_string = f'{{"annotations":[{last_match}]}}'
          print("json_string: ", json_string)
          try:
              json_data = json.loads(json_string)  # 将字符串解析为字典
              return json_data
          except json.JSONDecodeError as e:
              print("Error decoding JSON:", e)
              return json.loads('{"annotations":[]}')
      else:
          print("No matching JSON found.")
  ```
  （注意 L107：JSON 解析失败 → 静默返回 `{"annotations":[]}`，即"没有任何错误"= 最优译文分；L108-109 无匹配时隐式返回 None。）

  一致性 judge 的整段子串读取（stage2_3.py L209-216）：
  ```python
                          judge_ans = judge_response["choices"][0]["message"]["content"]

                          if "yes" in judge_ans:
                              response_dict[mqm_agents[mqm_agent_index]] = extract_annotations(agent_contexts[0][-1]['content'])
                              break

                  if "no" in judge_ans:
                      response_dict[mqm_agents[mqm_agent_index]] = extract_annotations(agent_contexts[0][-1]['content'])
  ```

  stage1 路径的提取与默认（code/stage1.py L22-25 + L217-236：花括号切片后 **eval()**；10 次重试失败后默认整段 non-translation/major）：
  ```python
  def extract_json(text):
      brace_open = text.find("{")
      brace_close = text.rfind("}")
      return text[brace_open:brace_close+1]
  ```
  ```python
          while True and count < 10:
              try:
                  self.judge_ans = self.judge.ask()
              except Exception as e:
                  print(f"An error occurred: {e}")
                  continue

              count += 1
              match = extract_json(self.judge_ans)
              if match:
                  try:
                      self.judge_ans = eval(match)
                      self.judge.add_memory(self.judge_ans)
                      break
                  except Exception as e:
                      print(f"Error in eval: {e}. Retrying...")

              if count >= 10:
                  self.judge_ans = {'annotations': [{'error span': 'all', 'category': 'non-translation', 'severity': 'major', 'is_source_error': 'no'}]}
                  self.judge.add_memory(self.judge_ans)
  ```
  （外层 L325-326 `except:\n            continue` 整条样本静默跳过。）

  原始回复落盘：stage1.py L266-267 `for player in self.players: self.save_file['players'][player.name] = player.memory_lst` → `data/output_{lp}_{system}_v1/{id}_v1.json`（含各 agent 与 judge 的原始 assistant 轮次）；stage2_3.py L88/L233 的原始内容仅 `print(...)`，L238 只写解析后的 `response_dict`（含 "judge" 键的最终 annotations）。

  提示词输出格式约束（stage2_3.py L38，辩论轮；L19，最终 judge；两处均为单行长 prompt 字符串的原文节选）：
  ```
  Provide your answer in the following JSON format at the end of your response: ```json\n{\"annotations\":[{\"error_span\": {error span in translated segment}, \"category\":\"{category}/{subcategory}\", \"severity\":\"{minor or major}\", \"is_source_error\":\"{yes or no}\"},...]}\n. If no errors are annotated, use the json format: ```json\n{"annotations": []}
  ```
  ```
  Based on the above information, output your analyses and the final annotations in JSON format as follows: {\"analysis\":(first, judge if it is non-translation error, if yes, explain responsibly why it is; if no, explain how do you use the rule when a single error_span contains multiple errors to output final annotations), \"annotations\":[{\"error_span\":(if non-translation error is selected, provide 'all'; otherwise, the error_span must be chosen from within the translated segment), \"category\":\"({category}/{subcategory} or non-translation)\", \"severity\":\"(minor or major)\", \"is_source_error\":\"(yes or no)\"},...]}"
  ```
notes: >-
  快照原本只有 README.md（manifest n_chosen=1），已按 tree_sha 8ea95f001fa85d9b784409978523b18a4c93eaa5
  从 raw.githubusercontent.com 补齐 code/stage1.py、code/stage2_3.py、code/utils/agent.py、code/few_shot_demos.py
  及三个 shell 入口。主路径取舍：README 的运行顺序是 run_stage1.sh（维度划分，单轮）→ run_stage2_3.sh
  （多智能体辩论 + 最终判定，论文主贡献 M-MAD），故主类按 stage2_3.py 记 whole_regex（re.findall 整条 +
  取最后匹配 + DOTALL 贪婪 `(.*)`），副类记一致性 judge 的 "yes"/"no" 整段子串（whole_substring——judge 明确
  被要求只回 yes/no 但代码用子串判断，回复里任何位置的 "yes" 都会触发"一致"分支并 break）。两条失败默认方向
  相反：stage2_3 解析失败→零错误（抬分），stage1 解析失败→整段最重错误（压分），都是静默默认。stage1 用
  eval() 执行 judge 输出（分类学归 first_json），且花括号切片是 find("{") 到 rfind("}")，跨多个 JSON 对象
  会整体失败。代码用 openai 0.x 的 ChatCompletion.create 但 requirements.txt 钉的是 openai==1.12.0——
  按仓库原样跑会直接 ImportError，说明发布时未做环境自洽。无任何解析函数的测试。

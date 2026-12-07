repo: SiyuanWangw/ULogic
stratum: S2
paper_or_purpose: ULogic（"Can LLMs Reason with Rules? Logic Scaffolding for Stress-Testing and Improving LLMs", arXiv:2402.11442, ACL 2024）——用 GPT-4 生成/筛选逻辑推演规则（ULogic 规则库）并对 LLM 做 rule probing（原文+翻转双问）；judge = GPT-4/GPT-3.5 对规则 True/False 的判定
judge_model_default: gpt-4-0613（limit_analysis.ipynb cell0 `model="gpt-4-0613"` 默认；GPT-3.5 档用 gpt-3.5-turbo-0613，base 档用 gpt-3.5-turbo-instruct；生成管线 gpt-4/gpt-3.5-turbo）
extraction_class: whole_substring + final_channel（symbolic probing 整条回复 `in` 判 True/False；verbalized probing 先按 "Final Answer:" 切尾再 `in`；两条路径都在主分析 notebook 里被执行）
failure_behavior: mixed：verbalized 路径回复缺 "Final Answer:" 标记 → `assert ... "Error in response"` 直接 raise；其余一切解析不满足（如回复同时含 True 和 False）→ 静默 `label_list[...] = 0`（计为模型答错，进准确率分母）；API 异常另在请求层 while True sleep 5s 无限重试
logs_raw: no（只把解析后的 0/1 label json.dump 到 ScriptData/Primitive/Analysis_data/annotations{version}/{model}.json；judge 原始回复仅 `# print(response)` 注释掉，未落盘）
extraction_tests: no
evidence: |
  1) 调用链（README L8-12 → 评测主路径）：README "For rule probing in terms of different questions in Section 3.2, please run `limit_analysis.ipynb`." →
  notebook 内被实际执行的 cell：`analysis_length("GPT-3.5")`（cell54，exec）→ cell52 内只调用 `probing_both_valid_invalid_symbolic_rules(...)`（verbalized 版被注释）；`analysis_depth`（cell60-63，exec）→ cell59 调 `probing_both_valid_invalid_rules(...)`；`analysis_detailed_structure`（cell65-68，exec）→ cell64 调 `probing_both_valid_invalid_rules(..., think_v=...)`。
  两条路径都发 `get_GPT4_response(probing_input, max_tokens=..., temp=0)`（openai.ChatCompletion.create，无 response_format）后直接读 `completion.choices[0].message["content"]`（limit_analysis.ipynb cell0，`def get_GPT4_response(..., model="gpt-4-0613")` 在 L14；L1569-1571 落盘与打印）。
  2) 判定提取（limit_analysis.ipynb，raw .ipynb 行号；cell48 `probing_both_valid_invalid_rules`，L1543-1553）：
  ```
  "            # print(response)\n",
  "            assert \"Final Answer:\" in response and \"Final Answer:\" in valid_response, \"Error in response\"\n",
  "            response = response.split(\"Final Answer:\")[-1].strip()\n",
  "            valid_response = valid_response.split(\"Final Answer:\")[-1].strip()\n",
  "\n",
  "            if version == \"\":\n",
  "                if \"True\" in response and \"False\" not in response and \"False\" in valid_response and \"True\" not in valid_response:\n",
  "                    acc_num += 1\n",
  "                    label_list[f\"{think_v}{rules[i]['s_rule'].strip()}\"] = 1\n",
  "                else:\n",
  "                    label_list[f\"{think_v}{rules[i]['s_rule'].strip()}\"] = 0\n",
  ```
  symbolic 路径无切尾、直接整条 substring（cell49 `probing_both_valid_invalid_symbolic_rules`，L1657-1661）：
  ```
  "                if \"True\" in response and \"False\" not in response and \"False\" in valid_response and \"True\" not in valid_response:\n",
  "                    acc_num += 1\n",
  "                    label_list[f\"Sym {rules[i]['s_rule'].strip()}\"] = 1\n",
  "                else:\n",
  "                    label_list[f\"Sym {rules[i]['s_rule'].strip()}\"] = 0\n",
  ```
  3) 失败分支：见上——assert 缺 "Final Answer:" 即 raise；`else: label_list[...] = 0` 是唯一的"兜底"，0 直接进 `acc_num/len(selected_index)` 的分母（L1571 `print(model, type, acc_num, acc_num/len(selected_index))`），解析失败与模型答错不可区分。
  4) 原始回复落盘：没有。只 `json.dump(label_list, w_f, indent=1)` 落 0/1 标签到 `ScriptData/Primitive/Analysis_data/annotations{version}/{model}.json`（L1568-1570）；原始 response 仅存在于注释掉的 print（L1543 `# print(response)`）。另有数据构造管线的 GPT-4 critic（primitive_rule_pipeline.ipynb cell29 `rule_critic`，L901 `if \"True\" in verbalized_label_list[i]:`，rule_composition.ipynb cell18 同款 L887）也是整条 substring，原始 critic 回复只 `print(verbalized_label_list[:20])`（L893），落盘的只有过滤后的规则。
  5) 提示词输出格式约束（limit_analysis.ipynb cell2 `get_affordance_verbalized_critic_input`，L156-163，plain 版没有格式指令、只靠 few-shot 示例 "Output: True. Because ..."）：
  ```
  "    input = \"True or False? Please predict whether the input rule is very likely to be true, and also explain why. ... \n\nExamples:\n\" + \\\n",
  "            \"Input: If Person X has an Age Z1 ... then Person X can drive Vehicle Y. \n\" + \\\n",
  "            \"Output: True. Because Person X has achieved the minimum age requirement for driving vehicle. \n\" + \\\n",
  "            \"Input: If Person X was born in Season Z ... then Person X can access Plant Y. \n\" + \\\n",
  "            \"Output: False. Because the season of a person's birth and the blooming season of a plant has no logical connection. \n\n\"  + \\\n",
  "            \"Input: \" + each_rule + \" \n\" + \\\n",
  "            \"Output:\n\"\n",
  ```
  Think_v2 版才显式要求 `Finally, output the final answer according to majority voting.` + few-shot 里的 `Final Answer: The statement is True.`（cell4，L219）——verbalized 路径的 assert 却对**所有** version 无条件要求 "Final Answer:"（L1544），plain prompt 下模型未被告知要输出该标记。
notes: >-
  全仓库为 notebook 形态（ipynb JSON），行号按 .ipynb 原始行数、并注明 cell 号；无 .py 评测入口（web_demo.py 与 RuleDistillation/generate.py 是推理引擎生成，不判分）。
  主路径取舍：README 指定的评测 notebook 是 limit_analysis.ipynb；其内 symbolic（whole_substring）与 verbalized（"Final Answer:" 切尾 + substring）两条都被已执行 cell 调用（analysis_length 用 symbolic、analysis_depth/detailed_structure 用 verbalized），
  故主类 whole_substring、副类 final_channel。注意 accuracy 的判定要求"原规则判 True 且翻转规则判 False"这种双问一致，substring 命中歧义（回复同时含 True/False，如 "False. Because ... not true"）一律落 0 计为错误，
  与论文的翻转一致率指标混在同一数字里。rule_critic（规则库构造时的 GPT-4 过滤 judge）同类 whole_substring，是第二条被调用的 LLM-judge 路径，但属数据构造非评测。无任何解析单元测试。

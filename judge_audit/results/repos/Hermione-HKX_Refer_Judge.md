repo: Hermione-HKX/Refer_Judge
stratum: S2
paper_or_purpose: "Jury-and-Judge Chain-of-Thought for Uncovering Toxic Data in 3D Visual Grounding"——对 ScanRefer 3D 视觉指称数据做多阶段 jury-and-judge 打分（帧存在性/唯一性/句法逻辑/一致性→最终 refer_judge 分），用 GPT-4o 揭露 toxic 数据
judge_model_default: gpt-4o（config.py L15 `model_name = 'gpt-4o'`；ref_jobs.py L14 注释 `model = 'gpt_4o'  gpt-4.1-mini`）
extraction_class: whole_regex
failure_behavior: default:-100（"Score:" 正则不中→取最后 3 行任意数字的最后一个→再不中默认 -100；get_llama_score_image 里默认 -1；句子型 job 另存 'No related reviews'）
logs_raw: partial（完整原始回复不落盘；只把 `llama_answer.split('\n')[-2]` 存为 *_Rationale、分数存进输出 json，token 用量写日志）
extraction_tests: no
evidence: |
  1) 调用链：README "Main end-to-end execution script" → `python refer_judge.py`（jury_and_judge/refer_judge.py L27 按 JOB_MARK_List 顺序跑 9 个 job）→ 每个 job 经 ref_jobs.py 里对应 `job_iter`（image_exist / sentence_judge / sentence_group_judge / refer_refine / refer_judge）→ `response_generator` / `response_generator_text`（call_llms.py L30-63/L66-88，OpenAI chat.completions）→ 返回 `llama_answer.content` 后在 ref_jobs.py 各函数内就地正则打分。最终汇总打分为 refer_judge.py JOB_MARK=8 的 `refer_judge`（ref_jobs.py L327-398）。结果 `json.dump` 到 `outputs/<exp>_<model>/{}_{}.json`（refer_judge.py L104-105）。
  2) 判定提取（最终 refer_judge，ref_jobs.py L384-398：对整条回复 re.findall 后取**最后一个**匹配）：
     ```python
     llama_answer = response_generator_text(system_message, USER_TEXT, max_token=max_token, lock=lock)
     llama_answer = llama_answer.content
     score_list = re.findall(r"Score:\s*(\d+)", llama_answer)
     if len(score_list) > 0:
         score = int(score_list[-1])
     else:
         last_five_lines = llama_answer.split('\n')[-3:]
         all_numbers = [num for s in last_five_lines for num in re.findall(r"\d+", s)]
         if len(all_numbers) > 0:
             score = int(all_numbers[-1])
         else:
             score = -100

     data_item.update({job_key: score})
     return data_item
     ```
     同款逻辑在 sentence_judge（ref_jobs.py L164-173，默认 -100）、sentence_group_judge（L222-231）、get_llama_score_image（L49-59，默认 -1）各复制一份。
  3) 解析失败分支：上段即失败分支——"Score:" 缺失时退化为"取末 3 行里最后一个纯数字"，再失败写 -100/-1 哨兵值；-100 在 ref_jobs.py L22-23 的 item_filter 里被当作"未完成"过滤（`if not filter_key in d or d[filter_key] == -100: filtered_list.append(d)`），重跑时这些条目会被再判。多进程包装 safe_job_iter（refer_judge.py L77-84）吞掉一切异常并原样返回 data_item。Rationale 提取失败时存固定字符串（ref_jobs.py L176-179）：
     ```python
     try:
         data_item.update({job_key + '_Rationale': llama_answer.split('\n')[-2]})
     except:
         data_item.update({job_key + '_Rationale': 'No related reviews'})
     ```
  4) 原始回复落盘：没有完整 judge 回复写盘。输出 json 只存 `(summarize, score)` 二元组，其中 summarize = `llama_answer.split('\n')[-2]`（ref_jobs.py L61/L96/L135）；call_llms.py L9-19 的 log_token_usage 只写 token 计数到 token_usage_log.txt。
  5) 提示词输出格式约束（SYSTEM_MESSAGE.py L493-496，SYSTEM_TEXT_REFER_JUDGE 末尾）：
     ```
     ### Note:
     - The Final Judgment **Score** must always be at the last line.
     - "Rationale: A brief summary" must always be at the second last line.
     ```
     各 job 系统提示同构（如 L9：`output a **Score** in the format: Rationale: xxxx; Score: [0-10].`；L42：`The **Score** must always be in the last line.`）。
notes: >-
  解析属"宽松兜底"典型：主正则 `Score:\s*(\d+)` 取整条回复的最后一个匹配（对"Score 必须在最后一行"的提示是软约束，模型中途写别的 "Score: 7" 会被最后一个匹配吸收）；兜底"末 3 行任意数字的最后一个"更宽（分析文字里的任何数字都可能被当分数）。哨兵值不统一（-1 / -100），下游 item_filter 只过滤 -100；get_llama_score_image 的 -1 会混进 image_exist 的分数序列参与 `max_exit = max(existing_judge)` 等计算。sentence_group_judge 在长度校验失败时直接给常量 8（ref_jobs.py L239/L242 `data_item.update({job_key: 8})`）。split('\n')[-2] 取 Rationale 依赖"倒数第二行"位置约定，模型输出错行就取到无关文字。无任何解析单元测试。多 job 间同一段解析代码复制 4 份，属主路径实际调用版本。

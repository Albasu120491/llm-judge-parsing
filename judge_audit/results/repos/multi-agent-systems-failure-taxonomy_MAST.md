repo: multi-agent-systems-failure-taxonomy/MAST
stratum: S2
paper_or_purpose: "Why Do Multi-Agent LLM Systems Fail?"（arXiv 2503.13657）——MAST 多智能体失败分类学；用 LLM-as-a-Judge 给 MAS trace 标注 14 个失败模式的 yes/no，产出 MAD 数据集（HuggingFace mcemri/MAD）
judge_model_default: o1（llm_judge_pipeline.ipynb cell 0 L19 硬编码 model='o1'；cell 0 L2 的 model = "NousResearch/Meta-Llama-3-8B-Instruct" 赋值后未在请求中使用）
extraction_class: whole_regex
failure_behavior: default:0（解析不到该 failure mode 时打印 warning 并默认记 0='no'；response 级异常时该条全部 mode 默认 0）
logs_raw: yes
extraction_tests: no
evidence: |
  1) 调用链：仓库快照（tree_sha a70542e541b2104ef8fcd785778179e173fb8d70）的 manifest 只有 README.md 与 traces/，判定代码不在快照内，按缺失规则从同一 tree_sha 拉取 `llm_judge_pipeline.ipynb`（存于 repos/multi-agent-systems-failure-taxonomy_MAST/_fetched/）。notebook 即 README "For LLM-as-a-Judge annotated traces" 的完整流水线：cell 0 `openai_evaluator(trace)` 构造 prompt → cell 0 `chat_completion_request_openai(prompt)` → `client.chat.completions.create(model='o1', ...)`（cell 0 L18-21）→ cell 6 循环收集 `openai_results`（原始回复 pickle 落盘）→ cell 9 `failure_mode_results_o1 = parse_responses(o1_results)` → cell 10 按来源求平均得分。以下引用均为 ipynb 内 cell 编号 + cell 内行号（source 数组逐行计数，已与 JSON 原文核对）。
  2) 判定提取函数 parse_responses（llm_judge_pipeline.ipynb cell 8 L30-54，对整条回复做 re.findall，取第一个匹配）：
     ```python
     for mode in failure_modes.keys():
         # Various patterns to match different response formats
         patterns = [
             # Format with C. prefix and colon
             rf"C\..*?{mode}.*?(yes|no)",
             # Format with just C prefix without dot
             rf"C{mode}\s+(yes|no)",
             # Format with mode directly (with or without spaces)
             rf"{mode}\s*[:]\s*(yes|no)",
             rf"{mode}\s+(yes|no)",
             # Format with newlines
             rf"{mode}\s*\n\s*(yes|no)",
             # Format with C prefix and newlines
             rf"C\.{mode}\s*\n\s*(yes|no)"
         ]

         found = False
         for pattern in patterns:
             matches = re.findall(pattern, cleaned_response, re.IGNORECASE | re.DOTALL)
             if matches:
                 # Use the first match
                 value = 1 if matches[0].lower() == 'yes' else 0
                 failure_modes[mode].append(value)
                 found = True
                 break
     ```
  3) 解析失败分支（cell 8 L56-68：全部 pattern 未命中 → 更宽松的 `(?:C\.)?{mode}.*?(yes|no)` 兜底，再不中就静默默认 0）：
     ```python
     if not found:
         # If we still can't find a match, try a more general approach
         # Look for the mode number followed by any text and then yes/no
         general_pattern = rf"(?:C\.)?{mode}.*?(yes|no)"
         match = re.search(general_pattern, cleaned_response, re.IGNORECASE | re.DOTALL)

         if match:
             value = 1 if match.group(1).lower() == 'yes' else 0
             failure_modes[mode].append(value)
         else:
             # If all attempts fail, default to 'no'
             print(f"Warning: Could not find mode {mode} in response {i}")
             failure_modes[mode].append(0)
     ```
     异常兜底（cell 8 L70-75）：`except Exception as e: ... for mode in failure_modes: ... failure_modes[mode].append(0)`——该条回复所有 mode 全部默认 0。cell 8 L77-81 还把长度不足的列表补 0 对齐。
  4) 原始回复落盘：cell 6 L14-20，每条评测后把含原始回复文本的 `openai_results` 整体 pickle 到 `saved_results/o1_results_checkpoint.pkl`（每 10 条再写 backup）：
     ```python
     try:
         openai_evaluation = openai_evaluator(full_trace_list[i], examples=examples)
         openai_results.append(openai_evaluation)

         # Save the current results after each evaluation
         with open(f'{dirname}/o1_results_checkpoint.pkl', 'wb') as f:
             pickle.dump(openai_results, f)
     ```
  5) 提示词输出格式约束（cell 0 L39-43 + L58）：要求答案夹在 @@ 符号之间、逐模式二值输出：
     ```
     "Here are the things you should answer. Start after the @@ sign and end before the next @@ sign (do not include the @@ symbols in your answer):"
     "*** begin of things you should answer *** @@"
     "B. Whether the task is successfully completed or not: <yes or no>"
     "C. Whether you encounter any of the failure modes or inefficiencies:"
     "1.1 Disobey Task Specification: <yes or no>"
     ...
     "@@*** end of your answer ***"
     ```
notes: >-
  快照 manifest 未含该 notebook（.ipynb 未被快照器收录），按规则用 tree_sha 从 raw.githubusercontent.com 拉取后核对；引用行号是 ipynb cell 内 source 的行号而非文件字节行号。分类上属较脆弱档：模式编号正则（如 `2\.1\s+(yes|no)`）叠加 re.DOTALL 的跨行 `.*?`，若 judge 在解释性文字里先提到"1.1 ... yes/no 之外"的字样仍可能被兜底正则 `(?:C\.)?1\.1.*?(yes|no)` 提前命中；默认值方向是 0（"无此失败模式"），会把解析失败系统性偏置为"系统无失败"。judge 模型在 notebook 里硬编码 'o1'，与 cell 0 顶部赋值的 Llama-3-8B 变量不一致（后者未被使用）。原始回复有 pickle 落盘（checkpoint 机制），无针对 parse_responses 的单元测试。

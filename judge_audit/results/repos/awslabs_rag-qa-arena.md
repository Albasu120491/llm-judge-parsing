repo: awslabs/rag-qa-arena
stratum: S2
paper_or_purpose: RAG-QA Arena（Han et al., "RAG-QA Arena: Evaluating Domain Robustness for Long-form Retrieval Augmented Question Answering", arXiv:2407.13998，任务清单标注 EMNLP 2024）——11 个 LLM 的长文 RAG 问答答案用 GPT-4-0125-preview 做 pairwise battle（对 LFRQA 参考及互打），报 win/win+tie，并与人工多数票算 Cohen's Kappa
judge_model_default: gpt-4-0125-preview（README §2 "We select `gpt-4-0125-preview` as our final evaluator."；run_pairwise_eval_lfrqa.sh `eval_model=gpt-4-0125-preview`；code/report_results.py L10 默认）
extraction_class: whole_regex + whole_substring（对整条回复 re.findall `<rating>.*\d+.*</rating>` 取第一段；正则不中时 rating=整条原文，退化为在整条上找 "0"/"1"/"2" 子串）
failure_behavior: mixed：pred 缺失/等于 'FAIL TO GENERATE ANS.'/不含 '<rating>' → 计入 fail 且 `counter['tie'] += 1`（静默按 tie 进分母）；正则与子串都读不出数字 → score 维持初值 0 → 同样 tie（default:tie）；注意子串循环无 break，rating 里同时出现 0/1/2 时后检查的数字覆盖 score 且各 counter 重复累加；API 层 5 次重试失败 → pred='FAIL TO GENERATE ANS.' → 走 tie 分支
logs_raw: yes（evaluate_pair_responses.py 把每条 ex 连同 'pred'（judge 原文）、'prompt'、'system'、order json.dump 到 eval_results/lfrqa/<n>_psgs/<domain>_<models>_eval_by_<model>.json；--eval_input_save_dir 另存完整输入）
extraction_tests: no
evidence: |
  1) 调用链（README §2 → 脚本）：`bash run_pairwise_eval_lfrqa.sh` → `python code/evaluate_pair_responses.py --model gpt-4-0125-preview --template_config pairwise_lfrqa.cfg ...` → LFRQADataProcessor/PairDataProcessor.load_data（code/data_processors.py，拼 system+few-shot `<thinking>...</thinking><rating>...</rating>` 助手示例 L188-189）→ `model.run_predictions`（code/models.py L86-117，OpenAI chat.completions.create，无 response_format，`ex['pred'] = ans.choices[0].message.content` L106）→ 全量落盘（evaluate_pair_responses.py L47-48）。随后 `python code/report_results.py`（README §3.1）→ `aggregate_evaluators`（code/compute_correlation.py L36）→ `get_majority_vote`（L24）→ win/win+tie。
  2) 判定提取（code/compute_correlation.py L9-11 与 L73-90，逐字）：
  ```python
  response_1_regex = re.compile(r'<answer 1>\n.+\n</answer 1>', flags=re.DOTALL)
  rating_regex = re.compile(r'<rating>.*\d+.*</rating>', flags=re.DOTALL)
  ...
              score = 0
              if 'pred' not in ex or ex['pred'] == 'FAIL TO GENERATE ANS.' or '<rating>' not in ex['pred']:
                  fail += 1
                  counter['tie'] += 1
              try:
                  rating = re.findall(rating_regex, ex['pred'])[0]
              except:
                  rating = ex['pred']

              for i in range(0, 3):
                  if str(i) in rating:
                      score = i
                      if i == 0:
                          counter['tie'] += 1
                          agg_counter['tie'] += 1
                      else:
                          counter[order[str(i)].replace('/', '-')] += 1
                          agg_counter[order[str(i)].replace('/', '-')] += 1
  ```
  正则命中时取第一段 `<rating>...</rating>`（DOTALL 贪婪，多段时会跨段连成一片）；不命中时 rating=整条原文再找数字子串（whole_substring 兜底）；`for i in range(0,3)` 无 break——"1" 和 "2" 同时出现时 score 取后者但两个模型 win 计数都被加 1。
  3) 失败分支：见上（fail→tie 静默默认，分母含 total）；另 L57-59 有一个写坏的三元表达式（比较而非赋值，本意应为 missing 时填默认 rating，实际是 no-op）：
  ```python
                  if not r2 or not r1:
                      missing += 1
                      ex['pred'] == '<rating>1</rating>' if not r2 else '<rating>2</rating>'
  ```
  L79-80 `except: rating = ex['pred'` 的兜底使任何异常都进入整条子串扫描。API 失败重试 5 次后 pred='FAIL TO GENERATE ANS.'（models.py L111-114）。
  4) 原始回复落盘：evaluate_pair_responses.py L44-48 `json.dump(data_to_save, outfile, indent=2)`（每 ex 含 judge 原文 'pred'）；data/human_eval 下也直接分享 `*-eval_by_gpt4-0125-preview.json`（README §3.4）。
  5) 提示词输出格式约束（templates/pairwise_lfrqa.cfg templateStr 末段）：
  ```
  Review the rubric in <rubric> tags,
  - if you prefer <answer 1>, output 1.
  - if you prefer <answer 2>, output 2.
  - if you are not sure, output 0.

  First, think step by step, put your thinking in <thinking></thinking> tags. Your thinking must be shorter than 50 words. Then, provide your rating inside <rating></rating> tags. Remember your rating should be 0 if you are not sure, and your rating must be either 0, 1, or 2.
  ```
notes: >-
  主类 whole_regex（整条 re.findall 标签正则取第一段）+ 副类 whole_substring（正则失配时对整条原文做 "0"/"1"/"2" 子串，且 0/1/2 无 break 循环后位覆盖）。
  失败语义很成问题：一切解析失败（含 API 彻底失败）都静默进 tie，并保留在分母（win+tie 上涨、win 不变），"default:tie"；fail/missing 数仅在 print 里出现（compute_correlation.py L110），report_results.py 不打印 fail。
  prompt 是 thinking→rating 的两段式（<thinking> 后 <rating>），但解析层并不读 <thinking> 之后的通道，而是对整条做标签正则——若 judge 把 <rating> 写进 thinking 或漏写标签即失配；few-shot 助手示例（data_processors.py L188-189 `f"<thinking>{ex['thinking']}</thinking><rating>{ex['label']}</rating>"`）保证格式大概率成立。
  另注意 human-vs-LLM 一致性路径（compute_correlation.py __main__，Cohen's Kappa/Pearson）复用同一解析。get_majority_vote 的多 evaluator 投票只在聚合多个 eval_model 时生效（report_results.py 只传一个）。无任何解析单元测试。

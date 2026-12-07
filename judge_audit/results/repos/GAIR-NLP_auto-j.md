repo: GAIR-NLP/auto-j
stratum: S2
paper_or_purpose: "Generative Judge for Evaluating Alignment"（Auto-J，ICLR 2024，arXiv 2310.05470）——开源生成式 judge；本仓库 leaderboard 评测中用 GPT-4 作 meta-judge 对比 critique 质量（critique generation 任务）
judge_model_default: gpt-4（pairwise_critique_openai_eval.py L8 `--openai_model` 默认 "gpt-4"）
extraction_class: prefix_regex
failure_behavior: raise（critique_eval.py L21 `raise ValueError("Cannot resolve decision")`；API 失败行写 "Failed!" 落盘后需 --fix_mode 人工重跑）
logs_raw: yes
extraction_tests: no
evidence: |
  1) 调用链：README → codes/leaderboard/README.md "Critique Generation"：`python pairwise_critique_openai_eval.py --openai_model gpt-4 ...`（L84-94）把 critique_eval_prompt 发给 GPT-4（OpenAIChat，temperature=0.0，max_tokens=2048），原始回复连同 cost/finish_reason/meta 逐行写 `data/outputs/gpt-4-Eval_{critic_name}_vs_chatgpt.jsonl`；随后 `python critique_eval.py --openai_comparison_file ...`（L121-124）读该 jsonl 汇总 winrate。判定读取发生在 critique_eval.py L50：`vote = extract_vote_from_decision(resolve_decision(output.split("\n")[0]), exchange_tag)`——只把 judge 回复的**第一行**交给 resolve_decision。pairwise 任务（pairwise_eval.py）只读用户已解析好的 `{"output": 0}` 整数标签（L117 `pred_label = preddata['output']  # 0,1,2`），不含文本判定解析；主 LLM-judge 文本解析路径即 critique_eval.py。
  2) 判定提取函数（codes/leaderboard/critique_eval.py L5-22，第一行内做 "A:"/"B:"/"C:" 子串判断）：
     ```python
     def resolve_decision(decision):
         sent1 = decision.split("\n")[0]
         # check at most one of the following are in the first sentence "A:", "B:", or "C:"
         found = False
         if "A:" in sent1:
             decision = 0
             found = True
         if "B:" in sent1:
             if found: raise ValueError
             decision = 1
             found = True
         if "C:" in sent1:
             if found: raise ValueError
             decision = 2
             found = True
         if not found:
             raise ValueError("Cannot resolve decision")
         return decision
     ```
  3) 解析失败分支：见上——首行无 A:/B:/C: 或出现多个 → 直接 raise ValueError 使整个汇总脚本崩溃（无逐条跳过、无默认值、无解析重试）。API 层失败另有一套：utils_constants.py L384-391（快照缺失，按规则从 tree_sha 2ae17a3965d933232e9cd50302aa0f176249c83b 拉取到 codes/leaderboard/_fetched/utils_constants.py）把失败请求写成哨兵行，README L107-118 说明用 --fix_mode 重跑修复：
     ```python
     preds = [
         {
             "output": prediction['choices'][0]['message']['content'],
             "cost": calculate_openai_api_cost(prediction['usage'], self.config["model_name"]),
             "finish_reason": prediction['choices'][0]['finish_reason']
         } if prediction is not None else {"output": "Failed!", "cost": 0.0, "finish_reason": "fail"}
         for prediction in predictions
     ]
     ```
     注意 critique_eval.py 若读到 "Failed!" 行同样会 raise（"Failed!" 首行无标签）。
  4) 原始回复落盘：utils_constants.py L386 取 `prediction['choices'][0]['message']['content']` 原文，经 batched_generate_with_write（L242 `safe_write_jsonl(outputs, output_file_name, mode='a')`）写进 `data/outputs/{model}-Eval_{critic}_vs_chatgpt.jsonl`，README L100-105 给出示例行（`{"output": "A: Feedback 1 is significantly better. ...", "cost": 0.03564, ...}`）。
  5) 提示词输出格式约束（_fetched/utils_constants.py L79-82，critique_eval_prompt 结尾）：
     ```
     Please choose from the following options, and give out your reason in the next line.
     A: Feedback 1 is significantly better.
     B: Feedback 2 is significantly better.
     C: Neither is significantly better.
     ```
notes: >-
  分类取舍：判定读取被显式限定在回复第一行（critique_eval.py L50 `output.split("\n")[0]`），故按分类学记 prefix_regex（第一行），而非整段子串；首行内用的是普通 `in` 子串判断而非正则。"reason in the next line" 只是提示软约束，若 judge 把理由写在首行（"A: Feedback 1 is significantly better because ..."）解析不受影响（仍含 "A:"），但若先输出 "Feedback 1 is significantly better\nA: ..." 则首行无标签直接崩。同一首行同时含 "A:" 与 "B:"（如理由里引述选项）也 raise。设计上无静默默认、有完整原文落盘，是较诚实的失败方式（崩溃可见），但一条坏行会终止整个 winrate 汇总。utils_constants.py（含 prompt 与 OpenAIChat 封装）不在快照 manifest 中，已按规则从同 tree_sha 拉取核对行号。

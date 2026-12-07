repo: baaivision/JudgeLM
stratum: S1
paper_or_purpose: JudgeLM（ICLR 2025 Spotlight）——开源 judge 模型 7B/13B/33B 及其评测 harness（MT-Bench 风格，judge 输出两个 1–10 分）
judge_model_default: JudgeLM-33B-v1.0（本地模型，vLLM/FastChat serving）
extraction_class: prefix（取第一行，按空格拆两个分数）
failure_behavior: default:[-1,-1]（且 [-1,-1] 随后在 win_list 里按**平局**计入指标）
logs_raw: yes（judgement 原文与 scores 一起写 answer/judgement 文件）
extraction_tests: no
evidence: |
  1) 调用链：`judgelm/llm_judge/gen_model_judgement_single.py` → 每题生成 judge 回复 → `common.parse_score`（同目录 `eval_model_judgement.py` 做胜/平/负聚合）。
  2) 提取（repos/baaivision_JudgeLM/judgelm/llm_judge/common.py L10-26）：
     ```python
     def parse_score(review):
         try:
             score_pair = review.split('\n')[0]
             score_pair = score_pair.replace(',', ' ')
             sp = score_pair.split(' ')
             if len(sp) == 2:
                 return [float(sp[0]), float(sp[1])]
             else:
                 raise Exception()
         except Exception as e:
             # print(f'{e}\nContent: {review}\n'
             #              'You must manually fix the score pair.')
             return [-1, -1]
     ```
  3) 失败默认：`[-1, -1]`；后续（L28-39）：
     ```python
     def translate_score_to_win_list(score_list, T=0.0):
         ...
         if score_list[i][0] - score_list[i][1] > T:
             win_list.append(1)
         elif score_list[i][1] - score_list[i][0] > T:
             win_list.append(-1)
         else:
             win_list.append(0)
     ```
     [-1,-1] 相减为 0 → **记为平局**，即解析失败静默地变成 tie 计入胜率。
  4) 原始回复：judgement 文本与解析分数一起落盘（fastchat 风格 answer 文件）。
  5) 提示词要求 judge 按行输出两个分数（MT-Bench 同款）。
notes: >-
  注释里留着被注释掉的 raise 和 "You must manually fix the score pair"：作者知道失败会来，选择了静默默认。
  这是"默认值直接改变指标语义"的典型（tie 而非丢弃）。JudgeBench 仓库里的 JudgeLM 解析器与此同源。

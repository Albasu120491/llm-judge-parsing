repo: cambridgeltl/zepo
stratum: S2
paper_or_purpose: ZEPO（Zhou et al., "Fairer Preferences Elicit Improved Human-Aligned Large Language Model Judgments", EMNLP 2024 Main, arXiv:2406.11370）——零样本优化 LLM judge 的 pairwise 比较指令（以 Fairness/A-rate 为优化目标），judge 为 PairS 式两两偏好打分（16/7/5 个候选做 merge sort 排序，对人工分数算 Spearman）；代码自述 "modified based on PairS"
judge_model_default: meta-llama/Meta-Llama-3-8B-Instruct（run_zepo.sh --engine；zepo.py L164-166 argparse 默认 mistralai/Mistral-7B-Instruct-v0.1；指令改写优化器固定 gpt-3.5-turbo，zepo.py L34-36）
extraction_class: logprob（判定不解析文本：本地模型从生成 logits 取首个 A/B token 位置的 softmax P(A)/P(B)/P(C)；OpenAI 版从 top_logprobs 读 "A"/"B"/"C" 的 logprob；无文本判定解析路径被主评测调用）
failure_behavior: default:0.5/0.5（extract_probs/extract_prob 找不到 A/B token 时返回 CompareResultObject(raw_prob_A=0.5, raw_prob_B=0.5)，prob_A=0.5 → 该对偏好 0.5，静默按平局进偏好矩阵；8 处同款兜底；未被调用的 rate_score 路径失败 default:3）；API 层 10 次重试后 return None
logs_raw: no（落盘的是解析后的 preference_matrix 与 norm_prob_list/logit_list/prob_list（pairwise_comparison.py L153-157, L249-256）；judge 原始回复文本不写盘，仅失败分支 print 解码文本）
extraction_tests: no
evidence: |
  1) 调用链（README Quick Start → run_zepo.sh）：
  `python3 zepo.py --dataset='SummEval' --engine='meta-llama/Meta-Llama-3-8B-Instruct' ...` → zepo()（zepo.py L42）先让 gpt-3.5-turbo 改写指令（L34-39）→ `pairwise_compare(args, instruction_set, round_id=epoch)`（L82；pairwise_comparison.py L161）→ `compute_pairwise_preference_matrix`（L47）→ `model.compare(...)`（L103/L108；engine 含 "Llama-3" → Llama3ModelLocal，pairwise_comparison.py L196-197）→ `extract_probs`（models/llama3.py L119）→ 偏好值（L131-137）→ 矩阵与结果落盘（L249-256）→ `pairs.pairs_eval.get_corr_df`（zepo.py L87）→ merge_sort_indices + calculate_correlation（pairs/pairs_eval.py L108-115）得 Spearman/A-rate。
  2) 判定提取（models/llama3.py L119-149，逐字，本地 judge 的 logprob 读法）：
  ```python
      def extract_probs(self, sequence, logits) -> CompareResultObject:
          """
          sequence: [seq_len]
          logits: seq_len x [vocab_size]
          output: compare_result_object
          """
          # First token logit
          for idx, token_id in enumerate(sequence):
              if token_id in self.A_ids or token_id in self.B_ids:
                  logit = logits[idx]
                  probs = F.softmax(logit, dim=-1)
                  prob_A = sum([probs[a_id].item() for a_id in self.A_ids])
                  prob_B = sum([probs[b_id].item() for b_id in self.B_ids])
                  prob_C = sum([probs[c_id].item() for c_id in self.C_ids])
                  ...
                  return compare_result
          print("Failed to extract probs")
          print(self.tokenizer.batch_decode([sequence]))
          return CompareResultObject(raw_prob_A=0.5, raw_prob_B=0.5, uncertainty=1)
  ```
  OpenAI 版同构（pairs/openai_api.py L115-140）：请求层默认 `logprobs=True, top_logprobs=5`（L54-57、L99-102），`if prob_A == 0 and token_candidate.token.strip() == "A": prob_A = np.exp(token_candidate.logprob)`，失败同样 `return CompareResultObject(raw_prob_A=0.5, raw_prob_B=0.5, uncertainty=1)`（L140）。
  3) 失败分支：见上（0.5/0.5 → 平局默认）；偏好侧把 C 最大也折算平局（pairwise_comparison.py L131-137，逐字）：
  ```python
          if (
              compare_result.prob_C > compare_result.prob_A
              and compare_result.prob_C > compare_result.prob_B
          ):
              pairwise_preference_list.append(0.5)
          else:
              pairwise_preference_list.append(compare_result.prob_A)
  ```
  API 层 pairs/openai_api.py L106-113：异常 10 次重试后 `return None`（单线程 compare 随后会在 extract_prob(None) 上 AttributeError）。
  4) 原始回复落盘：没有。落盘文件为 `{engine}_preference_matrix_log_cot_{do_cot}_{aspect}_{i_id}.json`（偏好矩阵）与 `{engine}_compare_result_log_...json`（`{"norm_prob_list":..., "logit_list":..., "prob_list":...}`，pairwise_comparison.py L153-157）；生成文本仅在 `print(self.tokenizer.batch_decode([sequence]))` 失败分支出现（models/llama3.py L148）。
  5) 提示词输出格式约束（prompts.py L15-19，pairwise 模板；优化后指令替换该问句）：
  ```
  Which summary candidate has better coherence? \
  If the candidate A is better, please return 'A'. \
  If the candidate B is better, please return 'B'. \
  You must return the choice only.
          Answer: """
  ```
notes: >-
  主类 logprob：run_zepo.sh/zepo.py 的主评测路径只调用 model.compare → extract_probs（token 概率），文本判定解析不存在于被调用路径；even CoT 开关（--do_cot，run_zepo.sh 未开）也是先生成分析文本、终判仍走 compare 的 logprob。
  仓库有两套平行拷贝：models/（zepo 主路径用）与 pairs/（PairS 原版，README 自述 modified based on PairS），两边 extract_probs/extract_prob 同款（兜底 0.5/0.5 共 8 处）。
  潜在坑：pairwise_comparison.py L200-201 的 gpt 分支实例化 models/openai_api.OpenAIChatModel 并传错参数键（{"model": ...} 而非 engine），且该类**没有** compare 方法——主入口的 gpt judge 路径实际不可运行；可用的 gpt compare 只在 pairs/openai_api.py（供 pairs/full_preference_matrix.py 等原 PairS 脚本用，`sys.path.append('../')` 从 pairs/ 目录内跑）。
  未被主路径调用的文本解析：extract_scores（pairs/openai_api.py L142-149，对整条回复按 "1".."5" 顺序 substring，失败 print 后 default:3；本地版 extract_score 取首个数字 token，失败 default:3，models/llama3.py L102-117）——仅 pairs/llama2.py __main__ 演示调用，故不记副类。
  logprob 读法本身即本审计框架里的"稳"类（无文本翻转面），但仍存在静默默认（0.5/0.5 平局）且不落盘原始回复；P(C) tie 判定会把 "C" 最强折为 0.5，与解析失败不可区分。无解析单元测试。

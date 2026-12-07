repo: EleutherAI/lm-evaluation-harness
stratum: S1
paper_or_purpose: lm-evaluation-harness——最广泛使用的开源评测框架；树内 LLM-as-judge 任务（如 PISA llm_judged 系列）与主体 logprob 任务并存
judge_model_default: MODEL_VERSION（utils.py 内常量，OpenAI gpt 系列；temperature=0, max_tokens=1）
extraction_class: prefix_exact（整条回复 strip 后与 "1" 精确比较；主体任务为 logprob 类，不解析文本）
failure_behavior: default:0（非 "1" 即判错——解析失败与"判否"无法区分）
logs_raw: no（judge 回复不落盘）
extraction_tests: no
evidence: |
  1) 调用链：task yaml `pisa_en_llm_judged.yaml` → `process_results: !function utils.pisa_process_results_llm_judged`（L1-5）→ `judge_mcq(results[0], ...)`（utils.py L101）→ OpenAI 调用 → 比较首字符。
  2) 提取（repos/EleutherAI_lm-evaluation-harness/lm_eval/tasks/pisa/utils.py L343-344）：
     ```python
     raw = resp.choices[0].message.content.strip()
     return 1 if raw == "1" else 0
     ```
  3) 提示词约束（utils.py L291-301）："Output only 1 or 0."（配合 `max_tokens=1`，L319-328）。
  4) 失败默认：`else 0`——无异常、无重试、无区分"模型判 0"与"输出格式错误"（例如回复 "Yes"/"1." 都计 0）。
  5) 原始 judge 回复：不写盘（process_results 直接返回 acc）。
  6) 框架主体（multiple_choice/generate_until→filter）为 logprob/regex 过滤类，不在此审计范围（此处记 LLM-judge 任务路径）。
notes: >-
  `max_tokens=1` 是硬截断式"防推理"手段（与 R-Judge 同思路）：把格式问题压到最低，但代价是 judge 无法解释，且任何
  非 "1" 的输出（含空串、空格、报错占位）都记为"判错"。属于"约束越强、默认越静默"的代表性案例。

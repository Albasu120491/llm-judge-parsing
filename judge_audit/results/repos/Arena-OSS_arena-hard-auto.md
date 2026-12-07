repo: Arena-OSS/arena-hard-auto
stratum: S1
paper_or_purpose: Arena-Hard-Auto benchmark (arena自动化评测), pairwise judging of model answers by a strong API judge
judge_model_default: gpt-4.1 (config/arena-hard-v2.0.yaml; o3-mini / gemini-2.0-flash in some categories)
extraction_class: whole_regex
failure_behavior: skip（score=None 的判定在 show_result 里单独计数 "Number of null judgments"，不进入胜率）
logs_raw: yes
extraction_tests: no
evidence: |
  1) 调用链：`python gen_judgment.py --setting-file config/arena-hard-v2.0.yaml`（gen_judgment.py L121-122）→ `judgment()` → `pairwise_judgment()` → `api_completion_func(**kwargs)` → `get_score(output['answer'], configs["regex_patterns"])`（gen_judgment.py L70）。结果 jsonl 里保存 `"score": score, "judgment": output`（L72-76）。
  2) 提取函数（repos/Arena-OSS_arena-hard-auto/gen_judgment.py L21-31）：
     ```python
     def get_score(judgment, patterns):
         import re
         for pattern in patterns:
             pattern = re.compile(pattern)

             matches = pattern.findall(judgment.upper())
             matches = [m for m in matches if m != ""]

             if len(set(matches)) > 0:
                 return matches[-1].strip("\n")
         return None
     ```
  3) 失败分支：`get_score` 返回 None（上面的 `return None`）；show_result.py L34 打印 `Number of null judgments found: ...` 后把空判定剔除。没有默认值、没有重试。
  4) 原始回复落盘：gen_judgment.py L72-76 `"judgment": output`（连同 prompt 一起写进 model_judgment/<judge>/<model>.jsonl）。
  5) 提示词格式约束（utils/judge_utils.py OG_ARENA_HARD_PROMPT 结尾）：
     ```
     ... you must output only one of the following choices as your final verdict with a label:
     1. Assistant A is significantly better: [[A>>B]]
     ...
     5. Assistant B is significantly better: [[B>>A]]
     Example output: "My final verdict is tie: [[A=B]]".
     ```
     正则（config/arena-hard-v2.0.yaml）：
     ```yaml
     regex_patterns:
       - \[\[([AB<>=]+)\]\]
       - \[([AB<>=]+)\]
     ```
notes: >-
  设计上属于同类里较稳的一档：判定标签是显著的 [[A=B]] 双括号记号，取的是**最后一个**匹配（findall 后 matches[-1]），失败只是丢
  弃并计数，且原始回复全部落盘。残余风险：第二个备用模式 `\[([AB<>=]+)\]` 会匹配单括号 [A]（例如推理里出现 [A] 且最后没写标签时，
  取的是整个回复的最后一个 [A..]，仍可能拿到推理中段的方括号）；另外 `judgment.upper()` 之后匹配不区分大小写。

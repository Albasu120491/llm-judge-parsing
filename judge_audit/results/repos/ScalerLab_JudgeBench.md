repo: ScalerLab/JudgeBench
stratum: S1
paper_or_purpose: JudgeBench——评测 12 个 LLM judge 在真实任务上的判断力；仓库为每个被测 judge 重新实现了各自的解析器
judge_model_default: 被测的各 judge（gpt-4o、prometheus-2、auto-j、PandaLM、JudgeLM、SkyworkCritic…）
extraction_class: multiple（每个 judge 类一条路径，见 parsers.csv；主类按最常见 API judge 记 whole_substring）
failure_behavior: mixed：Vanilla=raise；PandaLM=default:0(平局)；JudgeLM=default:[-1,-1]；AutoJ/Prometheus2=None(丢弃)；SkyworkCritic=None
logs_raw: yes（judgment.response 连同 prompt 落盘）
extraction_tests: no
evidence: |
  调用链：`python run_judge.py` → `judges.get_judge_from_judge_name_and_model(...)`（run_judge.py L17）→ 每个 Judge 类自己的 `get_judgment`（每个 pair 正反两问，L28/L36）。
  逐类解析（repos/ScalerLab_JudgeBench/utils/judges.py）：
  - Vanilla（L80-85，整串精确匹配，失败 raise）：
    ```python
    def extract_pairwise_result(self, raw_output):
        if raw_output == "Output (a)":
            return "A>B"
        elif raw_output == "Output (b)":
            return "B>A"
        raise Exception("Cannot parse output:", raw_output)
    ```
  - PandaLM（L153-160，看第一行，**失败默认 0=平局**）：
    ```python
    def parse_pandalm_response(self, text):
        sp = text.strip().split("\n")
        if sp[0] in ["1", "2"]:
            return int(sp[0])
        elif sp[0].lower() == "tie":
            return 0
        else:
            return 0
    ```
  - JudgeLM（L248-258，第一行拆分，**异常默认 [-1,-1]**）：
    ```python
    def parse_score(self, review):
        try:
            score_pair = review.split('\n')[0]
            ...
        except Exception:
            return [-1, -1]
    ```
  - AutoJ（L305-317，找最后一个 "final decision is " 前缀）：`pos = raw_output.rfind('final decision is ')` → `pred_rest.startswith('response 1'/'response 2'/'tie')`；找不到 → None。
  - Prometheus2（L349-371，whole-regex \[RESULT\] A|B）：`match = re.search(explicit_pattern, output, ...)`；无匹配 → `(None, None)`。
  - SkyworkCritic（L436-441，**整串子串匹配**，与我们 harness 同型的 bug）：
    ```python
    if "A" in output:
        decision = "A>B"
    elif "B" in output:
        decision = "B>A"
    else:
        decision = None
    ```
  原始回复落盘：各类的 `{"judgment": {..., "response": output}, "decision": ...}`（如 L443-449）。
notes: >-
  这个仓库是"判定提取方式"的博物馆：同一条评测流水线里并存 整串精确匹配(raise)、第一行(默认平局)、
  第一行拆分(默认-1)、rfind 前缀、whole-regex、整串子串 六种读法，其中 SkyworkCritic 的 `"A" in output` 与
  emergentRISK v1 的 bug 完全同型（"A" 出现在推理里任何地方即判 A 胜）。repo 级主类记 multiple；
  逐解析器明细进 results/parsers.csv。

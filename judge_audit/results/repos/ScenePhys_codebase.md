repo: ScenePhys/codebase
stratum: S2
paper_or_purpose: ScenePhys——物理仿真视频理解基准（382 个 PhET 仿真视频、1146 问答）；除 keypoint/checklist-F1 等确定性指标外，用 gpt-4o-mini 做 LLM-as-a-judge 对 conceptual / error-detection 回答打 1-5 分（论文页 README 未给出处，"citation details to be added"）
judge_model_default: gpt-4o-mini（rerun_standard_judge.py L20 `JUDGE_MODEL = "gpt-4o-mini"`；robust_evaluation.py L252 同；经 AvalAI OpenAI 兼容端点，无 response_format）
extraction_class: first_json（rerun_standard_judge.py：对整条回复直接 json.loads）+ whole_regex（robust_evaluation.py：整条回复 re.search "Score: (\d+)" 等，被 README 快速开始命令 batch_runner.py 内联调用）
failure_behavior: mixed——rerun_standard_judge：json.loads 失败=default:1.0（判为最低分）+flags=["parse_error"]（无重试）；robust_evaluation：regex 不中=default:3.0/0.5，外层异常=default:1.5（API 连接错有最多 5 次重试，解析错不重试）
logs_raw: partial（rerun_standard_judge 仅在解析失败分支把原始串存进 "raw": out，成功时存的是已解析 dict；robust_evaluation 只存 reasoning 文本，不存原文）
extraction_tests: no
evidence: |
  调用链（README "Run Evaluation" + repo structure）：
  1) `python src/batch_runner.py --dataset_path data/metadata --video_path data/videos ...`（快照缺此文件，
  从 raw.githubusercontent.com/ScenePhys/codebase/main 补取=/tmp/scenephys_fetch/batch_runner_main.py）→
  process_row L163-172 `evaluator = RobustPhysicsEvaluator(); eval_result = evaluator.evaluate_response(...)` →
  robust_evaluation.py `_llm_judge_evaluation` L176-317（L251-257 OpenAI chat 调用，temperature=0.3、max_tokens=150）→
  L284-293 正则解析。
  2) `python src/rerun_standard_judge.py --results batch_results.json --out batch_result_new.json`（仓库 results/
  里的最终文件 batch_result_new.json 即其产物；README "Subjective Metrics (LLM-as-a-Judge)" 描述的
  dual 评测只在此实现）→ process_item L206-215 `judge = dual_judge(question, answer, question_type)` →
  call_json_judge L115-133（L117-122 OpenAI 调用，temperature=0、max_tokens=200，system="Output only JSON"）→
  L124 json.loads。

  判定提取 1（src/rerun_standard_judge.py L123-133，逐字）：
  ```python
      try:
          js = json.loads(out)
          score = int(js.get("score", 3))
          score = max(1, min(5, score))
          reason = js.get("reason", "")
          flags = js.get("flags", [])
          if not isinstance(flags, list):
              flags = ["invalid_flags_format"]
          return {"score": float(score), "reason": reason, "flags": flags, "raw": js}
      except Exception:
          return {"score": 1.0, "reason": "Non-JSON judge output.", "flags": ["parse_error"], "raw": out}
  ```
  解析失败分支即末行：非 JSON 回复被静默计为 1.0 分（量表最低档），只留 parse_error flag 与原文。

  判定提取 2（src/robust_evaluation.py L284-293，逐字）：
  ```python
              judge_response = response_llm.choices[0].message.content

              # Parse the response
              score_match = re.search(r'Score:\s*(\d+)', judge_response)
              confidence_match = re.search(r'Confidence:\s*([0-9.]+)', judge_response)
              reasoning_match = re.search(r'Reasoning:\s*(.+)', judge_response)

              score = float(score_match.group(1)) if score_match else 3.0
              confidence = float(confidence_match.group(1)) if confidence_match else 0.5
              reasoning = reasoning_match.group(1) if reasoning_match else "No reasoning provided"
  ```
  失败分支（robust_evaluation.py L314-317，外层 except；L296-307 还会把解析出的分数乘 0.6-0.95"调更严"）：
  ```python
          except Exception as e:
              print(f"LLM judge evaluation failed after all reconnection attempts: {e}")
              # Give low scores for failed evaluations to maintain critical stance
              return 1.5, 0.2, f"Evaluation failed after reconnection attempts: {str(e)}"
  ```

  原始回复落盘：rerun_standard_judge.py 双 judge 结果（judge1/judge2 dict）随 metrics_standard 存进
  batch_result_new.json，但如上所述 "raw" 在成功路径是 json.loads 后的 dict、失败路径才是原文；
  robust_evaluation.py 的 save_results（L475-487）只存 dataclass 字段（llm_judge_reasoning 为解析切片），无原文。

  提示词输出格式约束（rerun_standard_judge.py L103-108）：
  ```
  Return STRICT JSON ONLY (no prose) with fields:
  {{
    "score": <int 1-5>,
    "reason": "<one-sentence justification>",
    "flags": ["units_issue" | "law_missing" | "direction_error" | "no_visual_grounding" | "other"...]
  }}
  ```
  （robust_evaluation.py L197：`Format: Score: X, Confidence: Y, Reasoning: Z`）
notes: >-
  快照 4 个非空文件（README/config.py/src 两个），batch_runner.py 与 working_video_analysis.py 缺失：
  manifest tree_sha a334d24… 在 raw 上 404（tree sha 非 commit sha），从 main 分支补取 batch_runner.py
  （17665 bytes）确认主路径调用 robust_evaluation。两条 judge 路径取舍：README 快速开始命令是
  batch_runner.py（内联 robust_evaluation 正则 judge），但 (a) 仓库结构节把 rerun_standard_judge.py 标注为
  "LLM-as-a-judge"，(b) README "Subjective Metrics" 描述的 Dual Evaluation/Structured JSON 只在
  rerun_standard_judge.py 实现，(c) 仓库自带的最终结果文件 batch_result_new.json 是它的默认输出——
  故主类记 first_json（最终 judge 指标），副类记 whole_regex（快速开始命令实际调用的）。注意两处都把
  解析失败当分数处理：rerun 版判 1.0、robust 版判 3.0/1.5，同一仓库两种静默默认。robust 版另有
  解析后的"critical adjustment"（L296-307）直接改写 judge 分数（≥4 乘 0.6 等），属审计范围外的额外
  分数操纵，记此备考。两文件均硬编码 AvalAI API key（rerun L11 / robust L13，形如 aa-…，疑似真实密钥，
  未在引用中复制）。

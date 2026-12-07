repo: MM-OPERA-Bench/MM-OPERA
stratum: S2
paper_or_purpose: MM-OPERA（NeurIPS 2025 DB Track，arXiv/OpenReview 6BpKATZQd8）——LVLM 开放式联想推理基准；LLM-as-judge 两条打分路径（regular 0-4 分 + reasoning 逐步过程分）
judge_model_default: gpt-4o-2024-08-06（model_config.yaml 里 "GPT-4o-judge"，四个 judge 的 default_judge_model_name 都是它）
extraction_class: first_json（四个 judge 脚本同型：剥 ```json 围栏后 json.loads 整条回复；无 response_format）
failure_behavior: mixed：RIA 两路径=skip（JSONDecodeError 只 logger.error 后 continue，条目不写入结果、可断点重跑）；ICA_regular=default:"Error"（逐条写 {"score_judge": "Error"}，stat 里再 skip）；RIA_regular 的 stat 中解析失败条目仍留在分母（等效按 0 分计）；RIA_reasoning 的 stat 把分母替换成 valid_items
logs_raw: partial——解析失败时原始回复随 logger.error 写进 logs/*.log（FileHandler 落盘）；成功回复只以解析后的 JSON 存 results/*.json，原文不落盘；ICA_reasoning 的错误记录存 raw_response_preview[:200]
extraction_tests: no
evidence: |
  调用链（README Usage）：`python -m evaluation.RIA.RIA_regular_judge --test_model_name X --judge_model_name Y`（ICA 同型四脚本）→ `judge_model_results_main`（RIA_regular_judge.py L150）→ 批量拼 prompt（judge_group_size=1）→ L287 `requests.post(judge_api_url, ...)` → L293-295 取 `choices[0].message.content` → L301-331 解析；之后 `python -m evaluation.RIA.RIA_stat` 消费 results/*.json 算指标。judge 模型与提示词全部来自 evaluation/model_config.yaml。

  主判定提取（evaluation/RIA/RIA_regular_judge.py L301-320，整条回复剥围栏后直接 json.loads，再按题目序号键取分）：
  ```python
              # Parse the JSON response
              try:
                  if response_text.startswith("```json"):
                      response_text = response_text[7:]
                  if response_text.endswith("```"):
                      response_text = response_text[:-3]
                  parsed_response = json.loads(response_text.strip())

                  # Map the responses back to the original items
                  for idx, item_id in enumerate(item_id_mapping, 1):
                      idx_str = str(idx)
                      if idx_str in parsed_response:
                          judge_results[item_id] = parsed_response[idx_str]
                      else:
                          logger.warning(
                              f"No judge result for item {item_id} in response."
                          )
  ```
  （reasoning 路径同型：RIA_reasoning_judge.py L255-261 `if judge_response_content.startswith("```json"): ... judge_response_content = judge_response_content[:-3]` + `parsed_judgements = json.loads(judge_response_content.strip())`；ICA_regular_judge.py L533-548 的围栏剥离稍复杂——按行 split 再 rsplit("```")——仍是 json.loads 整条。）

  失败分支（RIA_regular_judge.py L327-331，skip 且原始回复进日志）：
  ```python
              except json.JSONDecodeError as e:
                  logger.error(
                      f"Failed to parse judge response as JSON: {e}\nResponse: {response_text}"
                  )
                  continue
  ```
  （RIA_reasoning_judge.py L300-304 同型：`logger.error(f"Failed to parse JSON from judge model for batch {current_batch_ids}: {json_e}")` + `logger.error(f"Raw judge response: {judge_response_content}")`；结构校验失败 L284-291 只 logger.error、不写结果——注释掉的代码原本会写 raw_judgement。）

  失败分支（ICA_regular_judge.py L557-568，default 标记 "Error"）：
  ```python
              except json.JSONDecodeError as jde:
                  tqdm.write(
                      f"Error: JSON decoding error for batch {batch_idx + 1}: {jde}. Raw text was: '{judge_response_text[:500]}...'"
                  )
                  for item_id_map, judge_id_map in batch_mapping:
                      if item_id_map in judge_results and judge_id_map < len(
                          judge_results[item_id_map]
                      ):
                          judge_results[item_id_map][judge_id_map] = {
                              "score_judge": "Error",
                              "score_reason": f"Judge response decode failed: {jde}",
                          }
                  continue
  ```

  分数消费（RIA_stat.py L106-124：int() 失败 skip；注意 L62 `"test_num": len(judge_results)` 在循环前定死，skip 的条目不剔除分母，等效按 0 分计入 score_rate = total_score/(4*test_num)，L313）：
  ```python
              if not isinstance(result, dict) or "score_judge" not in result:
                  print(
                      f"Warning: Project {item_id} missing score_judge field or incorrect format, skipping"
                  )
                  continue

              # Convert the score to an integer, handle possible format errors
              try:
                  score = int(result["score_judge"])
                  if not (0 <= score <= 4):
                      print(
                          f"Warning: Project {item_id} score {score} out of range (0-4), skipping"
                      )
                      continue
              except (ValueError, TypeError):
                  print(
                      f"Warning: Project {item_id} score format is incorrect: {result['score_judge']}, skipping"
                  )
                  continue
  ```
  （ICA_stat.py L260-270 用 `score_str.isdigit()` 严格过滤，"Error" 与 "4.0" 都进不了指标，但 test_num 只在成功时自增 L273；RIA_stat.py L575 reasoning 路径 `stats["test_num"] = valid_items  # Update to the actual number of valid tests`。）

  原始回复落盘：解析失败时经 setup_logger 的 FileHandler 进 logs/*.log（evaluation/utils.py L31 `fh = logging.FileHandler(log_file, encoding="utf-8")`）；成功判定以解析后 JSON 存 `results/{model}_RIA_regular_scoring.json`（RIA_regular_judge.py L322 `save_json(judge_results, judge_scores_output_file)`）。

  提示词输出格式约束（evaluation/model_config.yaml L69-73，regular judge；L144-145，reasoning judge）：
  ```
    Provide your response in JSON format where each key is the question number and the value is your answer:
    {
                "1": {"score_judge": "",\n"score_reason": ""},
                "2": {"score_judge": "",\n"score_reason": ""}
    }
  ```
  ```
    Provide your response in JSON format where each key is the problem-answer pair number and the value is your evaluation:
    {"1": {...},"2": {...}}
  ```
notes: >-
  四个 judge 脚本（RIA/ICA × regular/reasoning）是同一模板的平行复制，解析写法一致（first_json），故主类无歧义；
  副类不另记。失败行为按脚本略有分叉，记 mixed。值得注意的两点：1) RIA_regular 的 stat 把 test_num 定死为
  len(judge_results)，score_judge 缺失/非整数的条目被 skip 却留在分母里，静默压低 score_rate（等效按 0 分计）；
  2) ICA_regular 在解析失败时把 score_judge 写成字符串 "Error" 而非丢弃，下游 isdigit() 过滤才避免崩溃——
  "Error" 若被当成文本匹配会误伤。围栏剥离只处理 ```json 前缀/``` 后缀（RIA）或首行围栏（ICA），judge 在
  JSON 前后加解释文字时 json.loads(整条) 直接失败。README 声称 judge 换模型只需改 model_config.yaml，
  judge_model_name 可从命令行覆盖（L389-395 的 argparse 参数）。

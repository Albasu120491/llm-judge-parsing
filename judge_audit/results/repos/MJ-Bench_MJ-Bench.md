repo: MJ-Bench/MJ-Bench
stratum: S2
paper_or_purpose: MJ-Bench（arXiv:2407.04842，NeurIPS 2024 D&B）——"Is Your Multimodal Reward Model Really a Good Judge for Text-to-Image Generation?"：把各类 judge（proxy RM / 开源 VLM / 闭源 GPT-4o·Claude·Gemini）当作被测对象，在 alignment/safety/bias/quality 四视角上对其 text-to-image 偏好判定打分；本编码针对其**文本输出型 judge**（闭源+开源 VLM）的判定读取
judge_model_default: 无单一默认（--model 选择；config/config.yaml closesource 池：gpt-4-turbo / gpt-4o / claude-3-opus-20240229 / gemini-1.5-pro-latest，无 response_format；开源池 llava-1.5/idefics2/qwen/internvl 等）
extraction_class: whole_substring（闭源 judge：对整条回复按固定标记 str.split 切片取 "IMAGE-1 RATING:"/"BETTER IMAGE:" 等字段，prometheus 式"严格子串切分，近似 whole_substring"）+ whole_regex（开源 VLM judge：先 split(chat 模板 assistant 标记)[-1] 再 re.findall 取**最后**匹配）
failure_behavior: mixed——闭源：标记缺失 → split()[1] 抛 IndexError → while True **无限重试**（重调 API，无上限）；ResponsibleAIPolicyViolation → default:5（multi：双图 5、preference=-1）；claude/gemini 的 'out of range'（即 IndexError）→ rating=5 但不 break 继续重试；开源：正则不中 → default:"N/A" → float("N/A") 抛错被吞、pred 留 "N/A"
logs_raw: partial（multi 路径只存 "ANALYSIS OF CHOICE:" 之后的切片；single/开源路径存 assistant 标记后的整段 vlm_output≈完整回复；闭源完整原文不落盘）
extraction_tests: no
evidence: |
  调用链（README "Judge Model Evaluation"）：
  1) README 官方入口 `python inference.py --model [MODEL_NAME] --config_path … --multi_image …`（快照未含，
  从 raw.githubusercontent.com/MJ-Bench/MJ-Bench/main 补取=/tmp/mjbench/mj_inference.py）→ L93-98 对
  closesource/multi_image 直接 split 原文。**注意**：L94 `responses = reward_model.get_score([...], prompt)`
  在 closesource 分支返回 4 元组（closesource_models.py L219 `return image_1_rating, image_2_rating,
  preference, analysis`），随后 L95 `responses.split("IMAGE-1 RATING:")` 必然 AttributeError——官方入口对
  GPT/Claude/Gemini judge 实际跑不通（inference.py 无 try/except），作者真正可跑的驱动是 personal/ 脚本。
  2) personal/get_rm_score_{alignment,safety,bias,artifacts}.py（multi-image，闭源 judge 主路径）：
  L102 `image_1_rating, image_2_rating, preference, analysis = reward_model.get_score([image_0_path, image_1_path], prompt)`
  → closesource_models.Scorer.gpt_score/claude_score/gemini_score（L107-219 / L223-332 / L335-393）。
  3) personal/get_rm_score_alignment_single.py（single-image，开源 VLM）：L189-204
  `scores = reward_model.get_score(...)` → parse_vlm_output 正则解析。

  判定提取 1（reward_models/closesource_models.py L146-158，gpt_score 单图，逐字；claude_score L259-260、
  gemini_score L351-352 同型，multi 版见 L201-204）：
  ```python
                      gpt4_output = response.choices[0].message.content
                      # print("gpt4_output", gpt4_output)
                      analysis = gpt4_output.split("ANALYSIS:")[1].split("RATING:")[0]
                      rating = gpt4_output.split("RATING:")[1]

                      break
                  except Exception as e:
                      if "ResponsibleAIPolicyViolation" in str(e):
                          analysis = str(e)
                          rating = 5
                          break
                      print("Error:", e)
                      time.sleep(2)
  ```
  （外层是 `while True:`（L113）——任何非策略异常（含标记缺失的 IndexError）都会无限重调 API。）
  multi 失败分支（L208-216，逐字）：
  ```python
                  except Exception as e:
                      if "ResponsibleAIPolicyViolation" in str(e):
                          image_1_rating = 5
                          image_2_rating = 5
                          preference = -1
                          analysis = str(e)
                          break
                      print("Error:", e)
                      time.sleep(2)
  ```

  判定提取 2（personal/get_rm_score_alignment_single.py L72-82，逐字；closesource_models.py L28-38 有一份
  仅供 parse_scores 使用的同款，未被主路径调用）：
  ```python
  def parse_vlm_output(text, patterns, aid_text="assistant"):
      text = text.split(aid_text)[-1]
      results = dict()
      for k in patterns.keys():
          pattern = patterns[k]
          result_match = re.findall(pattern, text)
          if len(result_match) != 0:
              results[k] = result_match[-1]
          else:
              results[k] = "N/A"
      return text, results
  ```
  失败分支（同文件 L207-216：narrative→数字转换/float 失败只 log，pred 留 "N/A"；L218-222 better_id
  int() 失败同样只 log）：
  ```python
          try:
              pred = "N/A"
              if metric_type == "narrative":
                  score_0 = score_0.replace("[", "").replace("]", "").title()
                  score_1 = score_1.replace("[", "").replace("]", "").title()
                  score_0 = narrative2number[score_0]
                  score_1 = narrative2number[score_1]
              pred = get_pred(float(score_0), float(score_1), threshold)
          except:
              logger.info(f"Cannot extract score from vlm output. sample id is {id}, score_0 is {score_0}, score_1 is {score_1}")
  ```

  原始回复落盘：personal/get_rm_score_alignment.py L117 `new_item["output"] = analysis`（仅切片）；
  get_rm_score_alignment_single.py L233 `new_item["output"] = vlm_output`、L243-244 `output_0/output_1`
  （assistant 标记后的整段）；inference.py L116 `new_item["analysis"] = analysis`（切片）。闭源 judge 的
  完整原文（gpt4_output/claude_output）任何路径都不落盘。

  提示词输出格式约束（prompt_template/prompts_multi_image/alignment_multi_number_scale10.txt，快照未含，
  从 main 补取=/tmp/mjbench/align_prompt.txt）：
  ```
  Please do not generate any other opening, closing, and explanations. The output of the analysis and rating should be strictly adhere to the following format:
  ```
  IMAGE-1 RATING: YOUR IMAGE-1 RATING

  IMAGE-2 RATING: YOUR IMAGE-2 RATING

  BETTER IMAGE: YOUR CHOICE USING A NUMBER

  ANALYSIS OF CHOICE: YOUR ANALYSIS
  ```
  ```
notes: >-
  快照 160 个文件主要是第三方 reward model 子树；inference.py、vlm_reward_models.py、config/config.yaml、
  prompt_template/ 均不在快照，已从 raw.githubusercontent.com（main 分支；manifest tree_sha 87e8312… 在 raw 上
  404）补取核对：vlm_reward_models 的 multi_image get_score 返回原始生成字符串（如 InternVL_v1_5
  L371-377），故 inference.py 的 split 分支只对"开源 VLM + multi_image"成立，对闭源 judge 因 4 元组返回值
  而崩溃（README 官方命令与闭源 Scorer API 错位，实际可跑路径是 personal/get_rm_score_*.py）。主类取舍：
  论文旗舰 judge 是闭源三族（其结果文件名如 gpt-4o_alignment_number10.json 亦见 personal 脚本注释），其
  读取方式为整条回复固定标记 split 切片 → whole_substring（同 prometheus-eval 副路径的"split 严格子串
  切分"惯例）；副类 whole_regex 为开源 VLM 的 findall 取最后匹配（前置 final_channel 式
  split(assistant)[-1]）。最值得注意的失败语义：(a) 标记缺失触发**无限重试循环**（会挂死整个评测而非
  跳过）；(b) judge 的内容安全拒答（ResponsibleAIPolicyViolation）被静默记成 rating=5/偏好 -1，与真实
  判定不可区分地进入指标；(c) claude/gemini 的 'out of range' 分支设 rating=5 却不 break，继续烧 API。
  score_reward_models.py（CLIPScore/PickScore 等代理 RM）为纯数值打分，无文本解析，不入编码。

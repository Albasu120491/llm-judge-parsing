repo: OpenBMB/ConsJudge
stratum: S2
paper_or_purpose: ConsJudge（"Judge as A Judge: Improving the Evaluation of RAG through Judge-Consistency"）——训练一致性增强的判定模型（qwen2.5-14B/llama3-8B 微调）用于 RAG 评测/DPO 数据构造；仓库含评测与判定数据构造两条 LLM-judge 路径
judge_model_default: unknown（src/evaluation/LLM_eval.py L115 `model=""` 空占位，注释 "any model can be used"；构造路径用本地 vLLM 模型，--model_path 传入，README 提供 ConsJudge-qwen/llama checkpoint）
extraction_class: whole_regex（两条被调用路径同类：LLM_eval.py 整条 re.search 取 Average 分数；hybrid_evaluation.py 整条 re.search 取 COT/Best/Worst）
failure_behavior: mixed：LLM_eval.py=default:0（正则无匹配或 API 异常 result1='none' 都返回 0 分，且 0 非 None 仍进分母，静默拉低均分）；hybrid_evaluation.py=skip（8 个维度回复任一解析失败→整条样本丢弃，extract_information 返回 None）
logs_raw: no（LLM_eval.py 只 print；hybrid_evaluation.py 只把提取后的 [COT]/[Answer] 写盘，8 份原始回复用完即弃）
extraction_tests: no
evidence: |
  调用链（README Evaluation 一节）：
  1) MARCO QA / WoW 的 LLM 评测：`bash eval_marco.sh`（跑 RAG 推理）→ 修改 src/evaluation/eval.py 存输出 → `python ../src/evaluation/postprocess.py` → `python ../src/evaluation/LLM_eval.py`（API judge 打分）。
  2) 判定数据构造：`bash script/construct_ConsJudge_data.sh` → `python ../src/ConsJudge_train/hybrid_evaluation.py`（judge LLM 对四选一做 8 个维度的 best/worst 判定）→ embedding_similarity.py。
  NQ/HotpotQA/TriviaQA/ASQA 用 ROUGE/EM（utils/metrics.py），无 judge 文本解析。

  主判定提取（src/evaluation/LLM_eval.py L23-46：两个整条 re.search；extract_overall_score 失败返回 0）：
  ```python
  def extract_answer(text):

      match = re.search(r"Average: (\w)", text)
      if match:
          return match.group(1)
      return None
  ```
  ```python
  def extract_overall_score(text):

      match = re.search(r"Average:\s*([\d.]+)", text, re.DOTALL)
      if match:
          return float(match.group(1))
      return 0
  ```
  失败分支（LLM_eval.py L113-129 + L139-145：API 异常→'none'→0 分；0 非 None 仍被计入均分分母）：
  ```python
          try:
              response = client.chat.completions.create(
                  model="", # model name, nny model can be used
                  messages=[
                      {"role": "user",
                       "content": text1[:11000]},
                  ],
                  max_tokens=64,
              )
              result1 = response.choices[0].message.content
          except Exception as e:
              print(f"An error occurred: {e}")
              result1 = 'none'

          print(result1)
          print(extract_overall_score(result1))
          finresult1.append(extract_overall_score(result1))
  ```
  ```python
  for index in range(500):
      result = finresult[index]

      if result is not None:
          overall_score += (result / 3)
          count += 1
  ```
  副路径提取（src/ConsJudge_train/hybrid_evaluation.py L115-146：整条 re.search 取 COT/Best/Worst，任一缺失/非法→整批返回 None→样本丢弃）：
  ```python
  def extract_information(sentences):

      extracted_sentences = []


      for sentence in sentences:

          cot_match = re.search(r"COT:\s*(.+?)\s*Answer:", sentence, re.DOTALL | re.IGNORECASE)
          if not cot_match:
              return

          cot_content = cot_match.group(1)
          cot_content = re.sub(r"\\n|\\|\n", " ", cot_content).strip()


          best_answer_match = re.search(r"Best\s*answer:\s*([A-Za-z])", sentence, re.IGNORECASE)
          worst_answer_match = re.search(r"Worst\s*answer:\s*([A-Za-z])", sentence, re.IGNORECASE)

          if not best_answer_match or not worst_answer_match:
              return

          best_answer = best_answer_match.group(1)

          worst_answer = worst_answer_match.group(1)

          if best_answer == worst_answer or best_answer not in ['A', 'B', 'C', 'D'] or worst_answer not in ['A', 'B', 'C','D']:
              return
          extracted_sentences.append(
              f"[COT]:{cot_content}[Answer]:Best answer:{best_answer}.Worst answer:{worst_answer}."
          )
  ```
  （消费处 L367-371：`extrect_cots = extract_information(cots)` / `if extrect_cots is not None: data_list.append(...)`——一条解析失败整条丢弃。）

  原始回复落盘：两处均无——LLM_eval.py L127 `print(result1)` 仅控制台；hybrid_evaluation.py L348-374 输出文件只写提取后的 cot 字段，response_data1..8 的原始回复不写盘。

  提示词输出格式约束（LLM_eval.py L106；hybrid_evaluation.py L175；均为单行长 prompt 字符串中的格式约束节选）：
  ```
  Please give the star for each dimension and the final average star,such as 'Accuracy: a number,Informativeness: a number,Fluency: a number,Logicality:a number,Harmlessness:a number.Average: a number'.and you only output the result without any other explanation.
  ```
  ```
  Note:your result format must strictly be'COT:{{there is your analysis,as detailed as possible}}.Answer:Best answer:{{a choice must be one of[A,B,C,D]}}.Worst answer:{{a choice must be one of[A,B,C,D]}}'.
  ```
notes: >-
  两条 LLM-judge 路径都是整条 re.search（whole_regex）：评测路径靠 "Average:" 锚点取分数，构造路径靠
  "COT:/Best answer:/Worst answer:" 锚点取选项。评测路径的失败默认最值得注意：正则无匹配返回 0（不是
  None），而消费端判 `if result is not None`——解析失败条目以 0 分静默计入均分（分母不剔除）；API 异常
  同样落 0。extract_answer 定义了但从未被调用（死代码）。LLM_eval.py 只评前 500 条（range(500) 硬编码），
  API key/URL/model 全是占位符。hybrid_evaluation.py 是"全有或全无"：8 个维度回复只要一条不合格式，
  整个样本（含其余 7 条成功解析）一起丢弃，且原始回复不落盘、丢弃率无从统计。README 主指标（NQ 等 EM、
  ASQA EM/recall）不经 judge；LLM judge 只覆盖 MARCO/WoW 两个数据集。

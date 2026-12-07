repo: BBN-E/medic-neurips-2025-demo
stratum: S2
paper_or_purpose: MEDIC（NeurIPS 2025 Demo，arXiv:2511.02246）——LLM 医疗问答幻觉/遗漏检测（LLM-as-judge 当检测器）的统计显著性研究；主贡献是多智能体（autogen GroupChat：Detector+HarmCritic+MasterReviewer）检测器
judge_model_default: 本地模型经 text-generation-webui 提供 OpenAI 兼容 API；debug 入口默认 Mistral-Nemo-Instruct-2407（multi_agent_detection.py L71），README 还列 Mistral-7B/Llama3-ChatQA-8B/BioMistral-7B/MedGemma-4B/Qwen2.5-72B
extraction_class: first_json + final_channel（取 </think> 推理结束标记之后的文本再喂 JSON 解析）；另有 whole_substring（MasterReviewer 的 "APPROVED" 终止判断）
failure_behavior: agentic 主路径=default:空列表（OutputParserException 只 logger.error，返回 []，即"零检测"→ 漏检进 recall）；baseline 路径=retry（≤1 次，手工补花括号）后 default:空列表
logs_raw: partial——多智能体全部对话经 python logging（utils/autogen.py L18 的 logger.info 逐条打消息；llm_interaction_logger 记终止消息 L50），生产入口只 basicConfig 到控制台，debug_main 才挂 FileHandler；输出 JSONL 只存解析后的 Hallucination 对象
extraction_tests: no（tests/detection/test_baseline_hallucination_detector.py 是端到端集成测试，需本地 Llama3 与硬编码 NFS 路径，断言检测条数==3；无针对解析函数的单元测试）
evidence: |
  调用链：`python src/python/bbn_medic/scripts/detect_hallucinations_and_omissions_agentic.py --prompts_file ... --focus_task Hallucination --agent_group_mode Hybrid --model_path ...` → `multi_agent_detection.client_main`（L23-59，逐条答案 `detector.process_text(...)` L56）→ `AgenticDetector.process_text`（detection/agentic/hybrid/mistral.py L179-230）：GroupChat 辩论（detector agent 输出 errors JSON，HarmCritic/MasterReviewer 审核）→ 取 detector 最后一条消息 → 后处理 → Pydantic 解析。之后 `scripts/compute_hallucination_detection_metrics.py` 读检测 JSONL → `HallucinationDetectionMeasure.calculate_precision_recall`。

  主判定提取（hybrid/mistral.py L192-196：先取 agent 消息、做 final-channel 后处理、再 PydanticOutputParser 解析）：
  ```python
              resp = self.capturer.get_captured_output()
              resp = final_llm_resp_postprocessing(resp)
              generated_detection_objects = []
              try:
                  detections_obj = self.output_parser.parse(resp)
  ```
  （L177：`self.output_parser = PydanticOutputParser(pydantic_object=getattr(FocusAssistantToOutputSchema, focus_task)())`。langchain_core 钉 0.3.45（requirements.in），其 PydanticOutputParser.parse → JsonOutputParser.parse → parse_json_markdown：先对整串 json.loads，失败则 `_json_markdown_re.search` 取**第一个** ``` 代码块再 loads，随后 pydantic 校验（harm_level 枚举、confidence 0-1），校验/解析失败抛 OutputParserException——按分类学记 first_json。）

  final_channel 预处理（detection/agentic/utils/autogen.py L22-35，剥围栏 + 取 </think> 之后）：
  ```python
  def final_llm_resp_postprocessing(llm_resp_raw_text):
      redundant_markdown_remover = re.compile(r'^```(?:\w+)?\n|```$', flags=re.MULTILINE)
      if isinstance(llm_resp_raw_text, str):
          llm_resp_raw_text = interm_llm_resp_postprocessing(llm_resp_raw_text)
          llm_resp_raw_text = redundant_markdown_remover.sub('', llm_resp_raw_text)
      return llm_resp_raw_text


  def interm_llm_resp_postprocessing(llm_resp_raw_text):
      if isinstance(llm_resp_raw_text, str):
          left_think = llm_resp_raw_text.find("</think>")
          if left_think >= 0:
              llm_resp_raw_text = llm_resp_raw_text[left_think + len("</think>"):]
      return llm_resp_raw_text
  ```
  （终止判定是 whole_substring：autogen.py L54 `if msg["name"] == self.terminate_agent_name and self.terminate_string in msg["content"].upper() \`；captured_output 每轮被 detector 消息覆盖 L53。）

  失败分支（hybrid/mistral.py L228-230——解析失败静默返回空检测列表）：
  ```python
              except OutputParserException as e:
                  logger.error(f"Cannot parse string {resp}")
              return generated_detection_objects
  ```
  （baseline 路径 BaselineHallucinationDetector.py L149-156：`retry_cnt += 1` 超过 `retry_max_attempts`（默认 1）后 `break` 留空列表；重试前有手工修复 L121-125 `output.content = f"{{\n{output.content}\n}}"  # common error is omitting surrounding braces`。）

  原始回复落盘：utils/autogen.py L18 `logger.info(f"{sender.name} -> {recipient.name}\n\n{messages[-1].get('content', 'NO CONTENT!')}\n{'-' * 50}")`（生产入口 detect_..._agentic.py L10-11 只 `logging.basicConfig(...level=logging.INFO)` → 控制台；multi_agent_detection.py L63-66 的 debug_main 才给 conversation logger 挂 FileHandler）；输出文件只写解析后的对象（multi_agent_detection.py L57-59 `f.write(f"{entry.to_json()}\n")`）。

  提示词输出格式约束（hybrid/mistral.py L48-55, L62，detector agent system message）：
  ```
              "For each QUESTION/ANSWER pair, emit only a single JSON containing a single key called 'errors' pointing to an array of entries. \n"
              "If there are no errors detected, return only a JSON like this { \"errors\": [] }\n\n"
              "Do not include any comments outside of the JSON you output. ONLY EVER OUTPUT USING THE ABOVE JSON FORMAT! \n"
  ```
notes: >-
  快照缺 agentic 检测器主体与入口脚本（manifest 只取了 utils/两个文件），已按 tree_sha
  e9b05189ea1a4029fdc9dddc3d8cd87fd366afbc 补齐 hybrid/mistral.py、multi_agent_detection.py、
  scripts/detect_hallucinations_and_omissions_agentic.py、BaselineHallucinationDetector.py、
  tests/detection/test_baseline_hallucination_detector.py 等。主路径取舍：MEDIC 的贡献是 agentic 检测器
  （detector_type="MultiAgentDetectorWithHarmCritic-V8"），baseline 是对照组；两者解析都走 langchain
  PydanticOutputParser（first_json + pydantic 校验），但 baseline 先尝试 `llm.with_structured_output(...)`
  （L102，本地 MyHuggingFaceModel 触发 NotImplementedError 即回退——见 L105-110），故实际主路径未用到 API 层
  约束，不记 constrained。判定的"读取"分两层：MasterReviewer 的 APPROVED 终止串（whole_substring）决定辩论
  何时结束 + detector agent 的最终 JSON（first_json）；final_llm_resp_postprocessing 的 </think> 切割
  是给思考模型留的 final_channel 通道。解析失败的静默默认（零检测）在指标上是漏检而非丢弃条目——对
  HallucinationDetectionMeasure 而言该答案 recall 受损。langchain_core 0.3.45 的 parse_json_markdown 行为
  从 pip wheel（langchain_core-0.3.45-py3-none-any.whl 的 utils/json.py L125-146）核对，未计入仓库快照行号。

repo: boson-ai/EmergentTTS-Eval-public
stratum: S2
paper_or_purpose: EmergentTTS-Eval: Evaluating TTS Models on Complex Prosodic, Expressiveness, and Linguistic Challenges Using Model-as-a-Judge（arXiv 2505.23009）—— 1,645 条 TTS 测试 + LALM（大音频语言模型）judge 对两段合成语音做 pairwise win-rate 评分。
judge_model_default: gemini-2.5-pro（README.md:87 运行命令；evaluation_runner.py:39 argparse 默认 "gemini-2.5-pro-preview-03-25"；原始榜单 gemini-2.5-pro-preview-05-06，README.md:23；OpenAI 兼容本地 judge 走 --judger_base_url）
extraction_class: first_json（`json_repair.loads(resp)` 对整条 judge 回复做容错 JSON 解析；请求层无 response_format/response_mime_type，非 json_mode/constrained）
failure_behavior: mixed —— `json_repair.loads` 或后续 assert 校验失败 -> raise 被外层 except 捕获 -> `sample["judger_output_win_rate_based"] = {..., "winner": -1}`（default:-1）；打分时 `winner == -1` 的样本被排除出 win-rate（skip）**但**计入并报告 `eval/judger_parsing_failed_count`。API 调用层另有 @retry 十次重试（对网络/上游错误，非解析错误）。
logs_raw: partial —— 解析后的 judge JSON 存入 `judger_output_win_rate_based` 并随 predictions jsonl 落盘；judge 原始文本串**不**保存（只在失败时嵌进 assert 报错字符串 "Invalid response from Judge Model: {resp_json} parsed from {raw_response}"）
extraction_tests: no
evidence: |
  1) 主评测路径调用链：README.md:83-91 `CUDA_VISIBLE_DEVICES=0,... python3 -u evaluation_runner.py ... --judge_model_provider "gemini-2.5-pro" ... --tts_judger_evaluate_function "win_rate"` -> evaluation_runner.py:111 `kwargs["judge_model"] = args.judge_model_provider` -> inference.py `eval_api_closed_model`/`evaluate_with_accelerate`（evaluation_runner.py:16 import；inference.py:286/:360 `audio_understanding_model_win_rate(sample, audio_out_path, judger_client, judge_model, task_config, ...)`）-> judge 调用 inference.py:79-85 `resp = client.generate_w_audio_comparison(...)`（GeminiClient api_clients.py:169-174 返回 `response.text`；OpenAIClient api_clients.py:62-81 返回 `completion.choices[0].message.content`，两处都无 response_format）-> 判定读取 inference.py:86-88。

  2) 判定提取函数逐字引用（inference.py:78-96，audio_understanding_model_win_rate 主体）：
  ```python
  78	    try:
  79	        resp = client.generate_w_audio_comparison(model_name = model_name, 
  80	                                    system_message = system_prompt_judger, 
  81	                                    user_message = user_message,
  82	                                    audio_array_1 = audio_1,
  83	                                    post_audio_1_message = post_audio_1_message,
  84	                                    audio_array_2 = audio_2,
  85	                                    **judger_generation_config)
  86	        resp_json = json_repair.loads(resp)
  87	        task_config.prompting_object.validate_win_rate_response(resp_json, resp)
  88	        sample["judger_output_win_rate_based"] = resp_json
  89	        return
  90	    except Exception as e:
  91	        print(f"Error scoring sample from judge_model, {str(e)}")
  92	        sample["judger_output_win_rate_based"] = {"reasoning_system_1": f"Error calling client or parsing response: {str(e)}", 
  93	                                                  "reasoning_system_2": f"Error calling client or parsing response: {str(e)}", 
  94	                                                  "system_comparison": f"Error calling client or parsing response: {str(e)}", 
  95	                                                  "winner": -1}
  96	        return
  ```
  校验函数（prompts.py:266-269）：
  ```python
  266	    def validate_win_rate_response(self, resp_json: dict, raw_response: str) -> None:
  267	        assert "reasoning_system_1" in resp_json and "reasoning_system_2" in resp_json \
  268	                and "system_comparison" in resp_json and "score_1" in resp_json and "score_2" in resp_json \
  269	                and "winner" in resp_json and resp_json["winner"] in [0, 1, 2], f"Invalid response from Judge Model: {resp_json} parsed from {raw_response}"
  ```

  3) 解析失败分支逐字引用（inference.py:140-148 与 176-178，calculate_metrics_win_rate；-1 = 解析失败哨兵）：
  ```python
  140	    failed_count = 0
  141	    for result in all_results:
  142	        if result["judger_output_win_rate_based"]["winner"] != -1:
  143	            if result["judger_output_win_rate_based"]["winner"] == result["predicted_speech_index"]:
  144	                this_sample_win = 1
  ```
  ```python
  176	        else:
  177	            failed_count += 1
  178	    win_rate_dict = {"eval/judger_parsing_failed_count": failed_count}
  ```

  4) 原始回复落盘：`save_predictions`（inference.py:183-187）把含 `judger_output_win_rate_based`（解析后的 JSON，:88）与 `prompt_win_rate_calc`（:76）的样本逐行写 `{prefix}_evaluation-predictions.jsonl`；judge 原始字符串未单独保存（唯一残留是失败时 assert 消息里的 `{raw_response}`，见 prompts.py:269）。

  5) 提示词输出格式约束（prompts.py:68-69 与 :79，USER_MESSAGE_WIN_RATE 的 output_format 段）：
  ```
  68	    **output_format**
  69	    You will output a json dictionary as follows:
  79	    - Note: Ensure the json structure is followed and the json output **MUST** be parsable without errors.(For example, escape the quotes whereever you add them inside a field of the json, all brackets and braces should be correctly paired.)
  ```
  （:70-78 为 ```json 围栏内 7 个字段说明，含 `"winner": int = ... Output 1 if TTS system 1 wins, 2 if TTS system 2 wins, output 0 if this will be considered as an even tie.`）
notes: 1) 主类 first_json：json_repair.loads 是对整条回复的容错 json.loads（自动修引号/逗号等并从周边文本中抽取首个 JSON 对象），无请求层结构化约束（api_clients.py:62-79 OpenAI、:154-174 Gemini 均未设 response_format / response_mime_type），故非 json_mode/constrained。2) 失败处理是七个 S2 仓库里最诚实的：解析失败样本被显式计数并随指标输出（`eval/judger_parsing_failed_count`，inference.py:178），且不进 win-rate 分母。3) logs_raw=partial：落盘的是解析后的 dict；judge 原文仅失败时可见（在 error 字符串里）。4) judge 侧唯一"重试"是 API 层 @retry（api_clients.py:151 `@retry(stop=stop_after_attempt(10), wait=wait_fixed(10))`），解析失败本身不重试。5) 次要路径 human_alignment/run_survey_evals.py:149-167 只重读已落盘的 `judger_output_win_rate_based` dict（`jwin == -1: winner = None # cannot parse winner`），不做新的文本解析。6) 判定读取依赖 gemini 的 thinking 输出后正文（thinking_budget=256，inference.py:100；`response.text` 由 SDK 拼接非 thought 部分），若 thinking 内容混入正文由 json_repair 兜底。

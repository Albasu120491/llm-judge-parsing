repo: yunx-z/MLRC-Bench
stratum: S2
paper_or_purpose: MLRC-Bench（NeurIPS 2025 D&B，arXiv:2504.09702）——ML 研究竞赛型 agent 基准（fork 自 MLAgentBench）；除每任务的确定性竞赛指标外，用 LLM-as-a-judge 按 Clarity/Validity/Rigorousness/Innovativeness/Generalizability 五维 rubric 对 agent 提出的科研方法（±代码）打 1-5 分
judge_model_default: o1（LLM_as_a_Judge.py L186 `FEEDBACK_MODEL = os.getenv("FEEDBACK_MODEL", "o1")`，经 MLAgentBench/LLM.py 的 OpenAI 兼容通道；无 response_format，纯文本补全）
extraction_class: first_json（剥掉 ```json 围栏后对**整条**回复直接 json.loads；无 fallback 正则）
failure_behavior: retry→default:None（json.loads/字段校验抛错 → 整轮重试最多 3 次、每次 sleep 2s；3 次耗尽后 `return None`，该 metric 的评分静默变 None，无标记无日志）
logs_raw: yes（judge 回复由 LLM.py 的 log_to_file 逐字追加写进 ${LOG_DIR}/env_log/llm_as_a_judge.txt）
extraction_tests: no
evidence: |
  调用链：MLAgentBench/LLM_as_a_Judge.py `llm_evaluate_method` L200-213 —— 对 5 个 rubric 维度各调两次
  （`add_code=False/True`）`llm_evaluate_method_on_metric` L115-198：
  L191 `response = complete_text(prompt, log_file=log_file, model=FEEDBACK_MODEL, max_tokens_to_sample=FEEDBACK_MAX_TOKENS)`
  （complete_text 走 MLAgentBench/LLM.py L466 起的分发，"o1" 无前缀命中 else 分支 → complete_text_openai）→
  L192 剥围栏 → L194 `return validate_json_response(response)`。
  注意：仓库内未找到调用 llm_evaluate_method 的驱动脚本/入口（见 notes），此模块即仓库唯一的 judge 实现路径。

  判定提取函数（MLAgentBench/LLM_as_a_Judge.py L96 + L184-198，逐字）：
  ```python
      parsed_response = json.loads(response)
  ```
  ````python
      retries = 0
      log_file = os.path.join(os.getenv("LOG_DIR", "logs/"), "env_log", "llm_as_a_judge.txt")
      FEEDBACK_MODEL = os.getenv("FEEDBACK_MODEL", "o1")
      FEEDBACK_MAX_TOKENS = int(os.getenv("FEEDBACK_MAX_TOKENS", "4000"))
      while retries < max_retries:
          try:
              # Call the LLM
              response = complete_text(prompt, log_file=log_file, model=FEEDBACK_MODEL, max_tokens_to_sample=FEEDBACK_MAX_TOKENS)
              response = response.replace("```json", "").replace("```", "").strip()
              # Parse the response into the desired JSON format
              return validate_json_response(response)
          except Exception as e:
              retries += 1
              time.sleep(delay)
      return None
  ````
  校验（L83-113）：json.loads 后要求 dict 且含 Review/Feedback/Rating，Rating 为 1-5 整数，否则 raise ValueError
  （L99-111）——同样走上面的 retry。

  解析失败分支：上面 L198 `return None`（重试耗尽；异常被 `except Exception as e` 吞掉后连 e 都没记录，
  只 sleep）。None 会原样存进 L209-212 的 eval_result["without_code"][metric] / ["with_code"][metric]。

  原始回复落盘（MLAgentBench/LLM.py L176-193，快照未含此文件，从 raw.githubusercontent.com/yunx-z/MLRC-Bench/main
  补取=/tmp/mlrc_fetch/mlrc_LLM.py；各后端如 complete_text_openai L427-428 调用之）：
  ```python
  def log_to_file(log_file, prompt, completion, model, max_tokens_to_sample, num_prompt_tokens, num_sample_tokens, thought=None):
      """ Log the prompt and completion to a file."""
      os.makedirs(os.path.dirname(log_file), exist_ok=True)
      with open(log_file, "a") as f:
          f.write("\n===================prompt=====================\n")
          f.write(f"{prompt}")
          if thought:
              f.write(f"\n==================={model} thought ({max_tokens_to_sample})=====================\n")
              f.write(f"{thought}")
          f.write(f"\n==================={model} response ({max_tokens_to_sample})=====================\n")
          f.write(completion)
  ```

  提示词输出格式约束（LLM_as_a_Judge.py L175-182）：
  ```
      After your evaluation of the above content, please respond **only** with a valid JSON object in the following format:
      {{
          "Review": "<Your review here>",
          "Feedback": "<Your feedback here>",
          "Rating": <Your rating here>
      }}
  ```
notes: >-
  快照从 593 个 tree 条目选了 160 个文件（145 个取回），MLAgentBench 包内只有 LLM_as_a_Judge.py 入选；
  LLM.py/environment.py/eval.py/launch.sh/root scripts 均不在快照，已用 raw.githubusercontent.com（main 分支）
  补取核对：manifest 的 tree_sha f765926… 在 raw 上 404（是 tree sha 非 commit sha）。仓库内检索不到
  llm_evaluate_method / LLM_as_a_Judge 的任何调用者（environment.py、eval.py、launch.sh、scripts/、
  capability_level.py、benchmarks_base 均无），judge 评分大概率为作者离线手动驱动（未提交 notebook/脚本）——
  编码以该模块自身为"主路径"。第一层日志 yes 但注意它混在 agent 运行的 env_log 里、按追加方式无条目边界标记
  （仅有 prompt/response 分隔线），parse 失败项与其对应原文难以对齐。重试逻辑混合了 API 错误与解析错误
  （同一 except），解析失败也会重烧一次 o1 调用。剥离围栏的写法对"回复=围栏 JSON+前后空文本"有效，
  但围栏外有任何多余文字即 json.loads 失败。

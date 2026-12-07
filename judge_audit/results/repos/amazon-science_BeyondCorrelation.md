repo: amazon-science/BeyondCorrelation
stratum: S2
paper_or_purpose: BeyondCorrelation（ICLR 2025，arXiv:2410.03775）——研究人标注不确定性下 LLM-as-judge 与人类标注的相关性度量；仓库自己用 Bedrock LLM 生成 judge 标注（JudgeBench/SNLI 数据），再做相关性分析
judge_model_default: llama_3_70B（meta.llama3-70b-instruct-v1:0，judge_bench_example.py L171 默认；另可选 sonnet_3 / mixtral_8x7B；temperature=1.0、每条 repeat=5 次采样）
extraction_class: whole_substring + prefix_regex（geval_example.py 取回复首字符——但该路径解析的是 GEval 已发布的回复，非本仓库自己的 judge 调用）
failure_behavior: skip（parse_score 失败 print "Cannot parse" 返回 None → filter_none 剔除该条标注；全失败则该 example 不进相关性计算并 logging.warning("missing annotation")；Bedrock 调用异常盲重试 10 次后该次采样缺失）
logs_raw: yes（examples/judge_bench_example.py L90-94 把 5 条原始回复存进 example["<llm>_raw"][metric]，L199-200 连同整个 dataset 落盘 JSON）
extraction_tests: no
evidence: |
  调用链（README）：`PYTHONPATH=. python3 examples/judge_bench_example.py --llm llama_3_70B` → `main`（L157-203：下载数据 → `run_judge_bench_inference`）→ `process_dataset`（L51-80 拼 prompt，附格式约束）→ beyond_correlation/bedrock_utils.py `predict_llama/claude/mistral`（L10-138，Bedrock invoke，每条 prompt 重复采样 5 次）→ 回到 L90-94 存原始回复 → L100-105 `parse_score` 逐条解析 → `run_judge_bench_analysis` → beyond_correlation_compare.py 算相关性。geval_example.py 不调 LLM，只下载 GEval 已发布的 gpt-4 结果再解析。

  主判定提取（examples/judge_bench_example.py L24-48：方括号切片 + 对整条剩余文本做子串匹配；失败返回 None）：
  ```python
  def parse_score(metric, x):
      if "[" in x:
          x = x[x.find("[") + 1 :]
      if "]" in x:
          x = x[: x.find("]")]
      x = x.strip()

      if metric["category"] == "categorical":
          if x in metric["labels_list"]:
              return x
          for t in metric["labels_list"]:
              if t in x:
                  return t
          print(f"Cannot parse {x}.")
          return None
      elif metric["category"] == "graded":
          if x.isdigit() and metric["worst"] <= int(x) <= metric["best"]:
              return int(x)
          for t in range(metric["worst"], metric["best"] + 1):
              if str(t) in x:
                  return t
          print(f"Cannot parse {x}.")
          return None
      else:
          raise ValueError(f"{metric['category']} not supported.")
  ```

  失败分支（L108-109 + L112-126：None 标注被过滤、样本级缺失打 warning 跳过）：
  ```python
  def filter_none(labels):
      return [x for x in labels if x is not None]
  ```
  ```python
          machine_labels_example = copy.deepcopy(filter_none(example[llm][metric_name]))
          random.shuffle(human_labels_example)
          random.shuffle(machine_labels_example)
          if len(human_labels_example) > 0 and len(machine_labels_example) > 0:
              human_labels.append(human_labels_example)
              machine_labels.append(machine_labels_example)
          else:
              logging.warning("missing annotation")
  ```
  （Bedrock 侧：bedrock_utils.py L38-51 每个 repeat 内 `for retry in range(10): try: ... break except: traceback.print_exc(); time.sleep(5)`——10 次盲重试，全失败则该次采样缺失，无报错传播。）

  原始回复落盘（judge_bench_example.py L90-94 + L198-200）：
  ```python
      for meta, response in zip(metadata, responses):
          example = dataset["instances"][meta["example_index"]]
          if llm_name + "_raw" not in example:
              example[llm_name + "_raw"] = {}
          example[llm_name + "_raw"][meta["metric"]["metric"]] = response
  ```
  （解析结果同存 `example[llm_name][metric]` L100-105；整份含 raw 的 dataset 写 `data/<name>-<llm>-sample..-seed..json`。）

  副路径（examples/geval_example.py L33-42，取回复**首字符**，失败 log+continue）：
  ```python
  def parse_geval_response(all_responses):
      parsed_results = []
      for response_raw in all_responses:
          try:
              response = response_raw.strip()[:1]
              parsed_results.append(int(float(response)))
          except Exception as e:
              logging.info(f"Count not parse {json.dumps(response_raw)}.")
              continue
      return parsed_results
  ```

  提示词输出格式约束（judge_bench_example.py L73-77）：
  ```
              prompt_text += (
                  f"\n\nChoose your answer from {response_options}. "
                  f"Your answer must be an score with squared brackets. "
                  f"Never write anything else."
              )
  ```
notes: >-
  快照缺 beyond_correlation/ 包本体（manifest 只取了 examples+README+setup.py），已按 tree_sha
  9b15f25fdcb922a9934acb919504f5bb74351e5f 补齐 bedrock_utils.py 与 beyond_correlation_compare.py。
  主路径分类：parse_score 先做方括号切片（若模型听话输出 "[3]" 则直接命中），但兜底是对整条剩余文本的
  `t in x` 子串匹配——graded 分支 `str(t) in x` 按从小到大顺序扫，"10" 会先被 "1" 命中、回复正文里出现
  任何范围内的数字都会被当成判定（含 CoT 里的数字），故记 whole_substring。每条 5 次重复采样
  （temperature=1.0）进 krippendorff/相关性分析是"多条回复分布比较"而非多数投票，不算 PROTOCOL 的
  multiple。geval 前缀解析（首字符）针对 GEval 官方已发布的 gpt-4 回复，属被调用的第二条读取路径，记副类
  prefix_regex。仓库无测试。README 建议先跑 geval（无 LLM 成本）再跑 judge_bench/snli（需 AWS Bedrock）。

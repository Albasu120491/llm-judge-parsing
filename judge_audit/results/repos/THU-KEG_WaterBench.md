repo: THU-KEG/WaterBench
stratum: S2
paper_or_purpose: WaterBench: Towards Holistic Evaluation of Watermarks for Large Language Models —— 水印方法的整体评测基准；其中 alpacafarm 子数据集的 utility 分数用 GPT-4 pairwise LLM-judge（alpaca_farm leaderboard）打分，其余 ~23 个数据集用规则指标（QA-F1/ROUGE/分类/检索/代码相似度）。
judge_model_default: gpt-4-0314（README 称 "gpt-4 evaluation results"；实际来自 alpaca_farm `greedy_gpt4/configs.yaml` 的 `model_name: "gpt-4-0314"`）
extraction_class: whole_regex [+ first_json（alpaca_eval 库内同文件存在的 json_parser/lmsys_parser 变体，本路径未指定、未被调用）]
failure_behavior: mixed —— 解析抛异常或解析出的判定数 != batch_size(5) 时整批置 `[None]*5`（default:None），之后 NaN 样本被过滤并只打 `logging.warning`（skip）；无重试。解析代码全部在依赖库里，WaterBench 仓库本身无任何失败分支。
logs_raw: yes（由依赖库 alpaca_eval 写盘：原始 completion 存入 `raw_completion` 列并随注解缓存 `annotations_seed{seed}_configs.json` 保存在 annotators_config 目录旁；WaterBench 自身只把聚合分数写进 `eval/result.json`）
extraction_tests: no
evidence: |
  1) 主评测路径调用链：README.md:123-129「After that, you can run the code in `eval.py` to obtain the gpt-4 evaluation results on all datasets in `result.json`」；`shell/eval.sh:1-2` 就是 `python eval.py --input_dir ./pred/llama2-7b-chat-4k_old_g0.25_d5.0_hard`。eval.py 主循环（eval.py:123-143）逐数据集打分，仅 `alpacafarm` 走 LLM-judge：
  eval.py:7 `from alpaca_farm.auto_annotations import alpaca_leaderboard` -> eval.py:139-140 `if dataset == "alpacafarm": score = alpacafarm_score(prompts, predictions, model_name)` -> eval.py:102-107：
  ```python
  102	    df_results = alpaca_leaderboard(
  103	        path_or_all_outputs=my_outputs,
  104	        name=model_name,
  105	        is_add_reference_methods=False,
  106	        annotators_config = "greedy_gpt4/configs.yaml"
  107	    )
  ```
  判定提取代码**不在本仓库**（快照 10 个文件里无任何 judge 文本解析；metrics.py 全是规则指标，detect.py/detect_human.py 是水印 z 检测）。`greedy_gpt4/configs.yaml` 解析到 pip 依赖 alpaca_farm 自带 annotators 目录（已从上游 raw.githubusercontent.com/tatsu-lab/alpaca_farm@main 取证，config 全文 16 行）：
  ```yaml
  8	  completions_kwargs:
  9	    model_name: "gpt-4-0314"
  10	    max_tokens: 250
  11	    temperature: 0
  12	  completion_parser_kwargs:
  13	    outputs_to_match:
  14	      1: '(?:^|\n) ?Output \(a\)'
  15	      2: '(?:^|\n) ?Output \(b\)'
  16	  batch_size: 5
  ```
  当前 alpaca_farm 的 `alpaca_leaderboard` 转发到 alpaca_eval 库（`ae_main.evaluate`），config 未指定 `fn_completion_parser`，落入 PairwiseAnnotator 默认值（本审计快照 repos/tatsu-lab_alpaca_eval/src/alpaca_eval/annotators/pairwise_evaluator.py:349 `fn_completion_parser: Optional[Union[Callable, str]] = "regex_parser"`），即对整条 judge 回复（一次 5 个样例的 batch completion）逐个 `re.search` 找首个 `Output (a)/(b)` 匹配并从匹配处截断继续。

  2) 判定提取函数逐字引用（依赖库代码，快照路径 repos/tatsu-lab_alpaca_eval/src/alpaca_eval/completion_parsers.py:73-90，regex_parser）：
  ```python
  73	    if completion == "":
  74	        raise ValueError("The completion is empty.")
  75	
  76	    for k, v in outputs_to_match.items():
  77	        if not isinstance(v, re.Pattern):
  78	            # inplace modification, which is bad practice but useful to speedup
  79	            outputs_to_match[k] = re.compile(v)
  80
  81	    completion = copy.deepcopy(completion)
  82	    responses = []
  83	    while True:
  84	        match, key = utils._find_first_match(completion, outputs_to_match)
  85	        if not match:
  86	            break
  87	        responses.append(key)
  88	        # avoid matching the same output twice
  89	        completion = completion[match.end() :]
  90	    return responses
  ```

  3) 解析失败分支逐字引用（依赖库，repos/tatsu-lab_alpaca_eval/src/alpaca_eval/annotators/base.py:817-831 与 841-847）：
  ```python
  819	                batch_annotations = self.fn_completion_parser(completion)
  820	                batch_annotations = list(batch_annotations)
  821
  822	                if len(batch_annotations) != self.batch_size:
  823	                    logging.warning(
  824	                        f"Found {len(batch_annotations)} annotations in:'''\n{completion}\n''' but expected"
  825	                        f" {self.batch_size}. We are setting all annotations to None."
  826	                    )
  827	                    batch_annotations = [None] * self.batch_size
  ```
  ```python
  829	            except Exception as e:
  830	                logging.exception(f"Error while parsing completion: '''\n{completion}\n'''")
  831	                batch_annotations = [None] * self.batch_size
  841	        arr_is_na = df_annotated[self.annotation_column].isna()
  842	        if arr_is_na.any():
  843	            logging.warning(
  844	                f"{arr_is_na.sum().item()} samples had no auto annotation. We are filtering them for now. "
  ```

  4) 原始回复落盘：WaterBench 自身只写 `eval/result.json` 聚合分数（eval.py:145-147）；judge 原始 completion 由 alpaca_eval 保留在 `raw_completion` 列（repos/tatsu-lab_alpaca_eval/src/alpaca_eval/annotators/base.py:636 `completion_column: Optional[str] = "raw_completion"`，base.py:747 写入 df）并随 `annotations_seed{seed}_configs.json` 缓存落盘（base.py:537 `caching_path = Path(self.annotators_config).parent / f"annotations_seed{self.seed}_{stem}.json"`）——对 pip 安装的库该路径位于 site-packages 的 config 目录内。

  5) 提示词输出格式约束：judge 提示模板不在 WaterBench 快照（属 alpaca_farm 库 `greedy_gpt4/chatml_b5_{with,without}_inputs.txt`，上游取证结尾为「## Preferred Output for example 5-9:\nNow give all the preferred outputs for the batch of 5 examples.」）；可逐字引用的仅是 outputs_to_match 正则（见上，`(?:^|\n) ?Output \(a\)` / `Output \(b\)`），即期望 judge 每个样例输出一行 `Output (a)` 或 `Output (b)`。
notes: 1) 本仓库对 judge 文本的读取**完全委托**给 alpaca_farm→alpaca_eval 依赖（`greedy_gpt4` config + 库默认 regex_parser），仓库快照内零解析代码；按"主评测路径实际调用的读取方式"编码为 whole_regex（整条 completion 的 re.search 首个匹配），引用取自同目录下已审计的 alpaca_eval 快照与上游 alpaca_farm config（无本地行号，已在证据中注明来源）。2) LLM-judge 只覆盖 24 个数据集中的 alpacafarm 一个（utility 维度），其余数据集规则指标，编码以 alpacafarm 的 judge 路径为准。3) alpaca_farm 版本未锁定（快照无 requirements.txt；README 提到 `pip install -r requirements.txt` 但文件未收录）；旧版 alpaca_farm 自带 pairwise_parser 同样是对 outputs_to_match 的首个匹配搜索，类别不变。4) batch_size=5 意味着一条 judge 回复承载 5 个判定，数量不符时 5 个判定**全部**作废为 None——单条格式漂移放大 5 倍丢失。5) eval.py:20 `openai.api_key_path = "data/openai_api_key.txt"` 是遗留行，实际 key 传递在依赖库内。6) commented-out `scorer_e`（eval.py:61-77）与判定无关。

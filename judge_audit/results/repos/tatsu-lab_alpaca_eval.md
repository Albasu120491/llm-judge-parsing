repo: tatsu-lab/alpaca_eval
stratum: S1
paper_or_purpose: AlpacaEval / AlpacaEval 2.0 — automatic pairwise evaluation of instruction-following models by an LLM annotator, producing (length-controlled/weighted) win-rates against a reference set.
judge_model_default: gpt-4-1106-preview (default evaluator config "weighted_alpaca_eval_gpt4_turbo", AlpacaEval 2.0); AE1 default "alpaca_eval_gpt4" uses gpt-4.
extraction_class: logprob [+ whole_regex (regex_parser, the default `fn_completion_parser` for every text-verdict config, e.g. vanilla win-rate "gpt4_turbo")]
failure_behavior: mixed — parser exception or wrong count of parsed annotations -> `[None]`; NaN annotations are then filtered out of the results with only a `logging.warning` (skip); lmsys/ranking parsers themselves return `[np.nan]`; logprob_parser returns NaN when no candidate token is in the top-logprobs.
logs_raw: yes
extraction_tests: no
evidence: |
  1) 主评测路径调用链（快照为 2026-12 main 分支的 src/ 布局，与任务描述中旧版 alpaca_eval/annotators/{single_annotator,pairwise_annotator,parsing_utils}.py 不同；见 notes）：
  `alpaca_eval evaluate`（src/alpaca_eval/main.py:17-38，"This is the default entrypoint if no command is specified."，main.py:20 默认 `annotators_config = constants.DEFAULT_ANNOTATOR_CONFIG`）
  -> main.py:154 `annotator = Annotator(annotators_config=annotators_config, ...)`（Annotator=PairwiseAnnotator，main.py:35）
  -> constants.py:39-42 `IS_ALPACA_EVAL_2` 默认 True => 默认 config = "weighted_alpaca_eval_gpt4_turbo"
  -> 该 config 指定 `fn_completion_parser: "logprob_parser"`（src/alpaca_eval/evaluators_configs/weighted_alpaca_eval_gpt4_turbo/configs.yaml），base.py:651-652 经 `_search_fn_completion_parser` 从 completion_parsers 解析函数名；
  vanilla 文本判定 config（如 `gpt4_turbo`，即普通 win-rate）未指定 fn_completion_parser，落入 pairwise_evaluator.py:349 的默认值 `"regex_parser"`，用 `outputs_to_match` 的正则在整条回复里反复找首个匹配；
  请求在 SingleAnnotator.__call__（base.py:718 `completions = self.fn_completions(prompts=...)`）发出，回复在 base.py:744 `self._parse_completions(completions=...)` 被解析。

  2) 判定提取函数逐字引用（文本路径 = regex_parser，src/alpaca_eval/completion_parsers.py:73-90）：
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
  （取第一个匹配并从匹配处截断继续；`utils._find_first_match` 的源码不在快照中——src/alpaca_eval/utils.py 未被收录。）
  默认 config（weighted_alpaca_eval_gpt4_turbo，logprob 路径）核心（src/alpaca_eval/completion_parsers.py:286-296）：
  ```python
  286	        baseline_logprob = map_tokens_to_logprobs.get(numerator_token, missing)
  287	        denominator_logprob = logsumexp([map_tokens_to_logprobs.get(t, missing) for t in denominator_tokens])
  288	
  289	        if is_binarize:
  290	            # in the binary case, we want to know whether the baseline token has a higher logprob than all the others
  291	            denominator_not_numerator_tokens = [t for t in denominator_tokens if t != numerator_token]
  292	            denominator_not_baseline_logprobs = [
  293	                map_tokens_to_logprobs.get(t, missing) for t in denominator_not_numerator_tokens
  294	            ]
  295	            is_baseline_best = all([baseline_logprob > t for t in denominator_not_baseline_logprobs])
  296	            out = 1 if is_baseline_best else 2
  ```
  config 原文（src/alpaca_eval/evaluators_configs/weighted_alpaca_eval_gpt4_turbo/configs.yaml，全文 16 行）：
  ```yaml
  weighted_alpaca_eval_gpt4_turbo:
    prompt_template: "alpaca_eval_clf_gpt4_turbo/alpaca_eval_clf.txt"
    fn_completions: "openai_completions"
    completions_kwargs:
      model_name: "gpt-4-1106-preview"
      max_tokens: 1
      temperature: 1 # temperature should be applied for sampling, so that should make no effect.
      logprobs: true
      top_logprobs: 5
    fn_completion_parser: "logprob_parser"
    completion_parser_kwargs:
      numerator_token: "m"
      denominator_tokens: ["m", "M"]
      is_binarize: false
    completion_key: "completions_all"
    batch_size: 1
  ```
  vanilla win-rate config（src/alpaca_eval/evaluators_configs/gpt4_turbo/configs.yaml，全文 11 行）：
  ```yaml
  gpt4_turbo:
    prompt_template: "chatgpt/basic_prompt.txt"
    fn_completions: "openai_completions"
    completions_kwargs:
      model_name: "gpt-4-1106-preview"
      max_tokens: 50
      temperature: 0
    completion_parser_kwargs:
      outputs_to_match:
        1: '(?:^|\n) ?Output \(a\)'
        2: '(?:^|\n) ?Output \(b\)'
    batch_size: 1
  ```

  3) 解析失败分支（src/alpaca_eval/annotators/base.py:817-831 与 841-847）：
  ```python
  817	        for completion in completions:
  818	            try:
  819	                batch_annotations = self.fn_completion_parser(completion)
  820	                batch_annotations = list(batch_annotations)
  821	
  822	                if len(batch_annotations) != self.batch_size:
  823	                    logging.warning(
  824	                        f"Found {len(batch_annotations)} annotations in:'''\n{completion}\n''' but expected"
  825	                        f" {self.batch_size}. We are setting all annotations to None."
  826	                    )
  827	                    batch_annotations = [None] * self.batch_size
  828
  829	            except Exception as e:
  830	                logging.exception(f"Error while parsing completion: '''\n{completion}\n'''")
  831	                batch_annotations = [None] * self.batch_size
  ```
  ```python
  841	        arr_is_na = df_annotated[self.annotation_column].isna()
  842	        if arr_is_na.any():
  843	            logging.warning(
  844	                f"{arr_is_na.sum().item()} samples had no auto annotation. We are filtering them for now. "
  845	                f"If you are using chain of thought it might be that max_tokens limit is too low. "
  846	            )
  847	            df_annotated = df_annotated[~arr_is_na]
  ```
  （regex_parser 无匹配时返回 `[]` -> 触发 822 行的长度检查 -> `[None]` -> 847 行被过滤；json_parser 的 `re.search(r"```json(.*?)```", ...).group(1)` 在无匹配时抛 AttributeError -> 829 行 except。）

  4) 原始回复落盘：base.py:102 默认保留列 `"{annotation_key}_raw_completion"`，base.py:636 `completion_column: Optional[str] = "raw_completion"`，base.py:744-747 把解析用的原始 completion 存进该列；BaseAnnotatorJSON._save（base.py:522）`self.df_annotations.to_json(path, orient="records", indent=2)`，缓存路径为 config 目录下 `annotations_seed{seed}_configs.json`（base.py:537，evaluators_configs/README.md 亦有说明）。logprob config 另存 `completions_all`（config 中 `completion_key: "completions_all"`，含 top_logprobs 的原始 API 响应）。

  5) 提示词输出格式约束：快照未包含任何 prompt 模板 .txt（manifest 只有 .py 与 configs.yaml）；configs.yaml 引用的 `alpaca_eval_clf_gpt4_turbo/alpaca_eval_clf.txt`、`chatgpt/basic_prompt.txt` 均不在快照中，故无法逐字引用提示词原文。可引用的间接证据是上引 yaml：`max_tokens: 1` + `logprobs: true`（logprob 路径只允许单 token 输出"m"/"M"）；文本路径的期望格式由 `outputs_to_match` 正则反推（`Output \(a\)` / `Output \(b\)`）。
notes: 1) 任务描述给的入口文件（annotators/single_annotator.py、pairwise_annotator.py、parsing_utils.py）在快照中不存在——快照是重构后的 main 分支：SingleAnnotator/SinglePairwiseAnnotator 在 annotators/base.py 与 annotators/pairwise_evaluator.py，解析函数集中在 completion_parsers.py；本编码基于快照实际内容。2) 主类取 `logprob`：默认（IS_ALPACA_EVAL_2=True）annotator config 就是 weighted_alpaca_eval_gpt4_turbo，其解析完全不读文本，只读单 token 的 top_logprobs（"m" vs "M"）。文本判定路径（whole_regex）是被显式调用但非默认的 vanilla win-rate 路径（config 不写 fn_completion_parser 时 pairwise_evaluator.py:349 默认 regex_parser；AE1 默认 alpaca_eval_gpt4 用的是 ranking_parser=ast.literal_eval 整串字面量，近似 first_json，未列为副类）。3) utils.py 与全部 prompt 模板、根 README、pyproject 均不在快照（160 个文件全在 src/alpaca_eval/ 下），doctest 是否在 CI 运行无法验证，extraction_tests 记 no（completion_parsers.py docstring 里有 doctest 格式示例，但没有测试文件）。4) 解析失败不会改变已有判定值（无默认 0/1/2），行为是 None -> 过滤（skip），且失败计数只出现在 logging.warning 中。5) `weighted_alpaca_eval_gpt4.1`、`weighted_alpaca_eval_gpt-4o-mini-2024-07-18` 与 weighted_alpaca_eval_gpt4_turbo 完全同构（logprob_parser）。

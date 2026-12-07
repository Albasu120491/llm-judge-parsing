repo: openai/openai_evals
stratum: S1
paper_or_purpose: OpenAI Evals 框架的 model-graded（LLM-as-judge）任务族：用一个 judge 模型对被评测模型的输出做分类打分（如 fact / humor / battle 等 modelgraded spec）。
judge_model_default: unknown（judge 由运行命令指定，如 registry 注释 `oaieval gpt-3.5-turbo,gpt-4,gpt-3.5-turbo best`；快照未含 CLI 默认值）
extraction_class: whole_substring (逐行 keyword/substring 匹配整条 judge 回复；cot_classify 系 eval_type 会把行序倒转、从最后一行开始匹配) [+ match_fn 可为 exact/endswith/include/starts_or_endswith，默认 starts_or_endswith]
failure_behavior: default:"__invalid__" —— 记 `logging.warn`，choice 记为 "__invalid__" 并计入聚合 counts（不重试、不丢弃行）；若 spec 给了 choice_scores，invalid 得 min(choice_scores)（最低分）。
logs_raw: partial
extraction_tests: no
evidence: |
  1) 主评测路径调用链（快照里 modelgraded 代码位于 evals/elsuite/modelgraded/，而非任务描述的 evals/elsuite/basic/modelgraded.py）：用户命令 `oaieval <model> <task>`（CLI 文件 evals/cli/oaieval.py 不在快照；命令样例见 evals/registry/evals/test-modelgraded.yaml:86 注释）-> registry yaml 声明任务类（test-modelgraded.yaml:5-10：`class: evals.elsuite.modelgraded.classify:ModelBasedClassify`，args `eval_type: cot_classify`、`modelgraded_spec: humor`）-> ModelBasedClassify.eval_sample（classify.py:53-102）-> classify()（classify_utils.py:51-87）-> `evaluate = PromptFn(...); evaluation, prompt = evaluate(n=n, **format_kwargs)`（classify_utils.py:78-79，发出 judge 请求）-> `choice = get_choice(evaluation, mg.eval_type or eval_type, match_fn, choice_strings)`（classify_utils.py:80）。

  2) 判定提取函数逐字引用（evals/elsuite/modelgraded/classify_utils.py:110-128）：
  ```python
  110	def get_choice(
  111	    text: str, eval_type: str, match_fn: Union[str, Callable], choice_strings: Iterable[str]
  112	) -> str:
  113	    """Clean the answer string to a choice string to one of choice_strings. Return '__invalid__.' if no match."""
  114	    if isinstance(match_fn, str):
  115	        match_fn = MATCH_FNS[match_fn]
  116	    lines = text.strip().split("\n")
  117	    if eval_type.startswith("cot_classify"):
  118	        lines = lines[::-1]  # reverse lines
  119	    for line in lines:
  120	        line = line.strip()
  121	        line = "".join(c for c in line if c not in string.punctuation)
  122	        if not line:
  123	            continue
  124	        for choice in choice_strings:
  125	            if match_fn(line, choice):
  126	                return choice
  127	    logging.warn(f"Choices {choice_strings} not parsable for {eval_type}: {text}")
  128	    return INVALID_STR
  ```
  匹配函数与常量（classify_utils.py:10、29-34）：
  ```python
  10	INVALID_STR = "__invalid__"
  ```
  ```python
  29	MATCH_FNS = {
  30	    "include": lambda x, y: float(x in y),
  31	    "exact": lambda x, y: float(x == y),
  32	    "endswith": lambda x, y: x.endswith(y),
  33	    "starts_or_endswith": lambda x, y: x.startswith(y) or x.endswith(y),
  34	}
  ```
  （默认 match_fn 为 "starts_or_endswith"，classify_utils.py:62 `match_fn = match_fn or "starts_or_endswith"`。）

  3) 失败分支逐字引用（classify_utils.py:90-102，invalid 被赋最低分）：
  ```python
  90	def get_choice_score(
  91	    choice: str,
  92	    choice_strings: Iterable[str],
  93	    choice_scores: Optional[Union[dict[str, float], str]] = None,
  94	) -> Optional[float]:
  95	    if choice_scores is None:
  96	        return None
  97	    if choice_scores == "from_strings":
  98	        choice_scores = {c: float(c) for c in choice_strings}
  99	    # assumption: each INVALID_STR contributes the lowest score
  100	    if choice == INVALID_STR:
  101	        return min(choice_scores.values())
  102	    return choice_scores[choice]
  ```

  4) 原始回复落盘：classify() 的返回值 info 里带原文——`sampled=[evaluation]`、`prompt=prompt`、`invalid_choice=choice == INVALID_STR`（classify_utils.py:82-87），但 ModelBasedClassify.eval_sample 只把 choice 和 score 写进 metrics（classify.py:93 `metrics.update(dict(choice=choice, score=info["score"]))`），`sampled` 未被记录；run() 聚合时 choice 计入 counts（classify.py:115-117，含 "__invalid__" 计数）。recorder 模块（evals/record.py）不在快照中，无法确认更底层是否把 events/sample 落盘，故记 partial。

  5) 提示词对输出格式的约束原文（classify_utils.py:19-22，cot_classify 的 answer prompt，会拼接进 judge prompt，classify_utils.py:131-143）：
  ```
  19	    "cot_classify": """
  20	First, write out in a step by step manner your reasoning to be sure that your conclusion is correct. Avoid simply stating the correct answer at the outset. Then print only a single choice from {choices} (without quotes or punctuation) on its own line corresponding to the correct answer. At the end, repeat just the answer by itself on a new line.
  21	
  22	Reasoning:""".strip(),
  ```

  任务 yaml 如何声明解析规则（evals/registry/evals/test-modelgraded.yaml:5-10）：
  ```yaml
  joke-fruits.dev.v0:
    class: evals.elsuite.modelgraded.classify:ModelBasedClassify
    args:
      samples_jsonl: test_modelgraded/joke_fruits.jsonl
      eval_type: cot_classify
      modelgraded_spec: humor
  ```
  任务 yaml 只声明 `eval_type`（决定 answer prompt 与行序）与 `modelgraded_spec`（指向 registry/modelgraded/*.yaml）；choice 集合与打分在 spec yaml 里声明（evals/registry/modelgraded/fact.yaml）：
  ```yaml
    choice_strings: ABCDE
    input_outputs:
      input: completion
  ```
  以及 battle.yaml：
  ```yaml
    choice_strings:
      - "Yes"
      - "No"
    choice_scores:
      "Yes": 1.0
      "No": 0.0
  ```
  match_fn 不在 yaml 中声明，由 classify() 默认 "starts_or_endswith"（classify_utils.py:62）。
notes: 1) 快照没有 evals/elsuite/basic/modelgraded.py——现行代码在 evals/elsuite/modelgraded/{base,classify,classify_utils}.py，本编码以此为准。2) 主类 whole_substring 的理由：get_choice 对整条 judge 回复按行拆分后做 `in`/`endswith`/`startswith` 关键词判断（MATCH_FNS 的 include 即子串判断，其余也是整行字符串关系判断），没有任何结构化/JSON 约束；cot_classify 把行序倒转（先看最后一行）是行序启发式而非显式 final_channel 标记（没有 </think> 之类分隔符），故不单列 final_channel。3) 失败不重试、不丢行：choice="__invalid__" 会出现在 counts/__invalid__ 聚合指标里，但若任务给了 choice_scores（如 battle 的 Yes=1.0/No=0.0），无法解析的回复会以最低分计入平均分——这是本仓库最值得关注的静默翻转风险（"assumption: each INVALID_STR contributes the lowest score"，classify_utils.py:99）。4) evals/cli/oaieval.py、evals/elsuite/utils.py（PromptFn）、evals/record.py 均不在快照，调用链的 CLI 端与落盘端靠 registry yaml 的 class/args 与 test-modelgraded.yaml:86 的命令注释佐证。5) extraction_tests 为 no：快照唯一单测 tests/unit/evals/test_metrics.py 只测 metrics.get_accuracy，与 get_choice 无关。6) choice_strings 允许 "from_n"/"from_n_abc"/"from_n_ABC"（classify_utils.py:37-48），并断言选项不含标点（classify_utils.py:47）；get_choice 匹配前会剥掉行内所有标点（121 行），意味着 "Yes!" 与 "yes" 都能命中 "Yes"（match 用整行，include 情况下 "Yes" 也命中 "Yes and no"——顺序上 choice_strings 的遍历顺序决定先命中谁）。

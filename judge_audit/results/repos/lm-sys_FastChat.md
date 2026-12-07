repo: lm-sys/FastChat
stratum: S1
paper_or_purpose: MT-Bench / "Judging LLM-as-a-Judge with GPT-4" — fastchat/llm_judge harness where GPT-4 grades model answers single-mode ([[rating]]) or pairwise ([[A]]/[[B]]/[[C]]), including the Chatbot Arena judging pipeline.
judge_model_default: gpt-4 (gen_judgment.py:183 `parser.add_argument("--judge-model", type=str, default="gpt-4")`)
extraction_class: whole_substring [+ whole_regex (single-answer grading mode `[[rating]]`, which is the CLI's default `--mode single`)]
failure_behavior: mixed — pairwise: no match -> `winner = "error"`; single: no match -> `rating = -1`; both are silently DROPPED at aggregation (show_result.py filters them without counting); no re-prompt/retry of parsing (only the OpenAI/Anthropic API call itself is retried 16 times; on exhaustion the judgment text is the literal "$ERROR$" string, which then fails parsing the same way).
logs_raw: yes
extraction_tests: no
evidence: |
  1) 主评测路径调用链：`python gen_judgment.py --model-list ... --mode [single|pairwise-baseline|pairwise-all]`（fastchat/llm_judge/gen_judgment.py:2-4 usage；README.md "Step 2. Generate GPT-4 judgments" 示例 `python gen_judgment.py --model-list ... --parallel 2`）-> `__main__`（gen_judgment.py:169-210，judge 默认 gpt-4，mode 默认 "single"）-> `play_a_match_single/play_a_match_pair`（gen_judgment.py:307-322 循环调用）-> `run_judge_single`（common.py:135-189）或 `run_judge_pair`（common.py:235-310）-> `chat_completion_openai`（common.py:407-428，读 `response["choices"][0]["message"]["content"]`）-> 判定提取就在 run_judge_single / run_judge_pair 内联完成。

  2) 判定提取函数逐字引用（pairwise，fastchat/llm_judge/common.py:282-304）：
  ```python
  282	    if judge.prompt_template["output_format"] == "[[A]]":
  283	        if "[[A]]" in judgment:
  284	            winner = "A"
  285	        elif "[[B]]" in judgment:
  286	            winner = "B"
  287	        elif "[[C]]" in judgment:
  288	            winner = "tie"
  289	        else:
  290	            winner = "error"
  291	    elif judge.prompt_template["output_format"] == "[[rating_a,rating_b]]":
  292	        match = re.search(two_score_pattern, judgment)
  293	        if not match:
  294	            match = re.search(two_score_pattern_backup, judgment)
  295	        if match:
  296	            scores = [ast.literal_eval(s.strip()) for s in match.groups()]
  297	            if abs(scores[0] - scores[1]) <= TIE_DELTA:
  298	                winner = "tie"
  299	            elif scores[0] > scores[1]:
  300	                winner = "A"
  301	            else:
  302	                winner = "B"
  303	        else:
  304	            winner = "error"
  ```
  单分模式（common.py:175-183）：
  ```python
  175	    if judge.prompt_template["output_format"] == "[[rating]]":
  176	        match = re.search(one_score_pattern, judgment)
  177	        if not match:
  178	            match = re.search(one_score_pattern_backup, judgment)
  179	
  180	        if match:
  181	            rating = ast.literal_eval(match.groups()[0])
  182	        else:
  183	            rating = -1
  ```
  所用 pattern（common.py:34-37）：
  ```python
  34	two_score_pattern = re.compile("\[\[(\d+\.?\d*),\s?(\d+\.?\d*)\]\]")
  35	two_score_pattern_backup = re.compile("\[(\d+\.?\d*),\s?(\d+\.?\d*)\]")
  36	one_score_pattern = re.compile("\[\[(\d+\.?\d*)\]\]")
  37	one_score_pattern_backup = re.compile("\[(\d+\.?\d*)\]")
  ```
  （`re.search` 取第一个匹配；`[[A]]` 路径无任何位置逻辑——只要字符串里出现 "[[A]]" 即判 A，若 [[A]] 与 [[B]] 都出现则按 if/elif 顺序 [[A]] 优先。）

  3) 失败分支的下游（fastchat/llm_judge/show_result.py:20 与 49）：
  ```python
  20	    df = df[df["score"] != -1]
  ```
  ```python
  49	    df_all = df_all[(df_all["g1_winner"] != "error") & (df_all["g2_winner"] != "error")]
  ```
  解析失败的样本在统计 win-rate 时被静默剔除，无任何计数/警告输出。API 层失败兜底（common.py:26、411、424-426）：`API_ERROR_OUTPUT = "$ERROR$"`，重试 16 次失败后 judgment 即为 "$ERROR$"，随后同样落入 "error"/-1。

  4) 原始回复落盘：play_a_match_pair 把 `g1_judgment`/`g2_judgment`（judge 完整原文）与 `g1_user_prompt`/`g2_user_prompt` 写入 `data/{bench}/model_judgment/{judge_model}_pair.jsonl`（common.py:340-353 构造 dict，common.py:399-402 `fout.write(json.dumps(result) + "\n")`）；单分模式写 `judgment` 字段（common.py:209-218、227-230）。

  5) 提示词输出格式约束：`data/judge_prompts.jsonl`（judge.prompt_template 的来源，含 output_format 与格式说明原文）不在快照中，无法逐字引用提示词原文；代码侧可见的格式约束是上引 `judge.prompt_template["output_format"] == "[[A]]"` 分支（由 prompt 文件声明 `[[A]]`、`[[rating]]`、`[[rating_a,rating_b]]` 三种格式之一，common.py:282/291/175 处的分发）。
notes: 1) 任务提到的"famous re-prompt / 1-vs-1 fallback"不在本快照中：manifest 仅 20 个文件，全仓 grep 无 1v1/reprompt/requery 逻辑，旧版 `fastchat/eval/eval_gpt_review.py` 亦未被收录；本快照（main 分支）的 run_judge_pair 没有任何再询问或 1-vs-1 降级，失败就是 `winner = "error"`。按协议"不编造不在快照中的内容"，只能记录现状并在 notes 说明。当前代码唯一的"位置"逻辑是 if/elif 顺序（[[A]] 先于 [[B]]）与 re.search 的首个匹配。2) 主类取 whole_substring：任务点名审计的 pairwise [[A]] 路径是纯 `in` 子串判断；副类 whole_regex 是 CLI 默认 --mode single 的 [[rating]] 路径（re.search 整条回复+backup pattern）。3) pairwise 模式天然"两次对战"（play_a_match_pair 先后以 (A,B) 与 (B,A) 调 run_judge_pair，common.py:326-331），g1/g2 不一致时按 "tie" 折算（show_result.py:64-66），这是位置随机化而非解析失败兜底。4) logs_raw 为 yes：judge 原文完整落盘到 model_judgment/*.jsonl。5) extraction_tests 为 no：快照无任何针对这些解析逻辑的测试（tests/ 下只有 README.md）。6) gen_judgment.py:304 `input("Press Enter to confirm...")` 交互式确认后才开始评测。

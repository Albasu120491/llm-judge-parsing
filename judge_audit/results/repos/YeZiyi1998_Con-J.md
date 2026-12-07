repo: YeZiyi1998/Con-J
stratum: S2
paper_or_purpose: Learning LLM-as-a-Judge for Preference Alignment（ICLR 2025，Ye et al.）—— 用自生成对比判断 DPO 训练生成式 judge（Con-J-Qwen2-7B）；`src/evaluation/evaluate_utils.py` 是对 judge 输出（中文 JSON `{"原因": ..., "更好的回答": 1|2}`）做 meta-evaluation（判准率）的解析/评分入口。
judge_model_default: Con-J-Qwen2-7B（被评测对象即 judge 本身，基座 Qwen/Qwen2-7B-Instruct；README.md:21-22）
extraction_class: first_json [+ whole_regex（case_our_mode 兜底：对整条回复按 21 个键名别名的 re.search，含全角数字）]
failure_behavior: default:0.5 —— 全部解析策略失败时 `acc = 0.5`、`json_content = {'更好的回答': 'None'}`，按"平局/半对"计入准确率；只把失败率打印为 `bug rate:`（stdout），不 raise、不 skip、不落盘失败明细。数值越界（不在 [1,2]）同样按 0.5 处理。
logs_raw: yes（judge 原文就是评测输入：`gen` 字段逐行存于 jsonl，`load_file` 读回；上游 src/examples/batch_inference.py 的 `writer.write(result)` 把 {"prompt", "gen", ...} 写到 --output_path）
extraction_tests: no
evidence: |
  1) 主评测路径调用链：README.md:168-169「# inference and evaluation\nsh vllm_inference2.sh $task_name $task_name」；推理产物是含 judge 原文的 jsonl，上游 src/examples/batch_inference.py:22 `from evaluation.evaluate_utils import evaluate_all, json_loads`，:230-234 `if args.evaluate: ... acc = evaluate_all(result)`（该脚本不在快照，已从上游同 tree_sha 取证）；快照内 src/evaluation/evaluate_utils.py:112-131 是独立 CLI 入口（`--path`/`--ref_path`）-> `evaluate_all(load_file(args.path), ...)`（:127）-> `meta_evaluate(line)`（:83）。judge 调用（vLLM 生成）不在快照（README.md:44-49 给出 transformers 用法：`model.generate(...)` -> `response = tokenizer.batch_decode(...)[0]`）。

  2) 判定提取函数逐字引用（src/evaluation/evaluate_utils.py:17-35，含键名别名表）：
  ```python
  17	def meta_evaluate(data,):
  18	    def case_our_mode(gen, soft=True):
  19	        json_content = None
  20	        for k in ['更好的回答','更好回答','更好得回答','更好地回答','better_answer','better answer','更好答案','更好得答案','更好的答案','更好地答案','更佳回答','更佳答案',"更好答","最佳答案","更好答 案","更好 的 回答 ","betterAnswer","更好 的 回应 ","更好得回应回答","答案",'回答']:
  21	            if f"{k}" in gen:
  22	                match = re.search(r'"'+k+r'":(.*?)([12１２])', gen, re.DOTALL)
  23	                if match is not None:
  24	                    json_content = {"更好的回答": int(match.group(2))}
  25	                elif soft:
  26	                    match = re.search(k+r'(.*?)([12１２])', gen, re.DOTALL)
  27	                    if match is not None:
  28	                        json_content = {"更好的回答": int(match.group(2))}
  29	                    else:
  30	                        match = re.search(f'([12])(?=(?:[^1|^2])*?{k})', gen, re.DOTALL)
  31	                        if match is not None:
  32	                            json_content = {"更好的回答": int(match.group(1))}
  33	            if type(json_content) == dict:
  34	                break
  35	        return json_content
  ```
  级联主体（:41-59）：先 ```json 围栏（首个，失败取**最后一个**围栏，:47），再整串 json.loads（:49-50），再首个 `{...}`（失败取最后一个，:56），最后 case_our_mode 兜底：
  ```python
  41	    json_content = None
  42	    if "```json" in gen: # 期待的匹配
  43	        match = re.search(r'```json(.*?)```', gen, re.DOTALL)
  44	        if match is not None:
  45	            json_content = json_loads(match.group(1))
  46	            if type(json_content) != dict or '更好的回答' not in json_content.keys():
  47	                match = re.search(r'```json(.*?)```', re.findall(r'```json(.*?)```', gen, re.DOTALL)[-1], re.DOTALL)
  48	                json_content = json_loads(match.group(0)) if match is not None else None
  49	    if type(json_content) != dict and gen.startswith(r'{'): # 直接是一个json
  50	        json_content = json_loads(gen)
  51	    if type(json_content) != dict and '{' in gen and '}' in gen: # 在中间出现
  52	        match = re.search(r'{(.*?)}', gen, re.DOTALL)
  ```

  3) 解析失败分支逐字引用（src/evaluation/evaluate_utils.py:61-68 与 77-86）：
  ```python
  61	    if type(json_content) != dict or '更好的回答' not in json_content.keys():
  62	        acc = 0.5
  63	        json_content = {'更好的回答': 'None'}
  64	        # print('--------------')
  65	        # print(gen)
  66	    if json_content['更好的回答'] not in [1,2]:
  67	        acc = 0.5
  68	        json_content = {'更好的回答': 'None'}
  ```
  ```python
  77	def evaluate_all(lines, test_id2chosen=None):
  78	    bug_rate = []
  79	    acc = []
  80	    for line in lines:
  81	        if test_id2chosen is not None:
  82	            line['chosen'] = test_id2chosen[line['test_id']]
  83	        result = meta_evaluate(line)
  84	        acc.append(result)
  85	        bug_rate.append(0 if result != 0.5 else 1)
  86	    print('bug rate:', np.mean(bug_rate))
  ```
  （json_loads 二段失败返回 None：:8-15 `json.loads` -> `demjson.decode` -> `return None`。）

  4) 原始回复落盘：评测输入文件本身即 judge 原文（:37 `gen = data['gen']`，:109-110 `def load_file(base_path): return [json.loads(line) for line in open(base_path).readlines()]`）；上游 batch_inference.py:226-227 `result = {"prompt": prompt, "gen": output}` -> `writer.write(result)`（取证）。

  5) 提示词输出格式约束（README.md:30，CON_J_PROMPT）：
  ```
  请用JSON格式输出你的判断, 其中"原因"是你提供的解释，"更好的回答"是整数类型的1或2，例如{{"原因": "你的解释", "更好的回答": 1}}。
  ```
notes: 1) 快照为 src/ 布局（README 写 Code/run_scripts/，仓库实际已改名；vllm_inference2.sh / batch_inference.py / 训练脚本均不在快照，调用链靠上游取证补齐，已标注）。2) 主类 first_json：整串 json.loads + 围栏/花括号切片取第一个 JSON（demjson 容错解码）；副类 whole_regex：case_our_mode 对整条文本按 21 个键别名 re.search（含 `([12１２])` 全角数字与"数字在键名之前"的第三正则 :30）。3) 解析级联包含"取最后一个 ```json/{} 块"的兜底（:47、:56），属于同一 first_json 级联内的回退，不单列。4) 失败=0.5 半分计入 acc（tie credit），且 bug_rate 只打印不落盘——静默偏置方向：解析失败向 0.5 收敛（若 ground truth 恰为该值则被"答对"一半）。5) 该解析器评估的是**自家 judge** 的判准率（meta-evaluation），仓库另有 alpaca_eval 的 GPT-4 对比路径（src/evaluation/gpt4/README.md:32 `alpaca_eval --model_outputs ... --annotators_config alpaca_eval_gpt4`，引自 OpenRLHF 模板，与 Con-J 主结果无直接调用关系）。6) ceval/cmmlu 子目录是选择题评测（evaluator.py:49 `self.normalize_answer(pred) == self.normalize_answer(target)`），无 LLM-judge 文本解析。

# 单个仓库的判定提取编码说明（给编码者/agent 的固定模板）

对 `repos/<name>/` 里的代码，回答七个问题，输出到 `results/repos/<name>.md`：

```
repo: <owner/name>
stratum: S1
paper_or_purpose: <一句话：这个 harness 评测什么、对应哪篇论文>
judge_model_default: <仓库默认/示例用的 judge 模型，如 gpt-4o、prometheus-7b；未知写 unknown>
extraction_class: <主类> [+ <副类，若有第二条被调用的路径>]
failure_behavior: <retry | default:<具体默认值> | raise | skip | mixed:<说明>>
logs_raw: <yes | no | partial>      # judge 原始回复是否写盘（文件名/字段写进 evidence）
extraction_tests: <yes | no>         # 有无针对解析函数的单元测试
evidence: |
  <1) 主评测路径调用链（哪条命令→哪个文件哪个函数→哪里发给 LLM→哪里读取回复）；
   2) 判定提取函数的逐字引用（≤ 25 行，含文件路径和行号）；
   3) 解析失败分支的逐字引用（含默认值/重试/异常处理）；
   4) 原始回复落盘处（或"没有"）；
   5) 提示词里对输出格式的约束原文（≤ 6 行，含路径）>
notes: <编码时拿不准的地方、多条路径并存时的取舍理由>
```

分类学（只能选这些；判据以**被主评测路径实际调用**的读取方式为准）：

| 代码 | 判据 |
|---|---|
| `whole_substring` | 对整条回复（可能 lower 后）做 `in` / `==` 关键词判断 |
| `first_json` | `json.loads(整条)` 或正则/字符串切片取**第一个** JSON 对象；`eval(text)` |
| `whole_regex` | 对整条回复做 `re.search/findall`（含取最后一个匹配的做法） |
| `prefix_regex` | 只看回复开头：`startswith`、`re.match`、第一行 |
| `final_channel` | 显式取推理标记（`</think>` 等）之后 / 最后一段 |
| `json_mode` | 请求层 `response_format: json_object` |
| `constrained` | `json_schema` / grammar / guided decoding |
| `logprob` | 不解析文本，用 token 概率/奖励模型打分 |
| `none` | 无文本判定解析（人工 / API 结构化字段） |

**易错点**：
- 仓库里常常同时存在"严格版"和"宽松版"解析；以主路径调用的为准（沿 CLI 入口/README 复现命令找调用链）。
- 有 `response_format` 但同时又对整条文本做子串兜底的：主类 `json_mode`，副类记兜底，failure_behavior 写 `default/mixed`。
- 判定 judge 是否真的输出"自由文本再解析"：如果用 OpenAI function calling 返回结构化参数，记 `constrained`（API 层约束）并在 notes 说明。
- 引用必须逐字（不许改写），行号从仓库快照里数；写完自查一遍"把引用贴回原文件能否对上"。

# P0: 已发表 LLM-as-judge harness 的判定提取普遍性审计 — 取样与编码协议

**目标**：回答两个问题：(1) 有多少比例的已发表 LLM-as-judge 评测代码用"脆弱"方式读取 judge 的判定（整段子串/首个 JSON/前缀正则），读不出时静默默认，且不落盘原始回复；(2) 这类解析在真实 judge 回复上的失效率/翻转率是多少（层二实测）。

**工作目录**：`judge_audit/`（repos/ 代码快照、papers/ 取样缓存、code/ 审计脚本、results/ 结果、corpus/ 层二语料）。

## 1. 取样（两个分层，分别报告）

### S1 影响力评测 harness
- 来源：GitHub 搜索 API（固定查询、`sort=stars&order=desc`，缓存原始 JSON 到 `papers/s1_search_<n>.json`，查询日期记录在案）。
- 纳入：仓库的用途是"用 LLM 对文本输出做自动评测"，且**代码中存在读取 judge 文本回复并转成判定/分数的逻辑**；星标 ≥ 300（或被广泛引用的基准官方实现）。
- 查询词（固定）："llm-as-judge"、"llm as a judge"、"llm judge evaluation"、"automatic evaluation llm judge"、"judge benchmark"。
- 目标 N ≈ 15–25。

### S2 近年论文带代码
- 来源一：OpenReview API（`api2.openreview.net`）搜索 "llm-as-judge"/"LLM judge"，venue 限 2024–2025 的 ACL/EMNLP/NAACL/ICLR/NeurIPS。
- 来源二：ACL Anthology 2024–2025（agent WebSearch 补充）。
- 纳入：论文声称用 LLM-as-judge 做主要评测指标，且有公开仓库且仓库包含 judge 判定提取代码。
- 取样：按论文标识符（anthology ID / OpenReview id）**字典序**取前 40 个满足条件者，保证确定性与可复现（排除原因逐条记录在 `papers/s2_screening.csv`）。

记录 PRISMA 式流程：识别 → 初筛（有无代码链接）→ 复筛（仓库里有无 judge 提取代码）→ 纳入。

## 2. 判定提取分类学（层一编码）

| 代码 | 含义 |
|---|---|
| `whole_substring` | 对整条回复做子串/关键词判断（`"violat" in text`、`if "yes" in output.lower()`） |
| `first_json` | 取整条回复里第一个 JSON 对象（`json.loads(整段)` 失败后 regex 找第一个 `{...}`） |
| `prefix_regex` | 只看回复开头/第一行/固定前缀的正则（`startswith`、`re.match`） |
| `final_channel` | 只读推理标记（`</think>` 等）之后的最终回答 |
| `json_mode` | 请求层 `response_format: json_object`（模型侧约束） |
| `constrained` | json_schema / grammar / guided decoding 约束解码 |
| `logprob` | token 概率/对数似然评分，不解析文本 |
| `multiple` | 多条回复多数字符串投票，其后仍归入上述某类 |
| `none` | 不解析文本（如 API 结构化字段、人工） |

每个仓库同时编码：
- **失败行为**：解析失败时 `retry` / `default:<值>` / `raise` / `skip`；
- **原始回复落盘**：是/否（有无 judge 原始回复写盘）；
- **提取测试**：有无针对解析函数的单元测试。

编码规则：以**仓库里实际被评测主流程调用的那个函数**为准（不是仓库里存在但不被调用的更稳版本）；引用文件路径与行号到 `results/audit.csv`。双人复核（第二编码者复核全部 S1 + 随机 20 个 S2）。

## 3. 层二：实测失效率（8–12 个代表性 harness）

- 对每个入选 harness：找到其 judge 提示词与目标 judge 模型；将提示词适配（最小改动）到 qwen4-max / glm-5.3（MaaS，费用小）+ 一个本地思考模型（可选），输入 ~100–200 条固定条目（来自 emergentRISK 任务 + 各 harness 自带的样例）；
- 收集原始回复落盘；
- 跑**它们自己的**解析函数（原样拷贝或忠实重实现，记录路径），对照"参考读取"（checker_v2 式最终通道读取 + 人工抽读 ≥ 50 条/设置）；
- 度量：`invalid` 率（解析失败）、`flip` 率（判定被翻转）、`default` 率（被静默默认）、reasoning 场景（思考模型无 parser 时）下的变化。

## 4. 立场声明

审计对象是**代码写法**，不是论文作者的疏忽清单；结果按"写法类别"汇总，逐仓库明细仅供复现。我们自己的 harness（emergentRISK v1）同样符合 `whole_substring`+`first_json`+`default` 三项，进表披露。

## 5. 取样执行记录（2026-12-04）

- S2 先从 OpenReview 帧入样：37 篇满足条件，去重后 35 个仓库（N=40 未满）。
- 之后 ACL Anthology 枚举（`papers/s2_acl.json`，68 篇带代码）作为帧扩展到达。为保持取样确定性，
  **不重抽**：S2 维持原 35 个；从"OpenReview ∪ ACL 按 paper_id 字典序"里补齐前 5 个未入样的条目至 N=40
  （`code/extend_s2.py` 记录选择）。ACL 全帧留存供后续扩展。

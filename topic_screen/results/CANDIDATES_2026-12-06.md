# AI safety 选题筛选：候选清单（2026-12-06）

要求：不考虑研究者已有背景，找出目前最容易出成果、最容易被顶会录取的 AI safety 选题。
这份清单分两部分：先是不依赖任何模型判断的**测量结果**，然后是在测量结果之上、由我（助手）给出的**候选题目**。
两部分要分开读：前者的数字都能从 `results/` 重新生成；后者是判断，依据只有标题和摘要级别的信息。

## 数据与口径

- **来源**：Paper Copilot 公开的逐年论文清单（`github.com/papercopilot/paperlists`）。ICLR 2025 / 2026 / 2027 是全量，含拒稿和撤稿；NeurIPS 2025 / 2026、ICML 2025 / 2026 只有录用稿。主会共 95,232 条记录。
- **分主题**：按作者自己填的关键词，31 个主题，正则在 `code/titles_by_keyword.py`。NeurIPS 2026 的清单里没有关键词，所以不在主题表里。
- **录用率**只能在 ICLR 算：分母是有效投稿（录用 + 拒稿 + 撤稿），不含 desk reject。ICLR 2025 基准 31.9%，ICLR 2026 基准 28.3%。区间是 95% Wilson 区间，z 是与当年基准的比较。
- **竞争增速** = ICLR 2027 投稿数（在审 + 撤稿）÷ ICLR 2026 有效投稿。会议整体是 **2.15 倍**，所以低于 2.15 说明该主题的份额在降，高于 2.15 说明比整体更挤。
- 没有调用任何模型，没有花钱。Apex-35B 的打分和回测都没有做。

## 一、测量结果

### 整体位置

| | ICLR 2025 | ICLR 2026 | ICLR 2027 在审 |
|---|---|---|---|
| 会议整体 | 11,607 篇 / 31.9% | 18,906 篇 / 28.3% | 33,229 篇 |
| 方向填 "alignment, fairness, safety, privacy, societal" | 1,046 / 32% | 1,609 / 26% | 2,602 |
| 关键词含 safety | 227 / 30% | 444 / 29% | 1,139 |

安全整体在 ICLR 略低于平均录用率，份额在降（9.0% → 8.5% → 7.6%；2027 的分子含撤稿，与前两年口径一致）。ICML 相反：safety 方向的录用数从 44 涨到 109，alignment 从 13 到 50，evaluation 从 38 到 121，而会议整体只涨 1.94 倍。

### 分主题（ICLR 2026 录用率；增速是 ICLR 2027 ÷ ICLR 2026，会议整体 2.15 倍）

**录用率显著高于平均，且竞争没有比整体更挤**

| 主题 | ICLR 2026 | 增速 | 其他会议录用 |
|---|---|---|---|
| 评测效度（benchmark validity / contamination / auditing） | 30 篇 / 47% [30–64]，z=+2.2 | 5.5 倍（166 篇） | ICML 8 → 10 |
| 安全对齐训练（refusal、fine-tuning attack） | 65 篇 / 40% [29–52]，z=+2.1 | 2.9 倍（186 篇） | NeurIPS 14；ICML 15 → 23 |
| 水印 / 溯源 / 指纹 | 124 篇 / 34% [26–43]，z=+1.4 | 2.9 倍（362 篇） | NeurIPS 31（8 篇 oral/spotlight）；ICML 19 → 41 |
| 机械可解释性 | 418 篇 / 31% [27–35]，z=+1.2 | 3.8 倍（1,590 篇） | NeurIPS 91；ICML 75 → 197 |

第一行的增速 5.5 倍看着高，但绝对量只有 166 篇，是这四行里最小的。

**录用率高于平均，但竞争白热化**

| 主题 | ICLR 2026 | 增速 | 备注 |
|---|---|---|---|
| AI control / 监控 / 可纠正性 | 23 篇 / 39% [22–59] | 4.0 倍（91 篇） | ICML 2 → 19；主力是前沿实验室 |
| reward hacking | 21 篇 / 38% [21–59] | 5.3 倍（112 篇） | ICML 2 → 14 |
| 自改进 / AI R&D | 57 篇 / 40% [29–53]，z=+2.0 | **17.2 倍（980 篇）** | 已经饱和 |
| LLM-as-a-judge | 87 篇 / 32% [23–43] | 4.7 倍（406 篇） | |
| scalable oversight / weak-to-strong | 21 篇 / 33% [17–55] | 3.6 倍（75 篇） | ICML 6 → 19 |

**录用率与平均相当，竞争增速接近会议整体**：人对 agent 的监督（55 篇 / 31%，2.3 倍）；jailbreak / red-teaming（198 篇 / 29%，2.0 倍）。

**录用率低于平均，或与平均相当但竞争远高于整体：不建议作为首选**

| 主题 | ICLR 2026 | 增速 | 原因 |
|---|---|---|---|
| agent 安全 / prompt injection | 45 篇 / 22% [13–36] | 7.4 倍（332 篇） | 两样都占 |
| 多智能体安全 | 23 篇 / 13% [5–32] | 5.2 倍（119 篇） | 录用率低 |
| guardrail / 内容审核 | 23 篇 / 17% [7–37] | 3.3 倍 | 录用率低 |
| 多模态 / 生成媒体安全 | 59 篇 / 17% [9–28]，z=−1.9 | 3.0 倍 | 录用率低 |
| 幻觉 / 校准 | 664 篇 / 26% [23–30]，z=−1.1 | 3.2 倍（2,098 篇） | 量大、略低于平均 |
| backdoor / 投毒 | 133 篇 / 13% [8–20]，z=−4.0 | 2.0 倍 | 录用率最低 |
| 对抗鲁棒性 | 614 篇 / 24% [21–28]，z=−2.1 | 1.8 倍 | 录用率低 |
| fairness | 176 篇 / 24% [19–31] | 1.2 倍 | 录用率低、在萎缩 |
| 治理 / 监管 / 审计 | 57 篇 / 26% [17–39] | 7.0 倍（397 篇） | 竞争远高于整体 |
| 风险 / 能力评测 | 17 篇 / 29% [13–53] | 8.3 倍（141 篇） | 与平均相当、竞争远高于整体 |

完整表（含 ICLR 2025、ICML 2025、oral/spotlight 数）在 `results/keyword_topic_table_2026-12-06.txt`，按会议方向的表在 `results/primary_areas_2026-12-06.txt`。

## 二、候选题目

排序依据三项：该主题已测得的录用率、竞争增速、拿到第一个结果要花多少算力和时间（第三项是我的估计）。
"是否已被占"只看了标题，没有读全文。

### 1. 安全评测和能力评测的效度审计

- **为什么排第一**：这是所有安全相关主题里录用率最高的一类（47%），成本最低（主要是 API 调用和统计），而且结果相对有把握：审计的范围够大，通常会找到问题。论文类型是"找出某类评测的系统性失效，并量化后果"。
- **已录用的样子**：ICML 2026 的 [A Coin Flip for Safety: LLM Judges Fail to Reliably Measure Adversarial Robustness](https://openreview.net/forum?id=RgnoWsmYBM)、[AgentSuite: Benchmark Auditing Pipeline](https://openreview.net/forum?id=2Exmr1eIKZ)、[CapBencher](https://openreview.net/forum?id=oCNT5PcMSQ)、spotlight [Adaptive Testing for LLM Evaluation](https://openreview.net/forum?id=ItJEC1Mk0V)；ICLR 2026 的 [Preference Leakage: A Contamination Problem in LLM-as-a-judge](https://openreview.net/forum?id=grIvSXVJ65)。
- **在审的竞品**（ICLR 2027）：通用的 agent 基准审计已经有好几个（Automated Benchmark Auditing for AI Agents and LLMs、BenchJack、HackDetect），还有 Accepted but Invalid、Benchmark Graders Miss What Agents Leave Behind、Before LLM Measurements Can Disagree: Auditing Output Admissibility Across Systems、Evaluating Model Capabilities After Benchmark Saturation。通用角度不用再做了。
- **可切入的假设（未验证）**：审计刚出现、还没人审过的一类——AI R&D 和自改进能力的基准。AstaBench 已录用（ICLR 2026 oral），RSIBench、AI4AI-Bench、RSI-Index、RSIBench-Code / Data 都在审。这类分数以后会被用来支撑安全框架里 "AI R&D" 能力阈值的判断，但分数是否真的对应研究能力、不同基准之间是否一致、评分器错多少，目前没人量过。
- **成本**：以 API 和统计为主。要跑的基准里，RSIBench 一类只需 API；AI4AI-Bench 一类要 B300 级 GPU，做不了。

### 2. 安全对齐训练的行为分析

- **数据**：40%，z=+2.1；增速 2.9 倍，是录用率高的几个主题里竞争最缓的；NeurIPS 和 ICML 都有录用。
- **已录用的样子**：结论清晰的分析论文，而不是多两个点的方法。NeurIPS 2025 的 [LLMs Encode Harmfulness and Refusal Separately](https://openreview.net/forum?id=zLkpt30ngy)、[LLM Safety Alignment is Divergence Estimation in Disguise](https://openreview.net/forum?id=axlGOT58e8)；ICLR 2026 的 [Superficial Safety Alignment Hypothesis](https://openreview.net/forum?id=9yS40pO1RF)、[Deep Ignorance: Filtering Pretraining Data Builds Tamper-Resistant Safeguards into Open-Weight LLMs](https://openreview.net/forum?id=xcf0QcTcGS)。
- **竞品**：按标题能匹配到 185 篇在审，多数是方法论文。良性微调导致安全退化、持续学习里的安全缺口、压缩后探测失效，这些角度都已经有在审稿。
- **进入条件**：能在 1–8B 开源模型上做微调的算力（一张 H200 够）；结论必须是别人没覆盖的训练设置，或者审稿人没想到的现象。
- **成本**：6–10 周。

### 3. Reward hacking

- **数据**：38%；ICLR 2026 有一篇 oral（[Is it Thinking or Cheating? Detecting Implicit Reward Hacking by Measuring Reasoning Effort](https://openreview.net/forum?id=Gk7gLAtVDO)），NeurIPS 2025 有一篇 spotlight（[Inference-Time Reward Hacking in Large Language Models](https://openreview.net/forum?id=hSX7Dd8dxy)）；ICML 录用 2 → 14。
- **竞品**：ICLR 2027 有 112 篇在审。RLVR 的验证器错误、rubric-based RL、judge 被刷、Best-of-N、coding RL、多模态 RL、self-play judge、多 agent 之间传递，常见设置基本都有人。
- **进入条件**：手里已经有 RL 训练流水线，并且有一个新的优化设置。没有这两样，不建议进。
- **成本**：4–8 周，小模型 RL。

### 4. AI control / 监控

- **数据**：39%；2026 各会议里有 oral 级别的录用：[Reliable Weak-to-Strong Monitoring of LLM Agents](https://openreview.net/forum?id=WV7xIboTDK)（ICLR oral）、[Monitoring Monitorability](https://openreview.net/forum?id=b82fgbMVpz)（ICML spotlight）、[CTRL-ALT-DECEIT](https://openreview.net/forum?id=XBMjXb6f4w)（NeurIPS spotlight）；ICML 2 → 19。
- **竞品**：ICLR 2027 这组关键词 91 篇，另有大量不含这些关键词的监控论文。监控被规避、合谋、误报、零检出的统计含义、shutdown 评测、AI R&D 破坏评测、agent 改自己的 trace、交互式监控，都有在审稿。
- **判断**：录用率高，但主力是能用到旗舰模型的实验室。独立团队适合做开源模型上的复现，再加一个新领域。
- **成本**：API 加小模型，4–8 周。

### 5. 水印 / 溯源 / 指纹

- **数据**：34%，z=+1.4；NeurIPS 2025 录用的 31 篇里 8 篇是 oral/spotlight；ICLR 2026 至少三篇 oral，例如 [Every Language Model Has a Forgery-Resistant Signature](https://openreview.net/forum?id=vLFqOoMBol)、[LLM DNA](https://openreview.net/forum?id=UIxHaAqFqQ)。
- **性质**：偏治理技术（可追溯、第三方验证），不属于失控风险研究。
- **在审的新方向**：agent 行为水印（AgentMarkArena）、agent 证据溯源（AgentXRay、AuditGym）、蒸馏谱系（DistillTrace 等）。这一支刚开始出现，比其他方向早。
- **成本**：API 加统计或密码学，6–10 周。

### 6. Scalable oversight / weak-to-strong；7. 人对 agent 的监督

两个都是录用率略高于平均、绝对量小的题目（分别 75 篇和 124 篇在审）。前者在审的主流已经转向 on-policy distillation，属于能力研究；监控方向有 LEASH、co-trained monitors。后者需要人类被试，周期长，但竞争最薄。

## 三、这份清单不能回答的

- 关键词是作者自己选的标签，不完全等于研究内容；主题之间有重叠；样本小的主题（n < 30）录用率波动很大。
- 录用率是某一类论文过去的比例，不是一篇新论文被录用的概率。AI control 的 39% 来自能用到旗舰模型的团队，换一个团队不成立。
- NeurIPS 和 ICML 的拒稿不公开，只能看录用数，算不出录用率。NeurIPS 2026 没有关键词，没进主题表。
- ICLR 2027 的结果还没出。"在审"只说明有人在做，不说明会被录用。
- 31 个主题同时比较，总会有几个 z 值超过 2 是碰巧的。
- 候选题目的"空缺"是从标题看出来的，没有读那些论文的全文。动手之前要先把最近的几篇读完。
- 录用率不等于重要性。这份清单回答的是"容易被录取"，不是"最值得做"。

## 复现

见同目录 `README.md`。

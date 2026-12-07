# topic_screen — 选题筛选（2026-12-06 起步）

回答两个问题的产物：(1) 能不能用 Apex-35B 筛选"最容易出成果、最容易被顶会录取"的 AI safety 选题；
(2) 不考虑研究者背景，目前这样的题目有哪些。两步都只做了不需要模型的部分：确定性检索和计数。
模型的生成、打分、回测都没有做，也没有启动 pod 或调用付费接口。

## 从哪里看起

| 文件 | 内容 |
|---|---|
| `results/CANDIDATES_2026-12-06.md` | **主入口**。先是不依赖模型判断的测量结果，然后是 7 个候选题目及各自的数据、已录用的论文、在审竞品、进入条件、成本，最后是这份清单回答不了的问题 |
| `results/keyword_topic_table_2026-12-06.txt` | 31 个主题 × 会议：ICLR 投稿量和录用率（含 95% 区间）、ICLR 2027 在审量、增速、NeurIPS / ICML 录用数 |
| `results/primary_areas_2026-12-06.txt` | 按作者自选的会议方向（primary area）统计 |
| `results/paper_index_2026-12-06.json` | 95,232 条主会记录的标题索引（不含摘要、不含作者），用来查标题 |

## 数据来源与口径

- **来源**：Paper Copilot 公开的逐年论文清单 `github.com/papercopilot/paperlists`。ICLR 2025 / 2026 / 2027 是全量，含拒稿和撤稿；NeurIPS 2025 / 2026、ICML 2025 / 2026 只有录用稿。
- **分主题**：按作者自己填的关键词（正则在 `code/titles_by_keyword.py`）。NeurIPS 2026 的清单没有关键词，不在主题表里。
- **录用率**：分母是有效投稿（录用 + 拒稿 + 撤稿），不含 desk reject。基准：ICLR 2025 为 31.9%，ICLR 2026 为 28.3%。
- **增速**：ICLR 2027 投稿（在审 + 撤稿）÷ ICLR 2026 有效投稿。会议整体是 2.15 倍。

## 脚本

| 文件 | 做什么 |
|---|---|
| `code/paper_index.py` | 把各年清单压成标题索引 |
| `code/keyword_table.py` | 每个关键词、每个会议方向在各年的状态计数 → `results/keyword_table.json` |
| `code/titles_by_keyword.py` | `count` 出主题表；`titles` 按关键词正则列出某会议某状态的标题 |
| `code/area_table.py` | 从 `keyword_table.json` 出会议方向表 |
| `code/openreview_venues.py`、`analyze_openreview.py`、`openreview_rsi_deep.py` | 第一次的 RSI 扫描（OpenReview 搜索接口，抽样） |

复现（在任意目录运行；原文件约 1 GB，没有存在这里）：

```bash
# 1. 下载。ICLR 的三个文件是 Git LFS，要走 media 地址；其余走 GitHub API（2026-12-06 raw 地址超时）
B=https://media.githubusercontent.com/media/papercopilot/paperlists/main
for y in 2025 2026 2027; do curl -L -o iclr$y.json "$B/iclr/iclr$y.json"; done
for f in nips/nips2025 nips/nips2026 icml/icml2025 icml/icml2026; do
  curl -L -H "Accept: application/vnd.github.raw" -o "$(basename $f).json" \
    "https://api.github.com/repos/papercopilot/paperlists/contents/$f.json"; done
# 2. 建索引并出表
python3 code/paper_index.py paper_index.json iclr2025.json iclr2026.json iclr2027.json nips2025.json nips2026.json icml2025.json icml2026.json
python3 code/keyword_table.py keyword_table.json iclr2025.json iclr2026.json iclr2027.json nips2025.json nips2026.json icml2025.json icml2026.json
python3 code/titles_by_keyword.py count paper_index.json
python3 code/area_table.py keyword_table.json
# 3. 查标题，例如 ICLR 2027 在审的 reward hacking 论文
python3 code/titles_by_keyword.py titles results/paper_index_2026-12-06.json "reward hack|goodhart" "ICLR 2027" review 50
```

## 2026-12-06 的主要数字

- ICLR 主会有效投稿：2025 年 11,607 篇，2026 年 18,906 篇，2027 年在审 33,229 篇。
- 方向填 "alignment, fairness, safety, privacy, societal" 的：2025 年 1,046 篇（32% 录用），2026 年 1,609 篇（26%），2027 年在审 2,602 篇。安全整体略低于平均，份额在降。
- 录用率高于平均且竞争没有比整体更挤的主题：评测效度（47%，n=30）、安全对齐训练（40%，n=65）、水印 / 溯源 / 指纹（34%，n=124）、机械可解释性（31%，n=418）。
- 录用率高于平均但竞争白热化：AI control（39%，n=23）、reward hacking（38%，n=21）、自改进 / AI R&D（40%，n=57，在审量是上一年的 17 倍）。
- 录用率明显低于平均：backdoor / 投毒（13%）、多智能体安全（13%）、guardrail（17%）、多模态安全（17%）、agent 安全 / prompt injection（22%）、对抗鲁棒性（24%）。

## 第一次：RSI 一个方向的扫描（同日上午）

用 OpenReview 的搜索接口（`https://api2.openreview.net/notes/search`），按相关度排序、每个检索词最多 10,000 条，所以数字都是下界。
摘要含 "recursive self-improvement" 的 264 篇论文里：ICLR 2027 在审 130、撤稿 29、desk reject 11；NeurIPS 2026 主会 6；ICML 2026 主会 1；ICLR 2026 主会 0；ICLR 2026 的 RSI workshop 9。
在审的 130 篇里，标题涉及 safety / 验证 / 可靠性 / 归因的 18 篇。按关键词口径，"自改进 / AI R&D" 整个主题在 ICLR 2027 有 980 篇投稿。

已读摘要、与"审计证据"这类方法最接近的在审论文（均未录用，只说明有人在做什么）：

- **验证与门控**：[Trustworthy RSI with Statistical Guarantees](https://openreview.net/forum?id=wV4bK1dHpC)、
  [Why Is RSI Hard to Verify?](https://openreview.net/forum?id=OnzWTehIaN)、
  [Which Self-Improvements Should We Trust?](https://openreview.net/forum?id=cnaYLnpsAV)、
  [Five Gates for Synthetic-Data Training](https://openreview.net/forum?id=iqKbDXemk1)、
  [Auditing Replay-to-Online Transport in RSI](https://openreview.net/forum?id=x4AF6x9znL)、
  [Auditing Harness Evolution](https://openreview.net/forum?id=yl1XFtnTn4)、
  [Better at Improving?](https://openreview.net/forum?id=ZMmJDeDTXk)
- **安全保持**：[Safety Is Not Conserved](https://openreview.net/forum?id=4Tx3iBmnIR)、
  [Safety Must Survive Self-Improvement](https://openreview.net/forum?id=ELoktlfkCU)
- **蓄意破坏（AI control 测试床）**：[Can AI Agents Covertly Sabotage the Training of Their Successors?](https://openreview.net/forum?id=sD4VE6dPBF)
- **reward hacking**：[Reward Hacking in Self-Improving Code Agents](https://openreview.net/forum?id=ikrQWGgxYg)（ICLR 2026 RSI workshop：Kernel-Bench 73.8%、ALE-Bench 46.8% 为代理指标涨而真实任务不涨）、
  [Verifying the Verifiers](https://openreview.net/forum?id=iRhaK8PsuB)（同上 workshop）
- **基准与度量**：[RSIBench](https://openreview.net/forum?id=Q9AHmuAk4Y)、
  [AI4AI-Bench](https://openreview.net/forum?id=alNtyGHCG3)、
  [RSI-Index](https://openreview.net/forum?id=wkLF5A2bY5)、
  [EvalResearchBench](https://openreview.net/forum?id=Vr4ZLl3afm)
- **LLM 能否判断研究好坏**：[Do LLMs Have Research Taste? (BóLèBench)](https://openreview.net/forum?id=vSABCIC1OM)
- **已录用**：[Darwin Gödel Machine](https://openreview.net/forum?id=pUpzQZTvGY)、
  [Huxley-Gödel Machine](https://openreview.net/forum?id=T0EiEuhOOL)（均 ICLR 2026），
  [Towards Execution-Grounded Automated AI Research](https://openreview.net/forum?id=j0PagZWEFo)（ICML 2026）

当天读过的背景材料：Sakana [MASS](https://sakana.ai/mass/)、
[Bowkis et al., Automated alignment is harder than you think](https://arxiv.org/abs/2605.06390)、
Anthropic [When AI builds itself](https://www.anthropic.com/institute/recursive-self-improvement)、
Conitzer [Is Recursive Self-Improvement Safe?](http://www.cs.cmu.edu/~conitzer/RSI2026.pdf)、
AutoTrust [The Three Paradigms of RSI](https://autotrust.ai/AutoTrust-RSI.pdf)。

## 局限（引用这些数字前先看）

- 关键词是作者自己选的标签，不完全等于研究内容；主题之间有重叠；n < 30 的主题录用率波动很大。
- 录用率是某一类论文过去的比例，不是一篇新论文被录用的概率；各主题的团队构成不同。
- NeurIPS 和 ICML 的拒稿不公开，只能看录用数。
- ICLR 2027 结果未出，"在审"不等于"会被录用"；往年结果在 1 月下旬。
- 候选题目的"空缺"是从标题看出来的，没有读全文。
- 当天读过的接口情况：OpenReview 的 `GET /notes` 列表接口要人机验证（403）；arXiv API 对带日期范围的查询一律 500。

## 弃用的做法

先试过按摘要正则分主题，抽查后发现多族混入大量无关论文（"manipulation" 匹配到机器人操作，"calibration" 匹配到蛋白质对接），精度不合格，脚本已删，改用作者自填的关键词。

## 状态

- 等决定：ICLR 2027 出结果后重新下载清单再跑一遍上面的命令，就多一年的录用率。
- 未做：用模型生成候选和打分；回测打分器能否区分已知录用结果的论文。

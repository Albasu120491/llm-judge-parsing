# 根目录导览（2026-12-05 整理后）

这个项目现在有六块东西，外加本说明。

| 目录 | 是什么 |
|---|---|
| `silent_verdicts/` | **正在写的论文**（Silent Verdicts）。骨架在 `SKELETON.md`，英文稿以后也放这里 |
| `judge_audit/` | 论文的主实验：62 个已发表评测仓库的判定提取审计 + 机制实验 + 真实数据后果实验。入口：`results/AUDIT_REPORT.md`（可用 `code/make_audit_report.py` 一键重生成）、协议在 `PROTOCOL.md` |
| `p0_extension/` | 论文第 6 节的案例研究（emergentRISK）：三处 harness 缺陷、三标注者人工共识、检查器重跑。入口：`CORRECTION_2026-12-04.md` 和 `RERUN_SUMMARY_2026-12-04.md`；重跑数据在 `rerun/` |
| `emergentRISK/` | 案例研究对应的 harness 代码（已修复，`checker_v2.py`）与原始运行数据 `ma_runs/`；第一版代码封存在 `v1_archive/` |
| `api_runs/` | 跑 API 模型的脚本。⚠️ 里面有 MaaS 的 key，**实验结束后轮换** |
| `topic_screen/` | 选题筛选，2026-12-06。ICLR 2025–2027、NeurIPS/ICML 2025–2026 共 95,232 条主会记录，按作者关键词分 31 个主题算录用率和竞争增速；另有 RSI 方向的单独扫描。未调用模型。入口：`topic_screen/README.md`；候选题目在 `topic_screen/results/CANDIDATES_2026-12-06.md` |

12 月 2 日那条 Apex-35B 自动研究流水线的全部交付物（论文、结果、脚本、日志）已整体移入 `apex35b_study/`，内容未动。当天及之后的作废、失败文件都在 `p0_extension/_superseded_2026-12-04/` 里，有 README 说明来源。

删掉的东西只有三类：各处缓存（`__pycache__`、`.DS_Store`）、可以用脚本重新生成的打包文件（`p0_bundle.tar.gz`）、以及经 md5 逐文件核对与 `emergentRISK/ma_runs/` 完全一致的五个传输用 tar 包。其余一律保留或归档，没有静默丢数据。

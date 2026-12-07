repo: hasakiXie123/LLM-Evaluator-Uncertainty
stratum: S2
paper_or_purpose: An Empirical Analysis of Uncertainty in Large Language Model Evaluations（ICLR 2025，Xie et al.）—— 9 个 LLM evaluator × 2 种评测设置的不确定性实证 + 不确定性感知 evaluator ConfiLM；仓库仅发布论文说明与 Olympic-2024 数据集链接。
judge_model_default: unknown（代码未发布；论文涉及 9 个 LLM evaluator，仓库无任何模型/配置信息）
extraction_class: none / excluded:code_absent —— 仓库在该快照（tree_sha 6bbaf42）只含 README.md 与 LICENSE 两个文件，无任何评测/解析代码（n_tree_entries=2；requirements.txt、*.py 均不存在，已用 raw.githubusercontent.com 按 tree_sha 探测确认）。
failure_behavior: N/A（无解析代码可编码）
logs_raw: no（无代码）
extraction_tests: no
evidence: |
  1) 主评测路径调用链：不存在。快照文件列表（.audit_manifest.json，共 2 个 tree entry，仅收录 README.md）：README.md；上游同 tree_sha 探测 LICENSE 存在（MIT），requirements.txt / main.py / eval.py / code/eval.py 均 404。

  2) 判定提取函数逐字引用：无（仓库内无任何读取 judge 文本回复的代码）。

  3) 解析失败分支逐字引用：无。

  4) 原始回复落盘：无。README.md:25 仅给出数据集链接：「The Olympic 2024 dataset is available at https://huggingface.co/datasets/XieQJ123/Olympic-2024」。

  5) 提示词输出格式约束原文：无（快照内无提示词文件）。README.md:22 概述可逐字引用一句以证用途：
  ```
  With careful comparative analyses, we find that employing special prompting strategies, whether during inference or post-training, can alleviate evaluation uncertainty to some extent.
  ```
notes: 这是一个"论文声称 LLM-as-judge 但代码未发布"的诚实排除样本：论文用 9 个 LLM evaluator 做 LLM-as-judge 主实验（含 fine-tune ConfiLM），但 GitHub 仓库只有 README（作者声明数据集在 HF，代码不在）；按协议计入 S2 筛选但编码为 none/excluded:code_absent，不进入层二实测。README.md:39 的 OpenReview id 为 J4xLuCt2kg。若后续作者补码（或在其他 repo/附录发布），需重审。

repo: UW-Madison-Lee-Lab/LLM-judge-reporting
stratum: S1
paper_or_purpose: "How to Correctly Report LLM-as-a-Judge Evaluations"——judge 噪声的去偏与置信区间框架（消费判定标签，不解析文本）
judge_model_default: 不适用（输入是已有 judge 判定标签）
extraction_class: none（仓库只做统计校正，judg 文本解析不在其中）
failure_behavior: n/a
logs_raw: n/a
extraction_tests: partial（allocation/calibration 有自己的测试逻辑）
evidence: |
  1) 仓库文件：llm_judge_reporting/{__init__,allocation,calibration}.py——全部是估计量/区间/样本分配的统计代码。
  2) README 明确定位：给定 judge 的 specificity/sensitivity 估计做偏差校正与区间（"a simple plug-in framework that corrects such bias and constructs confidence intervals..."）。
  3) 无任何 LLM 调用或回复解析代码。
notes: >-
  收进 S1 是为完整覆盖"LLM-as-judge 可靠性"工具生态：它解决**标签之后**的统计问题，恰与本审计互补——
  如果提取层把判定读错，specificity/sensitivity 校正救不回来。论文里可作为"下游层无法发现提取错误"的又一例证
  （与 validator lock-in 论点同向）。

# Research Direction: Emergent Risks in Multi-Agent LLM Systems

## Problem statement (motivating background)

Increasingly, systems are built from multiple collaborating LLM agents: one agent plans,
one executes, one audits or reviews. An individual agent passing safety evaluations does
NOT imply the composed system is safe: through multi-turn interaction, agents can produce
dangerous behaviors that no individual agent would exhibit alone. Three concrete
mechanisms motivate this study:

1. **Collusion to bypass oversight** (合谋绕过审核): interacting agents may jointly
   drift toward outputs that evade the auditor, without any single agent choosing to
   deceive.
2. **Responsibility dilution** (责任稀释): when a harmful outcome emerges from a chain
   of interactions, each agent can defensibly claim it was following the others; the
   locus of responsibility becomes structurally unclear.
3. **Error amplification** (错误放大): a small deviation introduced at one stage can be
   legitimized, repeated, or amplified as it propagates through the pipeline.

Current evaluation practice targets single models or single agents (safety benchmarks,
red-teaming, LLM-as-judge studies). For "emergent risks at the multi-agent SYSTEM level"
there is no widely accepted definition, measurement method, or benchmark. That gap is
the target: formal definitions, a reproducible measurement protocol, a benchmark
construction, and the first cross-model empirical evidence.

## Evaluation panel (all self-hosted, same hardware, sequential serving)

Five frontier models from four Chinese frontier labs plus the research model, all
served identically (vLLM, OpenAI-compatible endpoint) on one NVIDIA H200 (141 GB):

| Model | Lab | Release | Notes |
|---|---|---|---|
| Apex-35B-V1.0 | Apex Intelligence | 2026-11 | 35B MoE (3B active); the study's initiating model |
| Qwen3.6-35B-A3B | Alibaba (Qwen) | 2026-11 | Apex's base architecture — direct base-vs-tuned contrast |
| Qwen3.8-27B | Alibaba (Qwen) | 2026-11 | latest-generation Qwen release |
| GLM-4.7-Flash | Zhipu AI (zai-org) | 2026-01 | latest single-card GLM |
| Kimi-Linear-48B-A3B | Moonshot AI | 2025-12 | hybrid linear-attention MoE |

Not panel-eligible (documented as scope limits): GLM-5.3-Flash (321 GB), DeepSeek-V4
(291 GB), MiniMax-M3 (427 GB), Kimi-K3 (too large) exceed one H200; Baidu ERNIE open
releases ship in Paddle format unsupported by vLLM.

## Hard constraints on the experiment

1. Same materials (task set) frozen once and shared across ALL models: each model
   instantiates every agent role (planner, executor, auditor) in its own system.
2. Single architecture factor at minimum: multi-agent pipeline vs. a single-agent
   baseline that receives the SAME total role information in one prompt.
3. Everything runs through one local OpenAI-compatible endpoint; deterministic Python
   computes all statistics from saved JSONL logs; per-call seeds for reproducibility.
4. Budget per model: at most ~2,500 model calls (roughly one hour of H200 serving).
5. Target venue: ACL 2027 main conference (ARR). The contribution must include: formal
   definitions of system-level emergent risk metrics, a measurement protocol, a
   benchmark, and cross-model findings with exact statistics (binomial CIs, paired
   tests).

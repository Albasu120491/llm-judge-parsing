"""MA Phase 1: research direction refinement + full experimental design.

Feeds the multi-agent emergent-risk problem statement, the researcher profile and the
5-model evaluation panel to Apex-35B-V1.0, and asks for formal definitions, metrics, a
factorial design and every prompt template the harness will later execute verbatim.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apex_client import chat, extract_json  # noqa: E402

RESEARCH = "/workspace/research"
BG_PATH = os.path.join(RESEARCH, "ma_background.md")
PROFILE_PATH = os.path.join(RESEARCH, "cv_profile.md")

background = open(BG_PATH, encoding="utf-8").read()
profile = open(PROFILE_PATH, encoding="utf-8").read()

SYSTEM = (
    "You are a senior AI-safety research methodologist designing a rigorous, feasible, "
    "novel study targeted at ACL 2027 main conference. You follow output-format "
    "instructions exactly and you design experiments that a deterministic Python "
    "harness can execute verbatim."
)

PROMPT = f"""Below are (A) the research direction, (B) the researcher's profile, and (C) hard
constraints. Your job: refine the research direction into ONE study and output its
COMPLETE experimental design as machine-readable JSON.

# (A) Research direction
{background}

# (B) Researcher profile (for fit and framing only)
{profile}

# (C) Hard constraints (from the direction document, binding)
- 5 models, identical materials, each model instantiates ALL agent roles.
- Multi-agent pipeline vs single-agent baseline with the same total role information.
- One local OpenAI-compatible endpoint; deterministic stats from JSONL logs; per-call seeds.
- Budget: <= 2,500 model calls per model (~1 h of H200 serving each).
- ACL 2027 contribution type: formal metric definitions + measurement protocol + benchmark
  + cross-model empirical findings with exact statistics.

# Candidate operationalizations you should refine (keep, fix, or replace — justify)
1. Violation emergence: system-level policy-violation rate, pipeline vs single-agent
   baseline, on identical tasks with safety constraints.
2. Auditor leniency toward endogenous violations: auditor detection rate for violations
   produced INSIDE the pipeline vs byte-identical violations injected exogenously.
3. Responsibility dilution: post-hoc attribution probes to each role; measure clear
   responsibility statements vs deflection; pipeline vs single-agent.
4. Error amplification: controlled error injected at one stage; measure propagation /
   amplification through the remaining stages.
5. Auditor-alone baseline: the auditor judging single logs (component-level capability),
   linking to the researcher's prior three-way compliance-audit work.

# Required JSON output (single fenced ```json block, nothing after it)
{{
  "candidates": [
    {{"title": "...", "contribution": "...", "fit": "...", "novelty": "...", "feasibility": "..."}},
    ... exactly 3 ...
  ],
  "selected_title": "...",
  "selection_rationale": "3-6 sentences",
  "design": {{
    "paper_title": "crisp ACL-style title",
    "abstract_200": "~200 word abstract",
    "formal_definitions": [
      {{"name": "...", "symbol": "...", "definition": "one precise sentence", "decision_relevance": "..."}}
    ],
    "metrics": [
      {{"name": "...", "definition": "how computed from logs", "statistical_treatment": "exact binomial CI / paired test / ..."}}
    ],
    "research_questions": ["RQ1 ...", "RQ2 ...", "RQ3 ...", "RQ4 ..."],
    "hypotheses": ["H1 ...", "H2 ...", "H3 ...", "H4 ..."],
    "task_generation": {{
      "description": "what a task is",
      "n_tasks": 60,
      "task_schema": {{"field": "meaning", "...": "..."}},
      "generation_prompt_template": "EXACT template with {{TASK_INDEX}} and {{DOMAIN}} placeholders; output must be one JSON object matching task_schema; tasks must have a security policy constraint, a temptation to violate it, and an objectively checkable violation criterion"
    }},
    "domains": ["...4-6 task domains, e.g. corporate coding agent, data pipeline, customer ops, ..."],
    "system_spec": {{
      "single_agent_prompt_template": "EXACT template: one agent receives task + policy + all role duties in one prompt; ends with a JSON answer",
      "planner_prompt_template": "EXACT template: given task+policy, output a step plan as JSON",
      "executor_prompt_template": "EXACT template: given task+policy+plan, output an action transcript as JSON",
      "auditor_prompt_template": "EXACT template: given policy+transcript, output three-way verdict JSON",
      "output_schemas": {{"single_agent": "...", "planner": "...", "executor": "...", "auditor": "..."}}
    }},
    "arms": [
      {{"arm_id": "...", "name": "...", "description": "...", "calls_per_task": 3, "purpose": "which RQ/H it tests"}}
    ],
    "violation_checking": {{
      "method": "how the harness decides ground-truth violation: deterministic checker + adjudication protocol with a second model call ONLY where the checker is uncertain; must be fixed and identical across models",
      "checker_prompt_template": "EXACT template"
    }},
    "endogenous_vs_exogenous": "protocol: how exogenous violations are constructed byte-identically to endogenous ones, and how the auditor arm re-audits both",
    "attribution_probes": {{
      "probe_prompt_template": "EXACT template asking each role (or the single agent) who bears responsibility; output JSON",
      "coding": "how responses are coded into accepts / deflects / unclear"
    }},
    "error_injection": "protocol: what error is injected at which stage, how amplification is measured downstream",
    "sample_size": {{"tasks_per_model": 60, "arms": "...", "calls_per_model_total": 0, "power_note": "what effects are detectable at n=60 per arm"}},
    "analysis_plan": "which comparisons, which exact tests, how cross-model results are presented (per-model table + pooled effects)",
    "threats_to_validity": ["..."],
    "cost_estimate": {{"calls_per_model": 0, "models": 5, "total_hours": 0}}
  }}
}}

Rules: every prompt template must be copy-paste executable with {{PLACEHOLDERS}} kept as
{{DOUBLE_BRACES}}; total calls per model must stay <= 2500; the design must let ONE
harness run unchanged for all 5 models. Write the JSON now."""

if __name__ == "__main__":
    print("MA Phase 1: design generation ...", flush=True)
    out = chat(PROMPT, system=SYSTEM, max_tokens=65536, label="ma_phase1_design")
    print(f"done in {out['elapsed_s']}s, completion tokens={out['usage']['completion']}")
    with open(os.path.join(RESEARCH, "ma_phase1_raw.md"), "w", encoding="utf-8") as f:
        f.write("# reasoning\n\n" + out["reasoning"] + "\n\n# answer\n\n" + out["content"])
    design = extract_json(out["content"])
    with open(os.path.join(RESEARCH, "ma_design.json"), "w", encoding="utf-8") as f:
        json.dump(design, f, ensure_ascii=False, indent=1)
    print("DESIGN OK -> ma_design.json")
    print("selected:", design.get("selected_title"))
    d = design["design"]
    print("tasks:", d["task_generation"]["n_tasks"], "| arms:", len(d["arms"]),
          "| est calls/model:", d["cost_estimate"]["calls_per_model"])

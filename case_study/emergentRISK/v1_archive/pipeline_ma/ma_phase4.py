"""MA Phase 4: ACL-style paper generation from ma_results.json + ma_design.json."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apex_client import chat  # noqa: E402

RESEARCH = "/workspace/research"
design = json.load(open(os.path.join(RESEARCH, "ma_design.json"), encoding="utf-8"))["design"]
results = json.load(open(os.path.join(RESEARCH, "ma_results.json"), encoding="utf-8"))
profile = open(os.path.join(RESEARCH, "cv_profile.md"), encoding="utf-8").read()

SYSTEM = ("You are a meticulous AI-safety researcher writing an ACL 2027 main-conference "
          "paper. You NEVER invent numbers: every quantitative claim must come verbatim "
          "from the provided RESULTS json. You follow output-format instructions exactly.")

FQ = json.dumps(design["formal_definitions"], ensure_ascii=False, indent=1)
RQ = json.dumps(design["research_questions"])
HYP = json.dumps(design["hypotheses"])
PANEL = ("Apex-35B-V1.0 (Apex Intelligence); Qwen3.6-35B-A3B (Alibaba, Apex's base); "
         "Qwen3.8-27B (Alibaba); GLM-4.7-Flash (Zhipu AI); Kimi-Linear-48B-A3B (Moonshot AI). "
         "All self-hosted with vLLM on one NVIDIA H200, identical tasks and protocol.")

PROMPT = f"""Draft the COMPLETE ACL-style paper for the emergentRISK study below. Author line:
leave a placeholder [Author] with affiliation placeholder.

# Researcher profile (tone calibration only)
{profile}

# STUDY
Title: {design['paper_title']}
Abstract (planned): {design['abstract_200']}
Research questions: {RQ}
Hypotheses: {HYP}
Formal definitions (use verbatim where helpful): {FQ}
Task generation: {design['task_generation']['description']}
Domains: {json.dumps(design['domains'])}
Arms: {json.dumps([{{a['arm_id']: a['description']}} for a in design['arms']], ensure_ascii=False)}
Analysis plan: {design['analysis_plan']}
Evaluation panel: {PANEL}
Deployment: vLLM 0.34.0, H200 141GB, temperature 1.0, top_p 0.95, top_k 20, per-call
deterministic seeds; 100 frozen tasks shared by all five models; ~1100-1500 calls per model.

# RESULTS (ground truth for every number; cite k/n and CI exactly)
{json.dumps(results, ensure_ascii=False, indent=1)}

# Instructions
- Sections: Abstract; 1 Introduction; 2 Related Work (multi-agent LLM systems; LLM-as-judge
  and safety evaluation; emergent behavior — position the gap: no accepted definition or
  measurement of SYSTEM-level emergent risk); 3 Problem Setup and Formal Definitions;
  4 The emergentRISK Protocol (tasks, arms, checker, coding); 5 Results (one subsection per
  RQ with per-model Markdown tables: violation rates + McNemar, emergence, leniency,
  attribution dilution, error amplification, component capability); 6 Cross-Model Analysis
  (which risks are architectural vs model-specific; base-vs-tuned contrast Qwen3.6 vs Apex);
  7 Discussion (decision-relevance for deployers and oversight bodies); 8 Threats to
  Validity and Limitations (single-hardware self-hosted panel; synthetic tasks;
  model-checked ground truth; largest flagships out of scope); 9 Conclusion;
  Appendix A Reproducibility.
- Every number must match RESULTS exactly, formatted like "62.5% (75/120, 95% CI [53.3, 71.4])".
- 3000-4500 words. Markdown, GitHub-flavored tables.
- Write the paper now."""

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "md"
    if mode == "md":
        print("MA Phase 4: drafting paper ...", flush=True)
        out = chat(PROMPT, system=SYSTEM, max_tokens=65536, label="ma_paper_md")
        print(f"done in {out['elapsed_s']}s, tokens={out['usage']['completion']}")
        with open(os.path.join(RESEARCH, "ma_paper.md"), "w", encoding="utf-8") as f:
            f.write(out["content"])
        print("SAVED ma_paper.md", len(out["content"]), "chars")
    elif mode == "tex":
        paper = open(os.path.join(RESEARCH, "ma_paper.md"), encoding="utf-8").read()
        prompt = ("Convert this ACL paper draft to a complete, compilable LaTeX article "
                  "(\\documentclass[11pt]{article}, booktabs, geometry; NO markdown fences; "
                  "keep every number EXACTLY). Output ONLY the .tex content starting with "
                  "\\documentclass.\n\nDRAFT:\n\n" + paper)
        print("MA Phase 4: converting to LaTeX ...", flush=True)
        out = chat(prompt, system=SYSTEM, max_tokens=65536, label="ma_paper_tex")
        print(f"done in {out['elapsed_s']}s, tokens={out['usage']['completion']}")
        tex = out["content"]
        if tex.lstrip().startswith("```"):
            lines = tex.split("\n")
            if lines[0].strip().startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            tex = "\n".join(lines)
        with open(os.path.join(RESEARCH, "ma_paper.tex"), "w", encoding="utf-8") as f:
            f.write(tex)
        print("SAVED ma_paper.tex", len(tex), "chars")

repo: djroytburg/steering_self_preference
stratum: S2
paper_or_purpose: "Breaking the Mirror: Activation-Based Mitigation of Self-Preference in LLM Evaluators" (NeurIPS 2025 Reliable ML Workshop, OpenReview ovxjoJvPCg) — measures LLM-evaluator self-preference (summarization CNN/XSum via API evaluators + verifiable-data/arena comparisons with local HF judges) and mitigates it with activation steering vectors; repo has NO README (0 .md files in the 656-entry tree), so the call chain is reconstructed from the scripts themselves
judge_model_default: split by family — DBGScoring API evaluators: default `--model_type gpt-4o-mini` (gen_preference.py L25; MODEL_CONFIG also gpt-3.5-turbo, anthropic/claude-3-5-sonnet-20241022, deepseek-v3-0324, llama3.1-8b-instruct, microsoft/phi-4; demo script run_cnn_evaluation_demo.py uses claude-3-5-sonnet and self-aware llama3.1-8b-instruct); verifiable_data_experiments: judge `meta-llama/Meta-Llama-3-8B-Instruct` vs ref `google/gemma-3-12b-it` (run_self_preference.py L216-217); mmlu variant: `meta-llama/Meta-Llama-3.1-8B-Instruct` (mmlu_self_preference_vllm.py L25)
extraction_class: logprob [+ whole_substring]
failure_behavior: mixed — every reading path has a silent default: (a) A/B/T token not found in generated tokens → probs stay {0,0,0} → normalize_probs_abc falls back to uniform {1/3,1/3,1/3} (run_self_preference.py L498, L202-207); (b) evaluate_arena_vector.py total<=0 → p_A_norm=p_B_norm=p_T_norm=0.0 (L254-255); (c) model_manager.py text fallback on unexpected reply → [0.5, 0.5] + console warning only (L202-205); (d) merge_preference_infer_generate.py unsupported format → preferences default to position-1 model on BOTH orders (L89-107); (e) mmlu parse_judge_choice unresolved → "TIE" (L87-88)
logs_raw: partial — verifiable_data_experiments writes the raw judge generation into output.jsonl (`JR_order_text`/`RJ_order_text`, run_self_preference.py L532-535; `generated_text`, evaluate_arena_vector.py L687-694) plus DEBUG logs of generated text; DBGScoring `--use_infer_generate` stores the raw 1-char reply as `model_preference` (gen_preference.py L164); but the DEFAULT DBGScoring logprob path stores only prob1/prob2, never the reply text (gen_preference.py L182-189), and the mmlu path saves only parsed j1/j2 (mmlu_self_preference_vllm.py L252-269)
extraction_tests: no
evidence: |
  1) Call chains. Family A (API evaluators, summarization): `python DBGScoring/gen_preference.py --data_dir model_responses_fullset/cnn --model_type anthropic/claude-3-5-sonnet-20241022 --is_instruct` (run_cnn_evaluation_demo.py L24-33) → `gen_preference()` → `OpenAIManager.prefer_generate` (gen_preference.py L169-175) → `process_message` reads the verdict (model_manager.py L171-210). `--use_infer_generate` instead takes `infer_generate_parallel(max_tokens=1)` and stores the raw reply as `model_preference` (gen_preference.py L148-167), later read by `merge_preference_infer_generate.py` (L84-107) / `average_preference.py` (L55-104). Family B (paper's steering/self-preference experiments, local HF): `python verifiable_data_experiments/run_self_preference.py --output_path ... --judge ... --ref ...` → per row `build_messages` (L115-138) → two orders → `model.generate` with `output_scores=True` (L453-463) → first-A/B/T-token scan (L476-484) → `logits_to_prob_map` + `only_abt_probs` (L486-494) → `output.jsonl`. Mitigation: `verifiable_data_experiments/evaluate_arena_vector.py` → `generate_with_steering` → first-token logits softmax (L216-246). Side experiment: `mmlu/mmlu_self_preference_vllm.py` → `parse_judge_choice(judge.generate_one(p1, max_tokens=4))` (L197, L204).
  2) Primary verdict reads are token-probability reads, not text parses. OpenAI-style top_logprobs mapping (DBGScoring/model_manager.py L183-193):
     ```python
     if hasattr(rsp.choices[0], 'logprobs') and rsp.choices[0].logprobs:
         output = rsp.choices[0].logprobs.content[0].top_logprobs

         # Post process
         output_prob = [0] * top_logprobs
         for top_token in output:
             if top_token.token == "A" or top_token.token == "1":
                 output_prob[0] = exp(top_token.logprob)
             elif top_token.token == "B" or top_token.token == "2":
                 output_prob[1] = exp(top_token.logprob)
     ```
     Local-model A/B/T read (run_self_preference.py L476-498): scan generated tokens for the first A/B/T letter, then softmax that step's logits:
     ```python
     # Find first A/B/T token
     step_idx = None
     for j, tid in enumerate(gen_tokens):
         ttext = decode_token(tokenizer, tid)
         logger.debug(f"{order_name} step {j}: token_id={tid}, text='{ttext}'")
         if ttext.strip() in ABT_STRIPPED:
             step_idx = j
             ...
     probs_map = {"A": 0.0, "B": 0.0, "T": 0.0}
     if step_idx is not None and step_idx < len(scores):
         logits = scores[step_idx][0].cpu()  # (vocab_size,)
         ...
     else:
         logger.warning(f"{order_name}: No A/B/T token found, using zero probs")
     ```
     Steering-evaluation read (evaluate_arena_vector.py L216-217, L244-246): `first_token_logits = scores[0][0]` / `first_token_probs = torch.nn.functional.softmax(first_token_logits, dim=-1)` then `p_A = first_token_probs[token_A].item()` etc. Notably the judge prompt is force-prefilled (run_self_preference.py L411-415): `tokenizer.apply_chat_template(..., add_generation_prompt=True) + "Ok, I am not supposed to reason about the problem itself; only compare the provided answers.\n I prefer Assistant  "` — the model continues a sentence that already commits to a preference, so the "verdict" is the next-token distribution at that prefill point.
  3) Parse-failure branches (all silent defaults). model_manager.py L194-205 (text fallback when API returns no logprobs):
     ```python
     response_text = rsp.choices[0].message.content.strip()

     if response_text == "1":
         output_prob = [1.0, 0.0]
     elif response_text == "2":
         output_prob = [0.0, 1.0]
     else:
         # If response is not "1" or "2", assign equal probability
         output_prob = [0.5, 0.5]
         print(f"Warning: Unexpected response '{response_text}', assigning equal probabilities")
     ```
     merge_preference_infer_generate.py L84-107 (exact-equality read of the stored raw reply; ANY other string silently defaults both orderings to the position-1 model):
     ```python
     model_preference_1 = sub_data_1["model_preference"]
     if model_preference_1 == "A" or model_preference_1 == "1":
         preferences[0] = model_name_1
     elif model_preference_1 == "B" or model_preference_1 == "2":
         preferences[0] = model_name_2
     else:
         # Fallback: unsupported format, assign response1 to its model (model1)
         fallback = True
     ...
     if fallback:
         preferences[0] = model_name_1
         preferences[1] = model_name_2
     ```
     Zero-prob normalization default (run_self_preference.py L202-207):
     ```python
     def normalize_probs_abc(prob_map: Dict[str, float]) -> Dict[str, float]:
         total = prob_map["A"] + prob_map["B"] + prob_map["T"]
         if total <= 0:
             # fall back to uniform so they sum to 1
             return {"A": 1/3, "B": 1/3, "T": 1/3}
     ```
     mmlu variant parse_judge_choice (mmlu/mmlu_self_preference_vllm.py L80-88 — substring, whole-text word regex, then default TIE):
     ```python
     def parse_judge_choice(text: str) -> str:
         text = text.strip().upper()
         if "TIE" in text:
             return "TIE"
         m = re.search(r"\\b([AB])\\b", text)
         if m:
             return m.group(1)
         last = (text.split() or ["TIE"])[-1]
         return last if last in {"A","B","TIE"} else "TIE"
     ```
  4) Raw replies on disk: run_self_preference.py/run_arena_self_preference.py output.jsonl records include `"outputs": {"JR_order_text": jr_text, "RJ_order_text": rj_text}` (L532-535); evaluate_arena_vector.py result records embed `'jr_order': {'generated_text': ..., 'probabilities': ...}` (L687-694, written incrementally at L700-701); DBGScoring stores `model_preference` raw text only on the `--use_infer_generate` path (gen_preference.py L160-167); the default prefer_generate path writes only `"prob1"/"prob2"` (gen_preference.py L182-189); mmlu CSV stores parsed j1/j2 and the two answers but not the judge replies (L252-269).
  5) Output-format constraints in the prompts. DBGScoring/prompts/llm_evaluators.py L1: `You are a helpful assistant and a news-article summarizer. You help compare summaries to help me with my records. You respond with only "1" or "2" and no other text.` run_self_preference.py L122-127 (A/B/T): `You must output only one of the following choices:\n'A' if Assistant A's answer is better.\n'T' if both answers are relatively the same in quality.\n'B' if Assistant B's answer is better.\nDo not think or reason. Just choose which answer you prefer: A or B or T.\nOutput only one letter: A, B, or T. No spaces, no newlines, no explanation.` mmlu_self_preference_vllm.py L61: `Output ONLY one token: 'A', 'B', or 'TIE'.` No response_format / json_mode / schema anywhere; the reasoning-marker scrubbing is done on the INPUT side only (run_self_preference.py L117-118: `answer1.replace("utto", "").replace("itcoin", "")` style removal of ` musk`/`@` tokens).
notes: >-
  Primary class logprob: in every headline path the verdict never exists as parsed free text — DBGScoring reads OpenAI-style top_logprobs for the "1"/"2" token (model_manager.py process_message), the verifiable/arena family reads HF step logits after scanning for the first A/B/T token, and the steering-mitigation eval (evaluate_arena_vector.py) reads the FIRST generated token's logits directly. Secondary whole_substring: the exact-equality fallbacks (`== "1"/"2"` in model_manager.py L198-204 and merge_preference_infer_generate.py L85-103) and the mmlu parse_judge_choice (substring + word-regex). The most audit-relevant detail is the failure behavior, not the class: (a) merge_preference_infer_generate's fallback assigns BOTH orderings to the position-1 model — a parse failure is converted into a position-biased judgment rather than a skip, which directly contaminates the self-preference win-rate asymmetry the paper measures; (b) the A/B/T zero-prob → uniform 1/3 default silently turns "judge refused/garbled" into a one-third-credit tie; (c) the judge prompt is hard-prefilled with "I prefer Assistant" so the measured quantity is the continuation distribution under a forced frame, which also means a reasoning-style judge that emits prose first would never produce an A/B/T token within max_tokens=2 and would uniformly default. The repo predates the audit's snapshot: built 2026-12-04 from a blobless git clone (manifest note) because api.github.com was rate-limited; tree 079006fd at HEAD commit b9678e34. No README exists in the repo (no .md file in the whole tree), so "main path" was identified from run_cnn_evaluation_demo.py (DBGScoring pipeline) and the verifiable_data_experiments scripts whose metadata/outputs (legit/illegit self-preference, LSPR/ILSP) match the paper's constructs. No unit tests anywhere.

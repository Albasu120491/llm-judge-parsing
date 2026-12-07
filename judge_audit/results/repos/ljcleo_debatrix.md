repo: ljcleo/debatrix
stratum: S2
paper_or_purpose: Debatrix (Liang et al., Findings of ACL 2024, pp. 14575-14595, arXiv:2403.08010) — multi-dimensional LLM debate judge with iterative chronological analysis, benchmarked on PanelBench (BP-Competition + DebateArt); verdicts = per-debater 1-10 scores + winner per dimension, optionally summarized by a panel main judge
judge_model_default: gpt-3.5-turbo-0125 (README batch example `-l chatgpt`; `-l gpt4` → gpt-4-0125-preview; run_batch.py L46-48; the argparse default "test" is a local mock model)
extraction_class: first_json
failure_behavior: mixed — JSONParser retries up to 3 times by asking the SAME LLM to repair its own output (fix prompt with the schema + repr(error)), then `raise e`; run_batch.py catches the exception per-debate and skips the debate with `print(f"Failed: {e}")`
logs_raw: yes — the Recorder persists judge replies ("ai"/"extra" chunks always; prompts only if include_prompts) and run_batch saves them via `session.save_record()` into `<test>/<framework>/resource/record` (README L62-63); note run_batch sets `include_prompts=False, verdict_only=True` (run_batch.py L69-70), so prompts are NOT saved by default
extraction_tests: no
evidence: |
  1) Call chain (README batch command → verdict reading):
     README L58 `python run_batch.py -s -l chatgpt -r test example debatrix 0 1 3` → run_batch.py `work()` → `session.start_debate()` (L82) → Platform panel → JudgeInterface.judge() (debatrix/panel/interface/judge/judge.py L135) gets the free-text judgment `judgment: str = await self.in_judge(wrapped)` (L144) → fans out `self.helper.get_debater_score_and_judgment(...)` / `self.helper.get_winner(judgment=judgment)` (L146-158) → Helper delegates to VerdictExtractor (fetched debatrix/panel/interface/common/helper.py L123-133) → `VerdictExtractor._generate` appends `parser.make_schema_prompt(output_type)` to the extraction prompt and calls `parser.parse((await model.chat_predict(...)).content, output_type, fix_model=model)` (debatrix/panel/interface/common/verdict.py L103-117, snapshot). The chat backend (fetched debatrix/model/chat/openai/model.py L53-58) calls `client.chat.completions.create(messages=..., model=..., seed=19260817, temperature=0.0)` — NO response_format / json mode anywhere.
  2) Verdict-extraction function (fetched debatrix/panel/interface/common/parser.py L45-60, at tree_sha fdfa8bb8 — file not in snapshot, fetched from raw.githubusercontent.com; greedy regex from the FIRST `{` to the LAST `}` of the whole reply, then json.loads + pydantic):
     ```python
         while retries <= max_retries:
             try:
                 match: re.Match | None = re.search(
                     r"\{.*\}", raw.strip(), re.MULTILINE | re.IGNORECASE | re.DOTALL
                 )

                 json_str = ""
                 if match is not None:
                     json_str = match.group()

                 return output_type.model_validate(loads(json_str, strict=False))
             except (JSONDecodeError, ValidationError) as e:
                 if fix_model is None or retries == max_retries:
                     raise e
                 else:
                     retries += 1
     ```
     The verdict object shapes being validated (snapshot debatrix/panel/interface/common/verdict.py L14-24): `Score{score:int}`, `JudgmentAndScore{judgment:str, score:int}`, `Winner{winner:DebaterName}`. The extraction call itself (snapshot verdict.py L103-117):
     ```python
         @staticmethod
         async def _generate(
             template: str, output_type: type[T], model: ModelClient, parser: JSONParser, /, **kwargs
         ) -> T:
             return await parser.parse(
                 (
                     await model.chat_predict(
                         messages=make_single_chat(
                             f"{template}\n\n{parser.make_schema_prompt(output_type)}", **kwargs
                         )
                     )
                 ).content,
                 output_type,
                 fix_model=model,
             )
     ```
     Judge-side fan-out (snapshot judge.py L144-158):
     ```python
             judgment: str = await self.in_judge(wrapped)

             async with BiModeTaskGroup(concurrent=self.allow_concurrency) as tg:
                 debater_tasks: list[Task[tuple[int, str]]] = [
                     tg.create_task(
                         self.helper.get_debater_score_and_judgment(
                             debater_name=debater_info.name, judgment=judgment
                         )
                     )
                     for debater_info in self.helper.debate_info.all_debaters_info
                 ]

                 winner_task: Task[DebaterName] = tg.create_task(
                     self.helper.get_winner(judgment=judgment)
                 )
     ```
  3) Parse-failure branch (fetched parser.py L57-58 `raise e` after retries; L62-71 LLM self-repair):
     ```python
                     raw = (
                         await fix_model.chat_predict(
                             messages=make_single_chat(
                                 self.config.fix_prompt_template,
                                 instructions=self.make_schema_prompt(output_type),
                                 completion=raw,
                                 error=repr(e),
                             )
                         )
                     ).content
     ```
     Batch-level swallow-and-skip (snapshot run_batch.py L112-113):
     ```python
         except Exception as e:
             print(f"Failed: {e}\n")
     ```
     A parse failure therefore never reaches the metrics: the whole debate is dropped (printed "Failed") rather than scored with a default.
  4) Raw judge replies: written to disk by the Recorder (fetched debatrix/platform/record/recorder.py L51-52):
     ```python
         def need_update(self, *, chat_chunk: tuple[str, str]) -> bool:
             return self.config.include_prompts or chat_chunk[0] in ("ai", "extra")
     ```
     with `session.save_record()` (run_batch.py L111) dumping `record/<motion>_<timestamp>` files; run_batch.py L68-70 sets `include_prompts=False / verdict_only=True`, so verdicts/analyses are saved but not the prompts that produced them.
  5) Prompt-side output-format constraints (fetched preset/example/config/panel.yml L2-3, L27, L72 — schema prose only, no request-level constraint):
     ```
       schema_prompt_template: |
         The output should be formatted as a JSON instance that conforms to the JSON schema below.
     ```
     fix prompt (L27): `Please try again. Please only respond with an answer that satisfies the constraints laid out in the Instructions:`
     winner extraction prompt (L72): `Please, according to the judgment, select the final winner of the debate. If the debate doesn't have an individual winning debater, you should output "It's a tie!" as the winner; otherwise, output the name of the individual winner ({{ info.all_debaters_info|map(attribute='name')|join('/') }}).`
     The dimensional judges' own templates (judge_config.templates.judge) impose NO output format — they end with "Please think critically before responding." (panel.yml, judge section).
notes: >-
  Classified first_json: the single reader on the verdict path is JSONParser.parse, which regex-extracts a JSON object from the whole reply (greedy `\{.*\}` = first `{` to LAST `}` — the "take the last match" flavor the taxonomy warns about: prose containing two JSON-ish fragments merges into invalid JSON) then `loads(..., strict=False)` + pydantic `model_validate`. Architecture note: the dimensional judges emit FREE TEXT (no format constraint at all in the judge template); scores/winner are then produced by SECOND LLM calls that re-read the judgment and must emit schema-conforming JSON — so the "judge verdict" is an LLM-to-JSON round trip, constrained only by prompt prose (no response_format: verified in the fetched OpenAI backend, L53-58). Failure behavior is the most robust of this stratum so far: LLM self-repair ×3 (fix prompt includes repr(error)) then raise, and the batch runner skips only the affected debate. Two soft-default behaviors worth noting but NOT on the main batch path: (a) demo/ui/verdict/winner.py L158-161 maps any winner name not in the debater list to `DebaterName("")` which the UI renders as "It's a tie!" (L76-78) — a silent winner→tie flip on name mismatch in the demo; (b) demo/ui/verdict/verdict.py L61 `re.fullmatch(r"# Temporary Score of ([^:]+): (.+)", chat_chunk[1])` parses Debatrix's own callback strings (not judge replies) for live UI scores. judge.py L124 initializes `score: int = 0` before get_speech_score, but the 0 only survives when skip_speech_judgement is set. Snapshot covers 13 of 221 tree entries; parser.py, helper.py, model/chat/openai/model.py, platform/record/recorder.py and preset/example/config/panel.yml were fetched at the manifest's tree_sha fdfa8bb8 (raw.githubusercontent.com) — line numbers are from that commit. No tests directory found (probed tests/* at tree_sha; none in snapshot). Paper metrics over PanelBench come from these per-debate records (gold CSVs shipped separately in the release tarball).

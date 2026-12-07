repo: OSU-NLP-Group/Mind2Web-2
stratum: S2
paper_or_purpose: Mind2Web 2（NeurIPS 2025 D&B，arXiv:2506.21506）——长程 agentic search 基准 + "Agent-as-a-Judge" 评测框架：judge agent 把答案拆成 claim 树逐节点验证（可带 URL 证据核验），二值判定聚合成分数
judge_model_default: o4-mini（eval_toolkit.py L57 与各 task 脚本 `model: str = "o4-mini"` 默认；provider 可选 openai / azure_openai）
extraction_class: constrained（OpenAI structured outputs：`response_format=BinaryEvalResult` → `client.beta.chat.completions.parse`）；默认 majority_vote×3（PROTOCOL 的 multiple，投票后仍是 constrained）
failure_behavior: retry（API 错误指数退避重试）→ default:False（任何异常把 node.score 置 0.0、status="failed"、返回 False——判错方向）
logs_raw: partial——每次 verify 的 result/reasoning 以 logger extra 写进轮转 .jsonl/.log（logging_setup.py）；结果 JSON 存 final_score/eval_breakdown/extract 结构化字段；原始 message.content 文本不落盘（structured outputs 只取 .parsed）
extraction_tests: no（仓库无任何测试文件）
evidence: |
  调用链（README §4）：`python run_eval.py --agent_name example --task_id yu_lineage` → run_eval.py → mind2web2/eval_runner.py（逐答案调 task 脚本、存结果 JSON L174）→ eval_scripts/dev_set/yu_lineage.py `evaluate_answer`（L169-223：`evaluator.extract(template_class=AdvisorsExtraction, ...)` L199 + `evaluator.verify(claim=..., node=..., sources=...)` L138/L158）→ mind2web2/evaluator.py `verify` L446（按 SourceKind 路由 L512-526）→ mind2web2/eval_toolkit.py `Verifier._core_verify` L654 → `_execute_single_verification` L623 → llm_client。

  主判定提取（mind2web2/eval_toolkit.py L28-30 + L636-640：判定是 pydantic schema，请求层 response_format 约束）：
  ```python
  class BinaryEvalResult(BaseModel):
      reasoning: str
      result: bool
  ```
  ```python
          result = await self.call_llm_with_semaphore(
              model=self.MODEL_NAME,
              messages=[{"role": "user", "content": message_content}],
              response_format=BinaryEvalResult,
          )
  ```
  （客户端路由 mind2web2/llm_client/openai_client.py L106-112：）
  ```python
  async def acompletion_with_backoff(client: AsyncOpenAI, **kwargs):
      """
      Asynchronous completion request with exponential-backoff retry.
      """
      if "response_format" in kwargs:
          return await client.beta.chat.completions.parse(**kwargs)
      return await client.chat.completions.create(**kwargs)
  ```
  （提取路径同型：eval_toolkit.py L340-352 `Extractor._core_extract` 传 `response_format=template_class`。）

  多数投票（eval_toolkit.py L552-559，default_majority_vote=True / default_num_trials=3，L39-40）：
  ```python
              # Check early stopping condition
              if early_stop and len(results) >= 2:
                  vote_sum = sum(r.result for r in results)
                  if (vote_sum > len(results) // 2 or vote_sum == 0):
                      break

          # Calculate final majority result
          final_vote = sum(r.result for r in results) >= (len(results) / 2)
          return next(r for r in results if r.result == final_vote)
  ```

  失败分支（eval_toolkit.py L742-756——重试耗尽后异常兜底：记为失败、score=0、返回 False）：
  ```python
          except Exception as e:
              status = "error"
              description = node.desc if node else "Verification failed"
              if verify_context.get("url"):
                  description += f" @ {verify_context['url']}"

              self.logger.error(
                  f"[{op_id}] ❌ ERROR - {description}: {str(e)}",
                  extra={**verify_context, "status": status, "error": str(e)}
              )

              if node is not None:
                  node.score = 0.0
                  node.status = "failed"
              return False
  ```

  原始回复落盘：logging_setup.py L243-258 为每个 logger 配 `TimedRotatingFileHandler`（`.jsonl` 结构化 + `.log` 可读两份）；eval_toolkit.py L643-650 每次 LLM 返回把 `{"result":..., "reasoning":...}` 放 extra 进日志；eval_runner.py L182-193 `_save_result_json` 存 `evaluator.get_summary()`（含 final_score/judge_model/eval_breakdown，evaluator.py L713-738）。

  提示词输出格式约束（eval_toolkit.py L441，SIMPLE_PROMPT 单行的节选；实际格式由 schema 强制，文本只是要求二值判断）：
  ```
  Your task is to provide a binary judgment ("Correct" or "Incorrect") along with clear and detailed reasoning supporting your decision.
  ```
notes: >-
  这是 7 个仓库里唯一的"硬约束"读法：判定经 OpenAI structured outputs（beta.chat.completions.parse + json_schema）
  直接以 `BinaryEvalResult.result: bool` 返回，仓库代码不做任何文本解析——按 CODING_GUIDE 记 constrained（API 层
  结构化返回）。副路径同样是 constrained（extractor 的 response_format=template_class）。默认 majority vote
  3 票（PROTOCOL 的 multiple）进 notes 而不单列。失败行为值得注意：结构化调用若返回 refusal（parsed=None），
  `result.result` 会抛 AttributeError，走 L742 的兜底 → 该节点记 0 分（判错方向），与 API 重试（backoff 装饰器）
  叠加后仍是"失败=错"。快照缺 verification_tree.py 与 utils/logging_setup.py，已按 tree_sha
  1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee 补齐。原始 message.content 不保存（只存 .parsed 后的字段），
  故 logs_raw 记 partial。仓库无测试目录（jsdelivr 树核对）。

repo: promptfoo/promptfoo
stratum: S1
paper_or_purpose: promptfoo — widely used open-source LLM eval framework; audited path is the llm-rubric / model-graded assertion family where a grading LLM turns a rubric into pass/fail + score
judge_model_default: gpt-6-sol (default OpenAI gradingJsonProvider, src/providers/openai/defaults.ts L8; user-configurable via --grader; older releases used gpt-4o* — not in this snapshot)
extraction_class: json_mode [+ first_json]
failure_behavior: default:0/pass=false — a failed parse returns `graderFail(...)` = {pass:false, score:0, metadata.graderError:true} with the error text in `reason`; the row counts as a failed assertion (negation-safe), no retry, no raise (unless throwOnError)
logs_raw: partial
extraction_tests: yes
evidence: |
  1) 调用链（用户实际运行的命令 → 判定读取）：
     `promptfoo eval -c promptfooconfig.yaml`（src/main.ts L9/L75 注册 evalCommand）→ `evaluate`（src/evaluator/index.ts 再导出 src/node/evaluateTestSuite.ts → src/evaluator/engine.ts）→ 逐行跑断言：`runAssertions`/`runAssertion`（src/assertions/index.ts L685/L754）按注册表分发 → `'llm-rubric': handleLlmRubric`（src/assertions/index.ts L274）→ `handleLlmRubric`（src/assertions/llmRubric.ts L29-39，调用 `matchesLlmRubric`）→ `matchesLlmRubric`（src/matchers/llmGrading.ts L239-255）→ `runJsonGradingPrompt`（src/matchers/rubric.ts L876）→ `parseJsonGradingResponse`（L767）→ `extractJsonObjects`（src/util/json.ts L334）→ `deriveVerdictFromGrader`（L837）。
     默认 grader（src/providers/openai/defaults.ts L13-17，fetched at tree_sha 8dea9cca）带请求层 JSON mode：
     ```ts
         gradingProvider: new OpenAiChatCompletionProvider(DEFAULT_OPENAI_MODEL, { env }),
         gradingJsonProvider: new OpenAiChatCompletionProvider(DEFAULT_OPENAI_MODEL, {
           env,
           config: { response_format: { type: 'json_object' } },
         }),
     ```
  2) 判定提取函数（fetched: src/matchers/rubric.ts L773-797，对整条 grader 回复做容忍式取第一个 JSON 对象）：
     ```ts
       let jsonObjects: unknown[] = [];
       if (typeof resp.output === 'string') {
         try {
           jsonObjects = extractJsonObjects(resp.output);
           if (jsonObjects.length === 0) {
             return { failure: failWithTokens(`Could not extract JSON from ${label} response`) };
           }
         } catch (err) {
           return {
             failure: failWithTokens(`${label} produced malformed response: ${err}\n\n${resp.output}`),
           };
         }
       } else if (
         typeof resp.output === 'object' &&
         resp.output !== null &&
         !Array.isArray(resp.output)
       ) {
         jsonObjects = [resp.output];
       } else {
         return {
           failure: failWithTokens(
             `${label} produced malformed response - output must be string or object. Output: ${JSON.stringify(resp.output)}`,
           ),
         };
       }
     ```
     `jsonObjects[0]`（L799）即取第一个。`extractJsonObjects`（fetched: src/util/json.ts L334-347）先整段 `JSON.parse`，失败后扫描大括号配平并修复：
     ```ts
     export function extractJsonObjects(str: string): object[] {
       const jsonObjects: object[] = [];
       const maxJsonLength = 100000; // Limit the size of parsed candidates

       if (str.length <= maxJsonLength) {
         try {
           const parsed = JSON.parse(str);
           if (parsed !== null && typeof parsed === 'object' && !Array.isArray(parsed)) {
             return [parsed];
           }
         } catch {
           // Keep the original input for tolerant extraction below.
         }
       }
     ```
     pass/score 判定（fetched: src/matchers/rubric.ts L845-855）：
     ```ts
       if (parsed.pass === undefined || parsed.pass === null) {
         const score =
           typeof parsed.score === 'number'
             ? parsed.score
             : typeof parsed.score === 'string' && parsed.score.trim() !== ''
               ? Number(parsed.score)
               : NaN;
         if (!Number.isFinite(score)) {
           return undefined;
         }
         return { pass: hasThreshold ? score >= threshold : score > 0, score };
       }
     ```
     （同文件 L858-868：）
     ```ts
       let pass =
         typeof parsed.pass === 'boolean'
           ? parsed.pass
           : /^(true|yes|pass|y)$/i.test(String(parsed.pass));
       const numericScore = Number(parsed.score);
       const score =
         typeof parsed.score === 'number'
           ? parsed.score
           : Number.isFinite(numericScore)
             ? numericScore
             : Number(pass);
     ```
  3) 解析失败分支（fetched: src/matchers/rubric.ts L927-947 + src/matchers/shared.ts L35-45/L53-61）：
     ```ts
       if (resp.error || !resp.output) {
         if (throwOnError) {
           throw new Error(resp.error || 'No output');
         }
         return graderFailureFromResponse(resp.error || 'No output', resp);
       }
       const { parsed, failure } = parseJsonGradingResponse(label, resp);
       if (!parsed) {
         return failure as Omit<GradingResult, 'assertion'>;
       }

       const threshold =
         typeof assertion?.threshold === 'string' ? Number(assertion.threshold) : assertion?.threshold;

       const verdict = deriveVerdictFromGrader(parsed, threshold);
       if (!verdict) {
         return graderFailureFromResponse(
           'Grader response contained neither a pass verdict nor a finite numeric score',
           resp,
         );
       }
     ```
     ```ts
     export function fail(
       reason: string,
       tokensUsed?: Partial<TokenUsage>,
     ): Omit<GradingResult, 'assertion'> {
       return {
         pass: false,
         reason,
         score: 0,
         tokensUsed: normalizeMatcherTokenUsage(tokensUsed),
       };
     }
     ```
     graderFail = fail + `metadata: { graderError: true }`（shared.ts L53-61），`not-llm-rubric` 反转时 graderError 结果原样传播不翻转（src/assertions/ragDefaults.ts L29-32）。
  3b) 存活至今的旧式"单字符后缀"路径（fetched: src/matchers/llmGrading.ts L419-432，model-graded-closedqa）：
     ```ts
       invariant(typeof resp.output === 'string', 'model-graded-closedqa produced malformed response');
       try {
         const pass = resp.output.trimEnd().endsWith('Y');
         let reason;
         if (pass) {
           reason = `The submission meets the criterion:\n${resp.output}`;
         } else if (resp.output.trimEnd().endsWith('N')) {
           reason = `The submission does not meet the criterion:\n${resp.output}`;
         } else {
           return graderFail(
             `Model grader produced a malformed response:\n${resp.output}`,
             resp.tokenUsage,
           );
         }
     ```
  4) 原始回复落盘：partial。成功时 GradingResult 只存解析后的 `reason`/`score` 与 `metadata.renderedGradingPrompt`（rubric.ts L962-977，随每行写进 output.json / 数据库）；grader 的原始文本不落盘，只在部分失败分支拼进 `reason`（如 L782 `${label} produced malformed response: ${err}\n\n${resp.output}`），而 `Could not extract JSON from ${label} response`（L778）连原文都不带。grading 调用层无响应日志（src/matchers/providers.ts 仅 debug 级 provider 回退警告）。
  5) 提示词里对输出格式的约束（fetched: src/prompts/grading.ts L14，DEFAULT_GRADING_PROMPT 系统消息）：
     ```
     content: dedent`You are grading output according to a user-specified rubric. If the statement in the rubric is true, then the output passes the test. You respond with a JSON object with this structure: {reason: string, pass: boolean, score: number}
     ```
     示例（L18-20）：
     ```
     <Output>Hello world</Output>
     <Rubric>Content contains a greeting</Rubric>
     {"reason": "the content contains the word 'Hello'", "pass": true, "score": 1.0}
     ```
     closedqa 的格式约束（src/prompts/grading.ts L118）：`Then print only the single character "Y" or "N" ... At the end, repeat just the letter again by itself on a new line.`
notes: >-
  主类 json_mode：默认 grader（gradingJsonProvider，OpenAI 分支的默认兜底，也是 llmRubricProvider 缺位时 llm-rubric 的缺省，rubric.ts L905-907）在请求层带 `response_format: {type:'json_object'}`；用户自配 grader provider 时该约束消失，只剩 first_json 兜底。副类 first_json 指 `extractJsonObjects` 的容忍式全文扫描（含补右括号、`convertSlashCommentsToHash`、YAML 兜底解析，util/json.ts L349-413）。verdict 的 `/^(true|yes|pass|y)$/i` 是对解析出的 pass 字段做整值正则，不是对整条回复。抽到的三段式失败路径（extract 失败/形状不对/无 verdict）统一落 graderError 的 0 分，配合 not- 反转保护，比裸 default 稳一档。redteam 插件的 grader（src/redteam/graders.ts，快照内）只是注册表，最终也走 matchesLlmRubric/runJsonGradingPrompt 或远端 grading 服务。g-eval（llmGrading.ts L511/L573）用 `resp.output.match(/\{.+\}/g)` 取第一个 JSON——同属 first_json 家族；factuality 有 JSON + 旧正则两级（L86-129）。测试：test/assertions/llmRubric.test.ts、modelGradedNegation.test.ts、modelGradedClosedQa.test.ts（快照内）及 test/util/json.test.ts 覆盖解析与失败行为 → extraction_tests=yes。快照为 2026-12 的部分快照（160/7149 文件）；llmRubric.ts、rubric.ts、llmGrading.ts、util/json.ts、prompts/grading.ts、providers/openai/defaults.ts、matchers/shared.ts 等从 manifest tree_sha 8dea9cca 拉取，行号与该 commit 一致。不确定处：旧版本 promptfoo 的经典 "pass: yes"/startsWith 解析未在本快照出现（该历史代码不在本 tree，未引用）；`gradingProvider`（非 json）在部分 matcher（factuality/closedqa）用作兜底，那条路径无 response_format。

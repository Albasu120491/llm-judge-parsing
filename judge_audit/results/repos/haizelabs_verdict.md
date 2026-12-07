repo: haizelabs/verdict
stratum: S1
paper_or_purpose: Verdict 库（LLM-as-judge 的"推理时扩展"编排：judge 单元、级联、集成、graph 执行器）
judge_model_default: 任意 LiteLLM 后端模型（示例多为 gpt-4o 等）
extraction_class: constrained（默认 StructuredOutputExtractor：function calling / instructor 结构化输出）[可选 RegexExtractor / RawExtractor / TokenProbability]
failure_behavior: raise（结构化输出层校验失败由 instructor 报错；RegexExtractor 缺字段时按 schema 校验抛 ConfigurationError）
logs_raw: yes（verdict 的 Logger 记录原始请求/回复）
extraction_tests: yes（test/ 里有 extractor 相关测试）
evidence: |
  1) 调用链：`verdict/core/executor.py` L82-91：每个 Unit 默认 `"_extractor", default_factory=lambda: StructuredOutputExtractor()` → LLM 调用时走 `client_wrapper.function_calling_client(..., response_model=self.response_schema, ...)`。
  2) 默认提取器（repos/haizelabs_verdict/verdict/extractor.py L73-105，节选）：
     ```python
     class StructuredOutputExtractor(Extractor):
         def extract(self, client_wrapper, prompt_message, logger):
             ...
             response = client_wrapper.function_calling_client(
                 logger=logger,
                 messages=(messages := prompt_message.to_messages(
                     add_nonce=client_wrapper.model.use_nonce)),
                 response_model=self.response_schema,
                 streaming=self.streaming,
             )
             ...
             return response, usage
     ```
  3) 可选 RegexExtractor（L216-247）对原始文本按字段正则抽取并按 schema 类型转换，未命中字段时抛错（无静默默认）。
  4) 分类文档自述（extractor.py L34-44 的 docstring）：
     ```
     Represents a method of extracting a ResponseSchema from a provider call.
     Some examples:
         1. function-calling / structured output via `instructor`
         2. obtaining probability using logprobs on some token support (eg, `yes`, `no`)
         3. having a second LLM extract from a raw response string
     ```
  5) 判定定义在 schema 层（verdict/common/judge.py L36-37：`class ResponseSchema(Schema): choice: DiscreteScale = DiscreteScale(["A", "B"])`）。
notes: >-
  审计谱系的"稳健极"：默认路径是 API 层结构化输出（instructor/function calling），可选 logprob 提取器；
  失败显式抛错而不是默认值。可作为论文里"应该怎么做"的对照实现之一。

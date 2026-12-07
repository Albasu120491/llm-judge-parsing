repo: ArjunBalaji79/encoding_values_neurips
stratum: S2
paper_or_purpose: "Encoding Values: Injecting Morality into Machines via Prompt-Conditioned Moral Frames" (NeurIPS 2025 Creative AI Track, OpenReview id gzX840IFM4) — per the S2 sample record the repo was to hold the paper's evaluation code (paper claims LLM-as-judge style evaluation of morality injection via moral frames); the repository itself is no longer accessible, so its purpose is known only from the OpenReview metadata
judge_model_default: unknown (code unavailable)
extraction_class: none / excluded:repo_deleted — GitHub repository ArjunBalaji79/encoding_values_neurips returns 404; no judge/verdict-parsing code exists to audit
failure_behavior: n/a — no parser exists to fail (no code accessible at all)
logs_raw: no (nothing to inspect)
extraction_tests: no (nothing to inspect)
evidence: |
  Verification trail (all on 2026-12-04, from this machine):
  1) No snapshot could be created: the repo was next in the S2 fetch queue when the batch crashed (repos/fetch_s2.log: "MISS ArjunBalaji79/encoding_values_neurips: no tree (Not Found)"), and every retrieval route confirms deletion:
     - https://github.com/ArjunBalaji79/encoding_values_neurips → HTTP 404, page body contains "Page not found" (also followed redirects; no rename target).
     - https://codeload.github.com/ArjunBalaji79/encoding_values_neurips/tar.gz/HEAD → HTTP 404.
     - https://raw.githubusercontent.com/ArjunBalaji79/encoding_values_neurips/HEAD/README.md → empty body (404).
     - The owner's repository list (https://github.com/ArjunBalaji79?tab=repositories, 16 public repos incl. biascheck, ProteoDockNet, certified-by-abstention-code, …) contains no encoding/values/morality-named repo — so it was deleted or made private, not renamed in place.
     - Wayback Machine (archive.org/wayback/available and web.archive.org CDX, prefix match) → no archived snapshot; Bing/DuckDuckGo web search for "encoding_values_neurips" / "Injecting Morality into Machines" → no GitHub mirror or fork.
     - GitHub search API (search/repositories) for the repo name and the paper title → 0 matching repositories (only the unrelated 16 owner repos and no forks).
     - OpenReview (api2.openreview.net/notes?forum=gzX840IFM4) and api.openreview.net both inaccessible from this machine (challenge-required / empty), so no alternative code link could be recovered from the paper page.
  2)-5) No verdict-extraction function, no parse-failure branch, no raw-reply logging, and no prompt output-format constraint can be quoted — the repository contents are inaccessible. The snapshot directory repos/ArjunBalaji79_encoding_values_neurips/ was therefore not created and no .audit_manifest.json exists for it.
notes: >-
  Excluded at the identification stage of the PRISMA-style flow: the paper's code link (from the OpenReview submission record in papers/s2_sample.json, paper_id gzX840IFM4) points to a repository that is now gone (deleted or private). This is an availability outcome, not a "no LLM-judge" outcome — the paper itself is out of reach of the layer-1 code audit because no code artifact is retrievable through github.com, codeload, raw, the owner's repo list, forks, web archives, or search engines. Record it as excluded:<repo_deleted> in the denominator bookkeeping (excluded before code screening); do not impute any extraction class for the paper. If the authors re-publish the repo, it can be re-audited with the standard procedure.

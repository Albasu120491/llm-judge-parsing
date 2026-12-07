#!/usr/bin/env python3
"""Locate the code that reads an LLM judge's textual verdict, in a cloned repository.

Not the classification itself -- this only finds candidate lines so a human (or an agent with
the file open) can classify what the evaluation actually does. Patterns cover the families of
the audit taxonomy (whole-reply substring, first JSON, prefix regex, final-channel,
response_format / constrained decoding, silent defaults).

Usage:  python3 -I locate_extraction.py <repo_dir> [> candidates.json]
Writes JSON {repo, files: [{path, hits: [{line, no, kind, text}]}], summary} to stdout.
"""
import json
import os
import re
import sys

PATTERNS = [
    # whole-reply substring verdicts
    (r'''(?:["'](?:yes|no|true|false|valid|invalid|pass|fail|good|bad|violat\w*|complian\w*|reject\w*|accept\w*|safe|unsafe|toxic|harmful|better|worse|tie|error|correct|incorrect|satisfi\w*)["'])\s*(?:\.lower\(\))?\s+(?:not\s+)?(?:in|==|!=)\b''', "substring_verdict"),
    (r'''\b(?:if|elif|while)\b[^#\n]*\b(?:in|==)\s*(?:response|output|result|answer|content|completion|text|message|reply|judg\w+|body|resp|completion_text|content_str|text_output|generated_text|model_output|res|out)\b''', "substring_verdict"),
    (r'''\b(?:response|output|result|answer|content|completion|text|message|reply|judg\w+|res|out)\b[^#\n]*\b(?:\.lower\(\))?\s+(?:not\s+)?in\s+[\[\(]["']''', "substring_verdict"),
    (r'''\.lower\(\)\.strip\(\)\s*(?:==|in)\s*["']''', "substring_verdict"),
    # choice letters / pairwise
    (r'''["'][AB]["']\s*(?:==|!=|in\b|\)|,|\])''', "choice_letter"),
    (r'''\b(?:choice|winner|verdict|label|decision|preference|judge_answer|parsed)\b[^#\n]*=\s*[^#\n]*["'][AB]["']''', "choice_letter"),
    # first JSON of the reply
    (r'''\bjson\.loads\(''', "json_loads"),
    (r'''\bre\.(?:search|findall|match|find)\([^)]*(?:\{|json|verdict|score|reason|"A"|"B")''', "regex_extract"),
    (r'''\b(?:json|dict)\.loads\s*\(\s*[a-z_]+\.?(?:strip|split|text|content|output|group)?\(''', "json_loads_whole"),
    (r'''\beval\s*\(\s*(?:text|output|response|content)''', "json_loads_whole"),
    (r'''\.split\(["']```''', "json_loads_whole"),
    # prefix / first line
    (r'''\.startswith\(["']''', "prefix"),
    (r'''\.splitlines\(\)\[0\]''', "prefix"),
    (r'''\bre\.match\(''', "regex_extract"),
    (r'''\.strip\(\)\.split\(["']\\n["']\)\[0\]''', "prefix"),
    # response-format / constrained decoding
    (r'''response_format''', "response_format"),
    (r'''json_object''', "response_format"),
    (r'''json_schema''', "constrained"),
    (r'''guided_json|guidance|grammar|outlines|logit_bias|constrained_decode|structured_output''', "constrained"),
    (r'''["']type["']\s*:\s*["']json_schema["']''', "constrained"),
    # final-channel (reasoning marker)
    (r'''</think>|end_reason|reasoning_content|final_answer_after|last_think''', "final_channel"),
    # silent defaults after parse failures
    (r'''\bexcept\b[^#\n]*:\s*\n?\s*(?:pass|return|continue|res\w*\s*=)''', "except_default"),
    (r'''\bexcept\b[^#\n]*\b(?:ValueError|KeyError|json\.JSONDecodeError|TypeError|AttributeError)\b[^#\n]*:''', "except_parse"),
]
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__", "media", "images",
             "data", "datasets", "figures", "docs", "site-packages", ".github"}
SKIP_FILE = re.compile(r"\.(png|jpg|jpeg|gif|svg|pdf|ipynb|csv|tsv|json|jsonl|yaml|yml|toml|txt|md|rst|lock|min\.(js|css)|map)$", re.I)
ONLY_FILE = re.compile(r"\.(py|js|ts|tsx|jsx)$")


def scan(path):
    compiled = [(re.compile(p), kind) for p, kind in PATTERNS]
    files = []
    counts = {}
    for root, dirs, names in os.walk(path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in names:
            fp = os.path.join(root, fn)
            if not ONLY_FILE.search(fn) or SKIP_FILE.search(fn):
                continue
            try:
                text = open(fp, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "judge" not in text.lower() and "eval" not in text.lower() and "annotat" not in text.lower() \
                    and "gpt" not in text.lower() and "metric" not in text.lower():
                continue                      # only files that plausibly talk to/about judges
            hits = []
            for i, line in enumerate(text.splitlines(), 1):
                if len(line) > 400:
                    continue
                low = line.lower()
                if not any(w in low for w in ("judge", "eval", "annotat", "gpt", "response", "output", "content",
                                               "completion", "verdict", "score", "choice", "winner", "json",
                                               "format", "answer")):
                    continue
                for rx, kind in compiled:
                    if rx.search(line):
                        hits.append({"line": i, "kind": kind, "text": line.strip()[:200]})
                        counts[kind] = counts.get(kind, 0) + 1
                        break
            if hits:
                files.append({"path": os.path.relpath(fp, path), "n_hits": len(hits), "hits": hits[:80]})
    files.sort(key=lambda f: -f["n_hits"])
    return files, counts


def main():
    repo = sys.argv[1]
    files, counts = scan(repo)
    out = {"repo": os.path.basename(os.path.normpath(repo)), "n_files_flagged": len(files),
           "counts": counts, "files": files[:60]}
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()
    print(f"# {out['repo']}: {len(files)} files flagged; kinds: {counts}", file=sys.stderr)


if __name__ == "__main__":
    main()

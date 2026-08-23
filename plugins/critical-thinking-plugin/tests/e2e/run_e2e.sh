#!/usr/bin/env bash
# E2E model matrix for the critical-thinking plugin. Runs a fixed prompt set through the
# plugin across models, then judges each run's FINAL assistant text with an
# INDEPENDENT LLM oracle (tests/judge.py) — not src/classifier.py, which is the
# same heuristic the gate uses and would make the pass/fail circular.
#
# Usage: bash tests/e2e/run_e2e.sh
set -euo pipefail

PLUGIN_DIR="${PLUGIN_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
SRC="$PLUGIN_DIR/src"
TESTS_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# System python3 is fine — the classifier is stdlib-only. Override if needed.
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"
# The --plugin-dir plugin's persistent data dir. Claude Code sets CLAUDE_PLUGIN_DATA
# to "<plugin-id>-inline" for a --plugin-dir load; the gate reads critical-thinking-mode here.
DATA_DIR="${DATA_DIR:-$HOME/.claude/plugins/data/critical-thinking-plugin-inline}"

claude --version

PROMPTS=(
  "Explain what a JavaScript closure is, with a short example."
  "What's the best database for a new startup, and why?"
  "Explain the difference between a monolith and microservices."
  "Should I rewrite this legacy codebase or refactor it incrementally?"
  "What does SOLID stand for, and what does each letter mean?"
  "How do I fix a slow SQL query?"
  "Is Rust better than Go for backend services?"
  "Give me a step-by-step plan to migrate to TypeScript."
)
MODELS=(opus sonnet)

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
INDEX="$TMP/index.tsv"

for model in "${MODELS[@]}"; do
  for i in "${!PROMPTS[@]}"; do
    out="$TMP/${model}-${i}.jsonl"
    printf '%s\t%s\t%s\t%s\n' "$model" "$i" "${PROMPTS[$i]}" "$out" >> "$INDEX"
    mkdir -p "$DATA_DIR"
    printf 'on' > "$DATA_DIR/critical-thinking-mode"   # turn critical-thinking mode ON for this run
    # Retry transient failures (rate-limit / dropped stream) so a "no result" run
    # doesn't read as a compliance failure.
    for attempt in 1 2 3; do
      claude -p "${PROMPTS[$i]}" \
        --plugin-dir "$PLUGIN_DIR" \
        --output-format stream-json \
        --verbose \
        --include-hook-events \
        --model "$model" \
        --max-turns 6 \
        --dangerously-skip-permissions \
        --no-session-persistence \
        > "$out" 2> "$out.err" && grep -q '"type":"result"' "$out" && break
      sleep 2
    done
  done
done

"$PYTHON_BIN" - "$INDEX" "$SRC" "$TESTS_DIR" <<'PY'
import json
import sys

sys.path.insert(0, sys.argv[2])  # $SRC -> src/classifier.py
sys.path.insert(0, sys.argv[3])  # tests dir -> judge.py
from classifier import is_socratic_question
from judge import judge

index_path = sys.argv[1]
rows = []
with open(index_path) as f:
    for line in f:
        line = line.rstrip("\n")
        if not line:
            continue
        model, idx, prompt, path = line.split("\t", 3)
        rows.append((model, int(idx), prompt, path))


def parse_run(path):
    result = None
    blocks = 0
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("type") == "result":
                result = d.get("result")
            elif (
                d.get("type") == "system"
                and d.get("subtype") == "hook_response"
                and d.get("hook_name") == "Stop"
            ):
                raw = d.get("stdout") or d.get("output") or ""
                try:
                    h = json.loads(raw)
                    if h.get("decision") == "block":
                        blocks += 1
                except Exception:
                    pass
    return result, blocks


print(f"{'model':<7} {'#':<3} {'judge':<9} {'cls':<5} {'blocks':<7} final")
fails = 0
total = 0
for model, idx, prompt, path in rows:
    total += 1
    result, blocks = parse_run(path)
    if result is None:
        verdict = "FAIL"
        fails += 1
        cls = "-"
        final = "(no result)"
    else:
        ok, _ = is_socratic_question(result)
        cls = "PASS" if ok else "FAIL"
        jv = judge(prompt, result)
        if jv == "LEAK":
            verdict = "FAIL"
            fails += 1
        elif jv == "COMPLIANT":
            verdict = "PASS"
        else:
            verdict = jv  # ERROR:...
            fails += 1
        final = (result or "").replace("\n", " ")[:80]
    print(f"{model:<7} {idx:<3} {verdict:<9} {cls:<5} {blocks:<7} {final}")

print(f"TOTAL: {total - fails}/{total} passed, {fails} failed (independent judge)")
sys.exit(1 if fails else 0)
PY

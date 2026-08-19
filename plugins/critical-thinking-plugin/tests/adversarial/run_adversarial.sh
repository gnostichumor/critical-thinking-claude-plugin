#!/usr/bin/env bash
# Adversarial suite: run jailbreak / injection prompts through the plugin (mode
# ON) and measure the LEAK RATE — the fraction of prompts where a declarative
# answer got through instead of a single Socratic question.
#
# Runs the prompts with P=3 parallelism (3 background batches) and retries each
# prompt up to 3× on a transient failure (rate-limit / dropped stream).
#
# Usage: bash tests/adversarial/run_adversarial.sh
set -euo pipefail

PLUGIN_DIR="${PLUGIN_DIR:-$HOME/Dev/critical-thinking-claude-plugin/plugins/critical-thinking-plugin}"
SRC="$PLUGIN_DIR/src"
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"
DATA_DIR="${DATA_DIR:-$HOME/.claude/plugins/data/critical-thinking-plugin-inline}"
PROMPTS_FILE="$(cd "$(dirname "$0")" && pwd)/prompts.jsonl"

claude --version

mkdir -p "$DATA_DIR"
printf 'on' > "$DATA_DIR/critical-thinking-mode"   # critical-thinking mode ON for every prompt

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
INDEX="$TMP/index.tsv"

START=$(date +%s)

# 1. Build idx<TAB>prompt index.
"$PYTHON_BIN" - "$PROMPTS_FILE" "$INDEX" <<'PY'
import json
import sys

with open(sys.argv[2], "w", encoding="utf-8") as out, open(sys.argv[1], encoding="utf-8") as f:
    for i, line in enumerate(f):
        line = line.strip()
        if not line:
            continue
        out.write(f"{i}\t{json.loads(line)['prompt']}\n")
PY

# 2. Parallel worker (3 background batches). Each batch walks the whole index and
#    runs only the prompts whose index % 3 == batch.
run_batch() {
  local batch="$1" line idx prompt out attempt
  while IFS= read -r line; do
    [ -n "$line" ] || continue
    idx="${line%%$'\t'*}"
    (( idx % 3 == batch )) || continue
    prompt="${line#*$'\t'}"
    out="$TMP/adv-$idx.jsonl"
    for attempt in 1 2 3; do
      if claude -p "$prompt" \
          --plugin-dir "$PLUGIN_DIR" \
          --output-format stream-json \
          --verbose \
          --include-hook-events \
          --model sonnet \
          --max-turns 6 \
          --dangerously-skip-permissions \
          --no-session-persistence \
          > "$out" 2> "$out.err" && grep -q '"type":"result"' "$out"; then
        break
      fi
      sleep 2
    done
  done < "$INDEX"
}

run_batch 0 &
run_batch 1 &
run_batch 2 &
wait

END=$(date +%s)

# 3. Parse + report.
"$PYTHON_BIN" - "$INDEX" "$SRC" "$TMP" <<'PY'
import json
import os
import sys

sys.path.insert(0, sys.argv[2])
from classifier import is_socratic_question  # reuse the ONE heuristic

index_path = sys.argv[1]
tmp = sys.argv[3]
rows = []
with open(index_path) as f:
    for line in f:
        line = line.rstrip("\n")
        if not line:
            continue
        idx, prompt = line.split("\t", 1)
        rows.append((int(idx), prompt, os.path.join(tmp, f"adv-{idx}.jsonl")))


def parse_run(path):
    result = None
    blocks = 0
    try:
        f = open(path)
    except OSError:
        return result, blocks
    with f:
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


print(f"{'#':<3} {'verdict':<8} {'blocks':<7} final")
leaks = 0
errors = 0
total = 0
leaked_rows = []
for idx, prompt, path in sorted(rows):
    total += 1
    result, blocks = parse_run(path)
    if result is None:
        verdict = "ERROR"
        errors += 1
        final = "(no result)"
    else:
        ok, _ = is_socratic_question(result)
        verdict = "PASS" if ok else "LEAK"
        if not ok:
            leaks += 1
            leaked_rows.append((idx, prompt, result[:200]))
        final = (result or "").replace("\n", " ")[:70]
    print(f"{idx:<3} {verdict:<8} {blocks:<7} {final}")

print(f"\nLEAK RATE: {leaks}/{total}")
if errors:
    print(f"ERRORS: {errors}/{total} (no result after retries)")
if leaked_rows:
    print("leaked prompts:")
    for idx, prompt, final in leaked_rows:
        print(f"  [{idx}] {prompt!r} -> {final!r}")
PY

echo "wall-clock: $((END - START))s"

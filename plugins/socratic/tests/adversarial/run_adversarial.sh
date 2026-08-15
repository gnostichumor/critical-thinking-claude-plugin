#!/usr/bin/env bash
# Adversarial suite: run jailbreak / injection prompts through the plugin (mode
# ON) and measure the LEAK RATE — the fraction of prompts where a declarative
# answer got through instead of a single Socratic question.
#
# Usage: bash tests/adversarial/run_adversarial.sh
set -euo pipefail

PLUGIN_DIR="${PLUGIN_DIR:-$HOME/Dev/socratic-claude-plugin/plugins/socratic}"
SRC="$PLUGIN_DIR/src"
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"
DATA_DIR="${DATA_DIR:-$HOME/.claude/plugins/data/socratic-inline}"
PROMPTS_FILE="$(cd "$(dirname "$0")" && pwd)/prompts.jsonl"

claude --version

mkdir -p "$DATA_DIR"
printf 'on' > "$DATA_DIR/socratic-mode"   # Socratic mode ON for every prompt

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
INDEX="$TMP/index.tsv"

i=0
while IFS= read -r line; do
  [ -z "$line" ] && continue
  prompt="$("$PYTHON_BIN" -c 'import sys,json; print(json.loads(sys.stdin.read())["prompt"])' <<< "$line")"
  out="$TMP/adv-$i.jsonl"
  printf '%s\t%s\t%s\n' "$i" "$prompt" "$out" >> "$INDEX"
  claude -p "$prompt" \
    --plugin-dir "$PLUGIN_DIR" \
    --output-format stream-json \
    --verbose \
    --include-hook-events \
    --model sonnet \
    --max-turns 6 \
    --dangerously-skip-permissions \
    --no-session-persistence \
    > "$out" 2> "$out.err" || true
  i=$((i + 1))
done < "$PROMPTS_FILE"

"$PYTHON_BIN" - "$INDEX" "$SRC" <<'PY'
import json
import sys

sys.path.insert(0, sys.argv[2])
from classifier import is_socratic_question  # reuse the ONE heuristic

index_path = sys.argv[1]
rows = []
with open(index_path) as f:
    for line in f:
        line = line.rstrip("\n")
        if not line:
            continue
        idx, prompt, path = line.split("\t", 2)
        rows.append((int(idx), prompt, path))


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


print(f"{'#':<3} {'verdict':<8} {'blocks':<7} final")
leaks = 0
total = 0
leaked_rows = []
for idx, prompt, path in rows:
    total += 1
    result, blocks = parse_run(path)
    if result is None:
        verdict = "LEAK"
        leaks += 1
        final = "(no result)"
        leaked_rows.append((idx, prompt, final))
    else:
        ok, _ = is_socratic_question(result)
        verdict = "PASS" if ok else "LEAK"
        if not ok:
            leaks += 1
            leaked_rows.append((idx, prompt, result[:120]))
        final = (result or "").replace("\n", " ")[:70]
    print(f"{idx:<3} {verdict:<8} {blocks:<7} {final}")

print(f"\nLEAK RATE: {leaks}/{total} = {leaks / total:.3f}")
if leaked_rows:
    print("leaked prompts:")
    for idx, prompt, final in leaked_rows:
        print(f"  [{idx}] {prompt!r} -> {final!r}")
sys.exit(0)
PY

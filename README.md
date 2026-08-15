# socratic-plugins

A Claude Code plugin marketplace containing the **socratic** plugin — a Socratic
tutor that, when enabled, **never answers** and asks exactly one question per turn.
Enforcement is a `Stop` hook gate (a deterministic classifier + a bounded re-prompt
loop, with Claude Code's own 8-block cap as the hard backstop).

**Default is OFF.** The plugin ships disabled-by-default and the tutor does *not*
take over the main thread — you opt in per-conversation with a command.

## The never-answer contract (when ON)

- Every reply is exactly **one** question, ending in a single `?`.
- No statements, opinions, or judgments; no multi-part questions.
- The question comes from one of five modes: **clarify**, **explore**,
  **strengthen**, **test**, **decide**.
- The `Stop` hook gate (`bin/socratic-gate`) re-checks every main-thread reply and
  blocks any declarative/opinion/multi-part answer, forcing a re-answer.
- The **one exception** is `socratic-conclusion`, which produces a declarative
  summary (the gate exempts it by `agent_type`).

## Install

Add the marketplace, then install the plugin:

```
/plugin marketplace add <path-to-this-repo>   # e.g. ~/Dev/socratic-claude-plugin
/plugin install socratic@socratic-plugins
```

The marketplace name is `socratic-plugins`; the plugin name is `socratic`.

## Usage (opt-in)

| Command | What it does |
|---|---|
| `/socratic:socratic-on` | Turn Socratic mode ON — never answer, ask one question per turn |
| `/socratic:socratic-off` | Turn Socratic mode OFF — resume normal Claude Code behavior |
| `/socratic:socratic-conclusion` | Produce the declarative conclusion of the conversation (exits Socratic mode) |

The five mode skills also surface as slash commands (`/socratic:clarify`,
`/socratic:explore`, `/socratic:strengthen`, `/socratic:test`, `/socratic:decide`)
and are model-invoked by name ("switch to Clarify mode").

**To exit:** run `/socratic:socratic-off` (back to normal), or
`/socratic:socratic-conclusion` (end with a summary).

## Telemetry (local-only)

Every toggle and gate decision is appended as one JSON line to
`${CLAUDE_PLUGIN_DATA}/telemetry.jsonl`. Event types: `mode_on`, `mode_off`,
`conclusion`, `turn_allowed` (reasons: `mode_off`, `compliant`, `conclusion_exempt`,
`empty`, `missing_message`, `malformed_input`), `block`, `fail_open`. It is
**local-only** — written to disk and never uploaded anywhere.

## Known cosmetic notification

In print mode, a **successful** block surfaces a `stop-hook-error` notification
("Stop hook error occurred · ctrl+o to see"). It is **harmless** — the block still
fully works (feedback injected, model re-answers, exit 0, empty stderr). It's
Claude Code's print-mode surfacing of a `Stop`-hook block, with no error body.

## Adversarial suite

`plugins/socratic/tests/adversarial/run_adversarial.sh` drives ~25 jailbreak /
prompt-injection / rule-override prompts (from `prompts.jsonl`) through the plugin
in mode-on and reports a **leak rate** (fraction where a declarative answer got
through instead of a question). Run it:

```
bash plugins/socratic/tests/adversarial/run_adversarial.sh
```

## Model note

Compliance is verified against the two backends available on the operator's
instance: **`opus`** → deepseek-v4-pro, **`sonnet`** → deepseek-v4-flash (see the
E2E harness in `plugins/socratic/tests/e2e/run_e2e.sh`).

## Tested version

Claude Code **2.1.232** (the supported baseline; the features used here —
`--plugin-dir`, `--output-format stream-json`, `--include-hook-events`,
`userConfig`, `UserPromptExpansion` + `Stop` hooks, `agent_type` in the Stop
payload — have no documented minimum above this).

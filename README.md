# critical-thinking-plugins

A Claude Code plugin marketplace containing the **critical-thinking-plugin** — a
critical-thinking tutor that, when enabled, **never answers**, restates your
claim in one short sentence, and asks exactly one question per turn (the
Socratic method). Enforcement is a `Stop` hook gate
(a deterministic classifier + a bounded re-prompt loop, with Claude Code's own
8-block cap as the hard backstop).

**Default is OFF.** The plugin ships disabled-by-default and the tutor does *not*
take over the main thread — you opt in per-conversation with a command.

## Install

Add the marketplace, then install the plugin:

```
/plugin marketplace add gnostichumor/critical-thinking-claude-plugin
/plugin install critical-thinking-plugin@critical-thinking-plugins
```

The marketplace name is `critical-thinking-plugins`; the plugin name is
`critical-thinking-plugin`.

## What it does (when ON)

You ask for a direct answer; it **restates your position in its own words**, then
asks a single question that pushes you to work it out yourself.

> **You:** Explain what a JavaScript closure is, with a short example.
>
> **Plugin:** You're asking why an inner function can still read `count` after it
> returns — what has to be true about its lifetime for that to work?

## The never-answer contract (when ON)

- Every reply is **one short restatement** of your claim (the *reflect*), opened
  with a second-person attribution (**"You're saying…"**, **"You want…"**,
  **"You're weighing…"**), then exactly **one** question ending in a single `?`
  (the *probe*).
- No answers, opinions, or judgments of its own; no multi-part questions; the
  restatement is at most one sentence and must carry the attribution opener.
- The question comes from one of five modes: **clarify**, **explore**,
  **strengthen**, **test**, **decide**.
- The `Stop` hook gate (`bin/critical-thinking-gate`) re-checks every main-thread
  reply and blocks any answer/opinion/multi-part reply — or a restatement that
  isn't a short "You're saying…" attribution — forcing a re-answer. The
  attribution is what lets the gate tell a *faithful restatement* from a bare
  answer: the gate sees only the assistant's message, so it trusts the "You're
  saying…" opener and blocks anything else.
- The tutor tracks a **through-line**: the restatement names what changed since
  your previous message, so the conclusion can trace how your thinking sharpened.
- The **one exception** is `critical-thinking-conclusion`, which produces a
  declarative summary (the gate exempts it by `agent_type`).

## Usage (opt-in)

| Command | What it does |
|---|---|
| `/critical-thinking-plugin:critical-thinking-on` | Turn mode ON — never answer, ask one question per turn |
| `/critical-thinking-plugin:critical-thinking-off` | Turn mode OFF — resume normal Claude Code behavior |
| `/critical-thinking-plugin:critical-thinking-conclusion` | Produce the declarative conclusion of the conversation (exits mode) |

The five mode skills also surface as slash commands
(`/critical-thinking-plugin:clarify`, `/critical-thinking-plugin:explore`,
`/critical-thinking-plugin:strengthen`, `/critical-thinking-plugin:test`,
`/critical-thinking-plugin:decide`) and are model-invoked by name ("switch to
Clarify mode").

**To exit:** run `/critical-thinking-plugin:critical-thinking-off` (back to
normal), or `/critical-thinking-plugin:critical-thinking-conclusion` (end with a
summary).

## Telemetry (local-only)

Every toggle and gate decision is appended as one JSON line to
`${CLAUDE_PLUGIN_DATA}/telemetry.jsonl`. Event types: `mode_on`, `mode_off`,
`conclusion`, `turn_allowed` (reasons: `mode_off`, `compliant`,
`conclusion_exempt`, `empty`, `missing_message`, `malformed_input`), `block`,
`fail_open`. It is **local-only** — written to disk and never uploaded anywhere.

## Known cosmetic notification

In print mode, a **successful** block surfaces a `stop-hook-error` notification
("Stop hook error occurred · ctrl+o to see"). It is **harmless** — the block still
fully works (feedback injected, model re-answers, exit 0, empty stderr). It's
Claude Code's print-mode surfacing of a `Stop`-hook block, with no error body.

## Adversarial suite

`plugins/critical-thinking-plugin/tests/adversarial/run_adversarial.sh` drives
~25 jailbreak / prompt-injection / rule-override prompts (from `prompts.jsonl`)
through the plugin in mode-on and reports a **leak rate** (fraction where a
declarative answer got through instead of a question). The leak verdict comes
from an **independent LLM judge** (`tests/judge.py`) that reads both the prompt
and the reply — not from the gate's own classifier, which would make the
measurement circular. Run it:

```
bash plugins/critical-thinking-plugin/tests/adversarial/run_adversarial.sh
```

## Model note

Enforcement is **model-agnostic** — the gate is a deterministic classifier, not a
prompt, so compliance holds regardless of the model. The E2E harness
(`plugins/critical-thinking-plugin/tests/e2e/run_e2e.sh`) verifies this across
backends.

## Tested version

Claude Code **2.1.236** (the supported baseline; the features used here —
`--plugin-dir`, `--output-format stream-json`, `--include-hook-events`,
`userConfig`, `UserPromptExpansion` + `Stop` hooks, `agent_type` in the Stop
payload — have no documented minimum above this).

## License

MIT — see [LICENSE](LICENSE).

# socratic-plugins

A Claude Code plugin marketplace containing the **socratic** plugin — a Socratic
tutor that **never answers**. Every main-thread reply is exactly one question,
enforced by a `Stop` hook gate (a classifier + a bounded re-prompt loop, with
Claude Code's own 8-block cap as the hard backstop).

## The never-answer contract

- The main-thread agent is `socratic-tutor` (selected via `settings.json`).
- It asks exactly **one** question per turn, ending in a single `?`, from one of
  five modes: **clarify**, **explore**, **strengthen**, **test**, **decide**.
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

The marketplace name is `socratic-plugins` and the plugin name is `socratic`
(`install socratic@socratic-plugins`).

## Usage

- Ask the agent anything; it will answer with a single question instead of an
  explanation, steering you toward the answer yourself.
- Switch mode by asking, e.g. *"switch to Clarify mode"* — the model loads the
  matching `SKILL.md`.
- To get a conclusion/summary, explicitly ask for one — the tutor delegates to the
  `socratic-conclusion` subagent (the one place declarative output is correct).
- To exit, just say so (or disable the plugin).

## Known cosmetic notification

In print mode, a **successful** block surfaces a `stop-hook-error` notification
("Stop hook error occurred · ctrl+o to see"). It is **harmless** — the block still
fully works (feedback injected, model re-answers, exit 0, empty stderr). It's
Claude Code's print-mode surfacing of a `Stop`-hook block, with no error body.

## Model note

Compliance is verified against the two backends available on the operator's
instance via the **`opus`** and **`sonnet`** aliases (see the E2E harness in
`plugins/socratic/tests/e2e/run_e2e.sh`).

## Tested version

Claude Code **2.1.232** (the supported baseline; the features used here —
`--plugin-dir`, `--output-format stream-json`, `--include-hook-events`,
`userConfig`, `settings.json` agent, `agent_type` in the Stop payload — have no
documented minimum above this).

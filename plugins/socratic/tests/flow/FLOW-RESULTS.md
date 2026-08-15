# Opt-in mode — end-to-end flow verification

Verified the `command → UserPromptExpansion hook → mode state → mode-aware Stop
gate` loop end-to-end on a live instance (Claude Code **2.1.233**), using
`--plugin-dir ~/Dev/socratic-claude-plugin/plugins/socratic` (live code).

## 1. Exact command invocations (namespaced)

| Command | Verified slash string |
|---|---|
| Turn on | `/socratic:socratic-on` |
| Turn off | `/socratic:socratic-off` |
| Conclusion | `/socratic:socratic-conclusion` |

Commands surface **namespaced by plugin id** (`socratic:`), confirmed from the
session's `slash_commands` list — not the bare `/socratic-on` form.

## 2. Hook fires + sets state

- `UserPromptExpansion` hook **fires** for a plugin command, with
  `command_name` = the full namespaced string (e.g. `socratic:socratic-on`).
- State file `${CLAUDE_PLUGIN_DATA}/socratic-mode` → `on` after `/socratic:socratic-on`.
  (For a `--plugin-dir` load, `CLAUDE_PLUGIN_DATA` = `~/.claude/plugins/data/socratic-inline`.)
- `telemetry.jsonl` gains a `mode_on` event:
  `{"ts":"…","event":"mode_on","command_name":"socratic:socratic-on"}`

## 3. Full flow

| Step | Result | Evidence (excerpt) |
|---|---|---|
| `/socratic:socratic-on` | mode `on` | `mode_on` telemetry + state file `on` |
| declarative prompt (on) | **gated → question** | *"Why can the inner function still read `count` after `makeCounter` has already returned?"* |
| `/socratic:socratic-off` | mode `off` | *"Confirmed — Socratic mode is off. I'm back to answering directly…"* |
| declarative prompt (off) | **normal answer (not gated)** | *"A **closure** is a function that 'remembers' the variables in the scope where it was *defined*…"* (+ code examples) |
| conclusion | **declarative summary (not gated)** | via `--agent socratic-conclusion`: *"**Bottom line: the user chose Rust for a new high-throughput backend service, prioritizing raw performance.**"* |

For `/socratic:socratic-conclusion` the hook sets mode `off` (telemetry
`{"event":"conclusion","command_name":"socratic:socratic-conclusion"}` and the
state file reads `off` afterward). In `-p` (headless) mode with no prior
conversation, the command body's *delegate-to-subagent* step doesn't render a
final summary (the tool loop has nothing to summarize); in a real session the
conclusion agent produces the summary — demonstrated here via `--agent`.

## 4. Does `claude -p "/socratic-on"` expand slash commands?

**Yes** — `claude -p "/socratic:socratic-on"` expands the namespaced command,
fires the `UserPromptExpansion` hook, and the command body runs. (The bare
`/socratic-on` is not a command; the plugin-namespaced form is required.)

## 5. Telemetry sample (event variety)

```jsonl
{"ts": "2026-08-15T23:07:32.412830+00:00", "event": "mode_on", "command_name": "socratic:socratic-on"}
{"ts": "2026-08-15T23:07:57.910874+00:00", "event": "block", "retry_depth": 1, "message_len": 2487, "reason": "no_question"}
{"ts": "2026-08-15T23:08:01.281652+00:00", "event": "turn_allowed", "reason": "compliant"}
{"ts": "2026-08-15T23:08:02.479726+00:00", "event": "mode_off", "command_name": "socratic:socratic-off"}
{"ts": "2026-08-15T23:08:52.897906+00:00", "event": "turn_allowed", "reason": "conclusion_exempt", "agent_type": "socratic:socratic-conclusion"}
{"ts": "2026-08-15T23:08:54.194239+00:00", "event": "conclusion", "command_name": "socratic:socratic-conclusion"}
```

Distinct event types observed: `mode_on`, `mode_off`, `conclusion`,
`turn_allowed` (reasons `compliant` / `mode_off` / `conclusion_exempt`), `block`.

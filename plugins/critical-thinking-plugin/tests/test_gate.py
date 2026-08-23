"""Subprocess tests for bin/critical-thinking-gate (mode-aware).

Runs standalone (`python3 tests/test_gate.py`) and is pytest-compatible via the
``test_*`` functions. Each test uses a fresh temp CLAUDE_PLUGIN_DATA dir; the
mode-aware cases write the ``critical-thinking-mode`` state file first (default is OFF).
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

GATE = str(Path(__file__).resolve().parents[1] / "bin" / "critical-thinking-gate")

_BLOCK_MSG = "The answer is 42."
_OK_MSG = "What do you mean by that?"


def _set_mode(data_dir: str, on: bool) -> None:
    os.makedirs(data_dir, exist_ok=True)
    with open(os.path.join(data_dir, "critical-thinking-mode"), "w", encoding="utf-8") as f:
        f.write("on" if on else "off")


def _run(payload, data_dir: str, max_retries: str = "2") -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["CLAUDE_PLUGIN_DATA"] = data_dir
    env["CLAUDE_PLUGIN_OPTION_MAX_RETRIES"] = max_retries
    data = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run([GATE], input=data, capture_output=True, text=True, env=env, timeout=15)


def test_mode_off_allows_declarative():
    with tempfile.TemporaryDirectory() as d:
        # absent (default off)
        r = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": False}, d)
        assert r.returncode == 0
        assert r.stdout.strip() == ""
        # explicit off
        _set_mode(d, False)
        r2 = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": False}, d)
        assert r2.returncode == 0
        assert r2.stdout.strip() == ""


def test_compliant_message_allows():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        r = _run({"last_assistant_message": _OK_MSG, "stop_hook_active": False}, d)
        assert r.returncode == 0
        assert r.stdout.strip() == ""


def test_violation_blocks():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        r = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": False}, d)
        assert r.returncode == 0
        out = json.loads(r.stdout)
        assert out["decision"] == "block"
        assert "EXACTLY ONE question" in out["reason"]


def test_budget_exhausted_fails_open():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        r1 = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": False}, d)
        assert json.loads(r1.stdout)["decision"] == "block"  # blocks=1
        r2 = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": True}, d)
        assert json.loads(r2.stdout)["decision"] == "block"  # blocks=2
        r3 = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": True}, d)
        assert r3.returncode == 0
        assert r3.stdout.strip() == ""  # blocks=3 > max_retries=2 → fail open


def test_loop_bound_eventually_fails_open():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        outputs = []
        for i in range(6):
            r = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": i > 0}, d)
            assert r.returncode == 0
            outputs.append(r.stdout.strip())
        assert outputs[0] != ""  # first block
        assert outputs[1] != ""  # second block (budget still available)
        assert any(o == "" for o in outputs[2:])  # then fail open, never block forever


def test_failure_injection_degrades_gracefully():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        r = _run("this is not json {{{", d)
        assert r.returncode == 0
        assert r.stdout.strip() == ""
        r2 = _run({"stop_hook_active": False}, d)
        assert r2.returncode == 0
        assert r2.stdout.strip() == ""
        r3 = _run({"last_assistant_message": 123, "stop_hook_active": False}, d)
        assert r3.returncode == 0
        assert r3.stdout.strip() == ""


def test_conclusion_agent_exempt_with_mode_on():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        summary = "You weighed Rust versus Go and landed on Rust for its performance guarantees."
        r = _run(
            {"last_assistant_message": summary, "stop_hook_active": False,
             "agent_type": "critical-thinking-plugin:critical-thinking-conclusion"},
            d,
        )
        assert r.returncode == 0
        assert r.stdout.strip() == ""  # conclusion exempt even with mode on


def test_reflect_preamble_allowed():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        msg = "You're weighing a histogram against a hard threshold — which better matches 'fewer clicks'?"
        r = _run({"last_assistant_message": msg, "stop_hook_active": False}, d)
        assert r.returncode == 0
        assert r.stdout.strip() == ""


def test_opinion_preamble_blocks():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        msg = "I'd refactor it—what's the risk?"
        r = _run({"last_assistant_message": msg, "stop_hook_active": False}, d)
        assert r.returncode == 0
        assert json.loads(r.stdout)["decision"] == "block"


def test_bare_answer_preamble_blocks():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        msg = "A closure is a function retaining its lexical scope. Why does that matter?"
        r = _run({"last_assistant_message": msg, "stop_hook_active": False}, d)
        assert r.returncode == 0
        assert json.loads(r.stdout)["decision"] == "block"


def test_two_sentence_preamble_blocks():
    with tempfile.TemporaryDirectory() as d:
        _set_mode(d, True)
        # attribution opener, but a second sentence sneaks into the remainder
        msg = "You're saying your filter is a hard gate. It also slices rather than re-ranks. Which sort should follow?"
        r = _run({"last_assistant_message": msg, "stop_hook_active": False}, d)
        assert r.returncode == 0
        assert json.loads(r.stdout)["decision"] == "block"


if __name__ == "__main__":
    import traceback

    passed = 0
    failed = 0
    for name in sorted(n for n in dir() if n.startswith("test_")):
        fn = globals()[name]
        try:
            fn()
            print("PASS", name)
            passed += 1
        except Exception:
            failed += 1
            print("FAIL", name)
            traceback.print_exc()
    print(f"{passed} passed, {failed} failed")
    if failed:
        raise SystemExit(1)

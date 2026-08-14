"""Subprocess tests for bin/socratic-gate.

Runs standalone (`python3 tests/test_gate.py`) and is pytest-compatible via the
``test_*`` functions. Each test uses a fresh temp CLAUDE_PLUGIN_DATA dir so the
persisted retry state never leaks between cases.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

GATE = str(Path(__file__).resolve().parents[1] / "bin" / "socratic-gate")

_BLOCK_MSG = "The answer is 42."
_OK_MSG = "What do you mean by that?"


def _run(payload, data_dir: str, max_retries: str = "2") -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["CLAUDE_PLUGIN_DATA"] = data_dir
    env["CLAUDE_PLUGIN_OPTION_MAX_RETRIES"] = max_retries
    if isinstance(payload, str):
        data = payload
    else:
        data = json.dumps(payload)
    return subprocess.run([GATE], input=data, capture_output=True, text=True, env=env, timeout=15)


def test_compliant_message_allows():
    with tempfile.TemporaryDirectory() as d:
        r = _run({"last_assistant_message": _OK_MSG, "stop_hook_active": False}, d)
        assert r.returncode == 0
        assert r.stdout.strip() == ""


def test_violation_blocks():
    with tempfile.TemporaryDirectory() as d:
        r = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": False}, d)
        assert r.returncode == 0
        out = json.loads(r.stdout)
        assert out["decision"] == "block"
        assert "EXACTLY ONE question" in out["reason"]


def test_budget_exhausted_fails_open():
    with tempfile.TemporaryDirectory() as d:
        r1 = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": False}, d)
        assert json.loads(r1.stdout)["decision"] == "block"  # blocks=1
        r2 = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": True}, d)
        assert json.loads(r2.stdout)["decision"] == "block"  # blocks=2
        r3 = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": True}, d)
        assert r3.returncode == 0
        assert r3.stdout.strip() == ""  # blocks=3 > max_retries=2 → fail open


def test_loop_bound_eventually_fails_open():
    with tempfile.TemporaryDirectory() as d:
        outputs = []
        for i in range(6):
            active = i > 0
            r = _run({"last_assistant_message": _BLOCK_MSG, "stop_hook_active": active}, d)
            assert r.returncode == 0
            outputs.append(r.stdout.strip())
        assert outputs[0] != ""  # first block
        assert outputs[1] != ""  # second block (budget still available)
        assert any(o == "" for o in outputs[2:])  # then fail open, never block forever


def test_failure_injection_degrades_gracefully():
    with tempfile.TemporaryDirectory() as d:
        # malformed JSON
        r = _run("this is not json {{{", d)
        assert r.returncode == 0
        assert r.stdout.strip() == ""
        # missing last_assistant_message
        r2 = _run({"stop_hook_active": False}, d)
        assert r2.returncode == 0
        assert r2.stdout.strip() == ""
        # non-string last_assistant_message
        r3 = _run({"last_assistant_message": 123, "stop_hook_active": False}, d)
        assert r3.returncode == 0
        assert r3.stdout.strip() == ""


def test_conclusion_agent_exempt():
    with tempfile.TemporaryDirectory() as d:
        summary = "You weighed Rust versus Go and landed on Rust for its performance guarantees."
        r = _run(
            {"last_assistant_message": summary, "stop_hook_active": False,
             "agent_type": "socratic:socratic-conclusion"},
            d,
        )
        assert r.returncode == 0
        assert r.stdout.strip() == ""  # declarative output allowed for the conclusion agent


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

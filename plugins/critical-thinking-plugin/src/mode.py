"""Critical-thinking mode state + local telemetry (stdlib only, no network).

State lives in ``${CLAUDE_PLUGIN_DATA}/critical-thinking-mode`` ("on" / "off";
absent = off) and persists across sessions/updates. ``log_event`` appends one
JSON line per decision/toggle to ``${CLAUDE_PLUGIN_DATA}/telemetry.jsonl``.
"""

from __future__ import annotations

import datetime
import json
import os


def _data_dir() -> str:
    return os.environ.get("CLAUDE_PLUGIN_DATA") or "/tmp"


def _mode_path() -> str:
    return os.path.join(_data_dir(), "critical-thinking-mode")


def _telemetry_path() -> str:
    return os.path.join(_data_dir(), "telemetry.jsonl")


def get_mode() -> str:
    """Return "on", "off", or "" (absent)."""
    try:
        with open(_mode_path(), encoding="utf-8") as f:
            value = f.read().strip()
    except Exception:
        return ""
    return value if value in ("on", "off") else ""


def set_mode(on: bool) -> None:
    os.makedirs(_data_dir(), exist_ok=True)
    with open(_mode_path(), "w", encoding="utf-8") as f:
        f.write("on" if on else "off")


def log_event(event: str, **fields) -> None:
    """Append one JSON line: {"ts": <ISO-8601 UTC>, "event": event, **fields}."""
    rec = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "event": event,
        **fields,
    }
    try:
        os.makedirs(_data_dir(), exist_ok=True)
        with open(_telemetry_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass

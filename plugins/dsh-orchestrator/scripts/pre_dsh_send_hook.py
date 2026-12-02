#!/usr/bin/env python3
"""Codex PreToolUse hook for dsh_send.

Automatically injects `/codex-handoff-reply` on the first turn of each new
DeepSeek Harness session (or protects leading `/goal` by appending inline
structured reply requirements) whenever `dsh-orchestrator@local-plugins`
is enabled in `~/.codex/config.toml`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tomllib

PLUGIN_ID = "dsh-orchestrator@local-plugins"
MAX_STATE_ENTRIES = 200
GOAL_SUFFIX = (
    "\n\n[回传要求] 结束时请简洁提供："
    "1) 状态 DONE/PARTIAL/BLOCKED（禁止隐瞒失败或越界修改）；"
    "2) 改动文件与关键 file:line 证据；"
    "3) 真实执行的验证命令与退出码；"
    "4) 阻塞与需上游裁决项。"
)


def _noop() -> None:
    sys.stdout.write("{}\n")
    sys.stdout.flush()


def _is_plugin_enabled(config_path: Path) -> bool:
    if not config_path.is_file():
        return False
    try:
        data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return False
    plugins = data.get("plugins")
    if not isinstance(plugins, dict):
        return False
    entry = plugins.get(PLUGIN_ID)
    if not isinstance(entry, dict):
        return False
    return entry.get("enabled") is True


def _load_state(state_path: Path) -> list[str]:
    if not state_path.is_file():
        return []
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    keys = data.get("seen_keys") if isinstance(data, dict) else None
    if not isinstance(keys, list):
        return []
    return [k for k in keys if isinstance(k, str)]


def _save_state(state_path: Path, seen_keys: list[str]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    trimmed = seen_keys[-MAX_STATE_ENTRIES:]
    tmp_path = state_path.with_suffix(".tmp")
    tmp_path.write_text(
        json.dumps({"seen_keys": trimmed}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp_path, state_path)


def _build_target_key(tool_input: dict, event: dict) -> str:
    ws = tool_input.get("workspace_id")
    if isinstance(ws, str) and ws.strip():
        return f"ws:{ws.strip()}"
    raw_cwd = tool_input.get("cwd") or event.get("cwd") or ""
    if isinstance(raw_cwd, str) and raw_cwd.strip():
        return os.path.normcase(os.path.normpath(raw_cwd.strip()))
    return ""


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    raw = sys.stdin.read()
    if not raw.strip():
        _noop()
        return

    event = json.loads(raw)
    if not isinstance(event, dict):
        _noop()
        return

    tool_name = str(event.get("tool_name") or "")
    if not tool_name.endswith("dsh_send"):
        _noop()
        return

    config_path = Path(
        os.environ.get("DSH_ORCH_CONFIG_TOML")
        or (Path.home() / ".codex" / "config.toml")
    )
    if not _is_plugin_enabled(config_path):
        _noop()
        return

    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict):
        _noop()
        return

    message = tool_input.get("message")
    if not isinstance(message, str) or not message.strip():
        _noop()
        return

    existing_session = tool_input.get("session_id")
    if isinstance(existing_session, str) and existing_session.strip():
        _noop()
        return

    codex_session_id = str(event.get("session_id") or "")
    target_key = _build_target_key(tool_input, event)
    composite_key = f"{codex_session_id}||{target_key}"

    state_path = Path(
        os.environ.get("DSH_ORCH_STATE_FILE")
        or (Path.home() / ".codex" / "dsh-orchestrator-hook-state.json")
    )
    seen_keys = _load_state(state_path)
    is_new_session = tool_input.get("new_session") is True or (
        composite_key not in seen_keys
    )

    if not is_new_session:
        _noop()
        return

    # Record before emitting updatedInput so subsequent non-new_session calls skip.
    if composite_key in seen_keys:
        seen_keys.remove(composite_key)
    seen_keys.append(composite_key)
    _save_state(state_path, seen_keys)

    stripped = message.lstrip()
    if stripped.startswith("/codex-handoff-reply"):
        _noop()
        return

    if stripped.startswith("/goal"):
        if "[回传要求]" in message:
            _noop()
            return
        new_message = message.rstrip() + GOAL_SUFFIX
    else:
        new_message = "/codex-handoff-reply\n" + message

    updated_input = dict(tool_input)
    updated_input["message"] = new_message

    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "updatedInput": updated_input,
        }
    }
    sys.stdout.write(json.dumps(output, ensure_ascii=False) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        _noop()

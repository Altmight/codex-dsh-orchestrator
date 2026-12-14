#!/usr/bin/env python3
"""Codex PreToolUse hook for dsh_send.

Adds the reply contract to sends without an explicit DeepSeek Harness session
ID whenever `dsh-orchestrator@local-plugins` is enabled. A leading `/goal`
keeps its position and receives the reply contract inline.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tomllib

PLUGIN_ID = "dsh-orchestrator@local-plugins"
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

    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    config_path = Path(os.environ.get("DSH_ORCH_CONFIG_TOML") or codex_home / "config.toml")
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

    first_word = message.split(maxsplit=1)[0]
    if first_word == "/codex-handoff-reply":
        _noop()
        return

    if first_word == "/goal":
        if any(line.lstrip().startswith("[回传要求]") for line in message.splitlines()):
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

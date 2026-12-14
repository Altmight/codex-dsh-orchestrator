import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HOOK = (
    Path(__file__).resolve().parents[1]
    / "plugins"
    / "dsh-orchestrator"
    / "scripts"
    / "pre_dsh_send_hook.py"
)
PREFIX = "/codex-handoff-reply\n"


class PreDshSendHookTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.codex_home = Path(directory.name)
        self.config_path = self.codex_home / "config.toml"
        self.write_config(self.config_path, enabled=True)
        self.env = os.environ.copy()
        self.env.pop("DSH_ORCH_CONFIG_TOML", None)
        self.env["CODEX_HOME"] = str(self.codex_home)
        self.env["DSH_ORCH_STATE_FILE"] = str(self.codex_home / "old-state.json")

    def write_config(self, path, *, enabled):
        value = "true" if enabled else "false"
        path.write_text(
            f'[plugins."dsh-orchestrator@local-plugins"]\nenabled = {value}\n',
            encoding="utf-8",
        )

    def event(self, message, **arguments):
        return {
            "tool_name": "mcp__dsh_baton_orchestrator__dsh_send",
            "session_id": "same-codex-thread",
            "tool_input": {
                "cwd": str(self.codex_home / "same-worktree"),
                "message": message,
                **arguments,
            },
        }

    def run_hook(self, event):
        return self.run_raw_hook(json.dumps(event, ensure_ascii=False))

    def run_raw_hook(self, payload):
        result = subprocess.run(
            [sys.executable, "-B", str(HOOK)],
            input=payload,
            encoding="utf-8",
            capture_output=True,
            check=True,
            env=self.env,
            timeout=10,
        )
        return json.loads(result.stdout)

    def updated_input(self, result):
        output = result["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "allow")
        return output["updatedInput"]

    def test_same_directory_parallel_sends_each_receive_contract(self):
        events = [self.event("实现模块甲"), self.event("实现模块乙")]
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self.run_hook, events))

        for event, result in zip(events, results):
            original = event["tool_input"]
            self.assertEqual(
                self.updated_input(result),
                {**original, "message": PREFIX + original["message"]},
            )
        self.assertEqual(list(self.codex_home.iterdir()), [self.config_path])

    def test_retry_is_independent_and_already_rewritten_input_is_unchanged(self):
        event = self.event("重试任务", workspace_id="workspace-1", checks=["python -m unittest"])
        first = self.updated_input(self.run_hook(event))

        self.assertEqual(first, {**event["tool_input"], "message": PREFIX + "重试任务"})
        self.assertEqual(self.updated_input(self.run_hook(event)), first)
        self.assertEqual(self.run_hook({**event, "tool_input": first}), {})

    def test_goal_stays_first_with_one_inline_contract(self):
        message = "/goal 保持目标内容\n继续处理"
        event = self.event(message)
        updated = self.updated_input(self.run_hook(event))

        self.assertTrue(updated["message"].startswith(message + "\n\n[回传要求]"))
        self.assertEqual(updated["message"].count("[回传要求]"), 1)
        self.assertEqual(self.run_hook({**event, "tool_input": updated}), {})

    def test_goal_marker_in_task_prose_does_not_replace_reply_contract(self):
        message = "/goal 修改包含 [回传要求] 字样的文档"
        updated = self.updated_input(self.run_hook(self.event(message)))
        self.assertTrue(updated["message"].startswith(message + "\n\n[回传要求]"))

    def test_existing_command_and_explicit_session_are_unchanged(self):
        self.assertEqual(self.run_hook(self.event(PREFIX + "已有回传约定")), {})
        self.assertEqual(self.run_hook(self.event("增量返工", session_id="session-123")), {})

    def test_similar_slash_prefix_is_ordinary_task_text(self):
        for message in ("/goals is a path", "/codex-handoff-reply-notes is a path"):
            with self.subTest(message=message):
                self.assertEqual(
                    self.updated_input(self.run_hook(self.event(message)))["message"],
                    PREFIX + message,
                )

    def test_disabled_plugin_leaves_event_unchanged(self):
        self.write_config(self.config_path, enabled=False)
        self.assertEqual(self.run_hook(self.event("无需回传约定")), {})

    def test_explicit_config_overrides_codex_home_config(self):
        override_path = self.codex_home / "override.toml"
        self.write_config(override_path, enabled=False)
        self.env["DSH_ORCH_CONFIG_TOML"] = str(override_path)
        self.assertEqual(self.run_hook(self.event("沿用显式配置")), {})

    def test_missing_or_invalid_config_leaves_event_unchanged(self):
        self.config_path.unlink()
        self.assertEqual(self.run_hook(self.event("缺少配置")), {})
        self.config_path.write_text("not valid [[toml", encoding="utf-8")
        self.assertEqual(self.run_hook(self.event("配置错误")), {})

    def test_malformed_or_unrelated_events_leave_inputs_unchanged(self):
        for payload in ("", "{invalid-json", "[]", '{"tool_name":"dsh_send"}'):
            with self.subTest(payload=payload):
                self.assertEqual(self.run_raw_hook(payload), {})
        self.assertEqual(self.run_hook({**self.event("不用改写"), "tool_name": "dsh_wait"}), {})


if __name__ == "__main__":
    unittest.main()

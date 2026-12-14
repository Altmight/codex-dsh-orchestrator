"""Contract tests for the two natural-language skill entry points."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "plugins/dsh-orchestrator/skills/dsh-orchestrator/SKILL.md").read_text(encoding="utf-8")
REPLY = (ROOT / "dsh-skills/codex-handoff-reply/SKILL.md").read_text(encoding="utf-8")
RECOVERY = (ROOT / "plugins/dsh-orchestrator/skills/dsh-orchestrator/references/recovery.md").read_text(encoding="utf-8")
DIRECT = (ROOT / "antigravity-skills/dsh-direct/SKILL.md").read_text(encoding="utf-8")


class CollaborationContract(unittest.TestCase):
    def test_direct_antigravity_owns_its_runs_and_waits_in_background(self):
        for token in ("name: dsh-direct", "你和 DSH 一起做", "不调用 GPT", "禁止领用 GPT",
                      "new_session: true", "wait_command", "WaitMsBeforeAsync=500", "禁止再调 dsh_wait",
                      "harness-ui", "left_running", "最多两轮返工", "非 Git", "串行写"):
            self.assertIn(token, DIRECT)
        self.assertNotIn("codex_start_task", DIRECT)
        self.assertIn("Antigravity 独立直派", REPLY)

    def test_three_party_run_records_stay_with_gpt(self):
        self.assertIn("不给 Antigravity 发送 DSH 运行记录", SKILL)
        self.assertIn("不要求 Antigravity 提供或保存下游记录", RECOVERY)
        self.assertIn("dsh_list_runs", RECOVERY)
        self.assertIn("唯一匹配", RECOVERY)
        self.assertNotRegex(SKILL.split("## 4. 交付")[1], "run_id|session_id")

    def test_explicit_collaboration_differs_from_a_discussion(self):
        strategy = SKILL.split("**策略**", 1)[1].split("\n", 1)[0]
        for phrase in ("你和 DSH 一起完成", "三方协作开发", "仅讨论", "不派单", "required", "forbidden"):
            self.assertIn(phrase, strategy)
        self.assertIn("核验 DSH 实际贡献", SKILL)

    def test_current_brief_not_thread_history_selects_the_owner(self):
        direct = SKILL.split("**直接在 Codex 发起**", 1)[1].split("\n", 1)[0]
        delegated = SKILL.split("**Antigravity 委派**", 1)[1].split("\n", 1)[0]
        self.assertIn("GPT 负责", direct)
        self.assertIn("最终验收", direct)
        self.assertIn("无需 Antigravity", direct)
        for token in ("protocol: task-brief", "旧版 v1", "Antigravity 负责", "最终验收"):
            self.assertIn(token, delegated)
        self.assertIn("Orca Dispatch ID", SKILL)

    def test_explicit_participation_and_isolation(self):
        for token in ("delegation_policy: auto", "required", "forbidden", "禁止 dsh_send",
                      "独立 Git worktree", "无法隔离就串行", "new_session: true"):
            self.assertIn(token, SKILL)
        self.assertIn("不负责全局架构", REPLY)
        self.assertIn("disable-model-invocation: true", REPLY)

    def test_first_send_contract_survives_an_unavailable_hook(self):
        self.assertIn("首行显式写 `/codex-handoff-reply`", SKILL)
        self.assertIn("`[回传要求]`", SKILL)
        self.assertIn("原文首位", SKILL)

    def test_blocked_recovery_keeps_identity_and_budget(self):
        for token in ("harness-ui", "禁止用 dsh_answer", "原 run_id", "still_busy", "left_running",
                      "min(remaining_rework, 3 - attempt)", "余额为 0", "BLOCKED",
                      "session_id、run_id、cwd", "≤3500", "dispatch_request", "execution_metadata"):
            self.assertIn(token, SKILL + RECOVERY)
        self.assertIn("只汇报本轮增量", REPLY)

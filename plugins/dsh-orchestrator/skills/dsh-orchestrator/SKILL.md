---
name: dsh-orchestrator
description: >-
  Use for GPT + DeepSeek Harness (DSH, dsh-baton) collaboration, active Antigravity Task Brief execution or recovery, and independent implementation, refactoring, test or /goal work suitable for delegation. Decide whether collaboration helps. Keep ordinary Q&A and small fixes local.
metadata:
  short-description: Coordinate DSH directly or under an Antigravity Task Brief
---

# GPT 与 DeepSeek Harness 协作

## 1. 先识别本轮入口

- **直接在 Codex 发起**。GPT 负责澄清、规划、技术决策、集成与最终验收。无需 Antigravity 队列、回调或 Checkpoint。用户提及 Antigravity、引用旧 Brief、讨论插件或复用线程均不改变角色。
- **Antigravity 委派**。仅当前执行指令中的有效 `protocol: task-brief`（`orchestrator: antigravity`，或来自该入口的旧版 v1 Brief）及其明确关联的未完续办生效。核对 task_id、revision、attempt、绝对 cwd、sandbox、基线与 Ownership。GPT 只负责授权内技术拆分、DSH 调度与集成验证。Antigravity 负责向用户澄清、总体决策和最终验收。不得写 `.handoff/`、领取上游事件或代为 ack。上游要求与实际环境冲突时先返回 BLOCKED。
- **单一路径**。明确指定 Orca 的任务或已有 Orca Dispatch ID 走 Orca，不能让两套编排器重复接单。不得把同一任务再交回 Antigravity 直派 DSH。
- **策略**。按当前意图判断。有效 Brief 采用其 delegation_policy，缺字段按 auto。`delegation_policy: auto` 适用于普通任务、“可以用 DSH”“优先让 DSH 多做”。“你和 DSH 一起做”“你和 DSH 一起完成”“三方协作开发”“必须用 DSH”要求 `required`，至少交付一项可验收的实际工作。仅讨论、审视协作机制或引用示例不派单。用户说“自己做”“不要下派”用 `forbidden`。只读任务、只读沙箱或禁止下派时禁止 dsh_send，DSH 不继承 GPT 沙箱。要求冲突、工具不可用或 required 无法落实时报告 BLOCKED，不得假称已合作。
- **记录归属**。两种入口均由 GPT 独自管理 DSH 的派单、等待、返工、取消与恢复。不给 Antigravity 发送 DSH 运行记录、原始工具输出或可追溯到子会话的链接。旧任务单即便保留子任务明细占位，也只交付任务级证据。

## 2. 分工

- GPT 处理架构、接口、高耦合改动和疑难排错，负责集成验证。正式独立二审用新的只读 GPT 线程。auto 下问答与小修改本地完成。优先让 DSH 承担可独立验收的模块、批量实现、实验脚本和模块测试。required 下即使任务很小也要有实质分工。
- 将可写集合收窄为当前授权的子集，标明禁区和停止条件。并行写使用已获授权的独立 Git worktree 与互斥路径，无法隔离就串行。非 Git 项目串行，写前保存文件清单和哈希基线，写后核对新增、修改、删除及越界。GPT 不改仍由 DSH 持有的文件。

## 3. 派单与验收

1. 独立任务用 `dsh_send`，显式传绝对 `cwd` 和 `new_session: true`。首行显式写 `/codex-handoff-reply`，下一行带 `[任务 task_id/revision/attempt/子任务名 余量=N]`。直接模式生成本次唯一的 task_id。用用户语言给出完整目标、实际目录、可写范围、禁区、接口、验收命令和退出条件。要求回传状态、file:line、验证退出码及阻塞。DSH 看不到当前对话。
2. /goal 保持原文首位，在其后附任务标记和 `[回传要求]`。Hook 仅幂等补漏。默认省略 model 和 reasoning_effort。仅用户指定时用 dsh_list_models 核对，不支持按会话选择时说明限制，未经同意不替换。checks 只用项目已有测试，因其会额外启动审查代理，缺少对应授权时由 GPT 自行验证。
3. GPT 内部记录每个 session_id、run_id、cwd、范围、状态与余额。并行发齐后统一 `dsh_wait {run_ids: [...]}`，先处理 ended，再等 still_running 和返工任务。遵守工具给出的 yield_time_ms。普通 timed_out 继续原 ID 和 cursor，不轮询、不重发。
4. 同一任务增量追问用原 session_id，运行中授权内调整用 `mode: "steer"` 并改等新 run_id，不混用 new_session。返工前先更新余额和任务标记。遇到人工决定、取消、失联、跨窗口续办或返工先读 `references/recovery.md`。
5. 独立核对实际改动、越界、接口、集成与测试退出码。保留失败、PARTIAL、BLOCKED 和接管事实。required 仅在核验 DSH 实际贡献后才能报告该要求已满足。

## 4. 交付

直接模式向用户简报实际分工、关键证据、验证结果和未解决项。委派模式按 Task Return（YAML + 六段，含升级单合计 ≤3500 字符）回传任务结果、remaining_rework、变更定位、集成验证、失败与待决事项。仅报告任务层面的写入安全结论。无法确认的 Codex 作业或线程 ID 写 none，由上游关联。请求值标 dispatch_request，仅独立执行元数据标 execution_metadata，未确认的实际模型和推理等级写 unknown。

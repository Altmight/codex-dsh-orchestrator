---
name: dsh-direct
description: >-
  在 Antigravity 中直接与 DeepSeek Harness (DSH) 协作。用于 /dsh-direct、“你和 DSH 一起做”、“Antigravity + DSH”、“让 DSH 实现”或明确续办此前的直派任务。三方协作、要求 GPT 参与、讨论技能或引用旧任务时不启用。
---

# Antigravity 与 DSH 直接协作

Antigravity 负责需求、技术决策、拆分、调度、集成和最终验收。DSH 负责约定范围内的实现和模块验证。不调用 GPT、Codex MCP、Codex 队列、回调或 ack。仅管理自己直接派出的任务。禁止领用 GPT 派出的会话。

## 1. 确认入口

- 明确要求两方协作时 DSH 必须实际参与。只讨论协作、仅提及 DSH 或举例时不派单。若明确要求 GPT 或三方参与，转由 codex-orchestration 选择路径，尚未确认原任务停写前不得转派。
- 只读任务、只读沙箱、禁止外部委派、DSH 不可用或写入边界不明时，说明冲突并暂停。不自动改用 GPT。DSH 不继承宿主沙箱。
- 在本轮记录唯一任务标记、绝对 cwd、独占可写路径、禁止范围、验收命令和初始两次返工余额。Git 先核对 HEAD、已暂存、未暂存及未跟踪文件。有未提交改动时隔离或确认可安全处理。非 Git 项目记录文件清单和哈希，串行写。并行写要求已授权的独立 Git 工作树及互斥路径。未确认停写时不接管。

## 2. 派单

每个独立子任务用 dsh-baton 的 `dsh_send`，显式传绝对 `cwd` 和 `new_session: true`。使用用户语言给出自包含指令。不要依赖 Codex Hook。示例消息如下。

```text
/codex-handoff-reply
[任务 AG-<唯一标记>/1/1/<子任务名> 余量=2]
由 Antigravity 直接派单，仅向 Antigravity 回传。所有命令在 <绝对 cwd> 执行。
目标与接口 <具体要求>。仅可写 <路径>，禁止 <禁区>。遇到越界或决策问题立即停止。
执行 <验收命令>。回传 DONE/PARTIAL/BLOCKED、file:line、实际命令和退出码、失败或待决问题。
```

保留用户 /goal 原文首位，在末尾附任务标记、授权和 `[回传要求]` 四项。默认省略 model 和 reasoning_effort。仅在用户指定时查 dsh_list_models，不支持按会话选择时说明限制，未经同意不替换。额外审查代理需已获授权，否则省略 checks，由 Antigravity 验证。

## 3. 等待、续办与收尾

- 记录本次实际返回的 session_id、run_id 与 wait_command。每个 run_id 各启动一个后台 `run_command` 等待器，使用 `WaitMsBeforeAsync=500`、`IsDaemon=false`，发齐后结束本轮等唤醒。仅执行工具返回且与本次运行匹配的本地等待命令。Windows 使用下方说明。已有等待器时禁止再调 dsh_wait 或轮询。
- 无可用后台等待命令时使用 `dsh_wait`，并行传 run_ids，先处理 ended，再等 still_running。普通超时沿用原标识和 cursor。/goal 根据返回的 follow_command 继续到目标停止。按返回状态判断，等待器退出码不能代替任务验收。
- needs_input 涉及用户选择时直接询问。普通回答核对后调用 dsh_answer，harness-ui 由用户在 Harness 确认，随后续等原任务。答疑与恢复不扣返工。运行中仅对授权内更新用原 session_id 和 steer，转等新 run_id，旧结果去重。
- 中断后用 dsh_status 对账。标识缺失时按 cwd 用 dsh_list_sessions、dsh_list_runs 和 dsh_read_session 核验直派标记与范围，唯一匹配才续办。状态未知时冻结范围。仅经明确取消且确认专属会话后用 dsh_cancel，核实 still_busy、left_running 与实际文件。取消不代表已停写。
- 独立检查实际变更、越界和集成验收。失败需纠错时先扣一次余额，向原 session_id 增量发送失败证据和验收点，不同时传 new_session。最多两轮返工，耗尽仍失败报 BLOCKED。向用户简报分工、实际结果、验收和待决项。

## Windows PowerShell 等待

若工具给出 POSIX 形式的 `ELECTRON_RUN_AS_NODE=1 "..." "..." wait ...`，将路径和参数逐项按实际返回值代入，保留 cursor 等参数。仅在本次等待命令进程中设置环境变量。若返回普通 Node 命令，直接用调用运算符 `&`，省略环境变量。

```powershell
$previous = $env:ELECTRON_RUN_AS_NODE
try {
    $env:ELECTRON_RUN_AS_NODE = '1'
    & '<工具返回的可执行文件>' '<工具返回的 cli.mjs>' wait '<本次 run_id>'
} finally {
    $env:ELECTRON_RUN_AS_NODE = $previous
}
```

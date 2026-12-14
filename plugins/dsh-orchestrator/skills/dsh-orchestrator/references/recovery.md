# GPT 内部续办与返工

## 中断恢复

- 仅在原等待已经中断或明确续办时对账，正常等待期间不轮询。先核对本轮授权、原任务标记、工作目录、可写范围和返工余额。GPT 保管所有运行标识，不要求 Antigravity 提供或保存下游记录。
- 已知原 run_id 时用 dsh_status 核对。标识遗失时用 dsh_list_sessions 按 cwd 筛选，再通过 `dsh_call({"name":"dsh_list_runs","arguments":{"session_id":"<候选会话>","limit":100}})` 核对任务标记和实际运行。必要时用 dsh_read_session 核对原文和增量。仅依据工具可见的历史，不扫描 Harness 存储。
- 只有任务标记、会话、目录、范围和本轮授权唯一匹配才可继续。续等已运行的任务，已结束的取回结果验证。记录过期、匹配冲突、预算不明或 harness_down 时冻结范围并报告 BLOCKED。禁止猜测、重派或用新线程绕过。

## 等待人处理与取消

- needs_input 仅在答案有明确依据时用 dsh_answer。产品选择、追加授权和不可逆操作由用户决定。harness-ui 必须由用户在 Harness 操作，禁止用 dsh_answer 代批。
- 直接模式由 GPT 询问。委派模式返回 BLOCKED 和 Escalation，仅给待决问题、所需操作、余额及原范围能否接管。获答后核对原请求仍在等待，普通问题只提交一次，UI 已处理则直接续等原 run_id。等待和答疑不算返工。
- 仅在明确取消并确认专属会话后用 dsh_cancel，注意它会停止整个会话并丢弃排队消息。核对 still_busy、后台活动、left_running 和实际文件。上游超时或取消不能证明停写，无法核实时冻结原范围。

## 共享返工预算

每个 (task_id, revision) 初跑加两轮返工。直接模式初始 2，委派模式取 `min(remaining_rework, 3 - attempt)`，缺字段取 `3 - attempt`。发起纠错的一层先扣 1，接收层不再扣。并行同轮计一次，串行逐轮扣。余额为 0 可完成当前轮，仍失败立即 BLOCKED。仅授权范围变化才增加 revision 并重置。换会话、恢复、改由 GPT 接管均不重置。

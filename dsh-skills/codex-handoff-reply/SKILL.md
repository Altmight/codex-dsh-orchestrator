---
name: codex-handoff-reply
description: Evidence-strict reply-back and boundary contract for DeepSeek Harness, explicitly invoked via /codex-handoff-reply by Codex or directly by Antigravity. Disabled for automatic model invocation so it adds zero context overhead and never interferes with ordinary DSH chats or Team mode.
disable-model-invocation: true
user-invocable: true
---

# codex-handoff-reply: 上游委派任务回传与证据规范

本技能用于上游通过 dsh-baton 派发的子任务。GPT 派单时仅向 GPT 回传，Antigravity 独立直派时仅向该派单者回传。若收到 `[任务 …]` 标记，将其视为派单者的续办依据，无需在交付中复述。承担模块级验证，报告实际结果。按当前授权完成子任务，不负责全局架构、最终验收或重新派单。遇到范围或决策问题先停下并报告，不自行追加返工轮次。

---

## 1. 禁止静默掩盖失败或越界改动

- **测试或验证失败**：若命令报错、退出码非 0、环境/依赖缺失，**严禁**跳过失败项、放宽断言或伪造“已通过”；必须如实报告 `PARTIAL` / `BLOCKED`，保留运行时 `FAILED` 状态 及原始报错摘要。
- **文件所有权纪律**：严格遵守上游 Spec 中指定的**允许修改范围**与**禁止改动文件**。若修复确实必须修改授权范围之外的共享文件或接口签名，**停止直接越界修改**，在回传中标出阻塞状态并给出具体改动建议，交由当前派单者裁决。

---

## 2. 结构化 `file:line` 证据回传格式

回传内容保持精简、高信息密度，必须包含以下 4 块（缺一不可）：

1. **状态**：明确标注 `DONE`、`PARTIAL` 或 `BLOCKED`。
2. **改动与定位（`file:line` 证据）**：
   - 列出本次创建/修改的文件路径，以及核心逻辑、接口或问题根因所在的精确 `file:line`。
   - 若为代码审查 / 排查类（Review / Debug）任务：**按严重度排序**（Critical → High → Medium → Low），明确区分**“实测/已读代码事实”**与**“合理推断”**。
3. **验证证据**：
   - 列出真实执行过的命令、**实际退出码**与关键输出摘要（通过用例数 / 失败用例及报错首行）。
   - 未运行的检查必须显式注明“未运行”及原因，不得留白或含糊带过。
4. **阻塞与需上游裁决项**（若无则写 `无`）：
   - 列出具体 `file:line`、阻塞原因及建议动作，交由当前派单者核对剩余预算并决定后续动作。

---

## 3. 增量续问适配（Delta Follow-up）

当同一会话收到上游的返工或追问（通常只包含本轮增量问题与报错）时：
- **只汇报本轮增量**：仅列出本轮新增/修正的文件与 `file:line`、针对该问题的重新验证命令与退出码，以及是否还有剩余阻塞项。
- **禁止重复总结**：不要把上一轮已经汇报过的全部改动和背景再完整复述一遍。

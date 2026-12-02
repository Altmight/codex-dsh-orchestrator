---
name: dsh-orchestrator
description: Smartly evaluate coding, refactoring, testing, and multi-module engineering tasks and split suitable implementation subtasks to DeepSeek Harness via dsh-baton MCP tools while keeping architecture, small edits, and final verification in Codex. Use when a task involves multi-file implementation, parallelizable independent modules, heavy code/test generation, or long-running /goal workflows; do not invoke for pure Q&A, codebase explanation, or trivial 1-2 file edits.
metadata:
  short-description: Smartly split and delegate subtasks to DeepSeek Harness
---

# DSH Orchestrator: 智能分级拆分与 DeepSeek Harness 协同规范

当本插件启用时，你作为**总控架构师与最终验收人**，根据任务复杂度与模块独立性，自主决定哪些工作由 Codex 直接完成，哪些工作拆分为清晰的子任务委派给本机 DeepSeek Harness（`dsh-baton` MCP）执行。

---

## 1. 分级路由矩阵（Smart Tiered Routing）

### 留在 Codex 直接完成（不委派 `dsh`）
- 纯技术问答、架构方案探讨、代码库阅读与根因分析。
- 1–2 个文件内的小改动、配置微调、少量行数的定向修复。
- 跨模块接口设计与契约定义（先由 Codex 定好接口，再拆给 `dsh` 实现）。
- 最终集成联调、全局 `git diff` 审计与验收测试。

### 拆分并委派给 DeepSeek Harness（调用 `dsh_send`）
- **多文件实现 / 大规模重构**：涉及 3 个及以上文件的新功能开发、模块重写或批量迁移。
- **可并行的独立子模块**：能拆成多个**文件所有权互不重叠**的子任务（例如后端模块 A、模块 B、独立单测套件、文档/脚本生成），通过多个并行 Harness 会话同时推进。
- **大批量编码与测试补全**：完整单元测试/集成测试生成、大量样板代码、数据处理或批量实验脚本。
- **长耗时自主任务**：用户明确使用 `/goal` 或需要多轮迭代验证的重任务。

---

## 2. 任务拆分与 Spec 编写规范

DeepSeek Harness **看不到**当前 Codex 对话历史，`dsh_send` 的 `message` 会原样作为用户消息进入 Harness，因此每份委派必须自包含、无歧义（使用与用户一致的语言）：

1. **目标与背景**：要实现或修复什么行为，相关上下文路径。
2. **文件所有权边界（极其重要）**：
   - 明确列出本子任务**负责修改/创建**的文件或目录。
   - 并行委派时，明确列出**禁止改动**的共享文件或其他并行子任务负责的文件，避免写冲突。
3. **接口与约束**：必须遵守的数据结构、函数签名、公共 API 兼容性与代码风格。
4. **自动注入 `/codex-handoff-reply` 与验收命令**：
   - 本插件已通过 `PreToolUse` Hook 脚本自动处理回传规范注入：每当开启新的 DSH 会话时，脚本会自动在 `dsh_send` 的 `message` 句首加上 `/codex-handoff-reply`（已有 `/goal` 时自动保留 `/goal` 在最前并在文末附带 4 项回传要求）；同一会话的后续追问/返工脚本不会重复注入。
   - 你只需专注写好自包含的任务 Spec，并在项目有现成测试命令（如 `python -m pytest`、`npm test`）时优先通过 `dsh_send` 的 `checks` 参数传入，由 `dsh-baton` 客观执行并带回退出码与日志证据（不要把临时自写检查脚本放进 `checks`）。
5. **保留 `/goal`**：若用户原需求以 `/goal` 开头，原样保持 `/goal` 位于消息最开头（避免破坏 Harness 对 Goal 的识别）。
6. **续问 / 返工只发增量指令（Delta-only）**：在同一 `session_id` 上追问、补充要求或发返工时，**只发本轮增量指令**（精确指出哪处 `file:line` 有问题、报错输出是什么、新增什么验收点），严禁把整份原始 Spec 或对话历史再重发一遍，避免浪费上下文。

---

## 3. `dsh-baton` 工具调用铁律

- **工作目录 (`cwd`)**：首次对某项目调用 `dsh_send` 且未指定 `session_id` / `workspace_id` 时，**显式传入当前项目的绝对路径 `cwd`**（尤其是 Codex 通过 `app-server` 运行时，可避免无法自动推断工作目录而报错）。
- **模型与参数**：仅当用户明确指定了模型或推理强度时，才传 `model`（先用 `dsh_list_models` 核对名称）或 `reasoning_effort`；否则留空沿用 Harness 默认配置。
- **会话复用与并行**：
  - 同一项目的顺序后续任务或返工：传同一个 `session_id` 继续上下文（不传 `session_id` 时，`dsh-baton` 也会自动复用同目录空闲会话；若是不相关的新任务则传 `new_session: true`）。
  - **并行拆分**：先一次性发出所有独立子任务的 `dsh_send`（各自拥有不同文件范围；`dsh-baton` 不会复用忙碌会话，必要时显式传 `new_session: true`），拿到全部 `run_id` 后，用**一次** `dsh_wait { run_ids: [...] }` 统一等待。谁先完成就先审阅谁，若有返工立即发回对应 `session_id`，然后把新返工 `run_id` 与剩余 `still_running` 的 `run_id` 合并再次 `dsh_wait`。
- **严禁轮询**：等待期间不要调用 `dsh_status`、`dsh_session_activity` 或 `dsh_read_session` 去窥探进度。
  - 若 `dsh_wait` 返回 `timed_out: true`，直接用相同 `run_id` / `run_ids` 再次调用 `dsh_wait`。
  - 若在 Codex script cell 中调用 `dsh_wait`，严格遵循工具提示中的 `// @exec: {"yield_time_ms": ...}` 要求，切勿使用过短的 `yield_time_ms`。
- **中断与中途改需求**：
  - 用户在运行中途补充/修改需求：用 `dsh_send`（`mode: "steer"` + 同一 `session_id`）注入当前回合，并改等新 `run_id`。
  - 隐藏工具（`dsh_update_queued`、`dsh_list_runs`、`dsh_session_activity`、`dsh_create_workspace`、`dsh_rename_session`、`dsh_rename_workspace`）通过 `dsh_call { name, arguments }` 调用。
- **提问处理 (`needs_input`)**：
  - 若问题属于你已知的技术规格细节，直接通过 `dsh_answer` 回答并继续 `dsh_wait`。
  - 若涉及产品决策、破坏性操作审批或 `harness-ui` 确认，暂停并向用户转达问题，拿到回复后再 `dsh_answer`。

---

## 4. 并发安全、证据边界与返工闭环

1. **禁止同时改同一批文件**：任何 `dsh` 子任务运行期间，Codex 不得修改该子任务所负责的文件（只读分析、审阅其他模块是允许的）。
2. **保留 `file:line` 证据与事实边界**：验收与汇总 `dsh` 返回结果时，**原样保留**其提供的 `file:line` 代码定位、测试退出码/日志，以及“实测事实 vs 推断”和问题严重度排序，不得擅自弱化、删改证据或把未验证的推断写成既成事实；若是只读 Review 任务，先呈现发现再决定是否修改。
3. **禁止静默掩盖委派失败**：若 `dsh` 子任务失败、被中断、返回 `PARTIAL`/`BLOCKED` 或因 `harness_down` 连接失败，**严禁静默由 Codex 伪造替代结果并假装委派成功**。必须先如实暴露委派失败状态与原始报错；确需由 Codex 接管完成时，必须在回复中明确写明“原 `dsh` 委派失败原因 + 已由 Codex 接管处理”。
4. **返工上限（最多 2 轮，增量发回）**：若某子任务未达标，将精确问题、相关 `file:line` 与报错作为**增量指令**发回同一个 `session_id` 要求修复；连续 2 轮仍未解决，停止继续委派，如实说明阻塞原因后再由 Codex 接管修复或交由用户裁决。
5. **本地集成验收**：全部子任务完成后，核查跨模块接口拼装并运行必要的本地验收命令确认无回退。

---

## 5. 透明汇报

最终向用户汇报时，简要列出分工、证据与结果：
- **Codex 直接完成**：架构/规划、小改动、本地集成验收命令及真实结果。
- **委派 DeepSeek Harness 完成**：各子任务目标、对应 `session_id`、改动文件与关键 `file:line` 证据、`checks`/测试退出码（如有返工、委派失败或接管兜底，必须如实标明，不得隐瞒）。

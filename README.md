# codex-dsh-orchestrator

## 三种协作方式

| 从哪里发起 | 示例 | 分工 |
| --- | --- | --- |
| Antigravity | “三方协作开发这个功能” | Antigravity 规划和验收。GPT 拆分、管理 DSH 并集成，只回传任务级结果。 |
| Codex | “你和 DSH 一起完成这个功能” | GPT 直接管理 DSH 并最终验收，不使用 Antigravity 队列。 |
| Antigravity | “你和 DSH 一起完成这个功能” 或 `/dsh-direct` | Antigravity 直接管理 DSH 并验收，不启动 GPT。 |

明确要求协作时必须实际参与。普通任务按需分工。讨论规则、引用旧任务或只读审视不会触发派单。由直接派单者独自保管 DSH 记录。中途切换入口须先确认旧任务停写，避免同一范围重复委派。

## Antigravity 直接协作

确认 Antigravity 已注册 `dsh-baton`。运行 `.\sync_dsh_direct.ps1` 安装独立技能及 DSH 回传技能，支持 `-WhatIf`。此入口不依赖 Codex 插件或它的开关。Antigravity 使用工具返回的后台等待命令，GPT 使用 dsh_wait。当前环境不允许委派时报告阻塞。

## Codex 插件

- **显式回传，普通会话零上下文开销**。DSH 端通过 `/codex-handoff-reply` 显式加载技能，自动调用已关闭。被委派的会话回传 `DONE`、`PARTIAL` 或 `BLOCKED` 状态、关键 `file:line`、实际执行的验证命令和退出码，以及需上游裁决的阻塞项。
- **自动注入与 `/goal` 保护**。Hook 匹配以 `dsh_send` 结尾的工具名，在无明确 session_id 的消息前幂等地加上 `/codex-handoff-reply`。消息以 `/goal` 开头时，Hook 保留其位置，并在文末附上回传要求。带有已有 DSH `session_id` 的调用会直接跳过。
- **插件开关联动**。关闭 DSH Orchestrator 后，Codex 新会话不会加载编排技能或公开 `dsh_*` 工具。重新开启插件后，两者随插件恢复。回传 Hook 也读取同一个开关。

## 目录结构

```text
codex-dsh-orchestrator/
├── .agents/
│   └── plugins/
│       └── marketplace.json
├── antigravity-skills/dsh-direct/SKILL.md
├── sync_dsh_direct.ps1
├── dsh-skills/
│   └── codex-handoff-reply/
│       └── SKILL.md
├── plugins/
│   └── dsh-orchestrator/
│       ├── .codex-plugin/
│       │   └── plugin.json
│       ├── .mcp.json
│       ├── assets/
│       │   └── dsh-orchestrator.svg
│       ├── scripts/
│       │   ├── pre_dsh_send_hook.py
│       │   └── run_dsh_baton.py
│       └── skills/
│           └── dsh-orchestrator/
│               ├── agents/
│               │   └── openai.yaml
│               ├── references/recovery.md
│               └── SKILL.md
├── .gitignore
├── LICENSE
├── README.md
└── sync_plugin.ps1
```

## 环境依赖

- **OpenAI Codex Desktop / CLI**。需要支持本地插件市场、插件和 `PreToolUse` Hook 的 Codex 环境。仓库提供的 Windows 同步脚本通过 `Get-AppxPackage OpenAI.Codex` 查找 Desktop 安装包内的 `codex.exe`，因此运行该脚本需要安装 Windows 版 Codex Desktop。
- **DeepSeek Harness 和 `dsh-baton` MCP**。先安装并启动本机 DSH，让它完成初次的 MCP 注册。同步脚本会将注册切换为由插件管理，并安装配套技能和 Hook。
- **Python 3.11 或更高版本**。确保 PowerShell 和运行 Hook 的 Codex 进程均可通过 `python` 命令启动 Python。
- **Windows PowerShell 环境和 Git**。在可运行 `Get-AppxPackage` 的 PowerShell 会话中执行安装命令。

## 安装、一键同步与开关

在 PowerShell 中将仓库克隆到计划长期保留的位置。Hook 的命令指向该目录中的 Python 脚本。

```powershell
git clone https://github.com/Altmight/codex-dsh-orchestrator.git
Set-Location codex-dsh-orchestrator
.\sync_plugin.ps1 -Action sync
.\sync_plugin.ps1 -Action enable
.\sync_plugin.ps1 -Action status
```

| 命令 | 行为 |
| --- | --- |
| `./sync_plugin.ps1 -Action sync` | 安装或更新插件并保留开关状态，停用独立的 MCP 注册，安装回传技能和 Hook。省略 `-Action` 时默认执行此操作。 |
| `./sync_plugin.ps1 -Action enable` | 在 `~/.codex/config.toml` 中将插件的 `enabled` 设为 `true`。 |
| `./sync_plugin.ps1 -Action disable` | 将 `enabled` 设为 `false`。Hook 随即停止注入，插件安装和 Hook 注册保留。 |
| `./sync_plugin.ps1 -Action status` | 显示插件开关和 DSH 相关 MCP 的启用状态。 |

在 Codex Desktop 插件页面切换 **DSH Orchestrator**，并在新会话中使用。同步并启用后，也可显式调用 `$dsh-orchestrator`。若桌面仍显示旧的安装状态，重启 Codex 以刷新插件。

插件内的 `dsh-baton-orchestrator` MCP 复用独立注册中的本机启动参数。同步后，配置里的 `[mcp_servers.dsh-baton]` 应保持 `enabled = false`，这样 Harness 自动注册识别到已有条目，Codex 只会启动随插件加载的服务。手动执行 `dsh-baton setup` 会重新写入独立注册，之后再运行一次 `./sync_plugin.ps1 -Action sync` 即可恢复联动。

## 隐私与安全

- 同步脚本和 Hook 在本地运行，Python 部分仅使用标准库。两者都无需填写 API Key、密码或 Token，也无需创建 `.env`。
- 同步脚本调用本机 Codex CLI 并写入上述用户配置。Hook 读取插件开关，处理工具事件中的 `message`，不记录目录或会话历史。独立任务传 `new_session: true` 和绝对 `cwd`，续问传原 `session_id`。
- Hook 改写工具参数时会返回 `permissionDecision: "allow"` 和更新后的输入。该次工具调用携带的任务描述及工作目录等参数会交给 `dsh-baton`。DSH 如何使用模型及处理委派内容由你的 Harness 配置决定。

## 许可证

[MIT](LICENSE) © 2026 Altmight

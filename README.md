# codex-dsh-orchestrator

这是一个连接 OpenAI Codex 与 DeepSeek Harness（DSH）的双向协同插件。Codex 通过 `dsh-baton` MCP 委派任务，DSH 按约定回传改动、验证结果和阻塞项，由 Codex 集成和验收。配套的 `PreToolUse` Hook 会在发送任务前自动补充回传要求。

## 核心功能

- **智能分级拆分**。Codex 负责架构、接口、小改动和最终验证，将适合并行的多文件实现、重构或大批量测试交给 DSH。并行任务各自拥有独立的文件范围。
- **显式回传，普通会话零上下文开销**。DSH 端通过 `/codex-handoff-reply` 显式加载技能，自动调用已关闭。被委派的会话回传 `DONE`、`PARTIAL` 或 `BLOCKED` 状态、关键 `file:line`、实际执行的验证命令和退出码，以及需上游裁决的阻塞项。
- **自动注入与 `/goal` 保护**。Hook 匹配以 `dsh_send` 结尾的工具名，在新会话的首条消息前加上 `/codex-handoff-reply`。消息以 `/goal` 开头时，Hook 保留其位置，并在文末附上回传要求。带有已有 DSH `session_id` 的调用会直接跳过。
- **插件开关联动**。Hook 每次调用时读取 `dsh-orchestrator@local-plugins` 的 `enabled` 值。设为 `false` 后，已注册的 Hook 直接返回空结果，任务消息按原样发送。

## 目录结构

```text
codex-dsh-orchestrator/
├── .agents/
│   └── plugins/
│       └── marketplace.json
├── dsh-skills/
│   └── codex-handoff-reply/
│       └── SKILL.md
├── plugins/
│   └── dsh-orchestrator/
│       ├── .codex-plugin/
│       │   └── plugin.json
│       ├── assets/
│       │   └── dsh-orchestrator.svg
│       ├── scripts/
│       │   └── pre_dsh_send_hook.py
│       └── skills/
│           └── dsh-orchestrator/
│               ├── agents/
│               │   └── openai.yaml
│               └── SKILL.md
├── .gitignore
├── LICENSE
├── README.md
└── sync_plugin.ps1
```

## 环境依赖

- **OpenAI Codex Desktop / CLI**。需要支持本地插件市场、插件和 `PreToolUse` Hook 的 Codex 环境。仓库提供的 Windows 同步脚本通过 `Get-AppxPackage OpenAI.Codex` 查找 Desktop 安装包内的 `codex.exe`，因此运行该脚本需要安装 Windows 版 Codex Desktop。
- **DeepSeek Harness 和 `dsh-baton` MCP**。先安装并启动本机 DSH，确认 Codex 已能调用 `dsh_send`。同步脚本负责安装配套技能和 Hook。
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
| `./sync_plugin.ps1 -Action sync` | 注册当前目录的 `local-plugins` 市场，重新安装 Codex 插件，将回传技能复制到 `~/.dsh/skills/codex-handoff-reply/SKILL.md`，并在 `~/.codex/hooks.json` 注册 Hook。省略 `-Action` 时默认执行此操作，更新仓库后可再次运行。 |
| `./sync_plugin.ps1 -Action enable` | 在 `~/.codex/config.toml` 中将插件的 `enabled` 设为 `true`。 |
| `./sync_plugin.ps1 -Action disable` | 将 `enabled` 设为 `false`。Hook 随即停止注入，插件安装和 Hook 注册保留。 |
| `./sync_plugin.ps1 -Action status` | 显示 `~/.codex/config.toml` 中与插件或市场匹配的行及其后两行，用于查看插件开关。 |

同步并启用后，在 Codex 中可显式调用 `$dsh-orchestrator`，例如输入「用 `$dsh-orchestrator` 拆分这项功能，并行实现两个独立模块，再验证集成结果」。若当前会话尚未加载新配置，重新启动 Codex 后再使用。

## 隐私与安全

- 同步脚本和 Hook 在本地运行，Python 部分仅使用标准库。两者都无需填写 API Key、密码或 Token，也无需创建 `.env`。
- 同步脚本调用本机 Codex CLI 并写入上述用户配置。Hook 读取插件开关，处理工具事件中的 `message`，并在默认路径 `~/.codex/dsh-orchestrator-hook-state.json` 保存最近 200 条识别记录。记录键由 Codex 会话 ID 与工作区 ID 或规范化的工作目录组成，任务正文无需落盘。
- Hook 改写工具参数时会返回 `permissionDecision: "allow"` 和更新后的输入。该次工具调用携带的任务描述及工作目录等参数会交给 `dsh-baton`。DSH 如何使用模型及处理委派内容由你的 Harness 配置决定。

## 许可证

[MIT](LICENSE) © 2026 Altmight

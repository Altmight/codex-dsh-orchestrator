param(
    [ValidateSet("sync", "enable", "disable", "status")]
    [string]$Action = "sync"
)

$ErrorActionPreference = "Stop"

$AppxLoc = (Get-AppxPackage OpenAI.Codex | Select-Object -First 1).InstallLocation
if (-not $AppxLoc) {
    throw "OpenAI.Codex package not found."
}
$CodexExe = Join-Path $AppxLoc "app\resources\codex.exe"
$MarketplaceDir = $PSScriptRoot
$PluginId = "dsh-orchestrator@local-plugins"
$CodexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE ".codex" }
$ConfigToml = Join-Path $CodexHome "config.toml"

function Get-PluginEnabled {
    @'
from pathlib import Path
import sys
import tomllib

path = Path(sys.argv[1])
if path.is_file():
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    enabled = config.get("plugins", {}).get(sys.argv[2], {}).get("enabled", True)
    print(str(enabled).lower())
else:
    print("true")
'@ | python - $ConfigToml $PluginId
    if ($LASTEXITCODE -ne 0) { throw "Could not read the plugin state." }
}

function Disable-StandaloneDshMcp {
    @'
from pathlib import Path
import re
import sys
import tomllib

path = Path(sys.argv[1])
text = path.read_bytes().decode("utf-8")
server = tomllib.loads(text).get("mcp_servers", {}).get("dsh-baton", {})
if not server.get("command"):
    sys.exit("Set up the local dsh-baton MCP before syncing DSH Orchestrator.")
if server.get("enabled") is False:
    sys.exit(0)

table = re.search(r'''(?m)^[ \t]*\[[ \t]*mcp_servers[ \t]*\.[ \t]*(?:"dsh-baton"|'dsh-baton'|dsh-baton)[ \t]*\][^\r\n]*(\r?\n|$)''', text)
if not table:
    sys.exit("Could not locate the standalone dsh-baton table in config.toml.")

body_end = re.search(r"(?m)^[ \t]*\[", text[table.end():])
end = table.end() + body_end.start() if body_end else len(text)
body = text[table.end():end]
if "enabled" in server:
    body, count = re.subn(r'''(?m)^([ \t]*(?:"enabled"|'enabled'|enabled)[ \t]*=[ \t]*)true\b''', r"\g<1>false", body, count=1)
    if count != 1:
        sys.exit("Could not update the standalone dsh-baton enabled setting.")
else:
    newline = table[1] or "\n"
    body = ("" if table[1] else newline) + "enabled = false" + newline + body
updated = text[:table.end()] + body + text[end:]
expected = tomllib.loads(text)
expected["mcp_servers"]["dsh-baton"]["enabled"] = False
if tomllib.loads(updated) != expected:
    sys.exit("The dsh-baton edit would change an unrelated setting.")
path.write_bytes(updated.encode("utf-8"))
print("[OK] Disabled standalone dsh-baton registration")
'@ | python - $ConfigToml
    if ($LASTEXITCODE -ne 0) { throw "Could not disable the standalone dsh-baton registration." }
}

function Set-PluginEnabled([bool]$Enabled) {
    $val = if ($Enabled) { "true" } else { "false" }
    $py = @"
from pathlib import Path
import re

p = Path(r'$ConfigToml')
text = p.read_text(encoding='utf-8')
header = '[plugins."$PluginId"]'
pattern = re.compile(r'(\[plugins\."dsh-orchestrator@local-plugins"\]\r?\n(?:[^\[]*?))enabled\s*=\s*(?:true|false)', re.MULTILINE)
if pattern.search(text):
    text = pattern.sub(r'\1enabled = $val', text, count=1)
else:
    if not text.endswith('\n'):
        text += '\n'
    text += f'\n{header}\nenabled = $val\n'
p.write_text(text, encoding='utf-8')
print(f'[OK] {header} -> enabled = $val')
"@
    $py | python -
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

switch ($Action) {
    "sync" {
        $WasEnabled = Get-PluginEnabled
        Write-Host "Registering local marketplace: $MarketplaceDir"
        & $CodexExe plugin marketplace add $MarketplaceDir --json | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Could not register $MarketplaceDir." }
        Write-Host "Installing plugin: $PluginId"
        & $CodexExe plugin add $PluginId --json | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Could not install $PluginId." }
        if ((Get-PluginEnabled) -ne $WasEnabled) {
            Set-PluginEnabled ($WasEnabled -eq "true")
        }
        Disable-StandaloneDshMcp
        Write-Host "[OK] Synced $PluginId"

        $DshSkillSrc = Join-Path $MarketplaceDir "dsh-skills\codex-handoff-reply\SKILL.md"
        $DshSkillDstDir = Join-Path $env:USERPROFILE ".dsh\skills\codex-handoff-reply"
        $DshSkillDst = Join-Path $DshSkillDstDir "SKILL.md"
        if (Test-Path $DshSkillSrc) {
            New-Item -ItemType Directory -Force -Path $DshSkillDstDir | Out-Null
            Copy-Item -Force $DshSkillSrc $DshSkillDst
            Write-Host "[OK] Synced DSH skill -> $DshSkillDst"
        }

        $HooksJson = Join-Path $CodexHome "hooks.json"
        $HookScript = (Join-Path $MarketplaceDir "plugins\dsh-orchestrator\scripts\pre_dsh_send_hook.py") -replace '\\', '/'
        $HookCmd = "python `"$HookScript`""
        $pyHook = @"
import json
from pathlib import Path

hooks_path = Path(r'$HooksJson')
hook_script = r'$HookScript'
hook_cmd = r'''$HookCmd'''

if hooks_path.is_file():
    data = json.loads(hooks_path.read_text(encoding='utf-8'))
else:
    data = {}

if not isinstance(data, dict):
    data = {}
hooks = data.setdefault('hooks', {})
pre_list = hooks.setdefault('PreToolUse', [])

# Remove any previous entry pointing to pre_dsh_send_hook.py to keep idempotent
cleaned = []
for group in pre_list:
    if not isinstance(group, dict):
        cleaned.append(group)
        continue
    inner = group.get('hooks')
    if isinstance(inner, list):
        kept_inner = [
            h for h in inner
            if not (isinstance(h, dict) and hook_script in str(h.get('command', '')).replace('\\\\', '/'))
        ]
        if kept_inner:
            g_copy = dict(group)
            g_copy['hooks'] = kept_inner
            cleaned.append(g_copy)
    else:
        cleaned.append(group)

cleaned.append({
    'matcher': '.*dsh_send$',
    'hooks': [
        {
            'type': 'command',
            'command': hook_cmd,
        }
    ],
})
hooks['PreToolUse'] = cleaned
hooks_path.parent.mkdir(parents=True, exist_ok=True)
hooks_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'[OK] Registered PreToolUse hook -> {hooks_path}')
"@
        $pyHook | python -
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    "enable" {
        Set-PluginEnabled $true
    }
    "disable" {
        Set-PluginEnabled $false
    }
    "status" {
        Write-Host "DSH Orchestrator enabled: $(Get-PluginEnabled)"
        (& $CodexExe mcp list --json | ConvertFrom-Json) |
            Where-Object { $_.name -in 'dsh-baton', 'dsh-baton-orchestrator' } |
            Select-Object name, enabled
    }
}

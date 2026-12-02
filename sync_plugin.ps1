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
$ConfigToml = Join-Path $env:USERPROFILE ".codex\config.toml"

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
    python -c $py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

switch ($Action) {
    "sync" {
        Write-Host "Registering local marketplace: $MarketplaceDir"
        & $CodexExe plugin marketplace add $MarketplaceDir --json | Out-Host
        Write-Host "Re-installing plugin: $PluginId"
        & $CodexExe plugin remove $PluginId 2>$null | Out-Null
        & $CodexExe plugin add $PluginId --json | Out-Host
        Write-Host "[OK] Synced $PluginId"

        $DshSkillSrc = Join-Path $MarketplaceDir "dsh-skills\codex-handoff-reply\SKILL.md"
        $DshSkillDstDir = Join-Path $env:USERPROFILE ".dsh\skills\codex-handoff-reply"
        $DshSkillDst = Join-Path $DshSkillDstDir "SKILL.md"
        if (Test-Path $DshSkillSrc) {
            New-Item -ItemType Directory -Force -Path $DshSkillDstDir | Out-Null
            Copy-Item -Force $DshSkillSrc $DshSkillDst
            Write-Host "[OK] Synced DSH skill -> $DshSkillDst"
        }

        $HooksJson = Join-Path $env:USERPROFILE ".codex\hooks.json"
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
        python -c $pyHook
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    "enable" {
        Set-PluginEnabled $true
    }
    "disable" {
        Set-PluginEnabled $false
    }
    "status" {
        Select-String -Path $ConfigToml -Pattern 'dsh-orchestrator|local-plugins' -Context 0,2
    }
}

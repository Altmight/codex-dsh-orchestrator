# Independent of Codex Desktop, the Codex marketplace and its plugin toggle.
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$AntigravityConfig = (Join-Path $HOME '.gemini\config'),
    [string]$DshHome = (Join-Path $HOME '.dsh')
)

$ErrorActionPreference = 'Stop'
$targets = @(
    @{ Source = 'antigravity-skills\dsh-direct\SKILL.md'; Destination = (Join-Path $AntigravityConfig 'skills\dsh-direct\SKILL.md') },
    @{ Source = 'dsh-skills\codex-handoff-reply\SKILL.md'; Destination = (Join-Path $DshHome 'skills\codex-handoff-reply\SKILL.md') }
)
foreach ($entry in $targets) {
    $source = Join-Path $PSScriptRoot $entry.Source
    $target = $entry.Destination
    $hash = (Get-FileHash -LiteralPath $source).Hash
    if ((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $target).Hash -eq $hash) {
        Write-Output "Already current: $target"
        continue
    }
    if ($PSCmdlet.ShouldProcess($target, 'Sync DSH collaboration skill')) {
        New-Item -Path (Split-Path -Parent $target) -ItemType Directory -Force | Out-Null
        Copy-Item -LiteralPath $source -Destination $target -Force
        if ((Get-FileHash -LiteralPath $target).Hash -ne $hash) { throw "Sync failed: $target" }
        Write-Output "Synced: $target"
    }
}

# DEPLOY-STABLE: registers two Windows Task Scheduler entries (run once,
# as Administrator):
#   1. "TibyanStableStart"    -- runs start.ps1 at logon, retries on
#      failure (3 restarts, 1 minute apart).
#   2. "TibyanStableWatchdog" -- runs watchdog.ps1 every 5 minutes,
#      indefinitely, which itself calls start.ps1 if the public /healthz
#      is unreachable.
#
# Both run as the CURRENT user (not SYSTEM) so they can reach the user's
# own Docker Desktop session. Re-running this script replaces any
# existing registration (idempotent).

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..").Path
$StartScript = Join-Path $RepoRoot "deploy\stable\start.ps1"
$WatchdogScript = Join-Path $RepoRoot "deploy\stable\watchdog.ps1"
$Pwsh = (Get-Command powershell.exe).Source

function Register-Or-Replace {
    param([string]$TaskName, [string]$ScriptPath, [Microsoft.Management.Infrastructure.CimInstance]$Trigger)
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    $action = New-ScheduledTaskAction -Execute $Pwsh `
        -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$ScriptPath`""
    $settings = New-ScheduledTaskSettingsSet `
        -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
        -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
        -DontStopOnIdleEnd -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $Trigger `
        -Settings $settings -RunLevel Limited | Out-Null
    Write-Host "registered task: $TaskName"
}

$logonTrigger = New-ScheduledTaskTrigger -AtLogOn
Register-Or-Replace -TaskName "TibyanStableStart" -ScriptPath $StartScript -Trigger $logonTrigger

$watchdogTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date) `
    -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650)
Register-Or-Replace -TaskName "TibyanStableWatchdog" -ScriptPath $WatchdogScript -Trigger $watchdogTrigger

Write-Host ""
Write-Host "Done. Run 'Start-ScheduledTask -TaskName TibyanStableStart' to start now,"
Write-Host "or just log off/on -- it will start automatically."
Write-Host ""
Write-Host "IMPORTANT: disable sleep/hibernate while plugged in (see doc/DEPLOY-STABLE.md) --"
Write-Host "Task Scheduler triggers do not fire while the PC is asleep."

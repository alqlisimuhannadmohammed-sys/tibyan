<#
.SYNOPSIS
  B33c item 5: kill ONLY the Chromium process tree whose ultimate parent
  is this project's own scanner process -- never a name-based kill, never
  the machine owner's own browser.

.DESCRIPTION
  Walks the real Win32 process tree (ParentProcessId) down from a given
  root PID (the scanner's own `python -m tibyan_scanner` process) and
  kills only the chrome.exe processes found as real descendants of that
  root. A chrome.exe process that is not a descendant of the given root
  -- including every window of the machine owner's own Chrome -- is never
  touched, by construction: this script never matches on process name
  alone.

.PARAMETER ScannerRootPid
  The PID of the scanner's own root process (its `python -m
  tibyan_scanner` process, found by command line, never guessed).
#>
param(
    [Parameter(Mandatory = $true)]
    [int]$ScannerRootPid
)

$all = Get-CimInstance Win32_Process | Select-Object ProcessId, ParentProcessId, Name

function Get-DescendantPids {
    param([int]$RootPid, $AllProcesses)
    $result = New-Object System.Collections.Generic.List[int]
    $frontier = New-Object System.Collections.Generic.Queue[int]
    $frontier.Enqueue($RootPid)
    while ($frontier.Count -gt 0) {
        $current = $frontier.Dequeue()
        $children = $AllProcesses | Where-Object { $_.ParentProcessId -eq $current }
        foreach ($child in $children) {
            $result.Add($child.ProcessId)
            $frontier.Enqueue($child.ProcessId)
        }
    }
    return $result
}

$descendants = Get-DescendantPids -RootPid $ScannerRootPid -AllProcesses $all
# Playwright's Chromium build on this platform runs as either the full
# `chrome.exe` (ARM64/channel="chromium") or the lighter
# `headless_shell.exe` (this project's own default elsewhere, see
# `_chromium_channel_for_this_platform`'s docstring) -- match both, but
# ONLY among real descendants of the given scanner root PID.
$chromiumDescendants = $all | Where-Object {
    $descendants -contains $_.ProcessId -and ($_.Name -eq "chrome.exe" -or $_.Name -eq "headless_shell.exe")
}

if (-not $chromiumDescendants) {
    Write-Output "No Chromium descendant of PID $ScannerRootPid found -- nothing killed."
    exit 0
}

foreach ($proc in $chromiumDescendants) {
    Write-Output "Killing $($proc.Name) PID $($proc.ProcessId) (descendant of scanner root $ScannerRootPid)"
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
}

# DEPLOY-STABLE (native mode): stops the ngrok tunnel, the local reverse
# proxy, and the native stack (scripts/stop-local.sh). Postgres data is
# kept (stop-local.sh does not drop the container/volume).

$ErrorActionPreference = "Continue"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $RepoRoot

$LogDir = "deploy\stable\logs"
$GitBash = "C:\Program Files\Git\usr\bin\bash.exe"

foreach ($pidFile in @("$LogDir\ngrok.pid", "$LogDir\tunnel-proxy.pid")) {
    if (Test-Path $pidFile) {
        $p = Get-Content $pidFile -ErrorAction SilentlyContinue
        if ($p) {
            Stop-Process -Id $p -Force -ErrorAction SilentlyContinue
            Write-Host "stop.ps1: stopped pid $p ($pidFile)."
        }
        Remove-Item $pidFile -ErrorAction SilentlyContinue
    }
}

& $GitBash -lc "cd '$RepoRoot' && bash scripts/stop-local.sh"
Write-Host "stop.ps1: native stack stopped (Postgres data kept)."

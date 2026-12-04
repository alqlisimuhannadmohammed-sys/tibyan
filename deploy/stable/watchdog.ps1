# DEPLOY-STABLE / STABILIZE item 3(c): a /healthz watchdog -- checks the
# REAL LOCAL API health every interval (127.0.0.1:8000/healthz -- the
# actual stack this machine owns, unaffected by the public ngrok
# tunnel's own, separate flakiness) and restarts the stack (via
# start.ps1, itself idempotent) only after TWO CONSECUTIVE failures, not
# one -- a single transient blip (Docker momentarily busy, a slow
# request) must never trigger a full stack restart on its own; a real
# persistent outage (the real scenario this session hit: Docker Desktop
# itself crashed) still gets caught and recovered within two watchdog
# intervals. Intended to run as its own repeating Task Scheduler
# trigger (see register-task.ps1), separate from the logon task that
# runs start.ps1 once.

$ErrorActionPreference = "Continue"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $RepoRoot

$LogDir = "deploy\stable\logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$WatchdogLog = "$LogDir\watchdog.log"
$FailCountFile = "$LogDir\watchdog-fail-count.txt"
$LocalHealthzUrl = "http://127.0.0.1:8000/healthz"
$PublicAppUrl = "https://matted-remember-crushable.ngrok-free.dev/"

function Write-Log {
    param([string]$Message)
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"
    Add-Content -Path $WatchdogLog -Value $line
}

function Get-FailCount {
    if (-not (Test-Path $FailCountFile)) { return 0 }
    $raw = Get-Content $FailCountFile -ErrorAction SilentlyContinue | Select-Object -First 1
    $n = 0
    if ([int]::TryParse($raw, [ref]$n)) { return $n }
    return 0
}

function Set-FailCount {
    param([int]$Count)
    Set-Content -Path $FailCountFile -Value $Count
}

$healthy = $false
try {
    $resp = Invoke-WebRequest -Uri $LocalHealthzUrl -UseBasicParsing -TimeoutSec 10
    $healthy = ($resp.StatusCode -eq 200)
    if (-not $healthy) {
        Write-Log "unexpected status $($resp.StatusCode) from $LocalHealthzUrl"
    }
} catch {
    Write-Log "unreachable ($LocalHealthzUrl): $($_.Exception.Message)"
}

# STABILIZE item 4(d): `/healthz` only proves the Python API process is
# up -- it says NOTHING about whether `apps/web/dist` actually exists or
# the real app HTML is being served (the exact real bug this session hit
# twice: the API stayed healthy the whole time while `dist/` had
# disappeared and the public URL served nothing real). This checks the
# real PUBLIC URL itself for the real app's own HTML marker
# (`id="root"`, present in every real build of `index.html`) -- a bare
# 200 with an unrelated/empty/error body does not count as healthy.
if ($healthy) {
    try {
        $appResp = Invoke-WebRequest -Uri $PublicAppUrl -UseBasicParsing -TimeoutSec 15 `
            -Headers @{ "ngrok-skip-browser-warning" = "1" }
        if ($appResp.StatusCode -ne 200 -or $appResp.Content -notmatch 'id="root"') {
            $healthy = $false
            Write-Log "public URL did not serve real app HTML (status $($appResp.StatusCode), missing id=`"root`")"
        }
    } catch {
        $healthy = $false
        Write-Log "public URL unreachable/errored: $($_.Exception.Message)"
    }
}

# VERDICT-POWER-6 item A2(c): the real, proven failure this watchdog never
# caught -- the scanner process (the only consumer of `queue='capture'`
# jobs) can crash while the API/web stack stays perfectly healthy by every
# check above (confirmed live: API healthz 200, public URL serving real
# HTML, scanner process exited, every live audit stuck "queued" forever at
# fetch_policy/run_sessions). A real per-queue age check: if the oldest
# `queued` capture job is older than 90s, something is not claiming it --
# restart. `-ErrorAction SilentlyContinue`-equivalent via try/catch: a DB
# hiccup here must not itself force a restart (that is what the two-
# consecutive-failure counter below is already for).
if ($healthy) {
    try {
        $pyExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
        $oldestAgeSeconds = & $pyExe -c @'
import os, psycopg
dsn = os.environ.get("DATABASE_URL")
if not dsn:
    print(-1)
else:
    with psycopg.connect(dsn, connect_timeout=5) as c, c.cursor() as cur:
        cur.execute(
            "SELECT COALESCE(EXTRACT(EPOCH FROM (now() - min(created_at))), 0) "
            "FROM ops.jobs WHERE status = 'queued' AND queue = 'capture'"
        )
        print(cur.fetchone()[0])
'@
        $ageSeconds = [double]($oldestAgeSeconds.Trim())
        if ($ageSeconds -gt 90) {
            $healthy = $false
            Write-Log "oldest queued capture job is $([int]$ageSeconds)s old (>90s) -- treating as unhealthy (likely scanner down)"
        }
    } catch {
        Write-Log "capture-queue-age check itself failed (not forcing unhealthy): $($_.Exception.Message)"
    }
}

if ($healthy) {
    if ((Get-FailCount) -gt 0) {
        Write-Log "OK ($LocalHealthzUrl) -- clearing previous failure count"
    }
    Set-FailCount -Count 0
    exit 0
}

$failCount = (Get-FailCount) + 1
Set-FailCount -Count $failCount
Write-Log "local health check failed (consecutive count: $failCount)"

if ($failCount -lt 2) {
    Write-Log "only $failCount consecutive failure(s) so far -- NOT restarting yet (need 2)"
    exit 0
}

Write-Log "2+ consecutive failures -- restarting the stack via start.ps1"
Set-FailCount -Count 0
& "$PSScriptRoot\start.ps1" *>> $WatchdogLog
Write-Log "restart attempt finished"

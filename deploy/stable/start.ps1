# DEPLOY-STABLE (native mode): brings up the real stack NATIVELY --
# Postgres (docker, data-only container), API/worker/agent_api/scanner as
# local processes (scripts/start-local.sh, already-proven), the real
# production web build served by scripts/tunnel-proxy.mjs (NOT the vite
# dev server) -- and a real ngrok tunnel from the owner's static dev
# domain to that one local proxy port (8787). agent_api (:8100) and
# Postgres (:5433) are never tunneled -- only tunnel-proxy.mjs's own port
# is ever passed to ngrok.
#
# Secrets: ngrok's authtoken comes from .env.local if present there
# (NGROK_AUTHTOKEN), else from whatever ngrok already has saved in its own
# user config -- NEVER echoed to the console or any log file this script
# writes. Every other secret (GROQ_API_KEY etc.) is loaded by
# scripts/start-local.sh itself from .env.local, same as always.
#
# Idempotent: safe to run again while already running.

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $RepoRoot

$LogDir = "deploy\stable\logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

# STABILIZE: a real bug found live this session -- the watchdog task
# (every 5 min) and a manual `schtasks /run` overlapped, two concurrent
# `start.ps1` runs both built apps/web into the SAME dist-build-tmp/
# dist-old-build names at once and corrupted each other's swap, leaving
# the public URL's reverse proxy dead and a bogus "dist-old-build" full
# of raw tsc output rather than a real stale build. A simple PID-based
# lock file makes a second concurrent run exit immediately instead of
# racing the first one; released in the `finally` below no matter how
# this script's own run ends.
$LockFile = "$LogDir\start.lock"
$alreadyRunning = $false
if (Test-Path $LockFile) {
    $lockPid = Get-Content $LockFile -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($lockPid -and (Get-Process -Id $lockPid -ErrorAction SilentlyContinue)) {
        $alreadyRunning = $true
    }
}
if ($alreadyRunning) {
    Write-Warning "start.ps1: another start.ps1 (PID $lockPid) is already running -- exiting without touching anything, to avoid a concurrent-build race."
    exit 0
}
Set-Content -Path $LockFile -Value $PID

try {

$NgrokLog = "$LogDir\ngrok.log"
$NgrokPidFile = "$LogDir\ngrok.pid"
$ProxyLog = "$LogDir\tunnel-proxy.log"
$ProxyPidFile = "$LogDir\tunnel-proxy.pid"

$StaticDomain = "matted-remember-crushable.ngrok-free.dev"
$ProxyPort = 8787
$GitBash = "C:\Program Files\Git\usr\bin\bash.exe"

function Get-EnvValue {
    param([string]$Path, [string]$Key)
    if (-not (Test-Path $Path)) { return $null }
    $line = Get-Content $Path | Where-Object { $_ -match "^$Key=" } | Select-Object -First 1
    if ($null -eq $line) { return $null }
    return ($line -split "=", 2)[1]
}

function Test-ProcessAlive {
    param([string]$PidFile)
    if (-not (Test-Path $PidFile)) { return $false }
    $p = Get-Content $PidFile -ErrorAction SilentlyContinue
    if (-not $p) { return $false }
    return [bool](Get-Process -Id $p -ErrorAction SilentlyContinue)
}

# B33 TRY-IT item 3: this project's own real processes, identified ONLY by
# an exact command-line substring match (never by bare process name --
# this is exactly what keeps this from ever matching the machine owner's
# own Chrome/other software). `scripts/start-local.sh` already does its
# own PID-file-based stop-before-start for the four processes it manages
# (api/worker/agent_api/scanner, `stop_stale` there) -- this is the
# defense-in-depth layer on top, for the two this script itself owns
# (the proxy + ngrok) and as a real duplicate-process check for every one
# of the six before this script ever declares the stack "ready". This
# project hit exactly this class of bug more than once this same
# evaluation window (stale duplicate api/agent_api processes silently
# serving a 404 despite a real DB row existing) -- never again silently.
$ProcessRoles = [ordered]@{
    "api"         = "-m tibyan$"
    "worker"      = "-m tibyan.worker"
    "agent_api"   = "-m tibyan.agent_api"
    "scanner"     = "-m tibyan_scanner"
    "tunnel-proxy"= "tunnel-proxy\.mjs"
    "ngrok"       = "ngrok\.exe"
}

function Get-RoleProcesses {
    # Returns only the ROOT process of each matching instance -- `uv run
    # python -m X` launches a wrapper (uv) whose own child (the real
    # `.venv\Scripts\python.exe -m X`) ALSO matches the same command-line
    # pattern, which would otherwise count one real running service as
    # two and make the duplicate check below fail on a perfectly healthy
    # single instance. A "root" here is any match whose ParentProcessId
    # is NOT itself a process matching this same pattern; killing it with
    # `/T` (process tree) still takes down its real child exactly once.
    param([string]$Pattern)
    $all = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='node.exe' OR Name='ngrok.exe'" |
        Where-Object { $_.CommandLine -match $Pattern }
    $allIds = $all.ProcessId
    $all | Where-Object { $_.ParentProcessId -notin $allIds }
}

function Stop-AllRoleProcesses {
    Write-Host "start.ps1: stopping any existing process for each of this project's own roles ..."
    foreach ($role in $ProcessRoles.Keys) {
        $procs = Get-RoleProcesses -Pattern $ProcessRoles[$role]
        foreach ($p in $procs) {
            Write-Host "start.ps1:   stopping $role (PID $($p.ProcessId)): $($p.CommandLine)"
            # A parent killed with /T just above may already have taken this
            # child down too -- "process not found" here is expected, not a
            # real failure, so it must never abort the rest of this script.
            try { & taskkill /PID $p.ProcessId /T /F *>$null } catch {}
        }
    }
    Start-Sleep -Seconds 2
}

function Assert-NoDuplicateRoleProcesses {
    $problems = @()
    foreach ($role in $ProcessRoles.Keys) {
        # `@(...)` forces real array semantics -- a bare PowerShell
        # pipeline that matches exactly 0 or 1 objects does NOT return a
        # collection with a usable `.Count` (a real bug found while
        # verifying this script end-to-end: without this, every role
        # silently printed a blank count and the `-gt 1` check below could
        # never actually fire).
        $procs = @(Get-RoleProcesses -Pattern $ProcessRoles[$role])
        $count = $procs.Count
        Write-Host "start.ps1: role '$role' -> $count process(es)"
        if ($count -gt 1) { $problems += "$role has $count processes (expected at most 1)" }
    }
    if ($problems.Count -gt 0) {
        Write-Error "start.ps1: duplicate-process check FAILED: $($problems -join '; ')"
        exit 1
    }
}

# 0) Stop every existing process for every role this script manages --
#    always, every run, never "skip if already alive" (the real bug this
#    project hit was exactly a stale duplicate left running unnoticed).
Stop-AllRoleProcesses

# 1) Real native stack (Postgres + api/worker/agent_api/scanner), via the
#    already-proven scripts/start-local.sh (its own `stop_stale` already
#    covers these four by PID file; step 0 above is the extra, command-
#    line-based net for anything that PID file ever missed).
Write-Host "start.ps1: bringing up the real native stack (scripts/start-local.sh) ..."
# A real bug found while verifying this script end-to-end: `uv` itself
# was not on PATH for the Git-Bash environment this call launches
# (`scripts/start-local.sh`'s own `${UV[@]}` resolution then falls
# through to a bare `uv`, which fails loudly for every single process it
# tries to start) -- this is the one real install location known to have
# `uv.exe` on this machine. `start-local.sh`'s own `command -v uv` check
# still runs first and prefers whatever is already on PATH; this only
# adds a fallback location, never removes or reorders anything already
# there.
$UvDir = "C:\miniconda3\Scripts"
$BashPathPrefix = ""
if (Test-Path "$UvDir\uv.exe") {
    $BashPathPrefix = 'export PATH="/c/miniconda3/Scripts:$PATH" && '
}
# A real bug found while verifying this script end-to-end: piping
# start-local.sh's output through `Tee-Object` here hung forever, because
# one of the long-lived children start-local.sh itself backgrounds (its
# own real `npm run dev` web-dev-server step) inherits this call's pipe
# write end and never closes it, so PowerShell waits for a pipe EOF that
# never comes even though start-local.sh's own script already finished.
# Redirecting INSIDE the bash command line instead (a real file, not a
# live pipe this call must itself drain) has no such hang: `&
# $GitBash ...` then only waits on the top-level `bash` process itself,
# exactly as every other step here already does via `Start-Process`.
& $GitBash -lc "${BashPathPrefix}export TIBYAN_API_RELOAD=0 && cd '$RepoRoot' && bash scripts/start-local.sh > '$LogDir/start-local.log' 2>&1"
if ($LASTEXITCODE -ne 0) {
    Write-Error "start.ps1: scripts/start-local.sh exited non-zero ($LASTEXITCODE) -- see $LogDir\start-local.log"
    exit 1
}

Write-Host "start.ps1: waiting for /healthz on 127.0.0.1:8000 ..."
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/healthz" -UseBasicParsing -TimeoutSec 3
        if ($resp.StatusCode -eq 200) { $ready = $true; break }
    } catch {}
    Start-Sleep -Seconds 2
}
if (-not $ready) {
    Write-Error "start.ps1: API /healthz never became ready -- check .local-run/api.log"
    exit 1
}

# 2) Production web build, served by scripts/tunnel-proxy.mjs ("/" -> dist,
#    "/api"+"/healthz" -> :8000, streamed not buffered -- real Node
#    core http, no new dependency). Always rebuilt -- a real bug found
#    while verifying this script end-to-end: gating this on "dist/
#    index.html already exists" meant the FIRST build ever done on this
#    machine was also the LAST: every later source change kept being
#    served stale forever, since this script never re-ran `npm run
#    build` again after that. `npm run build` is deterministic and
#    reasonably fast; always running it is the only way this step can
#    actually guarantee "the public URL serves this exact source tree".
#
# STABILIZE item 4 (build safety): a build failure -- or ANY error during
# the swap itself -- must NEVER block the rest of this script (the proxy/
# ngrok steps right after it) or take down an already-working public URL.
# Builds into a throwaway `dist-build-tmp` directory first; the real
# `dist` directory (still serving the last GOOD build the whole time) is
# then updated via `robocopy /MIR` (mirror dist-build-tmp's content INTO
# dist, in place) -- NEVER a directory rename/delete of the live `dist`
# itself. This whole block is wrapped in its own try/catch, independent
# of the script-wide `$ErrorActionPreference = "Stop"` above -- an error
# partway through otherwise terminates the ENTIRE script right here,
# before it ever reaches the proxy/ngrok steps below, silently taking
# the public URL down instead of merely failing to update it.
#
# STABILIZE (root-caused live, twice): the ORIGINAL rename-based swap
# (`Rename-Item dist -> dist-old-build` then `dist-build-tmp -> dist`)
# made `dist` disappear entirely, repeatedly, with "Access denied" on
# the second rename -- root cause confirmed in `.local-run/web.log`: a
# Vite DEV server (`scripts/start-local.sh`'s own step 6, now disabled
# by default -- see that script) was running alongside every production
# build, and its own file watcher held real Windows file handles open
# inside `dist-build-tmp` ("[vite] page reload dist-build-tmp/index.html"
# in that log), which is exactly what blocks a directory rename on
# Windows. `robocopy /MIR` copies file-by-file instead of renaming a
# whole directory, so it tolerates a locked individual file (retries,
# then simply leaves that one file as-is) rather than failing the whole
# operation and leaving `dist` renamed-away with nothing in its place.
$WebDir = Join-Path $RepoRoot "apps\web"
$DistDir = Join-Path $WebDir "dist"
$DistTmpDir = Join-Path $WebDir "dist-build-tmp"

try {
    # Defensive: a previous run that died mid-build may have left this
    # behind -- never trusted as "the real build", always cleared before
    # a fresh attempt. `dist` itself is never touched here.
    if (Test-Path $DistTmpDir) { Remove-Item -Recurse -Force $DistTmpDir }

    Write-Host "start.ps1: building the production web bundle into a temp dir (always, never reused) ..."
    # Same two real steps `npm run build` itself defines (`"build": "tsc -b
    # && vite build"`) -- run explicitly (rather than via `npm run build`)
    # only so `--outDir`/`--emptyOutDir` can target the throwaway tmp dir
    # without needing a second, parallel vite config.
    & $GitBash -lc "cd '$RepoRoot/apps/web' && npx tsc -b && npx vite build --outDir dist-build-tmp --emptyOutDir"
    $buildExitCode = $LASTEXITCODE
    $builtIndexPath = Join-Path $DistTmpDir "index.html"

    if ($buildExitCode -eq 0 -and (Test-Path $builtIndexPath)) {
        Write-Host "start.ps1: build succeeded -- mirroring it into the real dist/ (robocopy /MIR, dist/ is never removed or renamed) ..."
        New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
        # /MIR mirrors dist-build-tmp's content into dist (adds/updates/
        # removes files to match exactly); /R:3 /W:2 retries a locked file
        # 3 times, 2s apart, instead of failing the whole copy outright;
        # /NFL /NDL /NJH /NJS keep the log to warnings/errors only.
        # Robocopy's own exit-code convention is NOT "0 = success" --
        # codes 0-7 are all real success (various combinations of "files
        # copied"/"extra files removed"/"no change needed"); only >= 8 is
        # a real failure.
        robocopy $DistTmpDir $DistDir /MIR /R:3 /W:2 /NFL /NDL /NJH /NJS | Out-Null
        if ($LASTEXITCODE -ge 8) {
            Write-Warning "start.ps1: *** robocopy /MIR reported a real failure (exit $LASTEXITCODE) *** -- dist/ may be only partially updated; left as-is rather than risking a worse state. Check robocopy's own exit-code table for the exact reason."
        } else {
            Write-Host "start.ps1: dist/ mirrored successfully (robocopy exit $LASTEXITCODE -- 0-7 is real success)."
        }
        Remove-Item -Recurse -Force $DistTmpDir -ErrorAction SilentlyContinue
    } else {
        Write-Warning "start.ps1: *** BUILD FAILED (exit $buildExitCode) *** -- apps/web production build did not produce a real dist-build-tmp/index.html. dist/ is left completely untouched -- the public URL keeps serving whatever build is already there (stale, but not broken). Fix the build and restart to pick up new changes."
        if (-not (Test-Path (Join-Path $DistDir "index.html"))) {
            Write-Warning "start.ps1: *** no previous good dist/ exists either -- the public URL will 404 until a build succeeds. ***"
        }
    }
} catch {
    Write-Warning "start.ps1: *** BUILD/SWAP STEP RAISED AN ERROR *** -- $($_.Exception.Message). dist/ is left as-is -- never letting this block the proxy/ngrok steps below or take down an already-working public URL."
}

# STABILIZE item 4(d): a real startup self-check -- if, after all of the
# above, `dist/index.html` is STILL missing (first-ever run on a fresh
# machine, or every single recovery attempt above genuinely failed),
# don't just start the proxy against an empty directory and hope: make
# one last, synchronous, blocking attempt to produce a real build before
# declaring this step done. Bounded (the one already-attempted build
# above is the first try; this is a single retry, not a loop) -- if this
# also fails, the warnings above already explain why, and the proxy
# still starts (serving a real, honest 404 instead of this script
# hanging or crashing).
if (-not (Test-Path (Join-Path $DistDir "index.html"))) {
    Write-Warning "start.ps1: dist/index.html still missing after the build attempt above -- retrying once, synchronously, before starting the proxy ..."
    try {
        if (Test-Path $DistTmpDir) { Remove-Item -Recurse -Force $DistTmpDir }
        & $GitBash -lc "cd '$RepoRoot/apps/web' && npx tsc -b && npx vite build --outDir dist-build-tmp --emptyOutDir"
        if ($LASTEXITCODE -eq 0 -and (Test-Path (Join-Path $DistTmpDir "index.html"))) {
            New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
            robocopy $DistTmpDir $DistDir /MIR /R:3 /W:2 /NFL /NDL /NJH /NJS | Out-Null
            Remove-Item -Recurse -Force $DistTmpDir -ErrorAction SilentlyContinue
        }
    } catch {
        Write-Warning "start.ps1: retry also raised an error -- $($_.Exception.Message)"
    }
    if (-not (Test-Path (Join-Path $DistDir "index.html"))) {
        Write-Warning "start.ps1: *** dist/index.html is STILL missing -- the public URL will genuinely 404 until this is fixed by hand. ***"
    } else {
        Write-Host "start.ps1: recovered -- dist/index.html now exists."
    }
}

Write-Host "start.ps1: starting the local reverse proxy on :$ProxyPort ..."
$proxyProc = Start-Process -FilePath "node" -ArgumentList "scripts\tunnel-proxy.mjs" `
    -RedirectStandardOutput $ProxyLog -RedirectStandardError "$LogDir\tunnel-proxy.err.log" `
    -WindowStyle Hidden -PassThru -WorkingDirectory $RepoRoot
Set-Content -Path $ProxyPidFile -Value $proxyProc.Id
Start-Sleep -Seconds 2

# 3) ngrok tunnel -> the ONE local proxy port above.
$NgrokToken = Get-EnvValue -Path ".env.local" -Key "NGROK_AUTHTOKEN"
if (-not [string]::IsNullOrWhiteSpace($NgrokToken)) {
    & ngrok config add-authtoken $NgrokToken | Out-Null
    Remove-Variable NgrokToken
    Write-Host "start.ps1: ngrok authtoken set from .env.local."
} else {
    Write-Host "start.ps1: NGROK_AUTHTOKEN not in .env.local -- using ngrok's already-saved config."
}

Write-Host "start.ps1: starting ngrok tunnel -> https://$StaticDomain (proxying 127.0.0.1:$ProxyPort) ..."
$ngrokProc = Start-Process -FilePath "ngrok" `
    -ArgumentList "http", "--url=https://$StaticDomain", "$ProxyPort", "--log=stdout" `
    -RedirectStandardOutput $NgrokLog -RedirectStandardError "$LogDir\ngrok.err.log" `
    -WindowStyle Hidden -PassThru
Set-Content -Path $NgrokPidFile -Value $ngrokProc.Id
Start-Sleep -Seconds 4
if (-not (Get-Process -Id $ngrokProc.Id -ErrorAction SilentlyContinue)) {
    Write-Error "start.ps1: ngrok exited immediately -- check $NgrokLog"
    exit 1
}

# 4) Never declare ready without both a real duplicate-process check AND a
#    real /healthz probe -- exactly the two checks this evaluation window
#    found missing the hard way.
Assert-NoDuplicateRoleProcesses

Write-Host "start.ps1: re-verifying /healthz on 127.0.0.1:8000 ..."
$readyFinal = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/healthz" -UseBasicParsing -TimeoutSec 3
        if ($resp.StatusCode -eq 200) { $readyFinal = $true; break }
    } catch {}
    Start-Sleep -Seconds 2
}
if (-not $readyFinal) {
    Write-Error "start.ps1: final /healthz re-check failed -- not declaring the stack ready."
    exit 1
}

Write-Host "start.ps1: done -- exactly one of each process, /healthz confirmed. Public URL: https://$StaticDomain"

} finally {
    Remove-Item -Path $LockFile -Force -ErrorAction SilentlyContinue
}

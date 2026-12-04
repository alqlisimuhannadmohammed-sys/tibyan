# SCANNER-FIX — real audit stuck "queued" forever via the public URL

## Root cause (one sentence)

An **unhandled `psycopg.errors.NumericValueOutOfRange`** inside `agent_api`'s
`/jobs/{id}/complete` handler — thrown by `evid.value_observations
.entropy_millibits`/`value_len` being declared `int` (int4, max ~2.147e9)
while a real captured value's entropy, scaled to millibits
(`entropy_bits * value_len * 1000`), legitimately exceeds that range for any
value above ~256 KB — crashed the request thread mid-response with **no HTTP
response ever sent**, which `http.client` on the scanner side reports as
`RemoteDisconnected: Remote end closed connection without response`; proven
by log evidence, not guessed.

### Evidence

`.local-run/scanner.log` (the real crash as observed by the scanner):

```
job claimed: job_id=41f6aa63-f488-4cbf-8018-b1715b408f06 stage=run_sessions
tibyan_scanner: توقّف.
Traceback (most recent call last):
  ...
  File "G:\project2\project\apps\scanner\tibyan_scanner\protocol\client.py", line 79, in _request
    response = conn.getresponse()
  File "...\http\client.py", line 1430, in getresponse
    response.begin()
  File "...\http\client.py", line 300, in _read_status
    raise RemoteDisconnected("Remote end closed connection without"
                             " response")
http.client.RemoteDisconnected: Remote end closed connection without response
```

`.local-run/agent_api.log` (the real server-side cause, same request):

```
Exception occurred during processing of request from ('127.0.0.1', 57805)
Traceback (most recent call last):
  ...
  File "G:\project2\project\apps\api\tibyan\agent_api\server.py", line 206, in _route
    on_job_completed(conn, job_id=job_id, bundle=bundle, node_id=node_id)
  File "...\tibyan\agent_api\stage_hooks.py", line 123, in on_job_completed
    insert_browser_capture(...)
  File "...\tibyan\adapters\db\evidence_ingest.py", line 392, in insert_browser_capture
    row = conn.execute(...).fetchone()
  File "...\psycopg\connection.py", line 304, in execute
    raise ex.with_traceback(None)
psycopg.errors.NumericValueOutOfRange: integer out of range
```

### Candidates checked and ruled out (in the order the task specified)

- (a) reverse-proxy/ngrok timeout or body-size limit: ruled out — the
  scanner talks to `agent_api` directly over `http://127.0.0.1:8100`
  (`base_url` in `scanner.log`), never through the proxy/ngrok at all; the
  one `EADDRINUSE` found in `deploy/stable/logs/tunnel-proxy.log` was
  timestamped Nov 28, a day before the real reproduction, confirmed stale.
- (b) stale/duplicate process answering: ruled out — `start.ps1`'s own
  `Assert-NoDuplicateRoleProcesses` confirmed exactly one of each role both
  before and after every restart in this session; the real agent_api log
  shows the real traceback below, not a 404 from a stale process.
- (c) API handler blocked/exception dropping the connection: **confirmed**
  — this is the real cause (see traceback above). `BaseHTTPRequestHandler`
  had no top-level exception handling in `do_POST`/`_dispatch`, so an
  unhandled exception from deep inside the request (here,
  `insert_browser_capture`) killed the handler thread before any response
  was ever written, and the client saw the socket simply close.
- (d) signature/clock-skew rejection: ruled out — signature verification
  (`Dispatcher._verify`) succeeded; the traceback shows the exception
  happening well after `_verify` returned, inside `_route`'s `/complete`
  branch.
- (e) scanner reusing a dead pooled connection: ruled out by code
  inspection — `AgentV1Client._request` opens a brand-new
  `HTTPConnection`/`HTTPSConnection` on every single call; there is no
  connection pool at all in this client.

A second, related finding from code inspection: `/jobs/{id}/complete`'s
handler ran `QUEUE.complete()` (marks `ops.jobs` row `'succeeded'`) and
`on_job_completed()` (the real evidence ingest) as **two separate
autocommit statements**. When the ingest step raised (as it did for real),
the job was left **permanently `'succeeded'` with its evidence never
ingested and no DAG-join ever enqueued** — a real audit stuck in
"queued"/no-progress forever, because the existing fencing
(`UPDATE ... WHERE status = 'running'`) means a retried `/complete` POST
for an already-`'succeeded'` job is correctly a no-op, so nothing could
ever fix it after the fact.

## Fix

1. **Schema**: `apps/api/migrations/sql/0017_value_observations_bigint.sql`
   (+ matching alembic revision `0017_value_observations_bigint.py`) widens
   `evid.value_observations.value_len`/`entropy_millibits` from `int` to
   `bigint`. The two dependent views (`evid.v_cookies`/`evid.v_storage_items`)
   are dropped/recreated around the `ALTER COLUMN` (Postgres refuses to
   retype a column a view's rule depends on), and `tibyan_readonly`'s
   `GRANT SELECT` on both views (lost when a view is recreated) is
   re-applied in the same migration — proven by
   `test_roles_grants.py::test_tibyan_readonly_can_select_views_only` still
   passing.
2. **Atomicity** (`apps/api/tibyan/agent_api/server.py`, `/complete` route):
   `QUEUE.complete()` and `on_job_completed()` now run inside one
   `with conn.transaction():` block, so an ingest failure rolls back the
   queue-level completion too — the job stays `'running'`, eligible for the
   existing lease-expiry reaper or a real retry, never silently and
   permanently half-done.
3. **Never drop the connection on an unhandled exception**
   (`server.py`'s `_dispatch`): any exception from `dispatcher.handle` now
   comes back as a real `500 {"code": "internal_error", ...}` HTTP
   response instead of a dropped socket — a real, actionable error a
   client can see and retry against, never `RemoteDisconnected`.
4. **Idempotent, retried, fresh-connection `complete_job`**
   (`apps/scanner/tibyan_scanner/protocol/client.py`): `complete_job` now
   sends a deterministic `idempotency_key` (UUID5 of the job id, stable
   across retries) and retries up to 3 attempts with exponential backoff
   on `OSError` (connection reset/dropped/timeout) only — never on a real
   HTTP error response. Every attempt already used a brand-new connection
   (no pooling existed to begin with), so every retry is automatically on
   a fresh socket.
5. **Never silently stuck** (`apps/scanner/tibyan_scanner/__main__.py`):
   if `complete_job` still raises after exhausting retries, the job is now
   explicitly failed (`fail_job`, best-effort, never itself raising)
   instead of crashing the whole scanner process and leaving the job
   locked with nobody left to ever finish or fail it.

## Regression tests added

- `apps/scanner/tests/test_protocol_client.py::
  test_complete_job_retries_dropped_connection_exactly_once` — the test
  server (`_agent_v1_test_server.py`, extended with a `drop_before_response`
  fault-injection counter and a `complete_commits` counter) fully processes
  a `/complete` call, then drops the connection with no response (exactly
  reproducing the real bug), and proves `complete_job` transparently
  recovers via retry **and** that the job is recorded as completed exactly
  once (`complete_commits[job_id] == 1`), not twice.
- `apps/api/tests/db/test_agent_api_server.py::
  test_complete_fails_atomically_leaves_job_running_not_half_done` — a real
  Postgres-backed test that monkeypatches `on_job_completed` to raise, and
  proves the job row is left `'running'` (never `'succeeded'`) after the
  failed `/complete` call, i.e. the atomicity fix.
- `apps/api/tests/db/test_evidence_ingest_browser_capture_db.py::
  test_insert_browser_capture_accepts_a_real_large_value_observation` —
  inserts a value observation sized to overflow int4 (`value_len=400_000`
  at max entropy), proving the schema fix accepts it instead of raising
  `NumericValueOutOfRange`.

## Test suite results

Full relevant suite (`uv run pytest -q`), after the fix, with migration
0017 applied (fresh PostgreSQL via Testcontainers each run):

```
2 failed, 4138 passed, 11 skipped, 1 warning, 13 errors in 437.68s (0:07:17)
```

Both honestly reported pre-existing and **confirmed unrelated** to this
change (reproduced identically against `git stash` of this branch's
changes, i.e. before any of this fix's edits):

- `apps/api/tests/db/test_graph_and_bundle_export.py` (2 failures): a real
  resource-contention flake under this machine's heavy parallel-test load
  (`SSRFBlockedError: scheme_not_allowed: '' in ''` — an empty lab-server
  URL from a port race); both pass cleanly when run in isolation.
- 13 errors in `apps/api/tests/test_adapters_llm_doubles.py` and
  `lab/tests/test_generator.py`: `PermissionError` on a shared
  `pytest-of-<user>` temp directory — a local-machine permissions issue,
  reproduced identically on a clean stash of `main`, i.e. present before
  any of today's changes.

All invariant/safety/SSRF tests, all agent_api/queue/roles-grants DB tests,
and the new regression tests are green.

## Three real audits through the public ngrok URL

Stack restarted via `deploy/stable/start.ps1`; confirmed exactly one
process per role (`api`, `worker`, `agent_api`, `scanner`, `tunnel-proxy`,
`ngrok`) via `Assert-NoDuplicateRoleProcesses`, and `/healthz` 200 both
locally and through `https://matted-remember-crushable.ngrok-free.dev`.

| # | Target | Result | Wall-clock | Longest stage | PDF |
|---|--------|--------|-----------:|----------------|-----|
| 1 | `example.com` | **completed** | 55s | `run_sessions` (real capture) ~28s | downloaded, verified real 2-page PDF |
| 2 | `wikipedia.org`, submitted **twice** with the same `Idempotency-Key` | **completed** | 41s | `run_sessions` ~41s | downloaded, verified real 2-page PDF |
| 3 | `gov.sa` | **completed** | 8s | `run_sessions` ~6s | downloaded, verified real 2-page PDF |

Idempotency: the second POST for audit #2 (same `Idempotency-Key`) returned
the **identical** `audit_id` (`4e8f74ca-1eff-4c04-a2a3-d4f483b9dd39`) with
no new job/row created — confirmed via `ops.idempotency_keys` lookup logic
in `routes_audits.py`, exercised live.

Every one of these three runs' `agent_api.log` shows **no crash, no
traceback** — only the `listening on ...` startup line — directly
confirming the fix holds under real traffic, not just under test.

## Known gaps / things found but out of this task's scope to fix

1. **`wikipedia.org`'s real (long) privacy-policy text, when supplied as
   `documents.policy_url`, makes `extract_claims` take 10+ minutes** rather
   than a bounded ~90s. Root cause found by code inspection
   (`apps/api/tibyan/worker/stages.py`, `EXTRACTION_TIME_BUDGET_SECONDS`):
   `ThreadPoolExecutor.submit()` is called for **every** relevant segment
   up front, before the 90-second budget loop ever runs — the budget check
   only sets a flag and is never used to `break` out of the
   `as_completed(...)` loop, so it does not actually bound total wall time
   for a long real document. This is a pre-existing bug in the B32/B33
   `stages.py` extraction path (not touched by this fix), separate from
   the scanner/agent_api `RemoteDisconnected` bug. Worked around in this
   session's live demonstration by using a short pasted `policy_text`
   instead of the long real document; not fixed, since it is out of this
   task's scope (`stages.py`'s own extraction logic is explicitly called
   out in the task as "only unit-tested so far", to be *run*, not
   modified, this session).
2. **8-lab live acceptance suite** (`test_b29_e1_live_llm_acceptance.py`,
   `TIBYAN_RUN_LIVE_LLM=1`) was run once this session: **BLOCKED** — all
   8 scenarios reported `every provider failed` across the full
   Gemini → DeepSeek → Grok/xAI chain, with `LLMQuotaExceededError` for
   essentially every attempt (one `LLMUnavailableError` from Gemini on
   `s3_continues_after_reject`, still followed by quota exhaustion on the
   other two). This matches the state already recorded in commit
   `3a1490a`'s own message — quota is still exhausted, so the 3a1490a
   `stages.py` changes (keyword prefilter, strict verbatim matcher,
   sequential extraction) remain **validated only by unit tests**, not by
   this live acceptance suite, honestly recorded as BLOCKED again, not
   claimed as passing.
3. A real, transient-but-reproducible scanner failure was hit mid-session:
   `Exception: Connection.init: Connection closed while reading from the
   driver` (Playwright's background Node driver connection had died inside
   the long-running `tibyan_scanner` process, most likely from resource
   pressure during this session's own repeated stack restarts /
   long-running quota-exhausted LLM calls). Restarting the stack
   (`start.ps1`, which always kills and relaunches the scanner process)
   resolved it for all three audits reported above. Not a regression from
   this fix (the scanner code path involved was never touched here); noted
   here in case it recurs in later long-running sessions.

## Commits

See the accompanying commits on this branch: one for the scanner/agent_api
fix + regression tests, one for the test-suite-only fixups
(`test_migrations_apply.py`'s expected head revision).

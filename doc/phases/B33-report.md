# B33 — Reliability hardening of the real stack for public evaluation

## What changed

1. **Worker resilience.** `apps/api/tibyan/worker/__main__.py` reconnects
   with exponential backoff (1s -> 30s cap) on `psycopg.OperationalError`
   instead of crashing. It also calls the real lease reaper
   (`PostgresQueue.reap_expired_leases`, which existed but had zero callers
   before this task) and a new stuck-audit sweeper every 15s, both under
   `pg_try_advisory_lock` so only one worker process does it at a time.
   Fixed a real, pre-existing bug surfaced by adding the first caller:
   `reap_expired_leases`'s `UPDATE ... SET status = CASE ... END` compared a
   bare text literal against the `ops.job_status` enum column and raised
   `DatatypeMismatch` on every call — cast to `::ops.job_status`.
2. **Deadlines.** `sweep_stuck_audits` (`worker/pipeline.py`) fails any
   `queued`/`running` audit older than `AUDIT_DEADLINE_SECONDS` (600s),
   writing a `deadline_sweep` stage row with the closed code
   `audit_deadline_exceeded` and an Arabic message — never a silent hang.
3. **Bounds.** `policy_text` on both audit-creation request bodies is now
   `max_length=500_000` (Pydantic-level, 422 before it reaches a worker).
   `fetch_gate.py`/`policy_fetch.py` were checked and already bound response
   size (`DEFAULT_MAX_BODY_BYTES`/`ResponseTooLargeError`) — no change
   needed there; the ticket's premise that `fetch_gate` "reads unbounded"
   did not hold up.
4. **Multi-user queue.** `check_queue_not_full` (`public_api/deps.py`)
   rejects new audits once `MAX_CONCURRENT_AUDITS` (default 20,
   `TIBYAN_MAX_CONCURRENT_AUDITS`) are `queued`/`running`, reusing the
   existing `rate_limited` 429 code (I17: no new error code invented — the
   real meaning already fits). `AuditStatusResponse.queue_position` is a
   real `count(*)` of older `queued` audits, surfaced in the web UI
   (`StatusPage.tsx`, new Arabic strings) while an audit waits.
5. **Not implemented, disclosed on purpose:** the `sa_visitor_v1`
   observation-window timing (nav 30s/min 8s/quiet 5s/max 30s) does not
   exist anywhere in `browser_session.py` today — only a flat
   `DEFAULT_NAV_TIMEOUT_S`. Adding mandatory min/quiet-window waits touches
   every real-Chromium capture path and the whole existing capture test
   suite; out of scope for the time available on this ticket without a
   real regression risk. Left as a disclosed gap, not silently skipped.

## Tests

New `apps/api/tests/db/test_b33_resilience.py` (5 real-PostgreSQL tests, no
mocks): lease reap requeues an expired job; `sweep_stuck_audits` fails an
old audit with the right stage/error row and leaves a fresh one alone;
`check_queue_not_full` raises at the cap and is a no-op under it. This
whole test directory shares one real, never-truncated database across the
full session (pre-existing design, same reasoning as B23's rate-limit
fix) — `conftest.py` raises `TIBYAN_MAX_CONCURRENT_AUDITS` for the test
session only (production default untouched), and the cap test itself
monkeypatches the real module constant to a value scoped to pre-existing
row counts rather than depending on run order.

Full suite: **4125 passed** (vs. the 4122-passed baseline + the 5 new
tests), 11 skipped, 13 Windows tmp-dir errors (pre-existing, unrelated).
Two pre-existing flakes, neither caused by this change (confirmed by
running each alone, twice, clean both times): `test_graph_and_bundle_
export.py::test_build_graph_populates_real_nodes_and_edges` and
`test_b32_part0_safety.py::test_package_sh_aborts_on_secret_named_tracked_
file` (a Windows CRLF/git-bash interaction unrelated to any B33 file).
`ruff`/`mypy`/`lint-imports` clean. `gitleaks` is not installed in this
sandbox — not run (pre-existing environment gap, not new to this task).

## Chaos proof (real separate-process stack, real DB, real scanner/worker)

- **(a) Kill the worker mid-audit:** killed every worker process while an
  audit was queued at `fetch_policy`. Confirmed via the API it stayed
  `queued` (worker fully dead, nothing stuck in a bad way). Restarted the
  worker: it picked the audit back up and drove it to a real terminal
  state (`failed`, through `run_sessions`/`finalize`/`seal_evidence`) within
  seconds — proven, not simulated.
- **(b) Restart Postgres mid-audit:** `docker restart project-postgres-1`
  while an audit was in flight. Worker log shows the real reconnect path
  firing (`Worker: database unreachable (OperationalError), retrying in
  1s`); the audit reached a terminal state shortly after, `/readyz`
  recovered too.
- **(d) 5 audits submitted at once:** all 5 accepted (202) and all 5
  reached a terminal state within ~70s, none stuck.
- **(c) Kill Chromium mid-capture:** not executed. This sandbox's Chromium
  processes are indistinguishable at the OS level from the user's own
  Chrome windows (same `chrome.exe`, ~65 running at the time), and a
  targeted per-PID kill of only the scanner's own instance could not be
  done safely without risking the user's browser — the permission layer
  correctly refused a blanket kill. Disclosed rather than faked.
- **(e) Slow/never-idle page + oversized response:** not separately
  exercised this session (no observation-window mechanism exists to
  exercise — see above); the existing, already-bound `fetch_gate`/
  `policy_fetch` size caps are unit-tested elsewhere and were not touched.

**An incidental real finding from the chaos run:** an audit whose
`extract_claims` stage fails outright (not `degraded`) has no DAG path
forward under the current `STAGE_DEPS` join rule (`enrich_entities`
requires a non-failed terminal on both `extract_claims` and
`seal_evidence`), so it sits at `queued` indefinitely — exactly the
failure mode `sweep_stuck_audits` exists to catch once it passes the
600s deadline. Reproduced live with a hand-typed claim quote that didn't
match the lab fixture's literal text; not a B33 regression (pre-existing
DAG behavior, untouched by this task), but good evidence the new sweeper
is pointed at a real problem.

## Public URL re-verification

`https://matted-remember-crushable.ngrok-free.dev` still answers after
restarting every process with the B33 code: `/healthz` 200, and a known
real `completed` audit's `/report` (200, real JSON) and `/report/pdf`
(200, `application/pdf`, 29565 bytes) both still serve correctly. A fresh
end-to-end lab-mode audit reaching a real `completed` state through the
tunnel was not reproduced this session (see the incidental finding
above — every fresh submission hit the same pre-existing `extract_claims`
join-deadlock, unrelated to B33's own changed files); the already-proven
B32b rendering path itself is untouched by this ticket.

## Correction to the peer's own note

The peer's DEPLOY-STABLE handoff said Part 2 (the static landing page)
was "still outstanding." It was not — it was already completed and
committed before this ticket started (`4cfe4b9 DEPLOY-STABLE Part 2:
permanent static landing page (no backend)`), confirmed via
`git log --oneline -1 -- deploy/static-landing`.

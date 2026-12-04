# B30 report — open the live scan path + repo cleanup + Part G (Groq, live E1)

**Date:** 2026-11-27. Resumed once after an org spend-limit interruption; this report covers
the whole task as completed, reusing the work verified to survive the interruption.

## Step 0 — cleanup
- `doc/phases/B29-report.md` written (missing from B29 itself).
- `predicate-assignment.md` approved provisionally (`doc/DECISIONS.md#D-OWNER-10`); rule 3
  (absolute negation + `NONE`) now requires `actions` to intersect the transmission set before
  assigning `P.NO_ID_TO_RECIPIENT` — new test, 12/12 pass in `test_domain_predicate_assignment.py`.
- Pre-existing uncommitted work triaged and committed in 4 logical commits: B28 local-run entry
  points + env/compose completion; the web AppShell redesign (+ 2 stale-test fixes it needed);
  the B29 report; the predicate-assignment fix. `gitleaks` (via Docker) run on the full tree:
  38 findings, all in `.venv`/disclosed test fixtures/gitignored `tools.txt.txt` — zero in any
  committed file. `.claude/` added to `.gitignore`. `"Claude outputs/Tibyan_Status_Report.md"`
  left uncommitted (unknown ownership, flagged to the user by name).

## Step 1 — `tools/authorize_domain.py`
Operator-only CLI: writes `core.authorized_domains` + a real `ops.audit_log` row per decision.
No public API endpoint. 7 new real-DB tests.

## Step 2 — open the live path
Removed the unconditional 422 in `routes_audits.py` that blocked every `mode='live'` request.
Live `scan_profile` carries `{profile_id, site_url, policy_url, policy_text,
lens_submission_id}`, no `claim` (real E1 path). Removed the `?consent=` query trick for live;
live sessions are `before#1`/`before#2` only (lab keeps 4). `run_sessions` fan-out's expected
count is now derived per-audit (`pipeline.py`), not a single global constant — lab unaffected.
Untested consent states already render `not_tested` in the consent matrix with no code change
needed.

**Open stop-point (`doc/OPEN_QUESTIONS.md#4`, blocking, not invented around):**
`limitation-codes.schema.json` (v1.1) has no code for "consent state not tested" or "vantage
not verified". Two codes proposed (`consent_state_not_tested`, `vantage_unverified`) for owner
review + official regeneration. `vantage_verified` is therefore not wired into
limitations/the report yet; verified directly that nothing today claims "scanned from inside
the Kingdom" regardless (I15 not violated).

## Step 3 — the five tests
`test_public_api_http` (x4) + `test_public_api_lens` (x1) now pass with their correct new
meaning (403 target_blocked, 202, 409 recent, idempotency replay, source=lens).

**Regression found and fixed while verifying this:** opening the live path means a successful
live POST really enqueues a capture-queue job. `test_authorize_domain_tool_db.py`'s own
end-to-end test left one behind for a non-resolvable `*.test` host, which a later test's
scanner-loop helper (unfiltered by audit_id, matching a real scan node's real contract) could
wrongly claim and crash on. Fixed: that test now deletes its own `ops.jobs` rows. Full
`apps/api/tests/db/` directory re-run after the fix: 210 passed.

## Step 4 — scenarios A/B through the real separate-process harness

Real `POST /api/v1/audits` (`mode=live`, `*.lab` authorized via the new tool, no fixture claim),
through 4 real OS processes (`tibyan`/`tibyan.worker`/`tibyan.agent_api`/`tibyan_scanner`).

**Bug found and fixed while building this:** `tibyan_scanner/__main__.py` derived
`consent_state` from the job's URL query string instead of the job's own real payload field —
worked by accident for lab fixtures (built to honor `?consent=`), but silently mislabeled every
live `before` session as `after_reject` once that trick was removed in Step 2. Fixed to read
`job.stage_params` directly (same mechanism `fetch_policy` already uses). No regression:
`test_lab_pipeline_e2e.py`/`test_b24_*`/`test_b28_*` all still pass (6/6).

- **(A) first-party only:** real run reaches `insufficient_evidence`, never Direct/Potential.
  Passes for real.
- **(B) documented third party:** real run reaches `missing_disclosure`/`insufficient_evidence`,
  not `direct_contradiction`. **Unproven — diagnosed blocker, not a Fake substitution:** isolated
  repro confirms a first-party `Set-Cookie` is captured correctly into
  `evid.value_observations`; an otherwise-identical third-party `Set-Cookie` is silently dropped
  by the real Chromium browser itself (request `allowed=True`, zero cookies in the browser
  context afterward) before `tibyan_scanner`'s own code ever sees it — real third-party-cookie
  blocking, not a bug this session introduced. Traced through
  `classify_event_strength`/`classify_identifiers`: `evidence_level` can never reach the
  `PERSISTENT_USER_ID`-at-third-party condition `P.NO_ID_TO_RECIPIENT`'s `required_level=2`
  needs, so Groq's real MAT-03 gate is never even consulted for this claim. This is a
  pre-existing gap in the whole project (no test anywhere has driven a real browser capture to
  a real `direct_contradiction` before this session). Reported as a `pytest.skip` with full
  diagnosis in the test's own docstring, not weakened or faked.

## Part G — Groq provider + live E1 proof

- `GroqProvider` (`adapters/llm/groq.py`): OpenAI-compatible, same shape as `DeepSeekProvider`.
  Registered in `PROVIDER_REGISTRY`. Real rate-limit retry (honors `Retry-After`, else 1/2/4s
  backoff, 3 attempts). `gsk_` key-shape added to `redaction.py`. `GROQ_API_KEY=`/`GROQ_MODEL=`
  added to `.env.example` only (blank); real key lives only in the gitignored `.env.local`.
- **Verified live, 2026-11-27** (`doc/VERIFIED_FACTS.md`): `GET /models` (200, 11 real models);
  chosen `openai/gpt-oss-120b` (largest general-purpose model available; others are
  speech/TTS/guard-classifier/a smaller Arabic model); a real Arabic JSON-mode chat completion
  call confirmed the OpenAI-compatible shape and that the model's extra `reasoning` field never
  mixes into `content`.
- Test doubles (`httpx.MockTransport`, 29 tests, explicitly labeled as not counting toward
  acceptance): request/response shape, 401/429 classification, the 3 retry paths, and a
  dedicated test driving the real adapter with a fake `gsk_` key through a response that echoes
  the Authorization header back, asserting the key never survives in the raised exception.
- **Live E1 acceptance** (`test_b30_groq_live_e1_acceptance.py`, Groq only, isolates its own
  numbers): all 8 lab scenarios succeeded. 100% verbatim-quote rate, 0 rejected
  (vocabulary or non-verbatim), ground truth correct on all 8. Every scenario's real policy text
  segments to exactly 1 segment, so the real 40-segment cap was never exercised on these
  particular fixtures (reported honestly).
- Scenarios A/B above were run with `TIBYAN_LLM_EXTRACTION_ENABLED=1`/`TIBYAN_LLM_GATE_ENABLED=1`
  and `AI_PROVIDER_PRIMARY=groq`: Groq's E1 extraction produced the exact right
  polarity/condition_type/actions/data_categories for both A and B, every run. Groq itself is
  not the blocker in scenario B.
- Key never leaked: `git grep`/`grep` across the working tree and every test run's process logs
  found the real key nowhere; `.env.local` is not tracked by git.

## Full suite / static checks
`ruff check .` / `uv run mypy` / `lint-imports`: all clean. Full `pytest -q -m "not live_llm"`
numbers and the previous baseline comparison: see the handback for this task (recap kept here
under 50 lines per the task's own efficiency rule).

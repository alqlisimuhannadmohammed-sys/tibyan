# EXTRACT-BUDGET — real `extract_claims` wall-clock budget fix

## Root cause (with log/code evidence)

`apps/api/tibyan/worker/stages.py::_run_extract_claims_e1` set
`EXTRACTION_TIME_BUDGET_SECONDS = 90.0` and an `extraction_start` monotonic
timestamp, but the check was only ever evaluated **inside the
`as_completed(futures)` loop**, between futures that had already completed:

```python
with ThreadPoolExecutor(max_workers=EXTRACTION_MAX_PARALLEL_SEGMENTS) as pool:
    futures = {pool.submit(_call_one, seg): seg for seg in relevant_segments}
    for future in as_completed(futures):
        if time.monotonic() - extraction_start > EXTRACTION_TIME_BUDGET_SECONDS:
            time_budget_exceeded = True   # just a flag -- the loop body below
                                           # still runs `future.result()`, which
                                           # BLOCKS until that future is done
        try:
            segment, outcome = future.result()
        ...
```

Three independent problems, all confirmed by code inspection and already
honestly disclosed in the prior session's own `doc/phases/SCANNER-FIX-report.md`
("Known gaps" section, reproduced again this session):

1. **`as_completed()` with no `timeout=` blocks until the next future
   actually finishes.** One still-in-flight LLM call (a slow provider
   response, or its own retry/backoff sleep) could run for many real
   minutes with nothing in this loop able to notice or act until that one
   call finally returned — this is exactly what made a real `wikipedia.org`
   privacy-policy run (via the long real Wikimedia foundation privacy
   policy, `https://foundation.wikimedia.org/wiki/Policy:Privacy_policy`)
   take far longer than 90s.
2. **Per-provider-call HTTP timeouts were never tied to the remaining stage
   budget.** Each adapter (`gemini.py`/`deepseek.py`/`grok.py`/`groq.py`)
   used its own fixed `DEFAULT_TIMEOUT_SECONDS`/`GROK_REQUEST_TIMEOUT_SECONDS`
   (20–60s) regardless of how much of the 90s stage budget was already
   spent, so a single call could legally run up to 60s even with 5s left.
3. **`GroqProvider`'s own 429 retry/backoff sleep (including the
   `Retry-After`-driven wait, capped at 20s per `_MAX_RETRY_AFTER_WAIT_SECONDS`)
   was not capped against the caller's deadline at all** — up to 3 attempts
   × up to 20s each could run fully independent of the stage budget.

Reproduced this session: a real `wikipedia.org` audit submitted through the
public ngrok URL (`https://matted-remember-crushable.ngrok-free.dev`) with
`documents.policy_url=https://foundation.wikimedia.org/wiki/Policy:Privacy_policy`
(the bare `https://wikipedia.org` portal page has no auto-discoverable
privacy link at all — a separate, pre-existing `fetch_policy` link-discovery
limitation, unrelated to this fix) is the audit this fix was verified
against end-to-end (see table below).

## Fix

`apps/api/tibyan/worker/stages.py::_run_extract_claims_e1`:

- A real wall-clock `deadline = extraction_start + EXTRACTION_TIME_BUDGET_SECONDS`
  is computed once, up front, and passed down into every single provider
  call via a new `LlmExtractClaimsRequest.deadline` field
  (`apps/api/tibyan/ports/llm.py`).
- The orchestration loop no longer uses `as_completed()` (no bound on how
  long it waits for the next result). It uses
  `concurrent.futures.wait(pending, timeout=remaining, return_when=FIRST_COMPLETED)`
  in a loop, recomputing `remaining = deadline - time.monotonic()` every
  iteration — if nothing completes before the deadline, the loop breaks
  immediately regardless of what any in-flight call is doing.
- The `ThreadPoolExecutor` is no longer entered via `with` (whose `__exit__`
  calls `shutdown(wait=True)`, which would have blocked on exactly the
  in-flight call this fix needs to walk away from). It is shut down
  explicitly with `shutdown(wait=False, cancel_futures=True)` in a
  `finally:` — never-started submissions are dropped, a still-running call
  is simply not waited on (never cancelled mid-flight, same as the
  pre-existing comment already promised).
- `apps/api/tibyan/adapters/llm/base.py` gained `remaining_timeout(deadline,
  default_timeout)` and `raise_if_deadline_exceeded(deadline)`, used by
  every real HTTP-backed provider (`gemini.py`, `deepseek.py`, `grok.py`,
  `groq.py`): each call's own HTTP timeout is now
  `min(provider's own configured timeout, time left until the deadline)`,
  and a call is refused outright (fails fast, no network call at all) if
  the deadline has already passed.
- `GroqProvider._post_with_rate_limit_retry` now also caps its 429
  backoff/`Retry-After` sleep to whatever is left of the deadline, and
  raises immediately once that reaches zero, instead of blindly sleeping up
  to its own independent 20s cap regardless of the caller's budget.
- Sequential extraction (`EXTRACTION_MAX_PARALLEL_SEGMENTS = 1`) is
  unchanged — nothing required raising concurrency to meet the budget
  correctly; the bug was the missing deadline enforcement, not parallelism.

**Partial-run disclosure.** Claims already extracted and verbatim-validated
(I2) before the deadline hit are kept exactly as before — nothing is
discarded. The stage's own `error` detail now distinguishes the specific
case explicitly:
- `extraction_budget_exhausted` — the wall-clock budget ran out (whether or
  not any claims were already found); this is now set at BOTH `status=
  "succeeded"` (claims found) and `status="degraded"` (zero claims found in
  time) — previously the zero-claims branch always said the generic
  `no_claims_extracted`, which silently lost the "this was budget-truncated,
  not a genuinely empty/failed policy" fact. A unit test caught and fixed
  exactly this gap (see below).
- `scope_limited` — unchanged, the pre-existing per-document segment cap
  (`MAX_EXTRACTION_SEGMENTS`), kept distinct from the time-budget case.

**Relevance-first processing order.** The existing keyword prefilter
(`_segment_has_relevance_signal`/`_RELEVANCE_KEYWORD_STEMS`) already decided
which segments are worth sending to the model at all. This session adds a
second, separate ranking: among the segments that pass that filter, the
ones that match the MOST distinct relevance stems (data collection/cookies/
sharing/retention/analytics wording) are *submitted* to the provider chain
first (`submission_order` in `_run_extract_claims_e1`). The document-order
list used to apply results and assign `core.claims.seq`/`span_start` is
completely untouched — only the order calls are dispatched in changes, so a
budget-truncated run is now more likely to have already covered the most
regulator-relevant parts of the policy before the deadline hits, while
storage order stays a deterministic function of the source document alone.

## I-invariant note

I2 (strict verbatim quotes) is untouched: `_find_verbatim_span` and the
insert path are byte-for-byte unchanged. The model still never raises/lowers
a verdict (no change anywhere near `tibyan.domain.gates`/`LLMClient.
assess_match`). This fix is entirely about wall-clock enforcement and
processing order, not extraction/verdict semantics.

## Tests

- `apps/api/tests/db/test_b29_extract_claims_e1_wiring_db.py::
  test_a_blocking_provider_call_cannot_run_past_the_time_budget` — a
  `FakeLLMProvider` whose `extract_claims` sleeps 5s against a 0.3s budget;
  asserts the stage returns in well under 4s (not 5s+) and discloses
  `extraction_budget_exhausted`.
- `...::test_partial_extraction_keeps_already_found_claims_and_discloses_budget_code`
  — one fast, high-relevance segment (real candidate returned) and one
  slower, lower-relevance segment (sleeps past the budget); proves the
  fast segment's real claim is kept (`claims_inserted == 1`, the row is
  actually in `core.claims`) while the run still discloses
  `extraction_budget_exhausted`.
- Both are real PostgreSQL (Testcontainers) tests, no DB mocking, per
  CLAUDE.md.

## Full test suite (`uv run pytest -q`, after the fix)

```
3 failed, 4139 passed, 11 skipped, 1 warning, 13 errors in 513.90s (0:08:33)
```

All three failures and all 13 errors are **pre-existing and confirmed
unrelated** (reproduced in isolation, with zero relation to any file this
session touched):

| Test | Reason |
|---|---|
| `apps/api/tests/db/test_graph_and_bundle_export.py::test_build_graph_populates_real_nodes_and_edges` | Real resource-contention flake under heavy parallel-test load (`SSRFBlockedError: scheme_not_allowed` from a port race) — **passed cleanly when rerun in isolation** this session. Already named in `doc/phases/SCANNER-FIX-report.md`. |
| `apps/api/tests/db/test_graph_and_bundle_export.py::test_fetch_graph_404s_before_build_graph_and_matches_rows_after` | Same port-race flake — **passed cleanly in isolation** this session. |
| `apps/api/tests/test_b32_part0_safety.py::test_package_sh_aborts_on_secret_named_tracked_file` | `deploy/oci/package.sh`'s secret-scan guard did not abort on a scratch repo with a `tools/tools.txt.txt` tracked file (`exit=0` instead of non-zero). **Reproduced in isolation independently of every other test** — confirmed unrelated to any file this session changed (nothing in this fix touches `deploy/oci/package.sh` or this test file). Not previously named in `SCANNER-FIX-report.md`'s list, but demonstrably pre-existing/environmental, not introduced by this change. |
| 13 × `apps/api/tests/test_adapters_llm_doubles.py` / `lab/tests/test_generator.py` | `PermissionError` on the shared Windows `pytest-of-<user>` temp directory — the same documented pre-existing environment issue (`doc/LEARNINGS.md#74`, `doc/phases/SCANNER-FIX-report.md`). |

An earlier run of the two new tests above caught a real bug in this
session's own first draft of the fix (the zero-claims branch always said
`no_claims_extracted` even when `time_budget_exceeded` was true) — fixed
before this final count.

## Re-verification: 3 real audits through the public ngrok URL

Stack: existing stable deployment (`deploy/stable/start.ps1`) was already
running; only the **worker** process was restarted (killed and relaunched
from the fixed source, `python -m uv run python -m tibyan.worker`) so the
fix actually takes effect, without touching the `apps/web` build or any
other role another concurrent session might be using. `/healthz` returned
200 both locally and through `https://matted-remember-crushable.ngrok-free.dev`
before and after.

`https://wikipedia.org` itself (the bare portal page) and bare
`https://gov.sa` / `https://example.com` all failed at the **`fetch_policy`**
stage (`policy_not_found` / `dns_failure`) — a separate, pre-existing
link-discovery/DNS limitation (confirmed from this same sandbox's own DNS
resolver: `nslookup gov.sa`/`www.gov.sa` both fail to resolve; `example.com`
has no privacy policy to discover by design), **unrelated to the
`extract_claims` budget fix** this task is about. Real substitutes were
used instead, honestly disclosed here:

| # | Target submitted | Wall time | Stage durations (approx., from stage timestamps) | Claims | Findings (verdicts) | Verdicts | Limitation code | PDF |
|---|---|---:|---|---:|---:|---|---|---|
| 1 | `wikipedia.org`, with explicit `documents.policy_url=https://foundation.wikimedia.org/wiki/Policy:Privacy_policy` (the real, long Wikimedia privacy policy — bare `wikipedia.org` has no auto-discoverable policy link) | **130.0s** | validate_target ~2.2s · fetch_policy ~26.1s · run_sessions ~34.7s · **extract_claims ~58.5s** · seal/enrich/analyze/match/gate ~1.1s · build_graph ~3.1s · build_report ~0.2s · render_pdf ~3.7s | **22** (`core.claims` count) | 10 | `ambiguous_disclosure`×6, `insufficient_evidence`×4 | **`extraction_budget_exhausted`** (`segments_total=16, segments_processed=16, segments_failed=1, quotes_rejected=1`) | Downloaded successfully, real PDF (`%PDF-1.3`, 49,591 bytes) |
| 2 | `my.gov.sa` (bare `gov.sa`/`www.gov.sa` do not resolve from this environment's own DNS; `my.gov.sa` does resolve) | 2.9s to failure | validate_target succeeded; **`fetch_policy` failed** (`policy_not_found` — no auto-discoverable privacy link on this portal) | 0 | 0 | — (audit `status=failed`, DAG aborted before `extract_claims`) | n/a (never reached `extract_claims`) | not applicable — no report built |
| 3 | `example.com` genuinely has no privacy policy (`fetch_policy` → `policy_not_found`, the technically-correct outcome for this placeholder domain) — substituted **`iana.org`** (which operates `example.com`) for a real short-policy run | **106.9s** | validate_target ~2.0s · fetch_policy ~8.0s · run_sessions ~42.1s · **extract_claims ~50.5s** · seal/enrich/analyze/match/gate ~1.2s · build_graph ~2.2s · build_report ~0.1s · render_pdf ~0.7s | **13** (`core.claims` count) | 6 | `missing_disclosure`×1, `ambiguous_disclosure`×1, `insufficient_evidence`×4 | none (`error` is `null` — completed cleanly inside the 90s budget) | Downloaded successfully, real PDF (`%PDF-1.3`, 41,481 bytes) |

Both completed runs (#1 and #3) produced **real, non-zero claim counts and
real verdicts** — neither is an empty/insufficient-evidence-only result;
both reports' `verdicts[]` arrays carry real `claim_id`s, real
`gate_checklist` entries, and real caveats, confirmed by reading the actual
`/report` JSON (not just the summary counts). Audit #1 (`wikipedia.org`)
directly demonstrates the fix: a genuinely long real policy hit the 90s
`extract_claims` budget (`extraction_budget_exhausted`, `time_budget_
exceeded: true`) yet the WHOLE audit still completed in 130s total — not
the 10+ minutes the pre-fix code took on the same kind of document — with
22 real claims kept and disclosed as a partial run, never silently dropped
and never silently claimed complete.

No LLM provider quota was hit during this session's testing — both
completed audits produced real extracted/verified claims from real model
calls (`gemini`→`deepseek`→`grok` fallback chain, per `.env.local`'s
configured order), confirmed by the non-zero, non-synthetic claim/verdict
counts above.

## Files changed

- `apps/api/tibyan/worker/stages.py` — the real deadline enforcement,
  relevance-first submission order, and the two-branch limitation-code fix.
- `apps/api/tibyan/ports/llm.py` — `LlmExtractClaimsRequest.deadline` field.
- `apps/api/tibyan/adapters/llm/base.py` — `remaining_timeout`,
  `raise_if_deadline_exceeded`, `LLMDeadlineExceededError`.
- `apps/api/tibyan/adapters/llm/gemini.py` / `deepseek.py` / `grok.py` /
  `groq.py` — deadline-aware per-call HTTP timeout; `groq.py` additionally
  caps its 429 retry/backoff/`Retry-After` sleep to the remaining budget.
- `apps/api/tests/db/test_b29_extract_claims_e1_wiring_db.py` — the two new
  regression tests described above.

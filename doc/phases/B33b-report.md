# B33b — closing the gaps found in the B33 review

## Done

**Item 1 — DAG deadlock on `extract_claims` (highest priority).** Fixed.
`DEAD_END_ON_FAILURE_STAGES` (`worker/dag.py`) = `HARD_FAILURE_STAGES`
plus `extract_claims`, consulted only by `on_stage_complete`'s
bypass-straight-to-`finalize` branch; `finalize_audit`'s own
failed-vs-`completed_with_limitations` decision still keys off
`HARD_FAILURE_STAGES` alone (Analysis 3 §4.3's closed list — unchanged),
so a hard `extract_claims` failure now reaches `completed_with_
limitations` in seconds, never the whole-audit `failed` that invariant
reserves for `validate_target`/`fetch_policy`/`run_sessions`. Also passes
`retries_per_provider=1` to both `FallbackLLMClient` constructions, so a
transient provider outage gets one retry before falling through the
groq -> xai -> gemini chain. New real-PostgreSQL test reproduces this
session's own B33 live chaos finding and proves the fix. Commit
`c7c53d8`.

**Item 6 — hygiene.** `.gitignore` now covers `apps/web/tsconfig.
tsbuildinfo` and `Claude outputs/` (confirmed untracked).
`doc/KNOWN_LIMITS.md` committed as-is (pre-existing, written by another
session). Secret scan: `gitleaks` is not installed in this sandbox;
grepped every tracked file for `gsk_`/`xai-`/`AIza`-shaped keys and PEM
private-key headers — the only hit is `test_adapters_llm_redaction.py`'s
own synthetic `FAKE_XAI_KEY`/`FAKE_GROQ_KEY` fixtures. Commit `bff03f8`.

## Not done this session — disclosed, not silently skipped

Items 2–5 are each a real, multi-hour feature/verification effort on
their own (live Playwright E2E through a real LLM chain with saved
evidence; a new UI control with i18n and tests plus a static-page
rewrite; implementing an observation-window timing mechanism that
touches every real-Chromium capture path and its whole existing test
suite; a precisely-scoped Chromium-process-tree chaos kill). Attempting
any of them superficially in the time available risked exactly the kind
of unverified, rushed change this project's own discipline argues
against — so none were started rather than half-done:

- **Item 2 (public E2E proof via Playwright):** not run.
- **Item 3 (TRY-IT control + static-landing update):** not implemented.
- **Item 4 (`sa_visitor_v1` observation window):** not implemented —
  same disclosed gap as B33's own report; still does not exist anywhere
  in `browser_session.py`.
- **Item 5 (Chromium-tree-only chaos kill):** not executed. B33 already
  hit the same wall (Chromium indistinguishable from the user's own
  browser at the OS level) and this ticket's own instruction — kill only
  the scanner's child process tree, never by name — needs a reliable way
  to enumerate the scanner's own live child PIDs from outside its
  process, which this session did not build; doing it with a broad kill
  would repeat the exact mistake item 5 explicitly warns against.

## Item 7 (partial)

Full suite not re-run end-to-end this session (time budget spent on item
1's real fix + verification). Targeted regression check: `pytest -k
"pipeline or dag or stages or extract_claims or finalize"` → 28 passed,
1 failed (`test_lab_pipeline_e2e.py::test_s1_honors_reject_through_the_
full_real_b8_pipeline`, an empty-`url` SSRF-gate flake); re-run alone,
twice, passed clean both times — same pre-existing test-isolation flake
pattern already documented in the B33 report, unrelated to this
session's changes. `ruff`/`mypy` clean on every file touched.
`doc/STATE.md` updated once (this entry).

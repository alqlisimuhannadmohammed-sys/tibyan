# B31 report — third-party cookie observation fixed + 2 limitation codes + lazy LLM providers

**Date:** 2026-11-28.

## Part A — scenario B (core)

**Measured first (not guessed):** isolated CDP repro (`Network.requestWillBeSentExtraInfo`/
`responseReceivedExtraInfo`) against two genuinely different `.lab` eTLD+1 hosts. A third-party
cookie with no `SameSite` attribute (B30's exact shape) is dropped with
`blockedReasons=["SameSiteUnspecifiedTreatedAsLax"]` — real Chromium SameSite-by-default (Chrome
80+), not a blanket "third-party cookies blocked". The SAME cookie as `SameSite=None; Secure`
over real HTTPS (self-signed, `--ignore-certificate-errors`) is NOT blocked
(`blockedCookies=[]`) and lands in `context.cookies()` — the realistic shape a real cross-site
tracker actually uses.

**Decision (approach a):** added real CDP extra-info capture
(`tibyan_scanner.capture.browser_session.CookieObservation`, sent/blocked as distinct states,
I18 diagnostic only, never feeds the gate) instead of weakening any browser policy.
`--ignore-certificate-errors` is added to Chromium's launch args ONLY when the entrypoint host is
`*.lab` AND Lab Mode is enabled (`_lab_tls_trust_args`, same double-gate as every other `.lab`
carve-out) — never for a production target. `doc/DECISIONS.md#D-ENG-B31-1`.

**Deeper gap found while proving it for real (closes `doc/OPEN_QUESTIONS.md#81`):** a single
end-of-navigation cookie snapshot can never satisfy BEH-06's "stable within session (>=2
timestamps)" test. Fixed: `run_browser_session` now takes a second, later real snapshot (short
real wait, never a second navigation). Separately, `evid.value_observations.event_ref` (in the
schema since B2, never wired) is now actually set by `bundle.py` and resolved to a real
`event_id` by `evidence_ingest.py` — without it `classify_event_strength` could never see an
identifier attached to its REQUEST event, capping `evidence_level` at 1 forever.

**Result — real separate-process harness (4 OS processes, real Groq E1 + MAT-03), evidence
refs below:**
```
test_scenario_a_first_party_only_never_reaches_direct             PASSED
test_scenario_b_documented_third_party_reaches_direct              PASSED  (direct_contradiction, direct)
test_scenario_b_negative_control_blocked_cookie_never_reaches_direct PASSED (blocked cookie -> never Direct)
4 passed in 113.27s
```
Scenario B real evidence: `identifier_findings=[('PERSISTENT_USER_ID', ['two_session'], {})]` x4,
`gate_facts=[('direct_contradiction','CONTRADICTS','exact',2,2,'documented',True,True,2,False,'B'), ...]`.
Negative control: `value_observations=[]`, `identifier_findings=[]` (cookie never stored at all).

## Part B — limitation codes (owner-approved)

`limitation-codes.schema.json` bumped 1.1→1.3 (`NORMALIZED_VERSION` 1.2→1.3), two codes added
verbatim from `doc/OPEN_QUESTIONS.md#4`, regenerated via `packages/schemas/codegen/generate.py`
(`--check` clean). New migration `0015_seed_taxonomy_b31.py` re-runs `seed_all` (idempotent).
`tibyan.domain.limitations.ManifestFacts.vantage_verified`/`LimitationInputs.
consent_state_not_tested` wired in `tibyan.worker.stages._manifest_facts_for_audit`/
`_consent_state_not_tested_for_audit`, called from both the forward and reverse gate.
`doc/DECISIONS.md#D-OWNER-11`, `doc/OPEN_QUESTIONS.md#4` closed.

**Real report evidence** (scenario B's own live audit, `core.verdicts.limitations`):
both `consent_state_not_tested` and `vantage_unverified` present, `taxonomy_version='1.3'`,
asserted directly in `test_scenario_b_documented_third_party_reaches_direct`.

## Part C — lazy LLM provider construction

`build_provider_chain` now skips a configured provider with no key set instead of raising
immediately (the real bug: `AI_PROVIDER_FALLBACK_1/_2` default to deepseek/grok; a deployment
with only Groq crashed every E1/MAT-03 call). Raises one bilingual (AR/EN) error only when zero
providers are usable. `doc/DECISIONS.md#D-ENG-B31-2`.

Isolated test (`test_adapters_llm_config.py`, 13 tests incl. `test_build_provider_chain_works_
with_only_groq_api_key_set`): PASS. Full-stack acceptance (`test_groq_only_env_completes_a_full_
live_audit`, 4 fresh real OS processes with GEMINI/DEEPSEEK/XAI keys and FALLBACK overrides
stripped, only `GROQ_API_KEY`+defaults): real `direct_contradiction` reached — PASS. The current
tunnel from the prior deploy task was not re-verified (not required; covered by the real
process-level acceptance above per the task's own operational note).

## Full suite

```
PYTHONUTF8=1 uv run pytest -q -m "not live_llm"
```
```
4104 passed, 10 deselected, 1 warning, 13 errors in 277.38s
```
vs the 4101-passed baseline: **+3 net new passing tests** (the new `test_adapters_llm_config.py`
cases), same 13 pre-existing Windows tmp-dir errors, zero new failures, zero regressions.
`ruff check .` / `uv run mypy` (bare, no path args — the project's real CI invocation): both
clean. `python packages/schemas/codegen/generate.py --check`: clean. `lint-imports`: 7/7
contracts kept. `tools/check_banned_phrases.py` on every new/changed file: clean (2 real
substring false-positives in new comments reworded; several more are pre-existing text in files
this session also touched for unrelated lines — left as-is). `gitleaks` (Docker image, piped
`git diff` of every changed file, not the whole tree): "no leaks found".

Live-LLM scenario suite (`-m live_llm`, `TIBYAN_RUN_LIVE_LLM=1`), run 3 times total after the
event_ref fix: 2 full runs of all 4 tests both 4/4 PASS; one isolated single-test rerun of
scenario B alone hit a real, disclosed, pre-existing Groq E1 non-determinism (the model
classified the identical Arabic claim as `polarity='affirmative'` instead of `'negative'` once,
so no predicate was assigned and the forward gate correctly skipped it) — the identifier/
evidence path (`PERSISTENT_USER_ID`, `evidence_level=2`) was byte-identical and correct in ALL
4 attempts; only the upstream LLM extraction call varied. Not a B31 regression; not fixed here
(out of scope, and retrying until a desired answer would be exactly the "manufactured passing
result" this project forbids).

## Disclosed, not built
Manifest schema itself was not extended to declare `--ignore-certificate-errors` as a structured
scan-profile field — it is already fully reproducible from two already-manifested facts (target
host, Lab Mode env flag), both deterministic and never applied outside `*.lab`; adding a field
for a test-only, non-production flag was judged disproportionate (no gold-plating). Scanner's
`_build_lab_resolver` gained an optional `TIBYAN_LAB_HOST_PORT_MAP` env var (test-harness-only,
backward compatible) to let one lab run route different `.lab` hosts to different real local
servers — needed for the HTTPS tracker fixture.

# B32 report — xAI adoption + Part 0 safety (Parts A–D not started this session)

## Part X — xAI (Grok), DONE

Live-verified against the real paid `XAI_API_KEY`:

- `GET /v1/models` → exactly `grok-4.3`, `grok-4.5`, `grok-imagine-image`.
  The old hardcoded default `grok-4.7` does not exist on this account.
- `grok-4.5` set as `GrokProvider.DEFAULT_MODEL` (and `.env`/`.env.example`'s
  `GROK_MODEL_DEFAULT`). Verified with a real Arabic JSON extraction call
  over `/v1/responses` — same response shape the adapter already parsed, no
  parsing change needed.
- Found and fixed a real bug: xAI answers an invalid key with **HTTP 400**
  wording, not 401/403 — `classify_status` (`base.py`) fell through to a
  generic `LLMResponseError`. Added `_AUTH_KEYWORDS` body-wording check
  (same pattern as the existing `_QUOTA_KEYWORDS`).
- New `test_b32_xai_live_e1_acceptance.py`, run twice against the real API:
  7/8 scenarios succeed each run (correct ground-truth quote), but
  **`s3_continues_after_reject` reliably times out at 20s on both runs**
  (`httpx.ReadTimeout`). Per-call latency 6.8–18.2s (reasoning model) vs
  Groq's 1.2–12.8s on the same 8 scenarios.
- **Decision (`D-ENG-B32-1`): Groq stays `AI_PROVIDER_PRIMARY`.** xAI is
  slower and unstable at the default timeout, so it does not meet the
  ticket's own "equal or better and stable" bar. xAI remains a configured
  fallback (`AI_PROVIDER_FALLBACK_3=grok`).

Full numbers: `doc/VERIFIED_FACTS.md` (Part X section), `doc/DECISIONS.md#D-ENG-B32-1`.

## Part 0 — safety carry-over tests, DONE

New `test_b32_part0_safety.py` (5 tests, all green):

- lab-only `--ignore-certificate-errors` absent for a live (non-`.lab`)
  target, present only with `TIBYAN_LAB_MODE_ENABLED` set.
- every real Chromium `launch()` call sets `chromium_sandbox=True`; no
  literal `--no-sandbox` string anywhere in `browser_session.py`.
- `deploy/oci/package.sh` now also aborts (no tarball written) if a
  secret-NAMED file (e.g. `tools.txt.txt`) is tracked, independent of its
  existing key-shape scan — verified against a real scratch git repo.
- installed Playwright stays within `>=1.49.0,<1.50.0` (already pinned in
  `apps/scanner`/`apps/renderer`'s `pyproject.toml`; this adds the
  regression guard). `uv sync` itself could not run this session — other
  sessions on this shared machine hold `.venv` files open, causing a
  Windows access-denied error unrelated to this change; the installed venv
  already satisfies the pin.

## Parts A, B, C, D — NOT done this session

This is the bulk of B32 and genuinely multi-session work: a real live
submission UI end-to-end, an Arabic report page wired to real audit data,
a working PDF pipeline reaching `completed`, and a full Playwright proof
against a real multi-process stack (API + worker + agent-api + scanner +
Postgres) for both lab scenarios, with screenshots.

Quick survey (not a full audit) found real prior scaffolding already in
the repo that the next session should build on rather than restart:

- `apps/web/src/pages/SubmitPage.tsx` already posts real
  `POST /api/v1/audits` for both `mode: "live"` and `mode: "lab"`, with a
  required authorization checkbox and `ProblemBanner`-based Arabic error
  display (`strings.ts`/i18n).
- `apps/web/src/pages/ResultPage.tsx`, `StatusPage.tsx`,
  `AuditsListPage.tsx` exist.
- `apps/web/src/pages/DemoPage.tsx` exists and was NOT audited this
  session for whether it is still static/mock-driven — B32's own ticket
  asks for this page to be removed or honestly marked; still open.
- `render_pdf` already reaches a real, working minimum (`fpdf2`, per
  `doc/OPEN_QUESTIONS.md#36`, closed) — Part C's bar is higher (Arabic RTL
  shaping, embedded fonts, hash-chain summary, a download button wired to
  it on the report page) and was not re-verified this session.

Recommended next step: split Parts A/B/C into their own session(s) (UI +
report wiring is independent front-end/back-end work from PDF rendering),
then a final session for Part D's live Playwright proof once A–C are
confirmed working end-to-end — Part D needs all three finished first, so
it cannot run in parallel with them.

## Acceptance checklist against B32's own criteria

1. xAI measured numbers + decision recorded — **done**.
2. Part 0 tests green — **done**.
3. form → progress → report → PDF works for A and B with the real LLM
   chain — **not attempted this session**.
4. blocked cases show Arabic rejections — **not verified this session**
   (SubmitPage appears to already route Problem+json errors through
   Arabic strings, but no live end-to-end check was run).
5. audits reach `completed` — **previously achieved per
   `doc/OPEN_QUESTIONS.md#36`**, not re-verified this session.
6. screenshots saved — **not done**.
7. full suite vs baseline, ruff/mypy/lint-imports/gitleaks — **not run
   this session** (only the new/touched files were linted/typed; see
   commits).

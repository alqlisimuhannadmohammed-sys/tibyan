# REPORT-REWRITE — redesigning the audit report (screen + PDF) for plain readability

## What changed

**One shared builder, not two parallel implementations.**
`apps/api/tibyan/public_api/report_view.py::build_report_view` is now the
single source of the report's entire structured content — header,
"الخلاصة" summary, the six-verdict count table, ordered finding cards,
the grouped insufficient-evidence table, the one global "حدود هذا الفحص"
box, and the appendix. Both outputs are built from it:

- **PDF**: `apps/renderer/tibyan_renderer/render.py` was rewritten from a
  per-verdict dump into the new 9-section layout, fed by this builder via
  a small converter (`tibyan.worker.stages.build_report_render_view`).
- **Screen**: a new endpoint, `GET /audits/{id}/report-view`
  (`ReportViewOut`), returns the exact same structure as JSON.
  `apps/web/src/pages/ResultPage.tsx` fetches it directly and renders it —
  the page no longer recomputes its own outcome-state/grouping logic
  client-side (`computeExecutiveSummaryState` is gone).

This is the real reason the two outputs can no longer drift apart: there
is only one place the grouping/wording decisions are made.

## Defects from the review, and how each was addressed

1. **Repeated global-limits bullets, "no evidence" repeated 8 times.**
   `GLOBAL_LIMITATION_CODES` (a closed set: `server_side_unobservable`,
   `no_authenticated_state`, `consent_state_not_tested`,
   `vantage_unverified`, `vantage_datacenter`, `scope_pages_limited`,
   `scope_documents_limited`, `zero_window_capped`, `capture_truncated`,
   `synthetic_site`, `bot_wall`, `banner_not_found`, `reject_unavailable`,
   `automation_uncertain`, `single_run`) is promoted to the one global box;
   every other limitation code stays on its own finding card. The
   "no evidence" repetition is gone structurally: `insufficient_evidence`
   claims are never rendered as individual cards at all anymore (item 4
   below), and the real evidence-linking bug (item 5) fixes the rest.
2. **Raw internal codes in the body.** Codes now appear ONLY in the
   appendix, paired with their own `label_ar`. Proven by a real test
   (`test_no_raw_internal_codes_appear_in_the_plain_language_body`, DB) and
   a renderer test scanning every non-appendix PDF page for the literal
   code strings.
3. **No summary header.** Added: site domain + full URL, the analysed
   policy URL and whether it was supplied or discovered, the date/time in
   Arabic format in Asia/Riyadh (`format_arabic_datetime`, e.g. "٣٠ نوفمبر
   ٢٠٢٦، ١٠:٤٩ ص" — verified against the task's own worked example in
   `test_report_view_pure.py`), and a short audit id.
4. **English quotes, no Arabic help, cut mid-sentence.** Every quote now
   carries (a) a best-effort Arabic gloss (see item 6) and (b)
   `extend_to_full_sentence`, which widens a stored span to its real
   surrounding sentence by walking outward to the nearest `. ! ? \n` on
   each side — proven directly against the task's own named example
   ("your / domain administrator and resellers…") in
   `test_report_view_pure.py`, and visible fixed in the regenerated Google
   PDF (page 1, finding/table row 4).
5. **Verdict 8: `missing_disclosure`, no quote, no evidence.** Investigated
   directly against the real stored data for `c6ada136-95fd-4fbc-9510-a6e6f242b4ef`:
   this verdict has no `claim_id` by design (`decide_reverse`, the
   reverse-direction gate, fires on an OBSERVED ENTITY, not a policy
   quote — there is no quote to show, correctly). But it also showed ZERO
   linked evidence, which is **a real bug, not by design**: `decide_reverse`
   only fires when the entity is `documented`/`verified` confidence and was
   seen in >= 2 real sessions (`core.event_analysis` already had 4 real
   rows for this exact entity, `audit_entity_id=148`, `gstatic.com`) — yet
   **no code anywhere in this project ever wrote to `core.verdict_evidence`
   for a reverse-direction verdict** (confirmed by `grep`: zero writers for
   this table outside the one this phase adds). Fixed in
   `_compute_and_insert_reverse_gate` (`tibyan.worker.stages`): after
   inserting the verdict row, every real event tied to that
   `audit_entity_id` is now linked with `role='supporting'`.
   **The owner's existing `c6ada136` data was explicitly left untouched**
   (no direct SQL write) — instead, verified live: a fresh `google.com`
   audit submitted through the public URL after the fix produced the
   equivalent verdict WITH 4 real linked events, confirmed directly in
   PostgreSQL and visible in the regenerated PDF's finding card #1
   ("ماذا رصدنا: رُصد 4 حدثاً تقنياً مرتبطاً بهذا الحكم.").
6. **Demo-environment footer + internal engine name.** Both removed from
   real reports. The PDF footer is now only the legal disclaimer; a
   sample/demo label exists in the renderer (`is_demo_sample`) but is
   never set by `build_report_view` (always `False` for a real stored
   audit) — proven by a dedicated DB test and a renderer test. The
   internal engine name is gone from both the PDF's and the web page's
   methodology note (`apps/web/src/i18n/strings.ts`'s `methodologyNote`
   was carrying it too, not just the PDF — fixed in both places).
7. **SHA-256/template id/ISO timestamp in the main body.** Moved entirely
   to the appendix (last page); the header/body only ever show the
   Arabic-formatted date, never an ISO string (`"T"`/`"+00:00"` absence is
   a direct unit-test assertion).
8. **7 generic unverifiable findings shown as 7 separate items.** Grouped
   into one table (`view.insufficient`), deduplicated by exact quote text
   (a real near-duplicate in the Google audit — two verdicts quoting
   "We encrypt data in transit." twice — collapses to one row, proven in
   `test_insufficient_evidence_claims_are_grouped_not_one_card_each`), with
   one shared sentence explaining why this whole CLASS of claim (security/
   encryption promises) cannot be technically verified from an external
   browser.

## A real rendering bug found while verifying this

The new PDF layout draws a card's outline AFTER its text (the box's own
height is only known once the text inside it has already been written).
The first working version used a **solid fill** (`style="F"`) for that
outline — which, because fpdf2 draws shapes in call order, painted
directly over the already-written text instead of behind it. Caught by
visually rendering the Google PDF to PNG and looking at it (the summary
box and first finding card were blank). Fixed by switching to an
outline-only border (`style="D"`) — this can never cover existing content
regardless of draw order.

## Tests

23 new/rewritten tests:

- `apps/api/tests/test_report_view_pure.py` (7) — Arabic date format
  (matches the task's own worked example exactly), outcome-state
  selection (ported 1:1 from the web's prior logic, now the one source of
  truth), sentence extension, global-code-set sanity.
- `apps/api/tests/test_gloss.py` (6) — missing key, empty text, real
  network failure, malformed response, successful reply, in-process
  caching — all failure paths proven to return `None`, never raise.
- `apps/api/tests/db/test_report_view_db.py` (6, real PostgreSQL) — global
  codes appear once and never per-finding; a finding-specific code stays
  on its own card; insufficient-evidence grouping/deduplication; no raw
  codes in the plain-language body; `is_demo_sample` is always `False`;
  header's policy-source sentence and Arabic date are real and non-ISO.
- `apps/renderer/tests/test_render.py` (10, rewritten for the new
  `RReportView` shape) — real PDF stream, no demo label by default, the
  sample label only when explicitly marked, the legal disclaimer always
  present, zero findings doesn't crash, same content given same input,
  no banned I6/I12 words, raw codes never on a non-appendix page, the
  Arabic font is really embedded and its text is recoverable.
- `apps/web/src/pages/ResultPage.test.tsx` (7, rewritten) + 1 fixed
  `DemoPage.test.tsx` heading string.

**tsc / eslint**: clean (also fixed a real pre-existing lint-config gap:
`.local-run/`/`.playwright-browsers/` weren't excluded, so a stray
downloaded JS file and the bundled Chromium's own assets were being
linted — now excluded).

**Full web vitest**: 134 passed, 1 failed (`real-backend.e2e.test.tsx`,
the same pre-existing flake named in the prior two sessions' reports,
confirmed unrelated again).

**Full backend pytest** (`uv run pytest -q`, after every change above):

```
3 failed, 4168 passed, 11 skipped, 1 warning, 13 errors in 514.06s
```

All 3 failures + 13 errors are the same previously-documented
pre-existing/environmental set (2 `test_graph_and_bundle_export.py`
port-race flakes, `test_b32_part0_safety.py`'s unrelated `package.sh`
secret-scan test, 13 × the Windows shared-temp-dir `PermissionError`) —
none caused by this phase's changes.

## Live regeneration — before/after

| Audit | Before (old template `b32b-arabic-v1`) | After (`report-rewrite-v2`) |
|---|---|---|
| `google.com` (`c6ada136`, the owner's real review) | 4 pages; same 5-6 limitation bullets repeated under all 8 verdicts; "no evidence" ×8; raw codes inline; no header/summary; verdict 8 unexplained | *(left untouched — see D-ENG-B38-2; the fix is proven on a fresh audit instead, below)* |
| `google.com` (fresh, same target + policy URL, post-fix) | — | **2 pages.** Header with site/policy/date/id. One الخلاصة box. 1 `missing_disclosure` finding card showing **4 real linked events** (the fix, confirmed in `core.verdict_evidence`). 4 `insufficient_evidence` claims grouped into 1 table (a real duplicate quote merged). Global limits shown once, on their own page, with the appendix. Zero raw codes outside the appendix. No "Demo environment", no internal engine name. |
| `wikipedia.org` (`02c2e09c`) | 2 pages (already rewritten once this session) | 2 pages; real gloss rendered live on finding #2 ("نحن لا نبيع أو نؤجر معلوماتك الشخصية…") — proves the gloss feature works end-to-end, not just in mocked tests |
| `moh.gov.sa` (`4bb01c27`) | 6 pages | 3 pages; 5 `missing_disclosure` findings, all pre-dating the evidence-linking fix (this audit ran before D-ENG-B38-1 was written) — correctly still show "لم يُرصد سلوك مرتبط" (honest, not a new bug: old data, left untouched per the owner's explicit instruction) |

Evidence saved under `doc/phases/REPORT-REWRITE-evidence/`: the 3
regenerated PDFs + PNG renders of every page, visually reviewed directly
(this is how the box-fill bug above was actually caught).

## A real, current external limit (not a defect)

Groq's own account-level **daily token quota** (200,000 TPD) was at
199,737/200,000 used by the time gloss calls ran for the fresh Google/moh
audits (from this session's own extensive live testing today) — confirmed
directly (`HTTP 429 rate_limit_exceeded`, quoted in full during
verification). Gloss calls after that point correctly degrade to `None`
(plain quote only, exactly as designed) rather than blocking anything.
The wikipedia.org regeneration above shows a gloss that succeeded before
the quota was fully exhausted, proving the feature itself works; the
quota will reset on Groq's own daily cycle, not something this session can
hasten.

## Known gaps, honestly

- The gloss cache is in-process only (`functools.lru_cache`, cleared on
  every restart) — a persistent cache would need a new `core.*` table/
  migration, explicitly out of this phase's scope (flagged in
  `D-ENG-B38-4`).
- `c6ada136`'s and `4bb01c27`'s own pre-fix reverse verdicts stay without
  linked evidence forever (historical data, not reprocessed) — by the
  owner's own explicit instruction, not an oversight.
- `scope_documents_limited`'s own taxonomy label (`"اقتصر الفحص على
  الوثائق: [القائمة]"`) still shows a literal `[القائمة]` placeholder —
  this is the project's own existing closed-vocabulary term text
  (`packages/schemas/.../limitation-codes.schema.json`), not something
  this phase introduced; left as-is (changing a taxonomy term's own text
  is out of this phase's scope).
- The pre-existing `real-backend.e2e.test.tsx` flake (web) was not
  investigated — confirmed unrelated to this session's changes only.

# B32b report — real Arabic PDF, `completed` state, real browser+PDF proof

## STEP 0 — what existed vs missing

`render_pdf` (`tibyan_renderer.render.render_report_pdf`, B12b) was a
minimal, deliberately English/machine-code-only `fpdf2` renderer with no
Arabic shaping, no fonts, no quotes/evidence — just verdict/ceiling codes.
It already ran in the real DAG (`STAGE_DEPS["render_pdf"] = {"build_report"}`,
`"finalize"` depends on it) and already let real audits reach `completed`
(not the open question #36 implied — that was closed before this ticket).
The PDF body was never stored anywhere (`storage_key` was a `memory://`
placeholder) and there was no download endpoint or button at all.

## Part 2 — real Arabic PDF

New renderer: verdict label_ar, verbatim quote, evidence refs, limitations
(incl. `consent_state_not_tested`/`vantage_unverified`), methodology note,
manifest/hash-chain summary, unconditional demo-environment note. Font:
Noto Naskh Arabic (SIL OFL 1.1, downloaded with explicit user permission),
instanced to a static TTF (embeds reliably; the published variable font
does not). Shaping: fpdf2's real HarfBuzz integration — not the
reshape+bidi hack, which was tried first and rejected because it reverses
the PDF's text stream into visual order. Disclosed, verified limitation:
fpdf2's own RTL layout still writes content in visual order for a shaped
run, and its ToUnicode CMap occasionally drops a word's last glyph —
the rendered page is correct (proven by rendering to PNG); only bare
text extraction is affected. No network/I/O beyond the bundled font.

## Part 3 — wiring

`run_render_pdf` now gathers real verdict/claim/evidence/limitation rows
and calls the real renderer. **Real bug found and fixed**: the data-
gathering step was outside the stage's own try/except; an exception
there (reproduced live under this session's load — real traceback
captured) skipped `on_stage_complete` entirely, leaving `render_pdf`
permanently pending and the audit stuck with no terminal status — not an
infinite loop, but observationally identical to a hang. Fixed by moving
the whole real attempt inside one try/except. New `GET /audits/{id}
/report.pdf` (404 until `render_pdf` succeeds) + `DownloadReportPdfButton`
on the report page. `core.reports.sha256` (format='pdf') is a hash of the
underlying verdict DATA, not the PDF bytes (hashing the bytes would be
circular: the manifest embeds this same hash as visible text) — the
endpoint regenerates a PDF on demand from the same stored rows, showing
the exact same stored hash as text (not byte-identical bytes — fpdf2's own
object ordering isn't byte-stable, verified directly).

## Part 4 — real proof

`playwright_live_proof_b32b.py` (real separate-process stack, same as
B32a) drove scenarios A and B through the real UI to a real `completed`
report, downloaded the real PDF via `GET /report.pdf`, and verified: font
embedded (`/FontFile2`), extracted text contains the stored `sha256_hex`,
`%PDF-` magic present. Rendered page 1 to PNG (`pymupdf`). Ran
successfully on the first try:

- Scenario A → `insufficient_evidence` (matches ground truth)
- Scenario B → `direct_contradiction` + `missing_disclosure` (matches
  ground truth)

10 evidence files in `doc/phases/B32b-evidence/`: both scenarios' form/
progress/report screenshots, both real `.pdf` files, both rendered first
pages, the blocked-case Arabic rejection. (Screenshots predate the
one-line unconditional-demo-footer fix below; that fix is verified by a
new unit test instead of a re-run.)

## Part 5 — tests & regression

New/changed tests: 7 renderer unit tests (stream validity, zero verdicts,
banned-phrase rejection at input and in extracted text, font embedding +
word recovery, demo note unconditional for both `live`/`lab`), 2
render-failure tests (degrades promptly, never raises), 1 integration
assertion in `test_public_api_e2e.py` (download endpoint, hash match).

Full suite: **4122 passed, 0 failed, 13 errors (pre-existing Windows
tmp-dir `PermissionError`, unchanged), 11 skipped** — up from the
4116-passed baseline. `ruff`/`mypy`/`lint-imports` (7/7 contracts) clean.
Web: 60/61 pass; the one failure (`real-backend.e2e.test.tsx`) is a
pre-existing, unrelated harness flake — reproduced directly: its
background drain thread dies on an uncaught `ConnectionResetError` inside
`tibyan_scanner.protocol.client.claim_job`'s HTTP polling (nothing this
ticket touched), under this session's heavy concurrent machine load.
`deploy/scan_secrets.py .` found only gitignored files and the existing
redaction-test fixture.

## Dependencies added

`uharfbuzz` (apps/renderer, real runtime dependency: fpdf2's own
`set_text_shaping` needs it installed explicitly, it is not one of
fpdf2's hard dependencies). `pypdf`, `pymupdf` (root dev group,
test/proof-only — PDF text/font-embedding verification and page
rasterization, never shipped to production).

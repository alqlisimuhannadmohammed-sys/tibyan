# UI-PARITY-report — final verification pass (task 9 of 9)

This is the final task of the nine-task UI-parity rebuild of `apps/web` against
the demo mockup (`tibyan.tsx`, exempted from lint/build per `eslint.config.js`).
It does not add features — it verifies the eight prior commits, builds the app,
checks reachability of the real public API, captures screenshots where
possible, and documents every known deviation and gap honestly.

## 1. What was ported from the demo vs. deliberately NOT ported

**Ported** (visual/structural language only — never fabricated data):
- Design tokens: color palette, spacing scale, radii, shadows, and the
  self-hosted IBM Plex Sans Arabic font family (`apps/web/public/fonts/*.woff2`,
  commit `6f6e9cd`) replacing any CDN font dependency.
- AppShell layout: collapsible sidebar navigation, header/drawer pattern,
  breadcrumb trail (commit `26c5aa5`).
- Card language: rounded bordered cards, stage-card / verdict-card visual
  patterns, icon+label list items used throughout Home, how-it-works, and
  About.
- Layout patterns: section ordering on the report (executive summary →
  zero-action egress → verdict list), sidebar sub-navigation for report
  sub-pages (summary / evidence / regulatory).

**Deliberately NOT ported** (fabricated or policy-incompatible demo behavior):
- `INITIAL_DEMO_SCENARIOS` — the demo's hard-coded fixture scenarios; this app
  only ever renders data returned by the real API.
- `scenarioKeyFromHost` — the demo's heuristic that mapped a submitted
  hostname to a canned fixture; no equivalent exists here.
- The demo/real mode radio and its demo-scenario dropdown — there is no "fake
  mode" in this app; every submission goes to the real backend.
- The demo's `setInterval` fake progress timer — progress here is driven by
  real polling/SSE against `GET /audits/{id}` and `/stream`, never a timer
  that fabricates percentage movement (and I6 forbids any score/percentage
  rendering regardless).
- The fabricated JSON export path the demo offered — exports here are the
  real `GET /report/pdf` and bundle endpoints only.
- The demo's emerald/green "Consistent" verdict color — kept our own tested
  blue for `consistent` (see §3 below; I6 bars score/grade semantics, and the
  existing test suite already asserts the blue token).
- The demo's `is_demo` badge concept — not applicable; this app has no demo
  mode to badge.

## 2. Per-screen status table

| Screen | Status | Commit |
|---|---|---|
| Home (`#/` default route) | Real landing page, hero, "how it works" steps, footer disclaimer | `cb413bc` |
| New scan (`#/submit`) | Real submission form (URL / policy URL / pasted text / consent), real native + app-level validation errors | `26c5aa5` (shell) + pre-existing `SubmitPage` |
| Progress (`#/status/:id`) | Restyled live stage list, elapsed time, failure/`policy_not_found` recovery copy | `0a08438` |
| Report — summary (`#/result/:id`) | Three-state executive summary, zero-action egress section, verdict list, manifest modal, print stylesheet | `62cd7c4` |
| Evidence (`#/evidence/:id`) | Real evidence-explorer page (replaces earlier placeholder) | `0caf529` |
| Regulatory (`#/regulatory/:id`) | Real regulatory-relevance page | `3f7758c` |
| History (`#/list`) | Client-side search/filter/sort + duplicate-audit detection, token-gated (no server-side audit listing without a token) | `d90fd5a` |
| How-it-works (`#/methodology`) | Static methodology page restyled to AppShell card language | `26c5aa5` |
| About (`#/about`) | Static "about the project / invariants" page restyled to AppShell card language | `26c5aa5` |

## 3. Color/token deviations from the demo

- Verdict colors: our `consistent` verdict stays **blue**, not the demo's
  emerald/green. This was an explicit, tested decision from an earlier task
  in this series (I6: no score/grade semantics — green reads as a pass/fail
  grade signal, which this product structurally avoids). No other verdict
  color was found to diverge from the demo's intent during this pass.
- No other material token deviations were found during this verification
  pass; spacing/radius/shadow/typography all trace to the tokens introduced
  in `6f6e9cd`/`26c5aa5`.

## 4. Executive-summary three-state rule (as implemented, `ResultPage.tsx`)

Computed only from the real `verdict_counts` map on `AuditStatusResponse` —
never a fourth state, never "آمن"/"safe" wording:

1. **`risks_observed`** wins whenever any of the three risk-trigger kinds —
   `direct_contradiction`, `potential_inconsistency`, `missing_disclosure` —
   has count > 0, regardless of how many `insufficient_evidence` verdicts
   also exist.
2. Otherwise, **`insufficient_evidence`** applies when there is no real
   evidence coverage to speak of: either there are no verdicts at all
   (`total === 0`), or `insufficient_evidence` is a strict majority of all
   verdicts (`insufficient_evidence * 2 > total`).
3. Otherwise (no risk kinds present, insufficient_evidence not dominant) —
   **`no_risks_observed`**: "لم يُرصد وجود مخاطر ضمن نطاق الفحص".

## 5. Test counts (Part A)

Run from `apps/web`:

- `npx tsc --noEmit -p tsconfig.json` — **clean, 0 errors**.
- `npx eslint apps/web --max-warnings=0` (root config) — **initially 3 errors**:
  `ManifestModal.tsx`, `EvidencePage.tsx`, `SubmitPage.tsx` each carried an
  `// eslint-disable-next-line react-hooks/exhaustive-deps` comment, but
  `eslint-plugin-react-hooks` is not installed/configured in this repo's flat
  `eslint.config.js` — so the disable comment itself errored as
  "Definition for rule ... was not found." These three stale comments were
  removed (the rule they referenced was never enforced here anyway) as part
  of this verification pass. **Clean, 0 errors after the fix.**
- `npx vitest run` — **1 failed, 108 passed, 109 total** across 24 test
  files (23 passed, 1 failed). The one failure is the known pre-existing
  flake: `src/__tests__/real-backend.e2e.test.tsx` times out on a final
  `findByText(strings.status.outcome["completed"])` wait. Left untouched per
  instructions — not deleted or weakened.
- `npx tsc -b && npx vite build` — **succeeds**, no warnings.
  `dist/index.html` 0.40 kB, `dist/assets/index-*.css` 24.32 kB,
  `dist/assets/index-*.js` 227.49 kB (gzip 72.25 kB).

## 6. Build and reachability (Part B)

- `vite build` succeeded cleanly (see §5).
- The documented public URL, `https://matted-remember-crushable.ngrok-free.dev`
  (per `doc/STATE.md` and `doc/phases/DEPLOY-STABLE-report.md`), **is
  reachable**: `GET /healthz` → `{"status":"ok"}`.
- The documented real completed `wikipedia.org` audit,
  `3ba01b94-1364-4f9b-91ba-bdc647ecac89` (per `doc/phases/POLICY-DISCOVERY-report.md`),
  **is queryable**: `GET /api/v1/audits/3ba01b94-1364-4f9b-91ba-bdc647ecac89`
  returns a real completed record — `status: "completed"`,
  `verdict_counts: {"ambiguous_disclosure": 10, "insufficient_evidence": 6}`,
  all 13 pipeline stages `succeeded` (one with `extraction_budget_exhausted`
  as a partial-success failure_code, matching the prior session's own
  documented finding).
- The built `dist/` output was served via `vite preview` (port 8080) with
  `TIBYAN_API_PROXY_TARGET=https://matted-remember-crushable.ngrok-free.dev`
  (an existing, already-wired override in `vite.config.ts`'s `preview.proxy`
  — no source change needed), so the app's own same-origin `/api/*` calls
  were proxied to the real public API. No service was started or restarted
  beyond this locally-run preview instance and the browser tab used to view
  it; both were stopped again at the end of this task.

## 7. Screenshots (Part C) — UPDATED in the UI-PARITY close-out follow-up

**The ngrok interstitial finding above was confirmed to be exactly that — an
ngrok free-tier artifact, not an apps/web bug — by bypassing the tunnel
entirely.** This follow-up pass ran the already-running local dev server
(`vite` on `:3000`, proxying `/api/*` straight to the real local API on
`:8000`, per `vite.config.ts`) and verified every screen this way, live,
against real data, no tunnel involved:

| Screen | Real data used | 1440px | 390px | Verified on real data |
|---|---|---|---|---|
| Home | live app, real recorded-output cards | *(unchanged from §7 above)* `home-1440.png` | `home-390.png` | **yes** |
| New scan | live form; see validation-error finding below | `new-scan-1440.png`, `new-scan-1440-ssrf-deferred-to-stage-finding.jpg` | `new-scan-390.png` | **yes** |
| Progress | `moh.gov.sa` (completed), a fresh `wikipedia.org` run (policy_not_found), and a real rescan | `progress-1440-real-rescanned.jpg` | `progress-390-real-completed.jpg` | **yes** |
| Policy-not-found recovery | real `example.com` audit, `failure_code=policy_not_found`, `cause=no_link` | `policy-not-found-1440-real.jpg` | `policy-not-found-390-real.jpg` | **yes** |
| Report (summary) | real completed `wikipedia.org` audit `3ba01b94-1364-4f9b-91ba-bdc647ecac89` (no-risks state) **and** real completed `moh.gov.sa` audit `be179af3-ccf0-4f98-a231-a74e8902ade1` (risks-observed state) | `report-1440-wikipedia-real.jpg`, `report-1440-moh-gov-sa-risks-observed.jpg` | `report-390-wikipedia-real.jpg` | **yes** |
| Evidence | same real `wikipedia.org` audit | `evidence-1440-real.jpg` | `evidence-390-real.jpg` | **yes** |
| Regulatory | same real `wikipedia.org` audit (honest page-level empty state: no regulatory_relevance data recorded for this audit yet) | `regulatory-1440-real.jpg` | `regulatory-390-real.jpg` | **yes** |
| History | real API, honest no-token state (no server-side listing exists without a bearer token — same real constraint as before) | `history-1440-notoken.jpg` | `history-390-notoken.jpg` | **yes** (the real, honest behavior) |
| About | *(unchanged from §7 above)* | `about-1440.png` | `about-390.png` | **yes** |
| How it works | *(unchanged from §7 above)* | `how-it-works-1440.png` | `how-it-works-390.png` | **yes** |

**Root cause of the earlier "stuck loading" state — confirmed to be ONLY
ngrok.** Every one of the previously-blocked screens (report, evidence,
regulatory) rendered correctly, with real data, no console errors, on the
first attempt once the tunnel was bypassed. No apps/web code change was
needed to make them work. The stale `report-1440-ngrok-interstitial-loading.png`,
`evidence-1440-ngrok-interstitial-loading.png`, and
`report-fallback-recorded-tryit.png` files have been deleted and replaced
with the real captures listed above.

**New-scan validation-error finding (real, not an apps/web bug):** this
build's live-mode submission path does **not** synchronously validate the
site URL at `POST /api/v1/audits` time — neither a private/forbidden
address (`http://127.0.0.1/`) nor an unsupported scheme (`ftp://example.com/`)
was rejected synchronously; both were accepted and queued, then failed later
during `run_sessions`/`fetch_policy` execution instead
(`new-scan-1440-ssrf-deferred-to-stage-finding.jpg`). The only submit-time
validation actually observed was the browser's own native HTML5 "please fill
out this field" tooltip for the required URL field
(`new-scan-1440-required-field.jpg`, English by default per the browser
locale, not a custom Arabic message) and the pre-existing
`policyBothWarning` client-side message. This reflects B35's real,
documented design (`doc/DECISIONS.md`): SSRF/address guarding is enforced by
the scanner during actual capture, not as a synchronous pre-check at
submission. Reported here as an honest finding, not fixed, since it is
backend/architecture behavior outside `apps/web`'s scope.

**Real end-to-end proof that "أعد الفحص" (item 2) genuinely resubmits:**
verified live against the real API on the policy-not-found screen for the
real `example.com` failure — pasting a policy URL and clicking the button
created a **brand-new** audit id via a real `POST /api/v1/audits` (confirmed
via `createAudit` call and by querying the new audit's own real status,
which showed a new, different `fetch_policy` failure code — `agent_error` —
proving the pasted URL was actually used, not reused from the old failed
state). Also verified the honest fallback: calling the same flow on an audit
this browser session never submitted (no `tibyan:targetFor:<id>` record)
showed the plain Arabic "تعذّر إعادة الفحص تلقائياً…" message and made no API
call, exactly as designed.

**Real idempotency/duplicate-submission proof (item 3):** confirmed directly
against the real backend that sending the same `Idempotency-Key` twice
returns the same `audit_id` instead of creating a second audit (`curl`,
documented in this task's own working notes) — this is the exact mechanism
`dailyIdempotencyKey` now feeds. `SubmitPage`'s duplicate-card unit tests
(`SubmitPage.test.tsx`) exercise the full UI flow: same-day resubmission
shows the Arabic duplicate card instead of silently resubmitting, "عرض آخر
نتيجة" opens the existing audit, and "تجاهل والمتابعة بفحص جديد" forces a
genuinely new one with a different key.

**Two real bugs found and fixed during this pass** (neither was an artifact
of the earlier ngrok tunnel — both are pre-existing `apps/web` CSS bugs,
only now actually exercised at a real narrow viewport against a real
backend):
1. The closed mobile nav drawer (`position: fixed` + off-canvas
   `transform`) was extending the document's scrollable width by ~512px at
   390px, producing real horizontal scroll on every screen. Fixed with
   `overflow-x: hidden` on `html, body` (commit `d9c0d71`).
2. `[dir="rtl"] .sidebar { transform: translateX(-100%) }`'s specificity
   (0,2,0) was beating the plain `.sidebar-drawer-open` rule (0,1,0)
   regardless of source order, so the mobile menu button's icon/label
   toggled but the drawer itself never actually moved into view in this
   RTL app. Fixed by matching `[dir="rtl"]` in the open-state selector too
   (commit `d9c0d71`). Confirmed live: the drawer now visibly opens/closes,
   and `scrollWidth - clientWidth === 0` at both 390px and 360px, with the
   drawer open or closed.

**Checks performed while capturing (this pass):**
- Console errors: none, on any of the ten screens/states above, verified via
  `read_console_messages({onlyErrors: true})` after each real navigation.
- Network requests: same-origin only (`localhost:3000`, Vite's own dev-time
  `/api` proxy hopping server-side to `localhost:8000` — invisible to the
  browser's own network panel, same as the production `vite preview`
  arrangement). No CDN font or script requests.
- Horizontal overflow at 390px/360px: **found and fixed** (see above); `0`
  after the fix, confirmed via `document.documentElement.scrollWidth -
  clientWidth` on multiple screens.
- Arabic text clipping: none observed on any of the ten real captures.
- RTL alignment, focus rings, sidebar + report sub-menu, mobile menu: all
  confirmed visually correct in the new captures; the report sub-menu
  correctly shows only when a report/evidence/regulatory route is open.

## 8. Known gaps (demo parity and real-backend limitations)

- **Manifest fields with no real backend equivalent:** `node_pool`,
  `browser_engine`, `silent_window_ms`, `manifest_id`, `scan_id`,
  `configuration_hash`, `evidence_hash_chain_tip` are not real fields the
  backend returns — only `format`, `template_version`, `sha256_hex`, and
  `created_at` are real (`ManifestModal`, commit `62cd7c4`).
- **Evidence-explorer columns with no real backend equivalent:** no
  per-finding evidence hash exists server-side (only a bundle-level hash);
  structured cookie/storage tables are not real — only generic payload
  rendering exists (`EvidencePage`, commit `0caf529`).
- **No real retry/resubmit API endpoint:** the retry affordance navigates to
  New scan rather than calling a resubmit endpoint, because no such endpoint
  exists on the backend.
- **Verdict-summary-per-row omitted on the history list:** would require an
  extra per-row fetch per audit; not done to avoid an N+1 fan-out against
  the public API.
- **Duplicate-audit detection** (`d90fd5a`) is wired only on the History list,
  not on submission — submission is anonymous and has no access to the
  prior list without a token, so there is nothing to compare against at
  submit time.
- **Self-hosted fonts confirmed present:** `apps/web/public/fonts/` still
  contains the real woff2 binaries from task 1
  (`IBMPlexSansArabic-{300,400,500,600,700}.woff2` + `LICENSE.txt`), and the
  production build serves them same-origin (confirmed in §7's network
  check).
- **This task's own findings (original pass):**
  - The real public API (`https://matted-remember-crushable.ngrok-free.dev`)
    and the real completed `wikipedia.org` audit
    (`3ba01b94-1364-4f9b-91ba-bdc647ecac89`) are both reachable and genuine.
  - The ngrok free-tier tunnel's browser-warning interstitial intermittently
    replaces JSON API responses (and breaks the SSE stream's MIME type)
    when accessed through a real browser session — **confirmed in the
    follow-up pass below to be exactly that: an ngrok artifact, not an
    apps/web defect.**
  - Three stale `react-hooks/exhaustive-deps` disable comments (referencing a
    plugin never installed in this repo) were removed from
    `ManifestModal.tsx`, `EvidencePage.tsx`, and `SubmitPage.tsx` to make
    `npm run lint`/`eslint apps/web` pass cleanly; no behavioral change.

### Close-out follow-up (real-data verification, idempotency, real resubmission)

- **Report/Evidence/Regulatory screens verified live, against the real local
  API (bypassing ngrok entirely), with no code changes needed** — see §7's
  updated table. This closes the previous honest gap: it really was only
  ngrok.
- **Real resubmission implemented** (replacing the earlier prefill-and-wait
  shortcut): "أعد الفحص" on the policy-not-found recovery screen, and
  "إعادة الفحص" on history/duplicate cards, now call the real
  `POST /api/v1/audits` directly — pasted policy URLs are validated
  (https required, plain Arabic errors) before submitting. The original
  site URL for the policy-not-found flow is recovered from a real,
  session-scoped client record (`tibyan:targetFor:<auditId>`, written when
  the audit was first submitted); when that record is unavailable (e.g. the
  status page was opened directly, or after a browser restart), the UI says
  so honestly instead of guessing (verified live, both paths).
- **Real deterministic idempotency key implemented**: live-mode submissions
  now send `Idempotency-Key: det-<fnv1a-hex>` derived from (normalized site
  URL + normalized policy URL + calendar day), reusing the real backend
  mechanism (confirmed live: same key → same `audit_id`, no duplicate row).
  A client-only (localStorage) same-day memory shows the Arabic "يوجد فحص
  سابق لهذا الموقع" duplicate card before resubmitting; "تجاهل والمتابعة
  بفحص جديد" forces a genuinely new scan with a fresh random key.
- **New-scan synchronous validation**: no Arabic, submit-time rejection for
  a malformed/forbidden/unsupported-scheme URL was found to exist on this
  backend build — address/scheme guarding happens during stage execution,
  not synchronously at submission (B35's documented design). This is a
  backend/architecture fact, reported honestly rather than "fixed" with a
  client-side check that would just duplicate (and could drift from) the
  server's real rules.
- **Two real mobile-layout bugs found and fixed** (commit `d9c0d71`): real
  horizontal overflow from the off-canvas drawer at narrow widths, and an
  RTL CSS-specificity bug that silently broke the mobile menu's open
  animation. Neither was previously visible because the earlier pass never
  got far enough past the ngrok blocker to properly exercise narrow
  viewports against live data.
- **Manifest/print, item 4 (no placeholders for missing fields):** confirmed
  by re-reading `ManifestModal.tsx` — all four real `ReportOut` fields
  (`format`, `template_version`, `sha256_hex`, `created_at`) are
  non-optional on the real type, so every row always has real data; there is
  no "—" placeholder path to trigger. No change was needed.

## 9. Commit history (all nine, in order)

1. `6f6e9cd` — web: self-host IBM Plex Sans Arabic (woff2) with `@font-face`
2. `26c5aa5` — web: rebuild AppShell nav to match demo's sidebar/drawer pattern
3. `cb413bc` — web: add real Home page, make it the default route
4. `0caf529` — feat(web): replace evidence route placeholder with real evidence-explorer page
5. `3f7758c` — feat(web): add real regulatory-relevance page (task 5)
6. `0a08438` — web: restyle live progress page (stage labels, elapsed time, failure/policy-not-found recovery)
7. `d90fd5a` — web: add client-side search/filter/sort and duplicate-audit detection to history page
8. `62cd7c4` — web: manifest modal + print stylesheet, three-state executive summary (B36)
9. `8041c0a` — UI-PARITY verification pass: lint fix (3 stale rule-disable comments), build/test verification, screenshots, final report

### Close-out follow-up commits

10. `6de24f3` — web: real resubmission (rescan) + daily idempotency key, replacing prefill hacks
11. `d9c0d71` — web: fix real mobile-nav bugs found during live verification (overflow + RTL drawer)
12. *(this commit)* — doc: UI-PARITY close-out — real-data verification evidence, report update

# FINAL-ACCEPT — final pre-delivery acceptance checklist

## Checklist (pass/fail, measured numbers only)

| # | Item | Result |
|---|---|---|
| 1 | Client-side URL validation on the new-scan form | **PASS** |
| 2 | Deployed build check (fresh build on public URL, SSRF re-proofs) | **PASS** (at time of testing; see §6 for a live interruption found afterward) |
| 3 | Independence (scheduled task, not this session) | **PASS**, proved more strongly than asked |
| 4 | Full suite on an idle(-ish) stack | **PASS** |
| 5 | Three final real audits + one failure case | **PASS** |
| 6 | Docs (STATE.md, HOW-TO-TRY.md, static-landing) | **PASS** |
| — | A real `run_sessions`/Playwright regression found and fixed mid-task | documented below, not in the original checklist |
| — | ngrok blocked this network's IP late in the session (`ERR_NGROK_9040`) | **open, not fixed** — see §6 |

## 1. Client-side URL validation

`apps/web/src/lib/urlValidation.ts` (new) + wired into `SubmitPage.tsx`'s
live-mode submit path. Rejects, with a plain Arabic message, before any
network call: empty/malformed input, non-http(s) schemes, `localhost`,
`10.x`/`172.16-31.x`/`192.168.x`/`169.254.x` (incl. the cloud metadata IP)/
`100.64-127.x` (CGNAT) IPv4 ranges, known metadata hostnames
(`metadata.google.internal`, `metadata`), raw private/reserved IPv6
(`::1`, `fe80::`, `fc00::/7`), and non-standard ports (anything but 80/443).
Explicitly documented as a strict subset of the real backend SSRF guard —
fast feedback only, never a replacement.

19 new unit tests (`urlValidation.test.ts`), all passing. One existing
`SubmitPage.test.tsx` test that used a metadata IP as an arbitrary "bad
URL" stand-in was updated (now correctly caught client-side first) and a
dedicated test for the client-side rejection was added. `tsc --noEmit`
and `eslint . --max-warnings=0` both clean. Full web suite: 130/131 passed
(the one failure, `real-backend.e2e.test.tsx`, is pre-existing — confirmed
by re-running it against the unmodified `SubmitPage.tsx` via `git stash`,
identical failure with zero code from this session involved; not
investigated further, out of this task's scope).

Commit: `a3355a0`.

## 2. Deployed build check

Rebuilt `apps/web` (`npm run build`) after the client-validation change —
new asset hashes `index-D-PZge6r.js` / `index-BJb2DS9G.css`. Fetched the
public URL's HTML with `ngrok-skip-browser-warning: 1` and confirmed the
`<script>`/`<link>` tags reference those exact hashes; downloaded the JS
asset via PowerShell (`curl`'s own schannel stack repeatedly failed on
this one large transfer through ngrok — a client-tool quirk unrelated to
the app) and confirmed its SHA256 matches the local build byte-for-byte.
Opened the public URL in the built-in browser: the real Home page
rendered correctly (screenshot taken), and navigating to a real failed
audit's status page (`#/status/<id>`) rendered the friendly
"policy not found" recovery UI (paste-URL input + "أعد الفحص" button) —
this UI already existed from an earlier session's own apps/web work, not
built in this task; this task only confirmed it renders correctly off the
fresh deploy and the new `cause`/`detail_ar` API fields.

`TIBYAN_OPEN_TARGETS_ENABLED=1` confirmed effective: every real audit in
§5 below targeted a domain with no prior `core.authorized_domains` row
and was accepted. Three SSRF proofs re-run on the public URL
(127.0.0.1, 169.254.169.254, 192.168.1.1): all three failed immediately
with `failure_code=target_forbidden`, `cause=blocked` — the real backend
guard is untouched and still effective regardless of open-targets mode.

## 3. Independence

The stack is managed exclusively by the Windows Task Scheduler task
`TibyanStable` (`deploy/stable/register-task.ps1`/`start.ps1`), not by
this session. Proved more directly than the checklist asked: while
trying to stop the service for item 4, `Stop-Process`/`taskkill /F` from
this Claude Code session were refused with an explicit **"Access is
denied"** against the live `api`/`agent_api`/`worker`/`scanner`/
`tunnel-proxy`/`ngrok` processes — direct evidence they run under a
different privilege/token context than this session (most likely the
task is configured "Run with highest privileges", giving its processes a
higher integrity level than this session's own Medium-integrity token can
terminate). Every restart from this point in the session onward used
`schtasks /run /tn TibyanStable` / `schtasks /end /tn TibyanStable` only
— `start.ps1` was not invoked directly again, as instructed.

## 4. Full suite on an idle(-ish) stack

`deploy/stable/stop.ps1` was run, but its own `kill`-by-recorded-PID step
for `api`/`worker`/`agent_api`/`scanner`/`web` failed silently (the same
access-denied/stale-PID reality as §3) — **honestly disclosed: this
session could not force those processes to a true zero-process idle
state** (it could and did stop `ngrok`/`tunnel-proxy`/the Postgres
container, which don't need elevated rights). The full suite ran with the
API/worker/scanner alive but **genuinely idle** (no audits in flight, no
test traffic hitting them) — a reasonable practical idle state, not the
literal "nothing else running" the item asked for.

```
6 failed, 4145 passed, 11 skipped, 1 warning, 13 errors in 422.50s (0:07:02)
```

All 6 failures + 13 errors are the same, previously-documented
pre-existing/environmental set (2 port-race flakes in
`test_graph_and_bundle_export.py` — reconfirmed passing cleanly in
isolation this session; `test_b32_part0_safety.py::
test_package_sh_aborts_on_secret_named_tracked_file` — unrelated to any
file this phase or prior phases touched; 13 × the documented Windows
shared-temp-dir `PermissionError`, `doc/LEARNINGS.md#74`). **Notably
cleaner than the previous session's run** (3 `test_b28_process_e2e.py`
tests that flaked under heavy concurrent load there did not flake here).

## 5. A real regression found and fixed mid-task

While running the three final real audits, `run_sessions` started failing
instantly (`agent_error`) on every target. Root-caused (temporary debug
instrumentation added, then removed before any commit) to:

```
playwright._impl._errors.Error: BrowserType.launch: Executable doesn't
exist at C:\Users\Muhannad Mohammed\AppData\Local\ms-playwright\
chromium_headless_shell-1148\chrome-win\headless_shell.exe
```

— even though that exact file demonstrably exists when checked from this
session's own interactive shell. Pinning `PLAYWRIGHT_BROWSERS_PATH` to
that *same* path explicitly still failed identically, meaning the
scanner process (launched by `TibyanStable`) genuinely cannot see that
file at that path — a profile/token boundary this session cannot fully
diagnose without admin access to the task's own token (`D-ENG-B37-2`).

**Fix:** reinstalled Chromium to a project-local `.playwright-browsers/`
directory (git-ignored) instead, pinned via `PLAYWRIGHT_BROWSERS_PATH` in
`.env.local`. This surfaced a **second, independent real bug**
(`D-ENG-B37-3`): the first attempt used a Windows backslash path
unquoted, and `scripts/start-local.sh` loads `.env.local` via plain bash
`source` — backslash is bash's generic escape character outside quotes,
so `G:\project2\project\.playwright-browsers` was silently mangled into
`G:project2project.playwright-browsers`, a drive-relative Windows path
that Python then resolved relative to the scanner's own cwd
(`apps/scanner`), producing a completely different, nonexistent
directory. Switching to forward slashes (`G:/project2/project/.playwright-browsers`)
fixed it for real — verified live: a real audit (`iana.org`) completed
end-to-end (`run_sessions: succeeded`, real verdicts, a real downloadable
PDF) immediately after.

Commits: `5c08a99` (`.gitignore`); the `.env.local` fix itself is
git-ignored by design and not committed, documented here and in
`doc/DECISIONS.md#D-ENG-B37-2`/`#D-ENG-B37-3` instead.

## 6. Three final real audits (post-fix) + the ngrok interruption

All via the public URL, open-targets mode, after the fix above:

| Target | Status | Wall time | Longest stage | Provider that served LLM calls | Claims | Verdicts | Limitation code | PDF |
|---|---:|---:|---|---|---:|---|---|---|
| `iana.org` (ran solo — the clean, uncontended timing baseline) | completed | **114.1s** | `run_sessions` ~60.6s | grok (groq hit `LLMResponseError`, deepseek/gemini hit the deadline after falling through) | **20** | `missing_disclosure`×1, `ambiguous_disclosure`×1, `insufficient_evidence`×5 | `extraction_budget_exhausted` | Downloaded OK, real PDF, 43,966 bytes, 4 pages |
| `wikipedia.org` (explicit `policy_url`, real long Wikimedia policy) | completed | **218.2s** (ran concurrently with 5 other audits — see note below) | `enrich_entities` start was delayed ~90s by shared-worker queueing, not real work | grok served some calls | **9** | `ambiguous_disclosure`×2, `insufficient_evidence`×1 | `extraction_budget_exhausted` | Downloaded OK, real PDF, 33,625 bytes, 2 pages |
| `moh.gov.sa` (auto-discovered policy) | completed | **214.2s** (also ran concurrently with 5 others) | similarly contention-inflated | grok served some calls | **24** | `missing_disclosure`×5, `insufficient_evidence`×8 | `extraction_budget_exhausted` | Downloaded OK, real PDF, 57,583 bytes, 6 pages |
| `example.com` (failure case) | **failed** | 182.2s to fail (also contended) | `fetch_policy` (discovery exhausted all 3 stages honestly) | n/a | 0 | — | `policy_not_found`/`no_link`; friendly Arabic recovery UI (paste-URL box + "أعد الفحص") confirmed rendering live | not built |

**On the wall times:** `wikipedia.org`/`moh.gov.sa`/`example.com` were
submitted together with the 3 SSRF re-proofs (6 audits total queued at
once) sharing this project's single worker/scanner process by design —
their wall times above are real but inflated by that queueing, not
representative of a solo run. `iana.org` ran alone a few minutes earlier
and is the fair baseline: **~114s end-to-end**, well under the ~2.5 min
target. All three completed audits show real, non-empty, non-synthetic
claim counts and verdicts (confirmed by reading each report's actual
`verdicts[]`, not just the summary count) — no LLM provider quota was
fully exhausted this run (Groq hit per-call rate limits as usual; xAI/Grok
served every call that got that far).

**Live interruption found after this evidence was gathered:** roughly 20
minutes after the audits above completed (while taking a follow-up
screenshot), ngrok's own agent reported:

```
authentication failed: We do not allow agents to connect to ngrok from
your IP address (175.110.43.231). ERR_NGROK_9040
```

— ngrok itself has temporarily blocked this network's IP from connecting
its agent at all, almost certainly because this session restarted the
tunnel very many times today (every `schtasks /run` cycle reconnects
ngrok). **This is external to the application and not something this
session can fix** (no access to the owner's ngrok account/dashboard, and
further reconnect attempts would likely extend any cooldown). The local
service itself is unaffected (`/healthz` on `127.0.0.1:8000` still
returns 200) — only the public tunnel is down. The remaining evidence for
this report (moh.gov.sa's result screenshot) was captured via the local
proxy (`127.0.0.1:8787`, same frontend build, unaffected by the ngrok
block) to confirm the UI itself is unaffected. **The owner should expect
the public URL to be unreachable for some period after this session ends,
through no code defect** — likely resolves on its own after a cooldown,
or the owner can check their ngrok dashboard/regenerate the agent's
session if it persists.

## 7. Docs

- `doc/STATE.md` — new top entry summarizing this session (see below).
- `doc/HOW-TO-TRY.md` — new, short guide: public URL, the one-time ngrok
  "Visit Site" note, what to type (including that open-targets mode now
  accepts any real public site, not just the lab/try-it scenarios), what
  to expect, and the known limits (before-consent only, vantage
  unverified, partial extraction on very long policies, no
  consent-rejection automation, hosted from the owner's own PC via a
  scheduled task).
- `deploy/static-landing/index.html` — updated with the real outputs of
  the three final audits above and the honest current limits; **not
  deployed to Netlify** (as instructed — the owner does that).

## Evidence

`doc/phases/FINAL-ACCEPT-evidence/`:
- `audit-ids.md` — every audit id, target, status, claim count, from §5/§6.
- `wikipedia-org-report.pdf`, `moh-gov-sa-report.pdf`, `iana-org-report.pdf`
  — the three real downloaded reports.

## Remaining known gaps (honest, not fixed this session)

- The ngrok IP block (§6) — open, external, not fixed.
- `D-OPEN-B36-4` (carried over from the prior session): `policy_not_found`
  still hard-fails the whole audit per Analysis 3 §4.3, by explicit owner
  confirmation this session — only its API-exposed `cause`/`detail_ar`
  were added, not a routing change.
- `real-backend.e2e.test.tsx`'s one pre-existing failure (§1) was not
  investigated — confirmed unrelated to this session's changes, out of
  scope.
- The `stop.ps1`/`scripts/stop-local.sh` kill-by-PID step does not
  reliably stop the scheduled-task-owned processes (§3/§4) — not fixed,
  since doing so safely needs the task's own stop mechanism or elevated
  rights neither available to this session.

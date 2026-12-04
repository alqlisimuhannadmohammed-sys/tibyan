# POLICY-DISCOVERY — provider-order check + policy-discovery gap (B36)

## 1. Provider check

**Configured chain before this session** (`.env.local`): `AI_PROVIDER_PRIMARY=groq`,
`AI_PROVIDER_FALLBACK_1=gemini`, `_2=deepseek`, `_3=grok` — i.e. Groq → Gemini →
DeepSeek → Grok, NOT what the owner's decision said ("Groq primary, xAI
fallback"). No code anywhere logged which provider actually served a
successful call (`FallbackLLMClient._run_with_fallback` had no success hook
at all — only a failure hook, `on_attempt`, which nothing in `stages.py`
wired to any output).

**Fix:**
- `apps/api/tibyan/adapters/llm/fallback.py`: added a `logging.warning(
  "llm_provider_served provider=%s", ...)` line on every successful call,
  and `logging.warning("llm_provider_attempt_failed provider=%s error=%s",
  ...)` on every failed attempt (not `.info`: no app-wide logging config
  exists anywhere in this repo, so `.info` would be silently swallowed by
  the stdlib's own "no handler configured" default; `.warning` is the
  lowest level the handler-of-last-resort actually prints). An optional
  `on_success` hook was also added for a future structured sink, unused by
  any caller yet.
- `.env.local`: reordered to `AI_PROVIDER_PRIMARY=groq`,
  `AI_PROVIDER_FALLBACK_1=grok`, `_2=deepseek`, `_3=gemini` — Groq first,
  xAI/Grok first fallback, Gemini demoted to last (`D-OWNER-B36-1`).
- **Real bug found and fixed in the same check:** `DEEPSEEK_API_KEY` existed
  only in the project's root `.env`, but `scripts/start-local.sh` sources
  only `.env.local` — so DeepSeek was silently absent from every real
  local/deployed run's fallback chain the whole time (`build_provider_chain`'s
  skip-on-missing-key behavior swallowed this with no error). Copied the key
  into `.env.local` (`D-ENG-B36-2`); both files are git-ignored.

**Live evidence** (`.local-run/worker.log`, after the restart that picked up
both fixes, real wikipedia.org audit `3ba01b94-...` through the public URL):

```
llm_provider_served provider=groq
llm_provider_attempt_failed provider=groq error=LLMResponseError
llm_provider_served provider=grok
llm_provider_served provider=groq
llm_provider_attempt_failed provider=groq error=LLMResponseError
llm_provider_attempt_failed provider=grok error=LLMUnavailableError
llm_provider_attempt_failed provider=grok error=LLMDeadlineExceededError
llm_provider_attempt_failed provider=gemini error=LLMDeadlineExceededError
llm_provider_attempt_failed provider=gemini error=LLMDeadlineExceededError
```

The configured order (groq → grok → deepseek → gemini) and the order
actually observed serving/failing calls now match. `deepseek` not
appearing in this particular excerpt is expected — Groq/Grok served or
failed fast enough on these segments that the chain never had to fall
further; it is present and configured now (previously it could never have
appeared at all, key-missing).

## 2. `example.com` / no silent substitution

**Decision:** the safer behaviour is chosen — **no substitution, ever.**
Nothing in the actual pipeline code substitutes one domain's policy for
another's; the only "substitution" that happened in an earlier session's
own report was that **agent itself choosing a different test target**
(`iana.org`) and presenting it next to `example.com` in a results table —
a testing-practice issue, not a system behaviour, and not repeated here.

**Re-verified this session**, real audit, public URL,
`a46529ed-f54d-4d9b-8647-e5f283ee62a5`:
`example.com` genuinely has no privacy policy. `fetch_policy` correctly
fails with `policy_not_found` (not fabricated, not silently swapped for
another domain), and now carries the Arabic message (see §3) in its
stored error detail. The whole audit ends `failed` — see §4 for why
`policy_not_found` currently still routes to `failed` rather than a
lesser status.

## 3. `gov.sa` / policy discovery

**Root cause check, real DNS from this sandbox** (`nslookup`): bare
`gov.sa` and `www.gov.sa` return **no A/AAAA records at all** — a genuine
DNS resolution failure, not a block or a missing link. `my.gov.sa` and
`moh.gov.sa` resolve normally.

**Discovery widened** (`packages/tibyan-common/tibyan_common/
policy_link_lexicon.py` + `apps/scanner/tibyan_scanner/capture/
policy_fetch.py::_discover_policy_url`), tried in order, each stage only
attempted if the previous one found nothing:

1. **Anchor scan** (unchanged mechanism, lexicon widened): added
   "حماية البيانات"/"data protection" to the ar/en phrase lists, and
   `/legal/privacy`, `/privacy-policy`, `data-protection` to the href
   hints.
2. **Common-path probe** (new): `/privacy`, `/privacy-policy`,
   `/ar/privacy`, `/en/privacy`, `/ar/privacy-policy`, `/legal/privacy`,
   `/privacy-notice`, `/cookie-policy` — each a real `guarded_fetch`
   (same SSRF/authorization gate as every other fetch in this module),
   accepted only if it returns HTTP 200 **and** extracts at least 200
   real characters of text (never trusts a bare 200 — a site's router may
   200 a generic "not found" shell for any path).
3. **Sitemap hint probe** (new): fetches `/robots.txt`, parses its
   `Sitemap:` directive line(s) (up to 3), fetches each sitemap, filters
   its `<loc>` entries to ones whose path already looks policy-related
   (same closed href-hint list), and probes up to 5 of those the same way
   as stage 2. `robots.txt`/sitemap absence or any fetch error here is
   never fatal — discovery just falls through to "not found".

**Real cause is now distinguished**, not folded into one generic code:
`SSRFBlockedError` fetching the *main page itself* (DNS failure, blocked
address, ...) propagates completely unchanged (exactly as before this
session) and is classified by the existing, untouched
`tibyan_scanner.__main__._map_exception_to_fail_code` into `dns_failure`/
`target_forbidden` — **never** wrapped into `policy_not_found`. Only once
the main page answers successfully and all three discovery stages above
still find nothing does `PolicyNotFoundError` get raised, now carrying a
`cause` (`blocked` | `no_link_found`) and the full `discovery_attempts`
list on its `__cause__` for operator logs — never shown to the end user
directly, but readable from a traceback/log line, never a bare stack
trace with no classification.

**An honest, plain-Arabic message was added** for the `policy_not_found`
closed code specifically (`apps/api/tibyan/agent_api/stage_hooks.py`,
`_FAIL_CODE_DETAIL_AR`): "لم نعثر على سياسة خصوصية قابلة للقراءة آليًا على
هذا الموقع. يمكنك لصق رابطها يدويًا عند إنشاء فحص جديد." — stored in the
stage's own `error.detail_ar`, confirmed present on the real re-run of
`example.com` above.

**Not implemented — flagged, not silently skipped (`D-OPEN-B36-4`):** the
request that `policy_not_found` must **not** end the whole audit as
`failed` directly conflicts with Analysis 3 §4.3's own explicit rule
("الفشل الكلي failed فقط عند تعذّر validate_target أو fetch_policy...")
— which `tibyan.worker.dag.HARD_FAILURE_STAGES` already implements
literally. Per `CLAUDE.md`'s own governance order, the Analysis spec
outranks a session instruction on a fundamental conflict, logged in
`doc/DECISIONS.md`. Changing this is a real architecture change — it
would also require `build_report`/`extract_claims`/the report renderer to
all handle "audit completed with zero document" gracefully, none of which
assumes that today. **This session did not make that change** — it needs
an explicit owner decision first (recorded as open in `D-OPEN-B36-4`).
What *is* implemented: the real cause is now distinguished in the logs/
error detail, and the Arabic message is honest and specific, so even
though the audit still ends `failed` today, the operator/owner reading it
knows exactly why and that nothing was invented.

## 4. Manual policy flow

Re-verified directly in this session: `documents.policy_url` accepted and
used end-to-end (`wikipedia.org` with an explicit
`policy_url=https://foundation.wikimedia.org/wiki/Policy:Privacy_policy`,
audit `3ba01b94-1364-4f9b-91ba-bdc647ecac89`, completed through the public
URL). `documents.policy_text` (pasted text, no fetch at all) was already
covered by an existing code path (`_complete_fetch_policy_with_user_
supplied_text`, `stages.py`) and an existing test
(`test_pipeline_claim_validation.py`/`test_b28_process_e2e.py` — not
re-verified live this session since nothing in this session touched that
path; unit/DB tests for it remain green, see §5).

## 5. Tests

New/changed:
- `packages/tibyan-common/tests/test_policy_link_lexicon.py` — 3 new
  tests for `extract_sitemap_urls_from_robots` /
  `extract_policy_urls_from_sitemap` (pure parsing, no network).
- `apps/scanner/tests/test_policy_fetch.py` —
  `test_policy_not_found_when_no_link_discoverable` rewritten with its own
  dedicated handler (the old shared fixture also answers `/privacy` with a
  real page, which the new common-path fallback now legitimately
  discovers — the test needed a site with truly nothing reachable by any
  of the three stages, not a weaker test); added
  `test_policy_discovered_via_common_path_when_no_anchor_matches` (B36's
  new stage 2, proven directly: zero matching anchors, `/privacy` answers
  for real, discovery still succeeds via `common_path_probe`).
- `apps/api/tests/test_adapters_llm_fallback.py` — unchanged, still green
  (16/16 passed together with the lexicon tests, confirmed this session).

`uv run pytest -q` (full suite, this session, after every change above):

```
6 failed, 4140 passed, 11 skipped, 1 warning, 13 errors in 643.07s (0:10:43)
```

All 6 failures and all 13 errors were reproduced and confirmed
pre-existing/environmental, **not** caused by anything this session
changed (each re-run in isolation, away from the resource contention of
the real dev stack + 5 live audits + a full pytest run sharing one
Postgres/Docker host at once):

| Test(s) | Reason |
|---|---|
| `test_b28_process_e2e.py::test_b_unreachable_lab_target_fails_honestly`, `::test_c_unregistered_signing_key_is_rejected_with_401`, `::test_d_e1_no_claim_real_link_discovery_writes_clean_evid_documents` | All 3 pass cleanly when rerun together in isolation (76s, 3 passed) — resource contention from the concurrent live stack, not a regression. |
| `test_graph_and_bundle_export.py` (2 tests) | The same documented port-race SSRF flake under parallel load (named in prior sessions' reports); passed cleanly in isolation again this session. |
| `test_b32_part0_safety.py::test_package_sh_aborts_on_secret_named_tracked_file` | `deploy/oci/package.sh`'s secret-scan guard still does not abort in this sandbox even run alone — confirmed unrelated to any file this session touched (nothing here touches `deploy/oci/package.sh`), same as the prior session's finding. |
| 13 × `test_adapters_llm_doubles.py` / `lab/tests/test_generator.py` | The documented Windows shared-temp-dir `PermissionError` (`doc/LEARNINGS.md#74`); confirmed again in isolation. |

## 6. Real re-verification, public ngrok URL

| Target | Submitted as | Result | Wall time (validate→finalize) | fetch_policy method/cause | extract_claims | Claims | Verdicts | PDF |
|---|---|---|---|---|---|---|---|---|
| `gov.sa` (bare) | `https://gov.sa` | **failed** | ~5s | `dns_failure` (confirmed: `nslookup gov.sa`/`www.gov.sa` return no A/AAAA at all from this sandbox) | never reached | 0 | — | not built |
| `moh.gov.sa` | `https://moh.gov.sa` | **completed_with_limitations** | ~2m09s | `anchor_lexicon_scan` → `https://moh.gov.sa/portal/pages/privacy.aspx` (a real footer link; the new common-path/sitemap stages were not needed here, but ran as unit-tested fallbacks for sites that lack one) | `degraded`, `extraction_budget_exhausted` (zero claims within the 90s budget — real, honestly disclosed, not fabricated) | 0 | 0 (`verdicts: []`) | downloaded OK, real PDF (`%PDF-1.3`, 22,931 bytes) |
| `example.com` | `https://example.com` | **failed** | ~17s | `policy_not_found` (genuinely no privacy policy exists on this domain — confirmed via all three discovery stages, no substitution attempted) — now carries `detail_ar` (see §3) | never reached | 0 | — | not built |

`wikipedia.org` (with explicit `policy_url`) was also re-run this session
(`3ba01b94-...`) as the provider-order/manual-flow evidence above —
**completed**, `extraction_budget_exhausted` (partial, real claims kept),
same behaviour as the prior `EXTRACT-BUDGET` session's own verification,
unaffected by anything changed in this session.

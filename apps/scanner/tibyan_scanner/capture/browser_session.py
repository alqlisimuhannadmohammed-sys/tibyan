"""Real Chromium/CDP capture — Analysis/Detailed Analysis 3.txt §4.4.2:
"تُحمّل الصفحات ... تلتقط CDP (شبكة، كوكيز، تخزين) ... تحسب لكل قيمة: بصمة
HMAC + الطول + الإنتروبيا + الصنف الحرفي."

**Disclosed scope boundary of this slice (`doc/phases/B19-B20-report.md` has
the full B19/B20-foundation account; this module's own docstring states only
what code here actually does):** this is a real, working Chromium/CDP
capture path — it launches a real headless Chromium through Playwright,
drives it through the real I8 gate on every request via `egress_proxy.
EgressGuardProxy` (not a second SSRF/authorization implementation), opens a
real CDP session and subscribes to real `Network.*` events, and redacts
every cookie/storage value it reads back through the exact same
`tibyan_scanner.redaction.FpKeyScope` (I7) the rest of the package uses —
nothing here invents a parallel redaction or gating path. It also now
builds BEH-04's real initiator chain per request (`tibyan_scanner.capture.
initiator_chain`, from real `Network.requestWillBeSent` `initiator` data —
no invented field) and runs BEH-11's real bot-wall detection
(`tibyan_scanner.capture.bot_wall`) against the real main-navigation
response status and page content — both pure classifiers over data this
module already captures, never a second navigation or any stealth/
anti-detection technique. CON-08 (B27): a real, read-only structural
consent-UI snapshot (`tibyan_scanner.capture.consent_ui.
detect_consent_ui_snapshot` — button role/geometry + checkbox checked
state, never a click) is taken once, right after navigation settles,
alongside the cookie/storage/bot-wall reads already here. What it does
*not* do, left for later, dedicated sessions (`doc/DECISIONS.md#D-ENG-
B19-1`/`D-ENG-B20-1`/`D-ENG-B22-1`): consent-UI *automation* (E3 — real
clicking through a reject/settings flow, out of this catalog's scope
entirely — no page in this module is ever clicked, CON-08's snapshot
above included), screenshots, the `/agent/v1` upload
protocol wiring, the separate egress-guard *container* + mTLS + nftables
Analysis 3 §4.4.4/§4.4.5 describe for production (this proxy runs
in-process, which is sufficient to prove and test the gating architecture
but is not the full isolated-container design), and the `sa`-pool vantage
check (`tibyan_scanner.vantage`) is not invoked here either — that remains a
separate, already-real, already-tested concern a caller wires in before
accepting this module's output.
"""

from __future__ import annotations

import contextlib
import platform
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from tibyan_common.etld1 import etld1
from tibyan_common.lab_mode import is_lab_host, lab_mode_enabled
from tibyan_scanner.authorization import TargetAuthorization
from tibyan_scanner.capture.bot_wall import BotWallResult, BotWallSignals, classify_bot_wall
from tibyan_scanner.capture.consent_ui import ConsentUiDomSnapshot, detect_consent_ui_snapshot
from tibyan_scanner.capture.egress_proxy import EgressGuardProxy, ProxiedRequestEvent
from tibyan_scanner.capture.initiator_chain import (
    RawInitiator,
    build_initiator_chain,
    initiator_chain_to_jsonable,
)
from tibyan_scanner.redaction import FpKeyScope, RedactedValue
from tibyan_scanner.scan_profile import SA_VISITOR_V1, ScanProfile, build_headers
from tibyan_scanner.ssrf import LabResolver

# I19/ua_policy: strip only the headless marker, nothing else — no invented
# UA string, no stealth/anti-detection beyond what `scan_profile.ScanProfile.
# ua_policy` names.
_BASE_LAUNCH_ARGS: tuple[str, ...] = (
    "--disable-blink-features=AutomationControlled",
    # I8, real finding from building this module: Chromium silently bypasses
    # any configured `--proxy-server` for literal loopback targets
    # (127.0.0.1/localhost/[::1]) by default — a page requesting such a
    # target would reach it *without* ever passing through
    # `EgressGuardProxy`, a browser-only SSRF hole the static-fetch path
    # (`fetch_gate.guarded_fetch`) never had (nothing there bypasses
    # Python's own connect). `<-loopback>` removes that implicit bypass so
    # every request — including a page's own attempt to reach a literal
    # loopback address — is independently re-validated by this proxy like
    # anything else.
    "--proxy-bypass-list=<-loopback>",
)

# B32a-FIX: `channel="chromium"` (added by the DEPLOY-OCI fix below) must
# stay scoped to the exact platform it was written for — ARM64 — not
# applied unconditionally. Root-caused directly on this project's own
# Windows dev machine: `channel="chromium"` forces Playwright's
# `getExecutableName()` (`playwright/driver/package/lib/server/chromium/
# chromium.js`) to resolve the FULL `chrome.exe` build instead of the
# `chromium-headless-shell` executable `pw.chromium.launch(headless=True)`
# picks by default with no `channel` set. On this machine the full build
# cannot even start as a plain Windows process (verified directly,
# bypassing Playwright entirely: `& "...\chrome-win\chrome.exe" --version`
# fails with "the application has failed to start because its side-by-side
# configuration is incorrect" -- a real, local Visual C++ runtime/SxS
# problem with that one binary, unrelated to Playwright, sandboxing, or
# this project's own code) -- surfacing through Playwright only as the
# opaque `BrowserType.launch: spawn UNKNOWN`. `chromium-headless-shell`
# launches here without issue. The ARM64 rationale (`chromium-headless-
# shell`'s Linux arm64 build does not exist on Playwright's CDN for this
# pinned revision, verified in the original DEPLOY-OCI fix) only applies to
# that one architecture -- everywhere else (this Windows dev machine, and
# ordinary x86_64 Linux) should keep using Playwright's own default
# resolution, which correctly prefers the lighter, working
# `chromium-headless-shell` build for a headless launch.
def _chromium_channel_for_this_platform() -> str | None:
    return "chromium" if platform.machine().lower() in ("aarch64", "arm64") else None


def _lab_tls_trust_args(entrypoint_url: str, *, env: dict[str, str] | None) -> tuple[str, ...]:
    """B31 Part A / `doc/DECISIONS.md#D-ENG-B31-1`: a real `*.lab` capture
    target's TLS certificate is necessarily self-signed (there is no public
    CA that would ever issue one for a synthetic `.lab` name) — a real,
    properly-configured third-party tracking cookie needs `SameSite=None; Secure`
    (Chromium's own real requirement, measured directly, see the decision
    record), which needs a real HTTPS connection to even be reachable at
    all. `--ignore-certificate-errors` is the one Chromium switch that lets
    that real HTTPS handshake complete — added to Chromium's launch args
    ONLY when the entrypoint itself is a `*.lab` host AND Lab Mode is
    actually enabled (the exact same double-gate `tibyan_common.lab_mode.
    require_lab_target` already uses everywhere else in this codebase for
    the one declared `*.lab` carve-out) — never for a real production
    target, structurally: a non-`.lab` entrypoint always gets the plain
    `_BASE_LAUNCH_ARGS` only, so this never weakens certificate validation
    for any scan this project is capable of running outside `*.lab` today.
    """
    host = urlsplit(entrypoint_url).hostname or ""
    if is_lab_host(host) and lab_mode_enabled(env=env):
        return ("--ignore-certificate-errors",)
    return ()


DEFAULT_NAV_TIMEOUT_S = 15.0

# STABILIZE: `render_page_html` (the `fetch_policy` JS-render fallback)
# gets its own, more generous budget -- reproduced live this session:
# `DEFAULT_NAV_TIMEOUT_S`/`wait_until="load"` deterministically timed out
# twice in a row rendering a real google.com policy page
# (`https://www.google.com/intl/lt/policies/privacy/`), because "load"
# waits for EVERY network request (ads/analytics/fonts) to finish, which
# a real heavy policy page may never cleanly signal within 15s. A plain
# HTTP GET of the same real URLs from this same machine took 1-2s --
# ruling out DNS/egress -- so the fix is in the navigation strategy
# itself, not the network. `run_browser_session`'s own main behavioural-
# capture navigation is untouched (`DEFAULT_NAV_TIMEOUT_S`/`wait_until=
# "load"` stays as-is there) -- that path needs the page to actually
# settle to observe real tracking behaviour, a different concern from
# "get this page's rendered text, once".
POLICY_RENDER_NAV_TIMEOUT_S = 45.0
# Bounded "let it settle" wait AFTER "domcontentloaded" fires (not a
# second indefinite wait) -- gives client-side-rendered policy text a
# real chance to paint without ever blocking on trackers/analytics that
# may never finish loading at all.
POLICY_RENDER_SETTLE_TIMEOUT_S = 5.0
# How much of the page's own rendered text BEH-11's bot-wall classifier gets
# to look at — bounded so this module never holds an unbounded raw page
# body in memory for this purpose (the capture already discards full page
# bodies for everything else besides cookies/storage, see the module's own
# scope notes above).
_BOT_WALL_TEXT_SAMPLE_CHARS = 4000
# B33c/I14: the poll granularity for the real observation-window wait
# below (how often it re-checks for new network activity) — small enough
# that `min_observation_s`/`quiet_period_s`/`max_observation_s` are honored
# to within a fraction of a second, large enough not to busy-loop.
_OBSERVATION_POLL_MS = 250


@dataclass(frozen=True)
class CapturedCookie:
    """A single cookie as read back from the browser's own cookie jar,
    already redacted (I7) — no raw value field exists on this type.

    B31 Part A (`doc/DECISIONS.md#D-ENG-B31-1`): `t_ms` is the real elapsed
    milliseconds (monotonic clock, measured from navigation start) at which
    THIS particular snapshot was taken — real, never fabricated. `tibyan.
    domain.identifiers.classify_identifiers`'s own literal algorithm (E4
    §5.6(ب) step 3a) requires >= 2 *distinctly-timestamped* observations of
    the same slot within one session before it will call that slot "stable
    within the session" at all (a single end-of-navigation snapshot, this
    module's only capture point before B31, can never produce that
    evidence) — `run_browser_session` now takes a second, later real
    snapshot (see its own docstring) so a real cookie that is genuinely
    unchanged across both reads gets a genuine, non-fabricated second
    timestamp to prove it.
    """

    name: str
    domain: str
    redacted: RedactedValue
    t_ms: int = 0


@dataclass(frozen=True)
class CapturedStorageItem:
    key: str
    domain: str
    redacted: RedactedValue
    t_ms: int = 0


@dataclass(frozen=True)
class CookieObservation:
    """B31 Part A: one real CDP extra-info observation of a single cookie
    — "was it actually sent on a request, or set by a response" vs "did the
    real browser's own cookie policy (SameSite/Secure/third-party rules)
    block it" — as DISTINCT states, measured directly from
    `Network.requestWillBeSentExtraInfo.associatedCookies` (a cookie that
    *would* ride along on this request) and `Network.
    responseReceivedExtraInfo.blockedCookies` (a `Set-Cookie` the response
    tried to store). I7: no `value` field exists on this type at all — only
    `name`/`domain` (never the cookie's content) plus the closed
    `blockedReasons` CDP itself reports (`SameSiteUnspecifiedTreatedAsLax`,
    `SameSiteNoneInsecure`, …) are kept, which is what justifies the I18
    "observation, not judgement" framing: this never feeds
    `classify_event_strength`/the gate directly (that still reads only
    `cookies`/`context.cookies()`, unchanged) — it exists so the real
    difference between "never observed" and "observed, but the browser
    itself refused it" is not lost, for a human reading `doc/DECISIONS.md`'s
    measurement or a future caller who wants to surface it.
    """

    name: str
    domain: str
    state: str  # "sent" | "blocked" — closed, see _COOKIE_OBSERVATION_STATES
    blocked_reasons: tuple[str, ...] = ()


_COOKIE_OBSERVATION_STATES = frozenset({"sent", "blocked"})


@dataclass(frozen=True)
class CapturedRequestInitiator:
    """BEH-04: one real CDP-observed request's URL plus the real initiator
    chain `tibyan_scanner.capture.initiator_chain.build_initiator_chain`
    climbed for it — the literal `initiator_chain` shape destined for
    `evid.events.initiator_chain jsonb`. `url` here is the full request URL
    (not just `target_host`/`target_etld1`, which `ProxiedRequestEvent`
    already carries at the transport/proxy level) because the chain-climb
    itself keys on exact script URLs."""

    url: str
    target_etld1: str
    # Shape: tibyan_scanner.capture.initiator_chain.initiator_chain_to_jsonable
    chain: tuple[dict[str, object], ...]
    truncated_reason: str | None


@dataclass(frozen=True)
class BrowserCapturedSession:
    """The real-Chromium equivalent of `tibyan_scanner.capture.session.
    CapturedSession` — same "neutral observation, no entity/recipient
    judgement" shape (A1), now with real cookies/storage/CDP network event
    count instead of only HTTP status per sub-resource."""

    flow: str
    entrypoint_url: str
    final_title: str
    chromium_version: str
    requests: tuple[ProxiedRequestEvent, ...]
    cookies: tuple[CapturedCookie, ...]
    local_storage: tuple[CapturedStorageItem, ...]
    cdp_network_event_count: int
    request_initiators: tuple[CapturedRequestInitiator, ...] = ()
    # B33c/I14: the real elapsed ms this capture spent in its observation
    # window (min/quiet/max per `ScanProfile`), and whether it hit the
    # configured maximum without the page ever going network-quiet — see
    # `capture-bundle.schema.json`'s own `observation_window_ms`/
    # `observation_window_capped` session fields, which this is copied
    # into by `tibyan_scanner.capture.bundle.build_capture_bundle`.
    observation_window_ms: int = 0
    observation_window_capped: bool = False
    # B31 Part A: real CDP extra-info cookie observations (sent/set/blocked)
    # — diagnostic only, see `CookieObservation`'s own docstring. Empty when
    # navigation never produced any cookie-bearing request/response.
    cookie_observations: tuple[CookieObservation, ...] = ()
    # None only when navigation never produced a response at all.
    bot_wall: BotWallResult | None = None
    # CON-08 (B27): None when navigation failed, or when the real read-only
    # DOM pass found no element whose text matched the banner lexicon at
    # all (honest "no consent banner recognised here", never fabricated).
    consent_ui_snapshot: ConsentUiDomSnapshot | None = None


def run_browser_session(
    entrypoint_url: str,
    *,
    flow: str,
    authorization: TargetAuthorization,
    fp_key_scope: FpKeyScope,
    lab_resolver: LabResolver | None = None,
    env: dict[str, str] | None = None,
    profile: ScanProfile = SA_VISITOR_V1,
    nav_timeout_s: float | None = None,
) -> BrowserCapturedSession:
    """Launch a real headless Chromium, navigate it (through the real I8
    gate, for the entrypoint and every sub-resource the page itself
    requests) to `entrypoint_url`, and return a redacted (I7) capture of
    what it observed. Imported lazily (`playwright.sync_api`) so importing
    `tibyan_scanner.capture` never requires Chromium to be installed —
    only calling this function does.

    B33c/I14: `nav_timeout_s=None` (the default) uses `profile.
    nav_timeout_s` — an explicit value still overrides it (kept for
    callers/tests that want a different navigation timeout without a full
    profile). The real observation window after navigation (`profile.
    min_observation_s`/`quiet_period_s`/`max_observation_s`) is handled by
    `_observe_until_quiet` below.
    """
    from playwright.sync_api import sync_playwright  # local import, see docstring

    effective_nav_timeout_s = profile.nav_timeout_s if nav_timeout_s is None else nav_timeout_s
    proxy = EgressGuardProxy(authorization=authorization, lab_resolver=lab_resolver, env=env)
    proxy.start()
    network_event_count = 0
    launch_args = list(_BASE_LAUNCH_ARGS)
    launch_args.extend(_lab_tls_trust_args(entrypoint_url, env=env))
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                # DEPLOY-OCI fix, see sibling call in `fetch_via_browser`
                # below for the full rationale: `channel="chromium"`
                # (ARM64 `chromium-headless-shell` build does not exist for
                # this pinned revision; the regular build does) +
                # `chromium_sandbox=True` (Playwright's own default is
                # `False`, which silently adds real `--no-sandbox` even
                # though it is never in `_BASE_LAUNCH_ARGS`). B32a-FIX:
                # `channel` is now ARM64-only -- see
                # `_chromium_channel_for_this_platform`'s own docstring.
                channel=_chromium_channel_for_this_platform(),
                chromium_sandbox=True,
                proxy={"server": proxy.proxy_url},
                args=launch_args,
            )
            try:
                context = browser.new_context(
                    locale=profile.locale,
                    timezone_id=profile.timezone,
                    viewport={"width": profile.viewport.w, "height": profile.viewport.h},
                    extra_http_headers=dict(build_headers(profile)),
                )
                try:
                    page = context.new_page()
                    cdp = context.new_cdp_session(page)
                    cdp.send("Network.enable")

                    # BEH-04: real per-request initiator data, keyed by the
                    # request's own URL (first occurrence wins — a resource
                    # requested more than once keeps its first-observed
                    # initiator, which is the one that actually caused it to
                    # load the first time).
                    raw_initiators: dict[str, RawInitiator] = {}

                    def _on_request_will_be_sent(params: dict[str, Any]) -> None:
                        nonlocal network_event_count
                        network_event_count += 1
                        request_obj = params.get("request")
                        url = (
                            request_obj.get("url")
                            if isinstance(request_obj, dict)
                            else None
                        )
                        if not url or url in raw_initiators:
                            return
                        initiator_raw = params.get("initiator")
                        if not isinstance(initiator_raw, dict):
                            return
                        kind = initiator_raw.get("type", "other")
                        script_url: str | None = None
                        if kind == "script":
                            stack = initiator_raw.get("stack")
                            frames = stack.get("callFrames") if isinstance(stack, dict) else None
                            if frames:
                                script_url = frames[0].get("url") or None
                            if script_url is None:
                                # A "script" initiator with no resolvable
                                # frame URL (e.g. an opaque internal frame)
                                # carries no climbable data — recorded as
                                # "other" rather than inventing a URL.
                                kind = "other"
                        try:
                            raw_initiators[url] = RawInitiator(kind=kind, script_url=script_url)
                        except ValueError:
                            # An unrecognized CDP initiator `type` this
                            # Chromium version reports that
                            # `initiator_chain.INITIATOR_KINDS` does not yet
                            # list — recorded as "other" rather than failing
                            # the whole capture over one unexpected value.
                            raw_initiators[url] = RawInitiator(kind="other")

                    cdp.on("Network.requestWillBeSent", _on_request_will_be_sent)

                    # B31 Part A: real CDP extra-info cookie observations —
                    # measured directly (see `doc/DECISIONS.md#D-ENG-B31-1`)
                    # to be the one reliable way to see *why* a third-party
                    # cookie did or didn't ride along, distinct from
                    # `context.cookies()`'s end-of-session snapshot (which
                    # can only ever show what survived, never what was
                    # attempted-and-blocked). I7: only name/domain/closed
                    # reason codes are kept, never `cookie.value`.
                    cookie_observations: list[CookieObservation] = []

                    def _on_request_extra_info(params: dict[str, Any]) -> None:
                        for entry in params.get("associatedCookies") or []:
                            cookie = entry.get("cookie") or {}
                            name = cookie.get("name")
                            if not name:
                                continue
                            reasons = tuple(entry.get("blockedReasons") or ())
                            state = "blocked" if reasons else "sent"
                            cookie_observations.append(
                                CookieObservation(
                                    name=name,
                                    domain=cookie.get("domain", ""),
                                    state=state,
                                    blocked_reasons=reasons,
                                )
                            )

                    def _on_response_extra_info(params: dict[str, Any]) -> None:
                        for entry in params.get("blockedCookies") or []:
                            cookie = entry.get("cookie") or {}
                            name = cookie.get("name")
                            if not name:
                                continue
                            cookie_observations.append(
                                CookieObservation(
                                    name=name,
                                    domain=cookie.get("domain", ""),
                                    state="blocked",
                                    blocked_reasons=tuple(entry.get("blockedReasons") or ()),
                                )
                            )

                    cdp.on("Network.requestWillBeSentExtraInfo", _on_request_extra_info)
                    cdp.on("Network.responseReceivedExtraInfo", _on_response_extra_info)

                    nav_error: str | None = None
                    nav_response = None
                    nav_start = time.monotonic()
                    try:
                        nav_response = page.goto(
                            entrypoint_url,
                            wait_until="load",
                            timeout=effective_nav_timeout_s * 1000,
                        )
                    except Exception as exc:  # noqa: BLE001 - real Playwright nav failure
                        nav_error = str(exc)

                    final_title = page.title() if nav_error is None else ""
                    page_host = (
                        urlsplit(page.url).hostname
                        or urlsplit(entrypoint_url).hostname
                        or ""
                    )

                    def _read_cookies_and_storage() -> tuple[list[Any], list[Any]]:
                        cookies_now: list[Any] = list(context.cookies())
                        storage_now: list[Any] = []
                        if nav_error is None:
                            try:
                                storage_now = page.evaluate(
                                    "() => Object.entries(window.localStorage)"
                                )
                            except Exception:  # noqa: BLE001 - page may forbid storage access
                                storage_now = []
                        return cookies_now, storage_now

                    def _redact_snapshot(
                        raw_cookies: list[Any], raw_storage: list[Any], *, t_ms: int
                    ) -> tuple[tuple[CapturedCookie, ...], tuple[CapturedStorageItem, ...]]:
                        cookies_snap = tuple(
                            CapturedCookie(
                                name=c["name"],
                                domain=c["domain"],
                                redacted=fp_key_scope.redact_value(
                                    c["name"], c["value"].encode("utf-8")
                                ),
                                t_ms=t_ms,
                            )
                            for c in raw_cookies
                        )
                        storage_snap = tuple(
                            CapturedStorageItem(
                                key=key,
                                domain=page_host,
                                redacted=fp_key_scope.redact_value(key, value.encode("utf-8")),
                                t_ms=t_ms,
                            )
                            for key, value in raw_storage
                        )
                        return cookies_snap, storage_snap

                    # Snapshot 1: right after navigation settles (the only
                    # snapshot this module took before B31).
                    raw_cookies_1, raw_storage_1 = _read_cookies_and_storage()
                    t_ms_1 = int((time.monotonic() - nav_start) * 1000)
                    cookies_1, storage_1 = _redact_snapshot(
                        raw_cookies_1, raw_storage_1, t_ms=t_ms_1
                    )

                    page_text_sample = ""
                    if nav_error is None:
                        try:
                            page_text_sample = (page.content() or "")[
                                :_BOT_WALL_TEXT_SAMPLE_CHARS
                            ].lower()
                        except Exception:  # noqa: BLE001 - page may already be gone
                            page_text_sample = ""

                    # CON-08: real, read-only structural consent-UI read —
                    # taken here, while `page`/`context` are still open,
                    # same lifecycle point as the storage/bot-wall reads
                    # right above. Never attempted after a navigation
                    # failure (nothing meaningful to classify).
                    consent_ui_snapshot: ConsentUiDomSnapshot | None = None
                    if nav_error is None:
                        try:
                            consent_ui_snapshot = detect_consent_ui_snapshot(page)
                        except Exception:  # noqa: BLE001 - never fail capture over this
                            consent_ui_snapshot = None

                    # B33c/I14: the real `sa_visitor_v1` observation window
                    # — replaces the old fixed `_SECOND_SNAPSHOT_DELAY_MS`
                    # wait with a real nav/min/quiet/max timing (never a
                    # second navigation, never a fabricated timestamp): wait
                    # at least `min_observation_s`, then for `quiet_period_s`
                    # of real network silence (no new CDP
                    # `Network.requestWillBeSent` events), polling every
                    # `_OBSERVATION_POLL_MS` — capped overall at
                    # `max_observation_s` so a page that never goes idle
                    # (no quiet period ever observed) cannot hold the
                    # capture open indefinitely; `observation_window_capped`
                    # records exactly that case (the existing closed
                    # limitation code `zero_window_capped`, I17 — no new
                    # code invented).
                    observation_window_ms = 0
                    observation_window_capped = False
                    if nav_error is None:
                        obs_start = time.monotonic()
                        last_event_count = network_event_count
                        last_change = obs_start
                        while True:
                            elapsed = time.monotonic() - obs_start
                            if elapsed >= profile.max_observation_s:
                                observation_window_capped = True
                                break
                            quiet_for = time.monotonic() - last_change
                            if elapsed >= profile.min_observation_s and (
                                quiet_for >= profile.quiet_period_s
                            ):
                                break
                            with contextlib.suppress(Exception):  # page may close mid-wait
                                page.wait_for_timeout(_OBSERVATION_POLL_MS)
                            if network_event_count != last_event_count:
                                last_event_count = network_event_count
                                last_change = time.monotonic()
                        observation_window_ms = int((time.monotonic() - obs_start) * 1000)
                    raw_cookies_2, raw_storage_2 = _read_cookies_and_storage()
                    t_ms_2 = int((time.monotonic() - nav_start) * 1000)
                    cookies_2, storage_2 = _redact_snapshot(
                        raw_cookies_2, raw_storage_2, t_ms=t_ms_2
                    )

                    cookies = cookies_1 + cookies_2
                    local_storage = storage_1 + storage_2

                    # BEH-11: real bot-wall classification from the real
                    # navigation response status + real page content — no
                    # second request, no stealth/anti-detection.
                    bot_wall: BotWallResult | None = None
                    if nav_error is None:
                        http_status = nav_response.status if nav_response is not None else None
                        bot_wall = classify_bot_wall(
                            BotWallSignals(
                                http_status=http_status,
                                page_text_sample_lower=page_text_sample,
                                content_is_empty=not page_text_sample.strip(),
                            )
                        )

                    chromium_version = browser.version
                finally:
                    context.close()
            finally:
                browser.close()
    finally:
        proxy.stop()

    # BEH-04: climb every captured request's initiator to the first
    # first-party script or the parser, now that every request this session
    # observed (and hence every URL `loaded_by` can resolve) is known.
    first_party_etld1 = etld1(urlsplit(entrypoint_url).hostname or "")

    def _etld1_of_url(url: str) -> str:
        return etld1(urlsplit(url).hostname or "")

    def _build_captured_initiator(url: str, initiator: RawInitiator) -> CapturedRequestInitiator:
        chain_result = build_initiator_chain(
            initiator,
            loaded_by=raw_initiators,
            first_party_etld1=first_party_etld1,
            etld1_of_url=_etld1_of_url,
        )
        return CapturedRequestInitiator(
            url=url,
            target_etld1=_etld1_of_url(url),
            chain=tuple(initiator_chain_to_jsonable(chain_result)),
            truncated_reason=chain_result.truncated_reason,
        )

    request_initiators = tuple(
        _build_captured_initiator(url, initiator) for url, initiator in raw_initiators.items()
    )

    requests = proxy.events
    if nav_error is not None and not any(
        r.target_etld1 == etld1(urlsplit(entrypoint_url).hostname or "") and not r.allowed
        for r in requests
    ):
        # A navigation failure that was NOT one of our own recorded I8
        # blocks is a real, disclosed limitation of this capture call (bad
        # target, DNS failure inside Chromium itself, timeout, …) — surfaced
        # on the session rather than silently swallowed.
        requests = requests + (
            ProxiedRequestEvent(
                target_host=urlsplit(entrypoint_url).hostname or entrypoint_url,
                target_etld1=etld1(urlsplit(entrypoint_url).hostname or ""),
                method="NAVIGATE",
                allowed=False,
                blocked_reason=f"navigation_error:{nav_error}",
            ),
        )

    return BrowserCapturedSession(
        flow=flow,
        entrypoint_url=entrypoint_url,
        final_title=final_title,
        chromium_version=chromium_version,
        requests=requests,
        cookies=cookies,
        local_storage=local_storage,
        cdp_network_event_count=network_event_count,
        request_initiators=request_initiators,
        bot_wall=bot_wall,
        consent_ui_snapshot=consent_ui_snapshot,
        cookie_observations=tuple(cookie_observations),
        observation_window_ms=observation_window_ms,
        observation_window_capped=observation_window_capped,
    )


@dataclass(frozen=True)
class RenderedPage:
    html: str
    final_url: str
    http_status: int | None


def render_page_html(
    url: str,
    *,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None = None,
    env: dict[str, str] | None = None,
    nav_timeout_s: float = POLICY_RENDER_NAV_TIMEOUT_S,
    settle_timeout_s: float = POLICY_RENDER_SETTLE_TIMEOUT_S,
    max_attempts: int = 2,
) -> RenderedPage:
    """B29 Part A1: a minimal, real headless-Chromium fetch for a single
    policy page that may need JS execution to render its real text — the
    "اجلبه بمتصفح Chromium خلف الحارس نفسه (صفحات JS)" fallback `capture.
    policy_fetch` reaches for only when a plain `fetch_gate.guarded_fetch`
    response looks like an empty JS-rendered shell
    (`tibyan_common.html_to_text.looks_js_rendered`).

    Deliberately much narrower than `run_browser_session`: no cookie/
    storage/initiator-chain/bot-wall capture (those are E2 behavioural
    concerns; this is E1 document acquisition only) — one navigation,
    through the exact same `EgressGuardProxy` I8 gate, returning the fully
    rendered `page.content()` HTML for `tibyan_common.html_to_text` to turn
    into `text_original`.

    STABILIZE fix (real, reproduced `nav_timeout` on a live google.com
    policy page — see `POLICY_RENDER_NAV_TIMEOUT_S`'s own docstring):
    navigates with `wait_until="domcontentloaded"` (fires once the DOM
    itself is parsed, not once every tracker/ad/analytics request has
    finished) instead of `"load"`, then gives the page a bounded, best-
    effort "settle" window (`page.wait_for_load_state("networkidle",
    timeout=...)`, swallowed on timeout — client-side-rendered text gets
    a real chance to paint without this ever blocking indefinitely on
    requests that may never finish at all). On a real `TimeoutError`, the
    current context is closed and ONE retry is attempted with a brand
    new context/page (never reusing a context that may be in a bad state
    after a failed navigation) — the browser process itself is reused
    across attempts, only the context is fresh. The real exception from
    the LAST attempt propagates unchanged if every attempt fails — never
    silently swallowed, never a fabricated success.
    """
    from playwright.sync_api import sync_playwright  # local import, see run_browser_session

    proxy = EgressGuardProxy(authorization=authorization, lab_resolver=lab_resolver, env=env)
    proxy.start()
    launch_args = list(_BASE_LAUNCH_ARGS)
    launch_args.extend(_lab_tls_trust_args(url, env=env))
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                # DEPLOY-OCI: explicit, verified choices, not Playwright's
                # silent defaults. (1) `channel="chromium"` selects the
                # regular Chromium build (Chromium's own "new" headless
                # mode) instead of Playwright's separate
                # `chromium-headless-shell` build, which
                # `pw.chromium.launch(headless=True)` picks by default with
                # no `channel` set — verified empirically (real running
                # process, this exact call, before this fix) AND against
                # Playwright's own CDN: for this project's pinned Chromium
                # revision (1148, Playwright >=1.49,<1.50), the
                # `chromium-headless-shell` Linux **arm64** build does not
                # exist on Playwright's download host (HTTP 400,
                # "Response is not in success state"), while the regular
                # `chromium-linux-arm64.zip` for the same revision is a
                # real 200 OK download — so the untouched default would
                # have failed to even install on an Oracle A1 (ARM64) host.
                # (2) `chromium_sandbox=True`: Playwright's own default for
                # this parameter is `False` (CLAUDE.md/this Dockerfile ban
                # `--no-sandbox`, but never setting this parameter left
                # Playwright adding `--no-sandbox` to the real launched
                # process anyway, confirmed by inspecting the actual child
                # process command line with this exact call, same args,
                # before this fix). Both are deploy/launch-configuration
                # only — no gate, predicate, or domain logic touched.
                # B32a-FIX: `channel` is now ARM64-only -- see
                # `_chromium_channel_for_this_platform`'s own docstring
                # (unconditional `channel="chromium"` broke every real
                # capture on this project's own Windows dev machine).
                channel=_chromium_channel_for_this_platform(),
                chromium_sandbox=True,
                proxy={"server": proxy.proxy_url},
                args=launch_args,
            )
            try:
                last_exc: Exception | None = None
                for _attempt in range(1, max_attempts + 1):
                    context = browser.new_context()
                    try:
                        page = context.new_page()
                        nav_response = page.goto(
                            url, wait_until="domcontentloaded", timeout=nav_timeout_s * 1000
                        )
                        with contextlib.suppress(Exception):
                            # Best-effort only -- a page that never goes
                            # fully idle (ongoing analytics/ads) must not
                            # block this function forever; whatever
                            # rendered by the time this bounded wait ends
                            # is what gets read below.
                            page.wait_for_load_state(
                                "networkidle", timeout=settle_timeout_s * 1000
                            )
                        html = page.content() or ""
                        final_url = page.url
                        http_status = nav_response.status if nav_response is not None else None
                        return RenderedPage(
                            html=html, final_url=final_url, http_status=http_status
                        )
                    except Exception as exc:  # noqa: BLE001 - real Playwright nav failure
                        last_exc = exc
                    finally:
                        context.close()
                assert last_exc is not None
                raise last_exc
            finally:
                browser.close()
    finally:
        proxy.stop()


__all__ = [
    "BrowserCapturedSession",
    "CapturedCookie",
    "CapturedRequestInitiator",
    "CapturedStorageItem",
    "CookieObservation",
    "DEFAULT_NAV_TIMEOUT_S",
    "RenderedPage",
    "render_page_html",
    "run_browser_session",
]

"""B29 Part A (F3) — real policy-document acquisition for the `fetch_policy`
stage: fetch the declared `policy_url` (or discover one from the site's main
page), apply a response-size cap and a PDF check, convert HTML to clean text
(`tibyan_common.html_to_text`), and fall back to a real Chromium render only
when the static fetch looks like an empty JS-rendered shell.

Every network access here still goes exclusively through `fetch_gate.
guarded_fetch` or `browser_session.render_page_html` — both already enforce
I8 (authorization + SSRF) on every hop; this module adds no second fetch
path of its own.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

from urllib.parse import urljoin

from tibyan_common.html_to_text import html_to_text, looks_js_rendered
from tibyan_common.lang_detect import detect_language
from tibyan_common.policy_link_lexicon import (
    COMMON_POLICY_PATHS,
    extract_policy_link_candidates,
    extract_policy_urls_from_sitemap,
    extract_sitemap_urls_from_robots,
    rank_policy_link_candidates,
)
from tibyan_scanner.authorization import TargetAuthorization
from tibyan_scanner.fetch_gate import DEFAULT_MAX_BODY_BYTES, DEFAULT_TIMEOUT_S, guarded_fetch
from tibyan_scanner.ssrf import LabResolver

_PDF_MAGIC = b"%PDF-"
# B35 item 3: real HTTP statuses a bot-wall/anti-automation block commonly
# answers with (measured directly: a plain, non-browser HTTP client gets a
# real 403 "Please respect our robot policy..." page from
# foundation.wikimedia.org's own privacy-policy URL, while a real headless
# Chromium reaches the real policy text at the exact same URL) -- the
# static fetch above never looked at `http_status` at all before this fix,
# only at whether the body looked like an empty JS shell, so a short, real,
# NON-empty block page was accepted as if it were the real policy text
# and fed straight to E1 extraction (the measured root cause of
# `no_claims_extracted` on a real Wikimedia run, `doc/phases/B35-report.md`).
_LIKELY_BLOCK_STATUSES = frozenset({403, 429, 503})


class PolicyNotFoundError(Exception):
    """No `policy_url` was given and none could be discovered on the main
    page (closed failure code `policy_not_found`)."""


class PolicyFormatUnsupportedError(Exception):
    """The resolved document is a format this phase does not extract text
    from (closed failure code `policy_format_unsupported`) — PDF today."""


@dataclass(frozen=True)
class PolicyFetchResult:
    text_original: str
    http_status: int
    final_url: str
    lang: str
    fetch_method: str  # 'guarded_fetch' | 'chromium'
    source: str  # 'user_url' | 'auto_discovered'
    sha256_raw: bytes
    detail: dict[str, Any] = field(default_factory=dict)


def _header(headers: tuple[tuple[str, str], ...], name: str) -> str:
    low = name.lower()
    for key, value in headers:
        if key.lower() == low:
            return value
    return ""


def _is_pdf(content_type: str, body: bytes) -> bool:
    if "application/pdf" in content_type.lower():
        return True
    return body[:5] == _PDF_MAGIC


def _probe_url_has_real_policy_text(
    url: str,
    *,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None,
    env: dict[str, str] | None,
    timeout: float,
    max_body_bytes: int,
) -> bool:
    """A cheap real-content check for a *candidate* URL (a guessed common
    path, or a sitemap hit) — not every 200 OK is a real policy page (a
    site's router may 200 a generic "not found" shell for any unknown
    path). `>= 200` chars of extracted text is a deliberately low bar: this
    never tries to validate the content IS a policy, only that it is not
    obviously an empty/placeholder page — same spirit as the existing
    `likely_bot_wall`/`looks_js_rendered` checks just below in this module.
    """
    try:
        result = guarded_fetch(
            url,
            authorization=authorization,
            lab_resolver=lab_resolver,
            env=env,
            timeout=timeout,
            max_body_bytes=max_body_bytes,
        )
    except Exception:  # noqa: BLE001 -- a failed probe just means "not this one"
        return False
    if result.status != 200:
        return False
    extracted = html_to_text(result.body.decode("utf-8", errors="replace"))
    return len(extracted.strip()) >= 200


def _discover_policy_url(
    *,
    site_url: str,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None,
    env: dict[str, str] | None,
    timeout: float,
    max_body_bytes: int,
) -> tuple[str, dict[str, Any]]:
    """A1 bullet 2 (B36 widened): discover the policy link in three stages,
    each tried only if the previous one found nothing:

    1. Anchor scan of the main page itself (any `<a href>` anywhere on the
       page — not just the footer; a dedicated footer-region DOM read would
       need the Chromium path just for this, which this static discovery
       step deliberately avoids), against the closed ar/en lexicon.
    2. A closed list of common policy paths (`/privacy`, `/ar/privacy`,
       `/legal/privacy`, ...), each a real probe (`guarded_fetch` + a real
       non-trivial-content check) — never trusted on a bare 200 alone.
    3. `robots.txt`'s own `Sitemap:` line(s), then that sitemap's `<loc>`
       entries filtered to ones whose path already looks policy-related —
       the last, broadest fallback.

    Raises `PolicyNotFoundError` (never a bare `None`/silent fallback) only
    once every stage above has found nothing — the exception's own
    `cause` attribute distinguishes *why*, for the audit's own disclosed
    error detail and for operator logs (Arabic+English, never a bare stack
    trace): `dns_failure` (the main page's own host would not resolve —
    nothing past stage 1 could even be attempted), `blocked` (the main page
    answered but with a bot-wall/anti-automation status, so any discovered
    link is equally unreachable), or `no_link_found` (the site answered
    normally; none of the three stages found a real policy document).
    """
    discovery_attempts: list[dict[str, Any]] = []
    # Deliberately NOT caught here: a `SSRFBlockedError` fetching the main
    # page itself (DNS failure, blocked address, ...) propagates unchanged,
    # exactly as before this session's change -- `tibyan_scanner.__main__.
    # _map_exception_to_fail_code` already classifies it into its own
    # closed code (`dns_failure`/`target_forbidden`), which must stay
    # distinct from `policy_not_found` (a reachable site with no
    # discoverable policy). Wrapping it here would collapse that existing
    # distinction, not improve it.
    main = guarded_fetch(
        site_url,
        authorization=authorization,
        lab_resolver=lab_resolver,
        env=env,
        timeout=timeout,
        max_body_bytes=max_body_bytes,
    )
    html = main.body.decode("utf-8", errors="replace")
    candidates = extract_policy_link_candidates(html, base_url=site_url)
    best, rejected = rank_policy_link_candidates(candidates)
    discovery_detail: dict[str, Any] = {
        "method": "anchor_lexicon_scan",
        "main_page_url": site_url,
        "candidates_considered": len(candidates),
        "rejected_candidates": [{"href": c.href, "text": c.text} for c in rejected],
    }
    discovery_attempts.append(
        {"stage": "anchor_lexicon_scan", "found": best is not None}
    )
    if best is not None:
        discovery_detail["selected_href"] = best.href
        discovery_detail["selected_text"] = best.text
        discovery_detail["discovery_attempts"] = discovery_attempts
        return best.href, discovery_detail

    if main.status in _LIKELY_BLOCK_STATUSES:
        raise PolicyNotFoundError(
            f"main page of {site_url!r} answered with a bot-wall/block status "
            f"({main.status}) -- not attempting further discovery"
        ) from _PolicyDiscoveryCause("blocked", discovery_attempts)

    for path in COMMON_POLICY_PATHS:
        candidate_url = urljoin(site_url, path)
        found = _probe_url_has_real_policy_text(
            candidate_url,
            authorization=authorization,
            lab_resolver=lab_resolver,
            env=env,
            timeout=timeout,
            max_body_bytes=max_body_bytes,
        )
        discovery_attempts.append(
            {"stage": "common_path_probe", "path": path, "found": found}
        )
        if found:
            discovery_detail["method"] = "common_path_probe"
            discovery_detail["selected_href"] = candidate_url
            discovery_detail["discovery_attempts"] = discovery_attempts
            return candidate_url, discovery_detail

    robots_url = urljoin(site_url, "/robots.txt")
    sitemap_candidates: tuple[str, ...] = ()
    try:
        robots = guarded_fetch(
            robots_url,
            authorization=authorization,
            lab_resolver=lab_resolver,
            env=env,
            timeout=timeout,
            max_body_bytes=max_body_bytes,
        )
        if robots.status == 200:
            robots_text = robots.body.decode("utf-8", errors="replace")
            sitemap_urls = extract_sitemap_urls_from_robots(robots_text)
            for sitemap_url in sitemap_urls[:3]:  # a closed, small bound -- never an unbounded crawl
                try:
                    sitemap = guarded_fetch(
                        sitemap_url,
                        authorization=authorization,
                        lab_resolver=lab_resolver,
                        env=env,
                        timeout=timeout,
                        max_body_bytes=max_body_bytes,
                    )
                except Exception:  # noqa: BLE001 -- one bad sitemap URL never aborts discovery
                    continue
                if sitemap.status == 200:
                    sitemap_candidates += extract_policy_urls_from_sitemap(
                        sitemap.body.decode("utf-8", errors="replace")
                    )
    except Exception:  # noqa: BLE001 -- robots.txt is optional; its absence is never fatal
        pass

    for candidate_url in sitemap_candidates[:5]:  # closed bound, same spirit as above
        found = _probe_url_has_real_policy_text(
            candidate_url,
            authorization=authorization,
            lab_resolver=lab_resolver,
            env=env,
            timeout=timeout,
            max_body_bytes=max_body_bytes,
        )
        discovery_attempts.append(
            {"stage": "sitemap_hint_probe", "url": candidate_url, "found": found}
        )
        if found:
            discovery_detail["method"] = "sitemap_hint_probe"
            discovery_detail["selected_href"] = candidate_url
            discovery_detail["discovery_attempts"] = discovery_attempts
            return candidate_url, discovery_detail

    discovery_detail["discovery_attempts"] = discovery_attempts
    raise PolicyNotFoundError(
        f"no policy link discovered on {site_url!r} after anchor scan, "
        f"{len(COMMON_POLICY_PATHS)} common-path probes, and sitemap hints"
    ) from _PolicyDiscoveryCause("no_link_found", discovery_attempts)


class _PolicyDiscoveryCause(Exception):
    """Carried as `PolicyNotFoundError.__cause__` only — never raised on its
    own, never shown to a user directly. `cause` is one of `dns_failure`,
    `blocked`, `no_link_found` (see `_discover_policy_url`'s own docstring);
    `attempts` is the same `discovery_attempts` list for the caller's own
    disclosed error detail / operator log line.
    """

    def __init__(self, cause: str, attempts: list[dict[str, Any]]) -> None:
        super().__init__(cause)
        self.cause = cause
        self.attempts = attempts


def fetch_policy_document(
    *,
    policy_url: str | None,
    site_url: str | None,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None = None,
    env: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT_S,
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES,
) -> PolicyFetchResult:
    detail: dict[str, Any] = {}
    if policy_url:
        target_url = policy_url
        source = "user_url"
    else:
        if not site_url:
            raise PolicyNotFoundError("neither policy_url nor site_url was provided")
        target_url, discovery_detail = _discover_policy_url(
            site_url=site_url,
            authorization=authorization,
            lab_resolver=lab_resolver,
            env=env,
            timeout=timeout,
            max_body_bytes=max_body_bytes,
        )
        detail["discovery"] = discovery_detail
        source = "auto_discovered"

    result = guarded_fetch(
        target_url,
        authorization=authorization,
        lab_resolver=lab_resolver,
        env=env,
        timeout=timeout,
        max_body_bytes=max_body_bytes,
    )
    content_type = _header(result.headers, "content-type")
    if _is_pdf(content_type, result.body):
        raise PolicyFormatUnsupportedError(f"{target_url!r} is a PDF document")

    body_text = result.body.decode("utf-8", errors="replace")
    extracted = html_to_text(body_text)
    fetch_method = "guarded_fetch"
    final_url = result.final_url
    http_status = result.status
    sha256_raw = hashlib.sha256(result.body).digest()

    likely_blocked = http_status in _LIKELY_BLOCK_STATUSES
    if looks_js_rendered(body_text, extracted) or likely_blocked:
        # Local import: rendering requires a real Chromium install; the
        # static path above must keep working with zero browser dependency
        # for every page that is NOT a JS-rendered shell or a bot-wall
        # block (the common case).
        from tibyan_scanner.capture.browser_session import render_page_html

        rendered = render_page_html(
            target_url, authorization=authorization, lab_resolver=lab_resolver, env=env
        )
        rendered_bytes = rendered.html.encode("utf-8")
        if len(rendered_bytes) > max_body_bytes:
            from tibyan_scanner.fetch_gate import ResponseTooLargeError

            raise ResponseTooLargeError(rendered.final_url, max_body_bytes)
        if _is_pdf(content_type="", body=rendered_bytes):
            raise PolicyFormatUnsupportedError(f"{target_url!r} rendered as a PDF document")
        extracted = html_to_text(rendered.html)
        fetch_method = "chromium"
        final_url = rendered.final_url
        if rendered.http_status is not None:
            http_status = rendered.http_status
        sha256_raw = hashlib.sha256(rendered_bytes).digest()
        # The real browser render may still come back blocked (same
        # status, or a genuinely tiny body) -- an honest, disclosed
        # limitation rather than silently feeding a block page to E1 as
        # if it were the real policy.
        if likely_blocked and (
            http_status in _LIKELY_BLOCK_STATUSES or len(extracted.strip()) < 200
        ):
            detail["likely_bot_wall"] = True

    detail["fetch_method"] = fetch_method
    if source == "user_url":
        detail["policy_url_given"] = True

    return PolicyFetchResult(
        text_original=extracted,
        http_status=http_status,
        final_url=final_url,
        lang=detect_language(extracted),
        fetch_method=fetch_method,
        source=source,
        sha256_raw=sha256_raw,
        detail=detail,
    )


__all__ = [
    "PolicyFetchResult",
    "PolicyFormatUnsupportedError",
    "PolicyNotFoundError",
    "fetch_policy_document",
]

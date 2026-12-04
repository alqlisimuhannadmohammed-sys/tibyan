"""B29 Part A (F3, policy link discovery): the closed ar/en phrase lists
used to spot a privacy-policy/cookie-policy link on a site's main page
(footer or elsewhere), plus a pure, I/O-free HTML anchor scanner and ranker
built on top of them.

**Disclosed duplication, not a new dictionary (I17's spirit, same posture
as `tibyan_scanner.capture.consent_ui`'s own ported copy of
`BANNER_PHRASES_AR/EN`):** `apps/extension/src/core/lexicon.ts` is the one
hand-maintained source of these phrases (its own module docstring already
names the ideal end-state — a single `packages/schemas/lexicons/*.json`
codegen source for both languages — as "does not exist yet", premature
infra for today's consumer count). `POLICY_LINK_PHRASES_AR/EN`/
`POLICY_HREF_HINTS` below are a literal, byte-for-byte port of that
TypeScript file's own arrays — DRY is satisfied only between this module's
own two real Python consumers (`tibyan_scanner`'s scanner-side discovery,
B29; any future worker-side consumer) per CLAUDE.md's "`packages/
tibyan-common` حصراً" rule for code shared between the scanner and the API,
not between Python and TypeScript (that still needs the lexicon.ts
docstring's own deferred codegen pipeline, out of this phase's scope).
Keep both phrase lists in sync by hand until that codegen exists — a drift
check is NOT automated here (no test imports TypeScript source).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

POLICY_LINK_PHRASES_AR: tuple[str, ...] = (
    "سياسة الخصوصية",
    "سياسة خصوصية",
    "الخصوصية",
    "سياسة ملفات الارتباط",
    "سياسة الكوكيز",
    "شروط الاستخدام",
    "حماية البيانات",
    "حماية البيانات الشخصية",
)

POLICY_LINK_PHRASES_EN: tuple[str, ...] = (
    "privacy policy",
    "privacy notice",
    "cookie policy",
    "cookies policy",
    "data policy",
    "terms of use",
    "terms & privacy",
    "data protection",
)

POLICY_HREF_HINTS: tuple[str, ...] = (
    "privacy",
    "/ar/privacy",
    "/en/privacy",
    "cookie-policy",
    "cookies",
    "/legal/privacy",
    "/privacy-policy",
    "data-protection",
)

# B36 (policy-discovery gap, this session): a closed list of common paths to
# probe directly when the anchor scan above finds nothing on the main page
# at all (no footer/header/nav link matched any ar/en phrase or href hint).
# Tried in this order, each a real `guarded_fetch` (same SSRF/authorization
# enforcement as every other fetch in this module) — the first one that
# resolves to a real, non-error HTML page with a non-trivial extracted body
# wins. This never invents a policy: a path that 404s/errors/renders a tiny
# "not found" shell is simply skipped, same as it never appearing as an
# anchor in the first place.
COMMON_POLICY_PATHS: tuple[str, ...] = (
    "/privacy",
    "/privacy-policy",
    "/ar/privacy",
    "/en/privacy",
    "/ar/privacy-policy",
    "/legal/privacy",
    "/privacy-notice",
    "/cookie-policy",
)

ALL_POLICY_LINK_PHRASES: tuple[str, ...] = POLICY_LINK_PHRASES_AR + POLICY_LINK_PHRASES_EN

# A link whose text/href matches one of these phrases first is preferred
# over one that only matches an href hint — an explicit "privacy policy"
# link text is stronger evidence than a bare `/privacy` URL substring.
_TEXT_PHRASE_RANK: tuple[str, ...] = (
    "سياسة الخصوصية",
    "privacy policy",
    "سياسة خصوصية",
    "privacy notice",
    "سياسة الكوكيز",
    "cookie policy",
    "cookies policy",
    "data policy",
    "سياسة ملفات الارتباط",
    "الخصوصية",
    "terms & privacy",
    "terms of use",
    "شروط الاستخدام",
)

_ANCHOR_RE = re.compile(
    r"<a\b[^>]*?\bhref\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))[^>]*>(.*?)</a>",
    re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class LinkCandidate:
    href: str
    text: str
    rank: int  # lower is better; -1 means "did not match any lexicon signal"


def _clean_anchor_text(raw_inner_html: str) -> str:
    text = _TAG_RE.sub(" ", raw_inner_html)
    text = _WS_RE.sub(" ", text).strip()
    return text


def extract_policy_link_candidates(html: str, *, base_url: str) -> tuple[LinkCandidate, ...]:
    """Pure, regex-based `<a href>` scan (same lightweight style as
    `tibyan_scanner.capture.html_links.extract_subresource_urls` — no DOM
    parse needed just to find anchors) — returns EVERY anchor whose link
    text or href matches the closed ar/en lexicon above, ranked best-first
    (lower `rank`). Absolute/relative hrefs are resolved against `base_url`.
    `javascript:`/`mailto:`/`#`-only hrefs are never candidates.
    """
    candidates: list[LinkCandidate] = []
    for match in _ANCHOR_RE.finditer(html):
        raw_href = match.group(2) or match.group(3) or match.group(4) or ""
        raw_href = raw_href.strip()
        if not raw_href or raw_href.startswith(("javascript:", "mailto:", "#")):
            continue
        text = _clean_anchor_text(match.group(5))
        href = urljoin(base_url, raw_href)
        scheme = urlsplit(href).scheme
        if scheme not in ("http", "https"):
            continue

        text_fold = text.casefold()
        href_fold = href.casefold()
        best_rank: int | None = None
        for idx, phrase in enumerate(_TEXT_PHRASE_RANK):
            if phrase.casefold() in text_fold:
                best_rank = idx
                break
        if best_rank is None:
            for phrase in ALL_POLICY_LINK_PHRASES:
                if phrase.casefold() in text_fold:
                    best_rank = len(_TEXT_PHRASE_RANK)
                    break
        if best_rank is None:
            for hint in POLICY_HREF_HINTS:
                if hint.casefold() in href_fold:
                    best_rank = len(_TEXT_PHRASE_RANK) + 1
                    break
        if best_rank is None:
            continue
        candidates.append(LinkCandidate(href=href, text=text, rank=best_rank))
    return tuple(candidates)


_SITEMAP_LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.IGNORECASE)
_ROBOTS_SITEMAP_RE = re.compile(r"^\s*sitemap\s*:\s*(\S+)", re.IGNORECASE | re.MULTILINE)


def extract_sitemap_urls_from_robots(robots_txt: str) -> tuple[str, ...]:
    """Pure parse of a `robots.txt` body's own `Sitemap:` directive lines
    (there may be more than one) — no I/O, the caller already fetched the
    body via `guarded_fetch`."""
    return tuple(m.group(1).strip() for m in _ROBOTS_SITEMAP_RE.finditer(robots_txt))


def extract_policy_urls_from_sitemap(sitemap_xml: str) -> tuple[str, ...]:
    """Pure parse of a sitemap XML body's own `<loc>` entries, filtered to
    the ones whose URL path itself contains an ar/en policy hint (same
    closed `POLICY_HREF_HINTS` list used for anchor hrefs) — a sitemap is
    only ever used as one more *candidate source* for the common-paths
    probe below, never trusted blindly."""
    hits: list[str] = []
    for m in _SITEMAP_LOC_RE.finditer(sitemap_xml):
        url = m.group(1).strip()
        low = url.casefold()
        if any(hint.casefold() in low for hint in POLICY_HREF_HINTS):
            hits.append(url)
    return tuple(hits)


def rank_policy_link_candidates(
    candidates: tuple[LinkCandidate, ...],
) -> tuple[LinkCandidate | None, tuple[LinkCandidate, ...]]:
    """Picks exactly one best candidate (lowest `rank`, first occurrence
    wins a tie) and returns every OTHER candidate as "rejected" — both are
    recorded verbatim by the caller into `evid.documents.detail` (C6: "طريقة
    الاكتشاف والمرشحين المرفوضين").
    """
    if not candidates:
        return None, ()
    best = min(candidates, key=lambda c: c.rank)
    rejected = tuple(c for c in candidates if c is not best)
    return best, rejected


__all__ = [
    "ALL_POLICY_LINK_PHRASES",
    "COMMON_POLICY_PATHS",
    "POLICY_HREF_HINTS",
    "POLICY_LINK_PHRASES_AR",
    "POLICY_LINK_PHRASES_EN",
    "LinkCandidate",
    "extract_policy_link_candidates",
    "extract_policy_urls_from_sitemap",
    "extract_sitemap_urls_from_robots",
    "rank_policy_link_candidates",
]

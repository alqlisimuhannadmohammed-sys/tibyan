"""BEH-11: التعامل مع جدار البوت — Analysis/Detailed Analysis 4.txt
§5.4(و), quoted in full:

> المؤشرات: رموز 403/429/503 مع نص تحدٍّ معروف، أو واجهات CAPTCHA، أو غياب
> المحتوى. **لا stealth ولا حل CAPTCHA.**
> ينتج `banner_outcome = BANNER_BLOCKED_BY_BOT_WALL`، وتُوسَم أحداث الجلسة
> `detail.from_challenge_page=true`. **تُستبعد هذه الأحداث من حقائق
> البوابة**، لأنها سلوك مزوّد التحدي لا سلوك الموقع.

This module only ever *detects and reports* a bot-wall/CAPTCHA challenge —
it never attempts to solve one, click through one, or apply any stealth/
anti-detection technique (the banned item in `CLAUDE.md`: "حل CAPTCHA").
Detection is itself an *observation*, exactly like any other capture-time
fact (`doc/spec`'s "لا stealth" is a hard constraint this module's tests
assert against: no `page.add_init_script` evasion, no fingerprint spoofing,
nothing beyond reading the response that was already going to arrive).

Pure, scanner-local (no I/O) — `apps/scanner/tibyan_scanner/capture/
browser_session.py` supplies the real signals (HTTP status, page content, a
captcha-markup flag) after a real navigation; this module only classifies
them, the same split `tibyan_scanner.capture.initiator_chain` uses for
BEH-04 and for the same reason (`.importlinter`'s `scanner-never-imports-
api` — this has no business living in `apps/api/tibyan/domain`, nothing
here needs cross-session data or a reference table).

**Known-challenge-text lexicon — disclosed, calibratable, same posture as
`doc/spec/vagueness-relevance.md`'s POL-08 lexicon (`doc/LEARNINGS.md#65`:
"ابتدائي يُعاير... يحتاج معايرة فعلية على عيّنة... حين تتوفر"):** Analysis
names the *category* ("نص تحدٍّ معروف") but does not enumerate literal
challenge-page strings anywhere in any Analysis file (confirmed by direct
search before writing this module — nothing to transcribe, so nothing was
invented beyond a reasonable, disclosed first list of widely-documented,
generic bot-wall/CAPTCHA-provider phrases). `KNOWN_CHALLENGE_TEXT_MARKERS`
below is that first list — logged as `doc/ASSUMPTIONS.md#A38`, replaceable
with a calibrated/expanded list later without changing this module's
public shape (a plain `Sequence[str]`, caller-overridable).

**Engineering reading of the three-branch "أو" (`doc/DECISIONS.md
#D-ENG-B20-*`):** the status-code branch and the known-text branch are read
as one *combined* condition ("رموز ... مع نص تحدٍّ معروف" — "codes ... with
known challenge text"), while CAPTCHA markup and empty content are each a
standalone, independent condition — a literal reading of the Arabic
conjunction placement, not an invented restriction. This means "empty
content" alone (no qualifying status, no known text) is sufficient by
itself per this literal reading — flagged explicitly as a likely
over-broad trigger needing real calibration (`doc/ASSUMPTIONS.md#A38`),
not silently narrowed, since narrowing it would itself be an invented
restriction Analysis does not state.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

KNOWN_CHALLENGE_STATUS_CODES: frozenset[int] = frozenset({403, 429, 503})

# Disclosed, calibratable initial list — see module docstring. Lowercase,
# matched as a plain substring against an already-lowercased page sample.
KNOWN_CHALLENGE_TEXT_MARKERS: tuple[str, ...] = (
    "checking your browser before accessing",
    "attention required",
    "please verify you are a human",
    "unusual traffic from your computer network",
    "please complete the security check to continue",
    "verifying you are human",
    "needs to review the security of your connection",
    "g-recaptcha",
    "hcaptcha",
    "recaptcha",
)

BANNER_OUTCOME_BOT_WALL = "BANNER_BLOCKED_BY_BOT_WALL"
CAPTURE_FAILURE_BOT_WALL = "bot_wall"


@dataclass(frozen=True)
class BotWallSignals:
    """Real, already-observed capture-time signals — no page is ever
    re-queried or re-navigated to produce these; they come from the one
    real navigation `browser_session.run_browser_session` already made."""

    http_status: int | None
    # A lowercased, length-bounded sample of the page's own text/markup the
    # caller already captured (e.g. `page.content()` or
    # `page.inner_text("body")`), never a second fetch. Bounded so this
    # module never holds an unbounded raw page body.
    page_text_sample_lower: str = ""
    has_captcha_markup: bool = False
    content_is_empty: bool = False


@dataclass(frozen=True)
class BotWallResult:
    detected: bool
    matched_markers: tuple[str, ...] = ()
    reason: str | None = None  # "known_challenge_text" | "captcha_markup" | "empty_content" | None

    def __post_init__(self) -> None:
        if self.detected and self.reason is None:
            raise ValueError("detected=True must carry a reason")
        if not self.detected and (self.matched_markers or self.reason is not None):
            raise ValueError("detected=False must carry no reason/markers")


def classify_bot_wall(
    signals: BotWallSignals,
    *,
    markers: Sequence[str] = KNOWN_CHALLENGE_TEXT_MARKERS,
) -> BotWallResult:
    """Classify one navigation's signals per the three `doc` branches above.
    Checked in a fixed order (status+text, then CAPTCHA markup, then empty
    content) only for a deterministic `reason`/`matched_markers` — all three
    are independent triggers, not a priority ladder that suppresses a later
    one once an earlier one fails.
    """
    status_qualifies = signals.http_status in KNOWN_CHALLENGE_STATUS_CODES
    matched = (
        tuple(m for m in markers if m in signals.page_text_sample_lower)
        if status_qualifies
        else ()
    )
    if status_qualifies and matched:
        return BotWallResult(detected=True, matched_markers=matched, reason="known_challenge_text")
    if signals.has_captcha_markup:
        return BotWallResult(detected=True, reason="captcha_markup")
    if signals.content_is_empty:
        return BotWallResult(detected=True, reason="empty_content")
    return BotWallResult(detected=False)


__all__ = [
    "BANNER_OUTCOME_BOT_WALL",
    "CAPTURE_FAILURE_BOT_WALL",
    "KNOWN_CHALLENGE_STATUS_CODES",
    "KNOWN_CHALLENGE_TEXT_MARKERS",
    "BotWallResult",
    "BotWallSignals",
    "classify_bot_wall",
]

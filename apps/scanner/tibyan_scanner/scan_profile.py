"""Scan Profile (Analysis/Detailed Analysis 3.txt §4.4.3) and I19
enforcement: "لا إشارات تفضيل خصوصية (Sec-GPC، DNT)، ولا فروق في الـ headers
بين الجلسات إلا ما يعلنه ملف الفحص الثابت المسجَّل في المانيفست" (the
clarified wording from §4.0 point 1, approved by the owner per
`doc/DECISIONS.md`).

`ScanProfile` is immutable and `build_headers()` is a pure function of it
— two calls with the identical profile always produce byte-identical
headers (I19's own acceptance test, `AC-4.8`: "تكافؤ الـheaders بين
التشغيل مع egress-guard وبدونه", generalised here to "between any two runs
of the same declared profile").
"""

from __future__ import annotations

from dataclasses import dataclass, field

# I19: these signals are banned outright, in every profile, with no way for
# a caller to opt back in through `headers_extra` — rejected at
# construction time, not merely omitted by default.
_FORBIDDEN_HEADER_NAMES = frozenset({"sec-gpc", "dnt"})


@dataclass(frozen=True)
class Viewport:
    w: int
    h: int


class ForbiddenProfileHeaderError(ValueError):
    """Raised if a profile's `headers_extra` tries to declare a banned
    privacy-preference header (I19) — fails at profile construction, long
    before any request is built."""


@dataclass(frozen=True)
class ScanProfile:
    """Exactly the shape of Analysis 3 §4.4.3's JSON example, as a typed,
    immutable value. `headers_extra` is a tuple of `(name, value)` pairs
    (not a dict) so profile equality/hashing is unambiguous and so the
    banned-header check below can iterate it the same way regardless of
    caller-supplied ordering.
    """

    profile_id: str
    locale: str = "ar-SA"
    accept_language: str = "ar-SA,ar;q=0.9,en;q=0.8"
    timezone: str = "Asia/Riyadh"
    viewport: Viewport = field(default_factory=lambda: Viewport(1366, 768))
    device: str = "desktop"
    ua_policy: str = "stock_chromium_minus_headless_token"
    headers_extra: tuple[tuple[str, str], ...] = ()
    network: str = "egress_guard_transparent"
    # B33c/I14: the real `sa_visitor_v1` observation-window parameters
    # (ticket's own figures) — `nav_timeout_s` bounds the initial
    # navigation itself; after it settles (or fails), `run_browser_session`
    # observes for at least `min_observation_s`, then waits for
    # `quiet_period_s` of real network silence (no new CDP
    # `Network.requestWillBeSent` events) before taking its second cookie/
    # storage snapshot — capped overall at `max_observation_s` so a page
    # that never goes quiet cannot hold a capture open indefinitely.
    nav_timeout_s: float = 30.0
    min_observation_s: float = 8.0
    quiet_period_s: float = 5.0
    max_observation_s: float = 30.0

    def __post_init__(self) -> None:
        for name, _value in self.headers_extra:
            if name.strip().lower() in _FORBIDDEN_HEADER_NAMES:
                raise ForbiddenProfileHeaderError(
                    f"{name!r} is a banned privacy-preference header (I19) — "
                    "no scan profile may declare it, ever."
                )


SA_VISITOR_V1 = ScanProfile(profile_id="sa_visitor_v1")


def build_headers(profile: ScanProfile) -> tuple[tuple[str, str], ...]:
    """The exact, ordered set of headers a session under `profile` sends.

    Deterministic given `profile` alone: no clock, no randomness, no I/O —
    which is what makes the I19 equivalence test meaningful (two
    independent calls with an identical profile *cannot* differ).
    """
    base: list[tuple[str, str]] = [
        ("Accept-Language", profile.accept_language),
    ]
    base.extend(profile.headers_extra)
    # Defence in depth: even if a future caller somehow constructs a
    # profile bypassing `__post_init__` (e.g. `dataclasses.replace` on a
    # loaded/deserialized object), the forbidden headers are stripped here
    # too, right before they would ever reach a real request.
    return tuple(
        (name, value) for name, value in base if name.strip().lower() not in _FORBIDDEN_HEADER_NAMES
    )


__all__ = [
    "SA_VISITOR_V1",
    "ForbiddenProfileHeaderError",
    "ScanProfile",
    "Viewport",
    "build_headers",
]

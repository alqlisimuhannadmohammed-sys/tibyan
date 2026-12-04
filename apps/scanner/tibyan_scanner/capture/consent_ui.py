"""CON-08 (`doc/phases/R3-SCOPE.md#B27`) — real, read-only consent-UI
structural signal extraction from an already-loaded Playwright `Page`.

Never clicks, never mutates the DOM — same "عدم التدخل" (X7) posture
`tibyan_scanner.capture.browser_session` already keeps for everything else
it reads (cookies/storage/network), and the same disclosed E3 boundary
that module's own docstring states ("no page in this module is ever
clicked" — still true after this phase: this module only *reads*).

The ar/en phrase lists below are a deliberate, disclosed port of
`apps/extension/src/core/lexicon.ts`'s `BANNER_PHRASES_AR/EN` — that
module's own docstring already discloses the "one file, one language"
simplification (`packages/schemas/lexicons/*.json` two-language codegen
not built, premature infrastructure for a single consumer). This is the
first real Python consumer; rather than building that codegen pipeline for
it now (same premature-infrastructure call), the same closed phrase list
is duplicated here with this note so a future shared-lexicon phase has
exactly one place on each side to reconcile.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

_ACCEPT_PHRASES: tuple[str, ...] = (
    "نوافق",
    "أوافق",
    "قبول الكل",
    "الموافقة على ملفات تعريف الارتباط",
    "accept all",
    "accept cookies",
    "i agree",
)
_REJECT_PHRASES: tuple[str, ...] = (
    "رفض الكل",
    "ارفض الكل",
    "reject all",
    "decline all",
)
_SETTINGS_PHRASES: tuple[str, ...] = (
    "إعدادات الخصوصية",
    "إدارة التفضيلات",
    "manage preferences",
    "cookie settings",
    "privacy preferences",
)


@dataclass(frozen=True)
class DetectedButton:
    role: str  # "accept" | "reject" | "settings"
    # Rounded to whole CSS pixels (never a bare float): this snapshot ends
    # up inside `evid.sessions.banner_info`, which is hashed verbatim by
    # `tibyan.adapters.db.canonical_hash.row_hash` — that encoding rejects
    # floats outright (I9, "لا أعداد عشرية في ما يُجزَّأ"), the same reason
    # the rest of this codebase scales fractional quantities to integers
    # before anything stores/hashes them (e.g. `entropy_millibits`).
    width_px: int | None
    height_px: int | None


@dataclass(frozen=True)
class DetectedCheckbox:
    checked: bool


@dataclass(frozen=True)
class ConsentUiDomSnapshot:
    buttons: tuple[DetectedButton, ...]
    checkboxes: tuple[DetectedCheckbox, ...]

    def to_jsonable(self) -> dict[str, Any]:
        """The exact shape `tibyan.domain.consent_ui_patterns.
        ConsentUiSnapshotFacts` is rebuilt from on the API side (via
        `evid.sessions.banner_info` jsonb) — plain dict, no Pydantic
        dependency here (`apps/scanner` never depends on `tibyan-schemas`,
        same posture as `tibyan_scanner.capture.bundle`)."""
        return {
            "buttons": [
                {"role": b.role, "width_px": b.width_px, "height_px": b.height_px}
                for b in self.buttons
            ],
            "checkboxes": [{"checked": c.checked} for c in self.checkboxes],
        }


def _classify(text: str) -> str | None:
    lowered = text.strip().lower()
    if not lowered:
        return None
    # Reject checked first: some real banners' reject button text also
    # contains an accept-like substring in longer phrases — checking the
    # narrower, higher-intent lists first (reject, then settings, then
    # accept) avoids misclassifying a reject button as accept.
    if any(phrase in lowered for phrase in _REJECT_PHRASES):
        return "reject"
    if any(phrase in lowered for phrase in _SETTINGS_PHRASES):
        return "settings"
    if any(phrase in lowered for phrase in _ACCEPT_PHRASES):
        return "accept"
    return None


def detect_consent_ui_snapshot(page: Any) -> ConsentUiDomSnapshot | None:
    """Real, read-only DOM introspection of an already-loaded Playwright
    `Page` — queries `button`/`a`/`[role=button]` elements, classifies each
    by its own visible text against the closed lexicon above, and reads
    its real CSS bounding box (never clicks it). Separately reads any
    `input[type=checkbox]`/`[role=checkbox]` element's real checked state.

    Returns `None` when no element's text matched the lexicon at all —
    an honest "no consent banner recognised here", never a fabricated
    empty finding. Every Playwright call is wrapped: a single element that
    cannot be measured (detached, zero-size, permission error) is skipped,
    never fails the whole capture.
    """
    buttons: list[DetectedButton] = []
    try:
        elements = page.query_selector_all("button, a, [role=button]")
    except Exception:  # noqa: BLE001 - real-world DOM read, never fail capture over this
        elements = []
    for el in elements:
        try:
            text = el.inner_text()
        except Exception:  # noqa: BLE001
            continue
        role = _classify(text)
        if role is None:
            continue
        width_px: int | None = None
        height_px: int | None = None
        try:
            box = el.bounding_box()
        except Exception:  # noqa: BLE001
            box = None
        if box:
            width_px = round(box["width"])
            height_px = round(box["height"])
        buttons.append(DetectedButton(role=role, width_px=width_px, height_px=height_px))

    if not buttons:
        return None

    checkboxes: list[DetectedCheckbox] = []
    try:
        checkbox_elements = page.query_selector_all("input[type=checkbox], [role=checkbox]")
    except Exception:  # noqa: BLE001
        checkbox_elements = []
    for cb in checkbox_elements:
        checked: bool | None = None
        try:
            checked = bool(cb.is_checked())
        except Exception:  # noqa: BLE001 - e.g. [role=checkbox] has no is_checked()
            try:
                checked = (cb.get_attribute("aria-checked") or "").lower() == "true"
            except Exception:  # noqa: BLE001
                checked = None
        if checked is not None:
            checkboxes.append(DetectedCheckbox(checked=checked))

    return ConsentUiDomSnapshot(buttons=tuple(buttons), checkboxes=tuple(checkboxes))


__all__ = [
    "ConsentUiDomSnapshot",
    "DetectedButton",
    "DetectedCheckbox",
    "detect_consent_ui_snapshot",
]

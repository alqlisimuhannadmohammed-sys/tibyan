"""CON-08 ("تحليل أنماط واجهة الموافقة المضللة" / consent-UI dark-pattern
analysis) — R3's B27 feature (`doc/phases/R3-SCOPE.md#B27`), catalogued
`Analysis/Detailed Analysis 1.txt` §CON-08 row ("تناظر الأزرار، وعدد
النقرات، وافتراضيات مفعّلة") as "**فريد**", surface `B/W`. The observation
type `CONSENT_UI_PATTERN` already exists in the closed taxonomy
(`packages/schemas/src/schema/taxonomy/observation-types.schema.json`,
B2/B3 seed), zero writer anywhere in the codebase until this phase — the
exact same shape of gap POL-11/MAT-07/REG-05 closed in B25/B26.

**What Analysis literally specifies:**
`Analysis/Preliminary analysis.txt` §"الأفكار الجانبية والميزات المضافة":
"فحص حتمي لـ**الأنماط المضللة** مثل زر 'قبول' أبرز من 'رفض'، أو الرفض يحتاج
نقرات أكثر، أو الخيارات الافتراضية مفعّلة مسبقاً. يعتمد على DOM وقياسات حجم
ولون وعدد النقرات، ويُعرض كملاحظة لا حكماً." (a deterministic check —
button prominence/size, reject needing more clicks, pre-enabled defaults;
based on DOM + size/colour/click-count measurements; shown as an
*observation*, never a verdict — I18). `Analysis/Detailed Analysis 4.txt`
§5.5 names the concrete button roles a real discovery pass classifies
(`reject`/`accept`/`settings`/`reject_equivalent`) and the two
already-closed `evid.sessions.banner_outcome` enum members this module's
`REJECT_BUTTON_ABSENT`/`REJECT_ONLY_VIA_SETTINGS` codes deliberately mirror
(`BANNER_FOUND_NO_REJECT_BUTTON`/`BANNER_FOUND_REJECT_NEEDS_SETTINGS`,
`apps/api/migrations/sql/0003_evid.sql`) rather than inventing new
semantics for the same real-world fact.

**Scoped out, disclosed (not invented here, `doc/OPEN_QUESTIONS.md`):**
real click-count / multi-step reject verification needs actually clicking
through a settings panel — that is E3 ("مؤتمِت الموافقة"), explicitly out
of this catalog's scope (`doc/DECISIONS.md#D-ENG-B20-1`/`#D-ENG-B22-1` —
"no page in this module is ever clicked" remains true after this phase
too). This module only reads the *structural* proxy a read-only DOM pass
can see without clicking anything: whether a direct, one-click reject
button exists at all, or only an indirect settings/"necessary only" path.
Button *colour*/contrast asymmetry is also deliberately left out: nearly
every real site styles its two buttons differently, so a bare
colour-inequality check would fire on almost any real page and carry no
real signal — Analysis's own "تناظر" (symmetry) wording is operationalised
here only along the one dimension a true/false structural check can
measure without inventing a contrast-scoring algorithm (which would risk
reading as a hidden score, I6): button bounding-box *area*.

Pure domain code: no I/O, no clock, no randomness, no framework import
(`domain-is-pure` import-linter contract).
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Closed vocabulary (plain Python frozenset inside the Observation's own
# free-form `payload` JSONB — I18 already exempts that field from the
# judgment-facing closed-dictionary machinery I17 targets, same posture as
# `tibyan.domain.fix_hints.FIX_HINT_CATEGORIES`/`tibyan.domain.
# lang_alignment.LANG_DIFF_TYPES`). Adding a member needs its own literal
# grounding in Analysis/the schema, never invented here.
CONSENT_UI_PATTERN_CODES: frozenset[str] = frozenset(
    {
        "BUTTON_SIZE_ASYMMETRY",
        "REJECT_BUTTON_ABSENT",
        "REJECT_ONLY_VIA_SETTINGS",
        "PRECHECKED_DEFAULT_TOGGLE",
    }
)

# Disclosed engineering threshold (`doc/DECISIONS.md#D-ENG-R3-CON08-1`) — no
# literal number appears in Analysis for this. Deliberately conservative
# (well below half) so this never fires on ordinary, non-manipulative
# styling differences between two buttons.
_SIZE_ASYMMETRY_RATIO = 0.5


@dataclass(frozen=True)
class ConsentUiButtonFact:
    """One real interactive element a read-only DOM pass classified by
    matching its own visible text against the closed ar/en banner lexicon
    (`tibyan_scanner.capture.consent_ui`, ported from `apps/extension/src/
    core/lexicon.ts`'s `BANNER_PHRASES_AR/EN` — never a second, diverging
    phrase list). `width_px`/`height_px` are the element's real CSS pixel
    bounding box; `None` only when it could not be measured (e.g.
    zero-size/detached)."""

    role: str  # "accept" | "reject" | "reject_equivalent" | "settings" | "other"
    # Whole CSS pixels, never a bare float — this fact is reconstructed from
    # `evid.sessions.banner_info` jsonb, which `tibyan.adapters.db.
    # canonical_hash.row_hash` hashes verbatim and which rejects floats
    # outright (I9). See `tibyan_scanner.capture.consent_ui.DetectedButton`
    # for where the rounding actually happens.
    width_px: int | None = None
    height_px: int | None = None


@dataclass(frozen=True)
class ConsentUiCheckboxFact:
    checked: bool


@dataclass(frozen=True)
class ConsentUiSnapshotFacts:
    """The real, already-captured structural facts for one session —
    never recomputed from raw DOM here (that is `tibyan_scanner.capture.
    consent_ui`'s job); this type is this module's own typed read of the
    `evid.sessions.banner_info` jsonb column a caller already fetched."""

    buttons: tuple[ConsentUiButtonFact, ...] = field(default_factory=tuple)
    checkboxes: tuple[ConsentUiCheckboxFact, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ConsentUiPatternFinding:
    patterns: tuple[str, ...]
    detail: dict[str, object]

    def __post_init__(self) -> None:
        if not self.patterns:
            raise ValueError("ConsentUiPatternFinding requires at least one pattern")
        unknown = [p for p in self.patterns if p not in CONSENT_UI_PATTERN_CODES]
        if unknown:
            raise ValueError(f"not in CONSENT_UI_PATTERN_CODES: {unknown!r}")


def _area(button: ConsentUiButtonFact) -> float | None:
    if button.width_px is None or button.height_px is None:
        return None
    return button.width_px * button.height_px


def detect_consent_ui_patterns(
    snapshot: ConsentUiSnapshotFacts,
) -> ConsentUiPatternFinding | None:
    """`None` when no banner-like button was found at all (never a
    fabricated finding on a page this pass never recognised as having a
    consent banner) or when every structural signal this module checks
    came back clean. Deterministic and order-independent over
    `snapshot.buttons`/`checkboxes` — the same snapshot in any element
    order yields the same `patterns` tuple (insertion order below is
    fixed by this function, not by input order).
    """
    if not snapshot.buttons:
        return None

    accept = [b for b in snapshot.buttons if b.role == "accept"]
    reject = [b for b in snapshot.buttons if b.role == "reject"]
    reject_equivalent = [b for b in snapshot.buttons if b.role == "reject_equivalent"]
    settings = [b for b in snapshot.buttons if b.role == "settings"]

    patterns: list[str] = []

    if not reject and not reject_equivalent and not settings:
        patterns.append("REJECT_BUTTON_ABSENT")
    elif not reject and (reject_equivalent or settings):
        patterns.append("REJECT_ONLY_VIA_SETTINGS")

    if accept and reject:
        accept_area = _area(accept[0])
        reject_area = _area(reject[0])
        if accept_area and reject_area and accept_area > 0 and reject_area > 0:
            smaller, larger = sorted((accept_area, reject_area))
            if smaller / larger < _SIZE_ASYMMETRY_RATIO:
                patterns.append("BUTTON_SIZE_ASYMMETRY")

    if any(c.checked for c in snapshot.checkboxes):
        patterns.append("PRECHECKED_DEFAULT_TOGGLE")

    if not patterns:
        return None

    return ConsentUiPatternFinding(
        patterns=tuple(patterns),
        detail={
            "button_roles": sorted({b.role for b in snapshot.buttons}),
            "checkbox_count": len(snapshot.checkboxes),
            "prechecked_count": sum(1 for c in snapshot.checkboxes if c.checked),
        },
    )


__all__ = [
    "CONSENT_UI_PATTERN_CODES",
    "ConsentUiButtonFact",
    "ConsentUiCheckboxFact",
    "ConsentUiPatternFinding",
    "ConsentUiSnapshotFacts",
    "detect_consent_ui_patterns",
]

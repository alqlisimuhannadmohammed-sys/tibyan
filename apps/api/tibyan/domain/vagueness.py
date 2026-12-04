"""POL-08: مكتبة أنماط الغموض والصيغ الخطرة (عربي/إنجليزي) — "Pixel Defence"
(Analysis/Detailed Analysis 1.txt §2.3's R2 catalogue entry; the detection
mechanism itself is Analysis 4 §5.3(هـ) point 4 + Analysis 5 §6.5.6, fully
specified in `doc/spec/vagueness-relevance.md`).

Pure domain code: no I/O, no clock, no randomness, no framework import
(enforced by the `domain-is-pure` import-linter contract, like every other
module in `tibyan.domain`).

**The real gap this closes (discovered this session, B17):** `tibyan.domain.
gates.FwdFacts.defeating_vagueness` has existed and been consumed by
`decide_forward` since B4, but nothing anywhere in the codebase ever computed
it from real claim text — `tibyan.worker.stages.run_gate` passed a hardcoded
`defeating_vagueness=False` unconditionally. This module is the first real
lexical detector; `tibyan.worker.stages` (B17) now calls it on the real
extracted quote text instead of hardcoding the field.

Two independent pure functions, matching the spec's two distinct concerns:
- `detect_vagueness_flags`: the LEXICAL rule itself — scans a quote for known
  Arabic/English vague-wording trigger phrases and returns the closed-taxonomy
  flags found (I17: only the 8 `vagueness-codes.schema.json` codes, never an
  invented one).
- `confirm_model_flag`: the "model flag is kept only if its own trigger text
  is found literally in the quote" rule (§5.3هـ.4) — a pure substring check,
  for when live LLM-proposed flags arrive (still blocked today by quota,
  `doc/OPEN_QUESTIONS.md#37`); the lexical rule always wins over the model.
"""

from __future__ import annotations

from collections.abc import Iterable

# I17: the closed `vagueness-codes.schema.json` enum, restated here as the
# only valid return values of `detect_vagueness_flags` — a typo'd/invented
# code can never leave this module (mirrors `tibyan.domain.predicates`'s own
# `IMPLEMENTED_PREDICATES`/`UnknownPredicateError` discipline).
VAGUENESS_CODES: frozenset[str] = frozenset(
    {
        "V.HEDGE",
        "V.UNDEF_PARTNER",
        "V.OPEN_LIST",
        "V.OPEN_PURPOSE",
        "V.TEMPORAL",
        "V.UNILATERAL",
        "V.DISCRETION",
        "V.GENERIC_TEMPLATE",
    }
)

# doc/spec/vagueness-relevance.md §5 — bilingual literal trigger phrases per
# flag. Lowercased for English matching (case-insensitive); Arabic phrases
# matched as literal substrings with no extra normalization (I2: this stays
# a check against the stored, already-verified `quote_text`, never against a
# normalized copy a human cannot trace back to the original).
LEXICON: dict[str, tuple[str, ...]] = {
    "V.HEDGE": (
        "قد ",
        "قد نقوم",
        "قد نشارك",
        "قد نستخدم",
        "ربما",
        "يجوز أن",
        "من الممكن أن",
        "may ",
        "might ",
        "could ",
        "possibly",
    ),
    "V.DISCRETION": (
        "وفق تقديرنا",
        "حسب تقديرنا",
        "تقديرنا المطلق",
        "نحتفظ بحق تحديد",
        "sole discretion",
        "as we deem appropriate",
        "at our discretion",
        "in our discretion",
    ),
    "V.UNDEF_PARTNER": (
        "شركاؤنا",
        "شركاءنا",
        "أطراف أخرى",
        "جهات خارجية",
        "جهات أخرى",
        "our partners",
        "third parties",
        "affiliates",
    ),
    "V.OPEN_LIST": (
        "وما شابه",
        "وما شابهها",
        "على سبيل المثال لا الحصر",
        "وغيرها",
        "وغيرها من",
        "including but not limited to",
        "such as, but not limited to",
        "and others",
    ),
    "V.OPEN_PURPOSE": (
        "أغراض تجارية أخرى",
        "أغراض متنوعة",
        "أغراض أخرى",
        "other business purposes",
        "various purposes",
        "other purposes",
    ),
    "V.TEMPORAL": (
        "لمدة غير محددة",
        "حسب الحاجة",
        "للمدة اللازمة",
        "for an undetermined period",
        "as needed",
        "for as long as necessary",
    ),
    "V.UNILATERAL": (
        "نحتفظ بحق تعديل هذه السياسة",
        "تعديل هذه السياسة في أي وقت",
        "دون إشعار",
        "we may change this policy at any time",
        "without notice",
        "at any time without prior notice",
    ),
    # V.GENERIC_TEMPLATE: no reliable lexical trigger today (doc/spec/
    # vagueness-relevance.md §7) — deliberately empty, never invented.
    "V.GENERIC_TEMPLATE": (),
}

# doc/spec/vagueness-relevance.md §3 — the 5 flags the literal Analysis 5
# §6.5.6 table marks as defeating a connection/identifier predicate test.
DEFEATING_FLAGS: frozenset[str] = frozenset(
    {"V.HEDGE", "V.DISCRETION", "V.UNDEF_PARTNER", "V.OPEN_LIST", "V.OPEN_PURPOSE"}
)

# doc/spec/vagueness-relevance.md §4 — this session's engineering reading of
# "محمولات الاتصال/المعرّفات" (`doc/DECISIONS.md#D-ENG-B17-1`): every
# testable-predicate whose own name is about a CONNECTION or an IDENTIFIER.
CONNECTION_IDENTIFIER_PREDICATES: frozenset[str] = frozenset(
    {
        "P.NO_CONN_BEFORE_CONSENT",
        "P.NO_ID_TO_RECIPIENT",
        "P.NO_ID_AFTER_REJECT",
        "P.NO_CROSS_SITE_ID",
        "P.NO_FINGERPRINTING",
    }
)


def detect_vagueness_flags(quote_text: str) -> frozenset[str]:
    """The lexical rule itself: every closed-taxonomy flag whose own lexicon
    has at least one literal trigger phrase appearing in *quote_text* (a
    case-sensitive substring check for Arabic phrases — Arabic has no case —
    and a case-insensitive one for the English phrases, since English legal
    boilerplate capitalizes inconsistently).
    """
    found: set[str] = set()
    for code, triggers in LEXICON.items():
        for trigger in triggers:
            haystack = quote_text.lower() if trigger.isascii() else quote_text
            needle = trigger.lower() if trigger.isascii() else trigger
            if needle in haystack:
                found.add(code)
                break
    return frozenset(found)


def confirm_model_flag(trigger_text: str, quote_text: str) -> bool:
    """§5.3هـ.4's "echo rule": a model-proposed vagueness flag is kept only
    if the model's own cited trigger text is found literally inside the
    quote it was proposed for — a pure substring check, nothing more. An
    empty/whitespace-only *trigger_text* can never confirm anything (G5: no
    silent pass on a missing trigger).
    """
    trigger = trigger_text.strip()
    if not trigger:
        return False
    return trigger in quote_text


def is_defeating(flags: Iterable[str], *, predicate_id: str | None) -> bool:
    """§6.5.6's `defeating_vagueness` fact the gate (`tibyan.domain.gates.
    FwdFacts.defeating_vagueness`) consumes directly: True iff *predicate_id*
    is one of `CONNECTION_IDENTIFIER_PREDICATES` AND at least one of *flags*
    is in `DEFEATING_FLAGS`. A claim about an unrelated predicate (e.g.
    `P.COOKIE_CATEGORY_DISCLOSED`) is never defeated by wording vagueness —
    the table in Analysis 5 §6.5.6 is scoped to connection/identifier tests
    only.
    """
    if predicate_id not in CONNECTION_IDENTIFIER_PREDICATES:
        return False
    return bool(frozenset(flags) & DEFEATING_FLAGS)


__all__ = [
    "CONNECTION_IDENTIFIER_PREDICATES",
    "DEFEATING_FLAGS",
    "LEXICON",
    "VAGUENESS_CODES",
    "confirm_model_flag",
    "detect_vagueness_flags",
    "is_defeating",
]

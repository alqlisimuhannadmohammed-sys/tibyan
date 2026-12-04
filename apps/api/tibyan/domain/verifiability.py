"""Verifiability-class (A/B/C/D) assignment, per
Analysis/Detailed Analysis 2.txt §3.4.2 (class definitions) and the V0
override rule added by correction C11 (Analysis/Detailed Analysis 5.txt
§6.13):

    "قاعدة تصنيف V0 (أسبق من بقية جدول الفئات): modality in
    {POSSIBILITY, PERMISSION} أو condition in {CONSENT_OPTOUT, USER_SETTING,
    AGE_GATE} => فئة D — لا يُدحض بالسلوك ادعاءٌ لا يلتزم أو شرطه خارج متناول
    المتصفح؛ ويمنع اتساقاً زائفاً."

I13 (`ref.verif_class` C/D must never reach direct/potential/consistent) is
enforced downstream in `tibyan.domain.gates` as a hard early-return, not
here — this module only *assigns* the class from a claim's own fields; it
does not know about events/evidence.

Analysis 4 §5.3(هـ) point 4 says the class is read off "جدول حتمي بدلالة
(الإجراءات، الفئات، المستقبِل، نوع المحمول)" but, unlike the gate pseudocode
in Analysis 5 §6.6 (which is reproduced verbatim), no file read for this
phase spells out that table row-by-row — only the four class *definitions*
and worked examples. The classification below is therefore the most
conservative deterministic reading of those definitions and examples that
could be built without inventing undocumented behaviour; every branch that
is not a literal restatement of the source text is called out in its own
comment and is tracked as doc/DECISIONS.md#D-ENG-B4-2 /
doc/OPEN_QUESTIONS.md for confirmation, not assumed final. Where the
decision is genuinely ambiguous between two classes, this module always
picks the *more* restrictive one (toward C, never toward A) — the
conservative direction given I13's purpose (never let an unobservable
practice masquerade as "consistent").
"""

from __future__ import annotations

from collections.abc import Collection

VerifClass = str  # "A" | "B" | "C" | "D" (ref.verif_class)

# §3.3.6: V0-triggering modality/condition values (C11).
_V0_MODALITIES = frozenset({"POSSIBILITY", "PERMISSION"})
_V0_CONDITIONS = frozenset({"CONSENT_OPTOUT", "USER_SETTING", "AGE_GATE"})

# §3.3.1: data categories explicitly marked "لا نرصدها" / "غير قابلة للرصد"
# (sessions never log in, never submit forms, never request precise
# geolocation — SEC-03) — these can never be class A/B regardless of action.
_UNOBSERVABLE_CATEGORIES = frozenset(
    {"CON.CONTACT", "ACC.PROFILE", "FIN.PAYMENT", "SEN.SPECIAL", "INF.PROFILE", "UGC.CONTENT"}
)

# §3.3.2: actions explicitly marked "غير قابل للرصد" (RETAIN/DELETE/PROFILE/
# PROTECT) — a claim whose *entire* action set is drawn from this set has no
# browser-observable component at all. TRANSFER_XB is explicitly "لا يُرصد،
# وتظهر فقط مؤشرات" (indicator only, Analysis 2 §3.16.3/§3.12) so it is
# treated the same way when it is not accompanied by an observable action.
_UNOBSERVABLE_ACTIONS = frozenset({"RETAIN", "DELETE", "PROFILE", "PROTECT", "TRANSFER_XB"})

# §3.3.1: categories that are directly observable from the browser itself
# (identifiers, device/technical attributes, browsing activity, location
# signals) with no claim about a third party's downstream processing.
_BROWSER_OBSERVABLE_CATEGORIES = frozenset(
    {
        "ID.COOKIE",
        "ID.DEVICE_AD",
        "ID.FINGERPRINT",
        "ID.NETWORK",
        "DEV.TECH",
        "ACT.BROWSING",
        "LOC.APPROX",
        "LOC.PRECISE",
    }
)

# Actions whose effect (transmission to another party) is itself the
# browser-observable event — §3.4.2 class B's own example ("لا نشارك بياناتك
# مع معلنين"). Browser sees the *send*, not what happens to the data after.
_TRANSMISSION_ACTIONS = frozenset({"SHARE", "SELL", "COMBINE"})

# Actions that, combined with browser-observable categories and no
# transmission, describe class A behaviour directly in the browser (§3.4.2
# class A examples: "نستخدم كوكيز تحليلية", "لا نستخدم بصمة المتصفح").
_LOCAL_BEHAVIOUR_ACTIONS = frozenset({"COLLECT", "USE"})


def classify_verifiability(
    *,
    modality: str,
    condition_type: str,
    actions: Collection[str],
    data_categories: Collection[str],
    predicate_id: str | None,
) -> VerifClass:
    """Deterministic A/B/C/D assignment. Rules apply in order; the first
    matching rule wins (V0 is always checked first, per C11's "أسبق من بقية
    جدول الفئات").
    """
    # V0 (C11) — takes precedence over everything else.
    if modality in _V0_MODALITIES or condition_type in _V0_CONDITIONS:
        return "D"

    # A predicate-less / explicitly non-testable claim is never observable.
    if predicate_id == "P.NONE_TESTABLE":
        return "C"

    actions_set = frozenset(actions)
    categories_set = frozenset(data_categories)

    # No action recorded at all: nothing to test against events (conservative
    # default toward C rather than guessing).
    if not actions_set:
        return "C"

    # Every category is explicitly server-side/administrative-only, or every
    # action is explicitly unobservable (and none of the observable-by-
    # transmission actions are also present): class C.
    if categories_set and categories_set <= _UNOBSERVABLE_CATEGORIES:
        return "C"
    if actions_set <= _UNOBSERVABLE_ACTIONS:
        return "C"

    # Transmission to another party is observable at the "send" level, but
    # the claim's downstream purpose/processing is not — class B (§3.4.2's
    # own worked example for this exact case).
    if actions_set & _TRANSMISSION_ACTIONS:
        return "B"

    # Purely local browser behaviour over browser-observable categories only,
    # with no transmission action at all: class A.
    if actions_set & _LOCAL_BEHAVIOUR_ACTIONS and categories_set <= _BROWSER_OBSERVABLE_CATEGORIES:
        return "A"

    # Anything else is a combination the read source material does not spell
    # out explicitly (doc/OPEN_QUESTIONS.md). Conservative default: B, never
    # A — the claim still goes through the full gate (so it can still reach
    # every one of the six verdicts, unlike C), but is never classified as
    # "purely a direct browser behaviour" without that being textually
    # justified above.
    return "B"

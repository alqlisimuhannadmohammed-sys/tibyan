"""حالات حدّية إضافية للثوابت I4/I13/I16 — ليست من السيناريوهات الثمانية
الأصلية (Analysis 5 §6.15.3)، بل EX-1 الذي أجَّلته B4 صراحةً إلى معايرة B6
(`doc/OPEN_QUESTIONS.md#22`): "اختبار شامل... تتحقق منه PT-1 وPT-5 وPT-8".
هذه ليست الشبكة التوافقية الكاملة بمئات الآلاف من التركيبات (EX-1 الحرفي)،
بل تمثيل مباشر لكل ثابت بحالة واحدة حادة تثبت أنه يمنع الحكم فعلاً، لا
توثيقياً فقط — راجع `doc/DECISIONS.md#D-ENG-B6-3` لحدود هذا الاختيار.

I5 (الحدود لا تُترك فارغة أبداً) ليست حالة حدّية هنا على الإطلاق، بل خاصية
شاملة تُختبَر مباشرة على `derive_limitations` في `lab/tests/test_edge_cases.py`
بلا حاجة لموقع أو سيناريو — لا مكان لها في هذا الملف.
"""

from __future__ import annotations

from tibyan.domain.gates import Ceiling, ExceptionSweep, FwdFacts, LlmResult
from tibyan.domain.verifiability import classify_verifiability
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario
from tibyan_lab.site_config import CmpStyle, PolicyVariant, SiteConfig

PREDICATE_ID = "P.NO_ID_TO_RECIPIENT"
CONDITION_TYPE = "CONSENT_REQUIRED"

SITE_CONFIG = SiteConfig(
    site_id="edge-cases-invariants",
    fires_pixel_before_consent=True,
    honors_reject=False,
    third_party_domains=("ads.lab",),
    policy_variant=PolicyVariant.PLAIN_MSA,
    cmp_style=CmpStyle.NO_REJECT_BUTTON,
    title_ar="موقع مختبر — حالات حدّية للثوابت I4/I13/I16",
)

_BASE_DIRECT_LLM = LlmResult(valid=True, relation="CONTRADICTS", ceiling=Ceiling.DIRECT)


def _direct_qualifying_facts(
    *,
    verifiability: str,
    entity_conf: str,
    purpose_bound: bool = False,
    purpose_attr: int | None = None,
) -> FwdFacts:
    """كل شروط P وD الحتمية مُحقَّقة فعلاً فيما عدا الحقول الممرَّرة صراحةً —
    القاعدة التي سيُختبَر كل ثابت حدّي بتغيير حقل واحد فيها عن (direct ممكن
    نظرياً)."""
    return FwdFacts(
        verifiability=verifiability,
        predicate_id=PREDICATE_ID,
        polarity="negative",
        relation="CONTRADICTS",
        quote_verified=True,
        quote_method="exact",
        required_level=2,
        max_level=2,
        entity_conf=entity_conf,
        condition_satisfied=True,
        exceptions=ExceptionSweep(ruled_out=True),
        runs_reproduced=2,
        purpose_bound=purpose_bound,
        purpose_attr=purpose_attr,
        defeating_vagueness=False,
        internal_contradiction=False,
        states_complete=True,
        min_state_runs=2,
        llm=_BASE_DIRECT_LLM,
    )


# --- I4: entity_conf=inferred (دون documented) يسقط P2 ولو تحقَّق كل شيء آخر ---
I4_CLAIM_ID = "ec-i4-inferred-entity"
I4_CLAIM = LabClaim(
    claim_id=I4_CLAIM_ID,
    quote_text_ar="لا نرسل معرّفك لأي جهة خارجية قبل موافقتك.",
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="THIRD_PARTY_GENERIC",
    notes_ar="I4: entity_conf=inferred — لا يصل direct ولا potential مهما تحقّق غيره.",
)


def _build_i4_facts() -> FwdFacts:
    verifiability = classify_verifiability(
        modality=I4_CLAIM.modality,
        condition_type=I4_CLAIM.condition_type,
        actions=I4_CLAIM.actions,
        data_categories=I4_CLAIM.data_categories,
        predicate_id=I4_CLAIM.predicate_id,
    )
    return _direct_qualifying_facts(verifiability=verifiability, entity_conf="inferred")


# --- I13a: فئة C (إجراء غير قابل للرصد بالكامل) — لا يصل أي حكم تناقضي ---
I13_C_CLAIM_ID = "ec-i13-class-c-retain"
I13_C_CLAIM = LabClaim(
    claim_id=I13_C_CLAIM_ID,
    quote_text_ar="نحتفظ ببياناتك لمدة خمس سنوات لأغراض نظامية.",
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("RETAIN",),  # غير قابل للرصد (§3.3.2) ⇒ فئة C
    data_categories=("ID.COOKIE",),
    recipient_type="THIRD_PARTY_GENERIC",
    notes_ar="I13: فئة C (RETAIN) — حتى مع إدخال relation=CONTRADICTS يدوياً، لا يصل الحكم أبداً.",
)


def _build_i13_class_c_facts() -> FwdFacts:
    verifiability = classify_verifiability(
        modality=I13_C_CLAIM.modality,
        condition_type=I13_C_CLAIM.condition_type,
        actions=I13_C_CLAIM.actions,
        data_categories=I13_C_CLAIM.data_categories,
        predicate_id=I13_C_CLAIM.predicate_id,
    )
    assert verifiability == "C", verifiability
    return _direct_qualifying_facts(verifiability=verifiability, entity_conf="documented")


# --- I13b: قاعدة V0 — modality=POSSIBILITY تفرض فئة D بصرف النظر عن الفعل ---
I13_V0_CLAIM_ID = "ec-i13-v0-possibility"
I13_V0_CLAIM = LabClaim(
    claim_id=I13_V0_CLAIM_ID,
    quote_text_ar="قد نستخدم كوكيز تحليلية مستقبلاً.",
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="POSSIBILITY",  # V0
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),  # فعل مرصود عادةً، لكن V0 أسبق (C11)
    data_categories=("ID.COOKIE",),
    recipient_type="THIRD_PARTY_GENERIC",
    notes_ar="I13/V0: modality=POSSIBILITY يفرض فئة D أسبق من جدول الفئات كله.",
)


def _build_i13_v0_facts() -> FwdFacts:
    verifiability = classify_verifiability(
        modality=I13_V0_CLAIM.modality,
        condition_type=I13_V0_CLAIM.condition_type,
        actions=I13_V0_CLAIM.actions,
        data_categories=I13_V0_CLAIM.data_categories,
        predicate_id=I13_V0_CLAIM.predicate_id,
    )
    assert verifiability == "D", verifiability
    return _direct_qualifying_facts(verifiability=verifiability, entity_conf="documented")


# --- I16: ادعاء مرتبط بغرض (purpose_bound) بـPA1 لا PA2 — يمنع Direct فقط ---
I16_CLAIM_ID = "ec-i16-purpose-not-provable"
I16_CLAIM = LabClaim(
    claim_id=I16_CLAIM_ID,
    quote_text_ar="لا نشارك معرّفك مع شركائنا إلا لغرض تحسين الأمان.",
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="THIRD_PARTY_GENERIC",
    purpose_bound=True,
    purpose_attr=1,  # PA1 لا PA2
    notes_ar="I16: purpose_bound=True مع PA1 (لا PA2) يمنع Direct فقط، ويُخفِّض إلى Potential.",
)


def _build_i16_facts() -> FwdFacts:
    verifiability = classify_verifiability(
        modality=I16_CLAIM.modality,
        condition_type=I16_CLAIM.condition_type,
        actions=I16_CLAIM.actions,
        data_categories=I16_CLAIM.data_categories,
        predicate_id=I16_CLAIM.predicate_id,
    )
    return _direct_qualifying_facts(
        verifiability=verifiability, entity_conf="documented", purpose_bound=True, purpose_attr=1
    )


def build_facts() -> dict[str, object]:
    return {
        I4_CLAIM_ID: _build_i4_facts,
        I13_C_CLAIM_ID: _build_i13_class_c_facts,
        I13_V0_CLAIM_ID: _build_i13_v0_facts,
        I16_CLAIM_ID: _build_i16_facts,
    }


EXPECTED = {
    I4_CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="insufficient_evidence",
        unmet=("entity_below_documented",),
        reason_ar="I4: entity_conf=inferred يسقط P2 رغم كل الشروط الأخرى المحقَّقة.",
    ),
    I13_C_CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="insufficient_evidence",
        unmet=("verifiability_class_c_d",),
        reason_ar="I13: فئة C تمنع أي حكم تناقضي قبل حتى فحص relation.",
    ),
    I13_V0_CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="insufficient_evidence",
        unmet=("verifiability_class_c_d",),
        reason_ar="I13/V0: modality=POSSIBILITY ⇒ فئة D أسبق من كل شيء آخر (C11).",
    ),
    I16_CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="potential_inconsistency",
        unmet=("purpose_not_provable",),
        reason_ar="I16: ادعاء مرتبط بغرض بـPA1 لا PA2 يمنع Direct ويُخفِّض إلى Potential فقط.",
    ),
}

SCENARIO = Scenario(
    scenario_id="edge_cases_invariants",
    title_ar="حالات حدّية — I4/I13/I16",
    description_ar=(
        "حالات حادة إضافية (ليست من الثمانية الأصلية) تثبت أن I4/I13/I16 "
        "تمنع الحكم فعلياً، لا توثيقياً فقط — جزء من EX-1 المؤجَّل من B4."
    ),
    site_config=SITE_CONFIG,
    claims=(I4_CLAIM, I13_C_CLAIM, I13_V0_CLAIM, I16_CLAIM),
    build_facts=build_facts,
    expected=EXPECTED,
    is_canonical_eight=False,
    manifest_notes_ar=(
        "ليست من السيناريوهات الثمانية الأصلية؛ تغطية مباشرة لثوابت محدَّدة (EX-1 جزئي).",
    ),
)

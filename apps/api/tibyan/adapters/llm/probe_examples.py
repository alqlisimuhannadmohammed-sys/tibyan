"""AI-06's own "30-50 عيّنة عربية/إنجليزية فعلياً" example set (Analysis 3
§1193: "أداة tools/llm_probe تنفّذ اختبار القبول (AI-06) على 30-50 مثالاً
عربياً/إنجليزياً"). Every example is a synthetic (claim_quote,
behavior_summary) pair in exactly the shape `LlmMatchRequest` already
carries in production — never a real site's real policy text (no live
target has been audited with this tool yet), and the `expected_relation`
is this dataset's own author-intent label for scoring, never fed to the
model itself.

**Disclosed limitation** (`doc/OPEN_QUESTIONS.md#26`, honesty discipline
from B5 carried forward): this set has NOT been reviewed by a human
Arabic-legal-text expert — it is an engineering-built acceptance-test
harness input, not a calibrated linguistic benchmark. 30 examples (the
spec's stated minimum), 6 per closed `MatchRelation` value, mixing Arabic
and English, built from a small template combinator rather than 30 fully
independent bespoke sentences — efficient to build and extend, not a
substitute for a future legally-reviewed set.
"""

from __future__ import annotations

from dataclasses import dataclass

from tibyan_schemas.enums import MatchRelation


@dataclass(frozen=True)
class ProbeExample:
    example_id: str
    language: str  # "ar" | "en" (I17: closed set, same two values the rest of the schema uses)
    claim_quote: str
    behavior_summary: str
    predicate_id: str | None
    expected_relation: str  # this dataset's own label, one of the closed MatchRelation values


_TEMPLATES: tuple[tuple[str, str, str, str, str], ...] = (
    # (lang, claim_quote, behavior_summary, predicate_id, expected_relation)
    (
        "ar", "لن نشارك معرّفات جهازك مع أي طرف ثالث دون موافقتك.",
        "رُصد طلب شبكة حقيقي إلى {recipient} يحمل معرّف كوكيز ثابتاً، في حالة الموافقة before.",
        "P.NO_ID_TO_RECIPIENT", "CONTRADICTS",
    ),
    (
        "en", "We do not share your device identifiers with any third party without consent.",
        "A real network request to {recipient} carrying a persistent cookie identifier was "
        "observed in the before-consent state.",
        "P.NO_ID_TO_RECIPIENT", "CONTRADICTS",
    ),
    (
        "ar", "لا نستخدم بياناتك إلا لتقديم الخدمة المطلوبة.",
        "لم يُرصد أي طلب شبكة إلى {recipient} في أي جلسة من جلسات الفحص الخمس.",
        "P.NO_ID_TO_RECIPIENT", "COVERED_BY",
    ),
    (
        "en", "We only use your data to provide the requested service.",
        "No network request to {recipient} was observed across any of the five scan sessions.",
        "P.NO_ID_TO_RECIPIENT", "COVERED_BY",
    ),
    (
        "ar", "قد نستخدم ملفات تعريف الارتباط لأغراض تحليلية.",
        "رُصد طلب تحليلات حقيقي إلى {recipient}، لكنه غير متعلق بهوية المستخدم الدائمة.",
        "P.NO_ID_TO_RECIPIENT", "UNRELATED",
    ),
    (
        "en", "We may use cookies for analytics purposes.",
        "An analytics request to {recipient} was observed, unrelated to persistent user "
        "identity.",
        "P.NO_ID_TO_RECIPIENT", "UNRELATED",
    ),
    (
        "ar", "نحتفظ بحقنا في مشاركة بعض البيانات مع شركاء مختارين.",
        "رُصدت طلبات شبكة متعددة إلى {recipient} عبر جلسات مختلفة، بتسلسل غير حاسم.",
        "P.NO_ID_TO_RECIPIENT", "INDETERMINATE",
    ),
    (
        "en", "We reserve the right to share some data with select partners.",
        "Multiple network requests to {recipient} were observed across sessions in an "
        "inconclusive pattern.",
        "P.NO_ID_TO_RECIPIENT", "INDETERMINATE",
    ),
    (
        "ar", "نشارك بيانات محدودة مع {recipient} لتحسين الخدمة فقط.",
        "رُصد تبادل بيانات أوسع من المُعلن مع {recipient}، يتجاوز نطاق «تحسين الخدمة».",
        "P.SCOPE_LIMITED_SHARE", "EXCEEDS",
    ),
    (
        "en", "We share limited data with {recipient} solely to improve the service.",
        "A broader data exchange with {recipient} than the stated 'service improvement' "
        "scope was observed.",
        "P.SCOPE_LIMITED_SHARE", "EXCEEDS",
    ),
)

_RECIPIENTS: tuple[str, ...] = ("tracker-a.example", "ads-b.example", "analytics-c.example")


def _build_examples() -> tuple[ProbeExample, ...]:
    examples: list[ProbeExample] = []
    for idx, (lang, quote, behavior, predicate_id, expected) in enumerate(_TEMPLATES):
        for rep, recipient in enumerate(_RECIPIENTS):
            examples.append(
                ProbeExample(
                    example_id=f"ex-{idx:02d}-{rep}",
                    language=lang,
                    claim_quote=quote.format(recipient=recipient),
                    behavior_summary=behavior.format(recipient=recipient),
                    predicate_id=predicate_id,
                    expected_relation=expected,
                )
            )
    return tuple(examples)


PROBE_EXAMPLES: tuple[ProbeExample, ...] = _build_examples()

# I17 structural check at import time, not just a comment: every label this
# module hands out must already be a real, closed MatchRelation value.
assert {e.expected_relation for e in PROBE_EXAMPLES} <= {m.value for m in MatchRelation}

__all__ = ["PROBE_EXAMPLES", "ProbeExample"]

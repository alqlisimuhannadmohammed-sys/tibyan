"""معاملات مولّد مواقع المختبر (LAB-01)، مقتبسة من البنية المقترحة في
`doc/spec/lab-and-benchmark.md` §1 (مسودة غير معتمدة — انظر
`doc/DECISIONS.md#D-ENG-B6-1` لتسجيل كل انحراف فعلي عنها).

هذه ليست قاموساً مغلقاً من التصنيف (I17) — هي معاملات توليد مواقع محض، لا
تُخزَّن في `core.*` ولا تُستهلك من `tibyan.domain`، فلا علاقة لها بـ
`packages/schemas/src/schema/taxonomy/*`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class PolicyVariant(Enum):
    """شكل نص السياسة المُولَّد — لا يغيّر الحقيقة المرجعية، فقط الصياغة
    (فصحى مباشرة مقابل صياغة أطول بفقرات تمهيدية) لاختبار أن المحرك لا يتأثر
    بطول النص نفسه."""

    PLAIN_MSA = "plain_msa"
    VERBOSE_MSA = "verbose_msa"


class CmpStyle(Enum):
    """نمط ظهور بانر الموافقة المحاكى بنياً فقط (بلا مسح لأي منتج تجاري
    فعلي — يحظر البرومبت الرئيسي §5.3 ذلك صراحة). الأسماء هنا وصفية عامة،
    لا أسماء منتجات."""

    SIMPLE_ACCEPT_REJECT = "simple_accept_reject"
    REJECT_BEHIND_SETTINGS = "reject_behind_settings"
    NO_REJECT_BUTTON = "no_reject_button"


@dataclass(frozen=True)
class SiteConfig:
    """معاملات موقع مختبر واحد. `third_party_domains` دائماً نطاقات `*.lab`
    فقط (`tibyan_lab.capability.is_lab_host` يُحقِّق هذا في `generator.py`
    قبل الكتابة إلى القرص — لا اعتماد على انضباط المستدعي وحده)."""

    site_id: str
    fires_pixel_before_consent: bool
    honors_reject: bool
    third_party_domains: tuple[str, ...]
    policy_variant: PolicyVariant = PolicyVariant.PLAIN_MSA
    cmp_style: CmpStyle = CmpStyle.SIMPLE_ACCEPT_REJECT
    title_ar: str = "موقع تجريبي اصطناعي"
    extra_notes_ar: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        from tibyan_lab.capability import is_lab_host

        for domain in self.third_party_domains:
            if not is_lab_host(domain):
                raise ValueError(
                    f"{domain!r} ليس نطاق *.lab — مواقع المختبر لا تذكر أي نطاق حقيقي (LAB-03)."
                )


__all__ = ["CmpStyle", "PolicyVariant", "SiteConfig"]

"""علم القدرة (`capabilities.lab_mode`) — Analysis/Detailed Analysis 3.txt §"وضع
المختبر (Lab Mode)": "إعداد بُنيَ في بيئة العقدة (متغير بيئة)، ولا يُطلب عبر
الـ API في الإنتاج. تنفّذ العقدة مهام `mode='lab'` فقط إن كانت
`capabilities.lab_mode=true`، وعقدة الإنتاج السعودية `false`."

**B7 ملاحظة انتقال (`doc/DECISIONS.md#D-ENG-B7-1`):** المنطق الفعلي
(المتغيرات، الدوال، الاستثناءات) انتقل إلى `tibyan_common.lab_mode` — المصدر
الوحيد للحقيقة الآن، يستورده كل من هذا الملف و`apps/scanner` دون أن يستورد
الأخير من `tibyan_lab` (ممنوع بعقد `.importlinter#production-never-imports-
lab`). هذا الملف يبقى موجوداً **بلا تغيير في الواجهة العامة** (نفس الأسماء،
نفس السلوك) حتى لا تحتاج أي مستدعٍ من B6 (الاختبارات، `site_config.py`)
لتعديل سطر واحد.
"""

from __future__ import annotations

from tibyan_common.lab_mode import (
    LAB_MODE_ENV_VAR,
    LabModeDisabledError,
    NotALabHostError,
    is_lab_host,
    lab_mode_enabled,
    require_lab_mode,
    require_lab_target,
)

__all__ = [
    "LAB_MODE_ENV_VAR",
    "LabModeDisabledError",
    "NotALabHostError",
    "is_lab_host",
    "lab_mode_enabled",
    "require_lab_mode",
    "require_lab_target",
]

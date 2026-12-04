# Phase 4 — نتائج حقيقية (3 مواقع، بعد النشر)

| موقع | audit_id | ثوانٍ | ادعاءات | لها predicate | توزيع الأحكام | أسباب insufficient |
|---|---|---|---|---|---|---|
| un.org | `02ee7fff-6c48-4a65-b573-020a912e5429` | 160 | 32 | 16 (50%) | ambiguous_disclosure×4, insufficient_evidence×12 | class_c_d×10, condition_not_satisfied×2, single_run×2, level_below_required×1 |
| google.com | `f2f048af-3c97-4d24-aa01-ce4006c745d7` | 161 | 25 | 6 (24%) | insufficient_evidence×6 | class_c_d×6 |
| wikipedia.org | `e647a377-3c36-46ce-b5ff-fa0d0e3849fe` | 117 | 9 | 3 (33%) | insufficient_evidence×3 | class_c_d×2, condition_not_satisfied×1, single_run×1 |

لا `direct_contradiction`/`potential_inconsistency`/`consistent` ظهر لأي من الثلاثة — صادق: لا
محمول جديد يُنتج هذه الأحكام أُضيف فعلياً هذه الجولة (Phase 1 وسّع فقط متى يُسنَد
`P.NO_ID_TO_RECIPIENT` الموجود أصلاً؛ `P.RECIPIENT_DISCLOSED` تخطّيناه بصراحة).

## ما تبقى "أدلة غير كافية" ولماذا (حقيقي، بالكود)

- **`verifiability_class_c_d`** (الأغلبية الساحقة): ادعاءات فئة C/D بتصميم I13 — تشفير داخلي، مدة
  احتفاظ، ضوابط موظفين، إلخ. لا تصل أبداً لحكم آخر مهما تحسّن الإسناد.
  وعود/أذونات غير قابلة للرصد من المتصفح.
- **`condition_not_satisfied`**: الادعاء له predicate لكن حالة الموافقة المطلوبة لم تُختبَر فعلياً
  في هذا الفحص (فحص `before` فقط اليوم، لا أتمتة رفض/قبول).
- **`single_run`**: ظاهرة رُصدت مرة واحدة فقط، لا في جلستين مستقلتين كما يتطلب §6.4.
- **`level_below_required`**: دليل رُصد فعلاً لكن بمستوى أقل من الحد المطلوب لهذا المحمول.

## ما تحسَّن فعلياً مقابل ما لم يتغيّر

- نسبة الإسناد (claims with_predicate) لم تتجاوز 50% حتى بعد Phase 1 — لأن إضافتنا الوحيدة
  (`CONTRACT_NECESSITY`) نمط ضيق واحد فقط؛ الفجوة الأكبر (ادعاءات COLLECT/USE عامة بلا
  `ID.COOKIE`) تبقى بلا predicate كما وثّق Phase 0/1.
- الزمن (117–161 ثانية) ضمن هدف ≤180 نموذجي للثلاثة.
- عدد الادعاءات المستخرَجة (9–32) واقعي ومطابق لحجم كل سياسة؛ لا دليل على مشكلة استخراج بعد
  إصلاح دائرة التحكم.

## ما لم يُنفَّذ هذه الجولة (صريح)

- `P.RECIPIENT_DISCLOSED` و`P.NO_CROSS_SITE_ID`: لم يُبنيا (راجع `phase1-decision.md`).
- Phase 3 (الوضعية الأمنية المرصودة: HTTPS/HSTS/أعلام الكوكيز): لم يُنفَّذ إطلاقاً (راجع
  `phase3-decision.md`) — البيانات غير مُجمَّعة اليوم.
- لا لقطة شاشة إضافية أُخذت هذه الجولة (ميزانية رموز ضيقة) غير واحدة مرفقة سابقاً من POLISH-3.

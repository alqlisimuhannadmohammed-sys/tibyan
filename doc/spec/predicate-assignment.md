# مواصفة إسناد المحمول (Predicate Assignment, PA) — مسودة

**حالة هذا الملف: معتمدة مؤقتاً من قائد المشروع 2026-11-27، قابلة للنقض من
المالك (`doc/DECISIONS.md#D-OWNER-10`).** كانت "مسودة (نقطة توقف 5، مهمة
B29 Part B3)" حتى قرار المالك هذا، الذي صحّح أيضاً القاعدة 3 أدناه (نفي مطلق
+ `NONE`). `Analysis/Detailed Analysis 4.txt` يشير حرفياً
(حوالي السطر 101) إلى هذا المسار كمصدر "الجدول الكامل مع اختبارات" لكنه لم
يُكتب قط قبل هذه الجلسة — `apps/api/tibyan/adapters/db/taxonomy_seed.py`
(`PREDICATE_SPECS`) يسجّل هذه الفجوة صراحة منذ B3: "الخمسة الأخرى... متروكة
عمداً بلا بذر — `doc/OPEN_QUESTIONS.md` يتتبّع هذا كمعلَّق لـ
`doc/spec/predicate-assignment.md` (موعود صراحة، لم يُكتب بعد)".

## ما هو حاسم (مبني على نص صريح، لا اختراع)

`ref.predicate_specs` اليوم يحوي 4 صفوف فقط من أصل 10 أكواد
`testable-predicates.schema.json`:

| `predicate_id` | `required_level` | `states_rule` |
|---|---|---|
| `P.NO_ID_TO_RECIPIENT` | 2 | before, after_reject, reload_after_reject, after_withdraw |
| `P.NO_CONN_BEFORE_CONSENT` | 1 | before |
| `P.COOKIE_CATEGORY_DISCLOSED` | 1 | before, after_reject, reload_after_reject, after_accept, after_withdraw |
| `P.NONE_TESTABLE` | (لا ينطبق) | (لا ينطبق) |

الستة الباقية (`P.NO_ID_AFTER_REJECT`, `P.RECIPIENT_DISCLOSED`,
`P.STOPS_AFTER_WITHDRAW`, `P.NO_CROSS_SITE_ID`, `P.NO_FINGERPRINTING`,
`P.CONSENT_HONORED`) **ليس لها required_level/states_rule مبذورة إطلاقاً** —
إسنادها لادعاء حقيقي الآن سيُفشل `evaluate_predicate` بـ
`PredicateNotSpecifiedError` (`doc/DECISIONS.md#D-ENG-B3-5`). لذا هذه
المسودة **لا** تُسنِد أياً منها — أي ادعاء لا يطابق أحد الأنماط الأربعة أدناه
حرفياً يبقى **بلا محمول مُسنَد** (`core.claim_predicates` بلا صف له)، وهذا
**ليس خطأ** حسب نص المهمة B29 نفسه: "ادعاء بلا محمول مبذور ← يبقى فئة C/D
(verifiability) فلا يصل Direct/Potential/Consistent (I13)، وليس خطأً ولا
يُسقط التدقيق".

## الجدول الحرفي (من `Analysis/Detailed Analysis 4.txt` حوالي السطر 101،
غير حصري بنص الأنالِزِز نفسه)

| الشرط | المحمول |
|---|---|
| نفي + `SHARE/SELL/COLLECT` + `ID.*`/`ACT.BROWSING` + مستقبِل محدد النوع + `CONSENT_REQUIRED` | `P.NO_ID_TO_RECIPIENT` |
| نفي + تحميل/اتصال بمتتبعات + `CONSENT_REQUIRED` | `P.NO_CONN_BEFORE_CONSENT` |
| إثبات: «نستخدم كوكيز التحليلات» | `P.COOKIE_CATEGORY_DISCLOSED` |
| نفي مطلق + `NONE`/`CONTRACT_NECESSITY` | `P.NO_ID_TO_RECIPIENT` (مستوى 2، كل الحالات) |
| `RETAIN/DELETE/PROTECT` أو فئات غير مرصودة | `P.NONE_TESTABLE` |

## القاعدة الحتمية المُنفَّذة فعلياً (`tibyan.domain.predicate_assignment`)

ترجمة حرفية للجدول أعلاه إلى حقول مغلقة فعلية
(`polarity`/`condition_type`/`actions`/`data_categories`/`verifiability` —
الأخير محسوب أصلاً بـ`classify_verifiability`، لا حساباً جديداً):

1. **`verifiability == "C"`** (فئات/أفعال غير قابلة للرصد، يشمل حرفياً
   `RETAIN`/`DELETE`/`PROTECT`) ← `P.NONE_TESTABLE`.
2. **إثبات (`affirmative`) + `ID.COOKIE` ضمن `data_categories` + فعل
   `COLLECT`/`USE`** ← `P.COOKIE_CATEGORY_DISCLOSED` (تجسيد حرفي لمثال
   «نستخدم كوكيز التحليلات»).
3. **نفي (`negative`) + `condition_type in ("NONE", "CONTRACT_NECESSITY")`**
   (نفي مطلق بلا شرط، أو نفي باستثناء «ما يلزم تنفيذاً للعقد» — الاستثناء
   يضيّق متى يُسمح بالمشاركة، لا ما إذا كان الاختبار المرصود من المتصفح
   ينطبق) **و**تقاطعت `actions` مع `{COLLECT, SHARE, SELL, TRANSFER_XB}` ←
   `P.NO_ID_TO_RECIPIENT` (مستوى 2). **VERDICT-POWER phase 1:** أضيف
   `CONTRACT_NECESSITY` لنفس الفرع بعد رصد ادعاء حقيقي حي (un.org، "We do
   not regularly share any personal data ... to any third party") من فئة B
   سقط بلا إسناد رغم كونه قابلاً للرصد تماماً مثل النفي المطلق. **قرار قائد
   المشروع 2026-11-27
   (`doc/DECISIONS.md#D-OWNER-10`):** الصياغة الأصلية (قبل هذا القرار)
   كانت تُسند `P.NO_ID_TO_RECIPIENT` لأي نفي مطلق بصرف النظر عن الفعل
   المذكور — هذا كان يُفرط في الإسناد لادعاء مثل «لا نحتفظ ببيانات التحليل
   أبداً» (فعل `RETAIN`، لا نقل بيانات لجهة أصلاً). الشرط الإضافي يطابق
   حرفياً نفس شرط الفرع 4 أدناه (نقل فعلي)، فلا يُسنَد المحمول إلا حين
   الادعاء فعلاً عن نقل/مشاركة/جمع/نقل عابر للحدود. نفي مطلق بفعل آخر
   (`RETAIN`/`DELETE`/`PROTECT`/إلخ بلا نقل) ← **بلا إسناد** الآن.
4. **نفي + `condition_type == "CONSENT_REQUIRED"`**:
   - إن تقاطعت `actions` مع `{COLLECT, SHARE, SELL, TRANSFER_XB}` **و**
     `data_categories` مع `{ID.COOKIE, ID.DEVICE_AD, ID.FINGERPRINT,
     ID.NETWORK, ACT.BROWSING}` ← `P.NO_ID_TO_RECIPIENT` (مستوى 2: تطابق
     حرفي مع «ID.*/ACT.BROWSING + مستقبِل محدد النوع»).
   - وإلا إن تقاطعت `actions` مع نفس مجموعة النقل أعلاه **بلا** أي
     `data_categories` معلَنة (ادعاء عن مجرد الاتصال/التحميل، لا عن بيانات
     محدَّدة) ← `P.NO_CONN_BEFORE_CONSENT` (مستوى 1).
   - غير ذلك ← **بلا إسناد** (غموض حقيقي بين النمطين الأول والثاني يتجاوز
     ما يحسمه المثال غير الحصري — لا تخمين).
5. أي حالة أخرى (مثلاً نفي بشرط غير `NONE`/`CONSENT_REQUIRED`، أو إثبات غير
   متعلق بالكوكيز) ← **بلا إسناد**.

## ما تبقى مفتوحاً للمالك (غير مبني هنا، يحتاج قراراً صريحاً)

- تعريف `required_level`/`states_rule` للأكواد الستة غير المبذورة أصلاً —
  شرط أساسي قبل إسنادها لأي ادعاء مهما كانت دقة PA.
- تمييز أدق بين `P.NO_ID_TO_RECIPIENT` و`P.NO_CONN_BEFORE_CONSENT` عند تقاطع
  غامض (البند 4 أعلاه) — يحتاج مثالاً حرفياً إضافياً من Analysis أو قراراً
  صريحاً، لا تخميناً هندسياً.
- مطابقة `recipient_types`/`recipient_scope` الفعلية للادعاء (بند «مستقبِل
  محدد النوع» في الصف الأول) — غير مُستعملة في القاعدة أعلاه لأن النموذج (B1)
  لا يُضمَن أن يملأها دائماً؛ إضافتها شرطاً إضافياً لاحقاً يحتاج تأكيداً أن
  غيابها لا يُسقط إسناداً صحيحاً خطأً.

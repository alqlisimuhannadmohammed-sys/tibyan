# vagueness-relevance.md — جدول الغموض المُبطل `defeating_vagueness` (POL-08)

**لماذا هذا الملف كُتب الآن (B17) لا قبله:** `doc/spec/gates.md` (B4) أشار إليه كجدول "ابتدائي يُعاير"
لحساب `FwdFacts.defeating_vagueness`، لكنه لم يُكتب فعلياً — `tibyan.domain.gates` استهلك الحقل كبوليانية
جاهزة منذ B4 (`decide_forward`'s `if f.defeating_vagueness`), و`tibyan.worker.stages.run_gate` كان
يمرر `defeating_vagueness=False` ثابتاً دائماً (لا كاشف حقيقي). هذا الملف + `tibyan.domain.vagueness`
(B17) يغلقان تلك الفجوة: أول كاشف حقيقي لأعلام الغموض من نص الاقتباس الفعلي.

## 1. المصدر

Analysis/Detailed Analysis 5.txt §6.5.6 (الجدول الحرفي) + Analysis/Detailed Analysis 4.txt §5.3هـ
نقطة 4 ("القاعدة المعجمية أولاً. علم النموذج يُحتفظ به فقط إن وُجد نص محفِّزه حرفياً داخل الاقتباس").

## 2. قاموس أعلام الغموض (مغلق، I17 — `packages/schemas/src/schema/taxonomy/vagueness-codes.schema.json`)

ثمانية أعلام: `V.HEDGE`، `V.UNDEF_PARTNER`، `V.OPEN_LIST`، `V.OPEN_PURPOSE`، `V.TEMPORAL`،
`V.UNILATERAL`، `V.DISCRETION`، `V.GENERIC_TEMPLATE`. لا كود جديد يُخترع هنا.

## 3. أيّ الأعلام تُبطل `محمولات الاتصال/المعرّفات` (`defeating_vagueness = True`)

من الجدول الحرفي (Analysis 5 §6.5.6):

| علَم الغموض | مُبطِل؟ |
|---|---|
| `V.HEDGE` | نعم |
| `V.DISCRETION` | نعم |
| `V.UNDEF_PARTNER` | نعم |
| `V.OPEN_LIST` | نعم |
| `V.OPEN_PURPOSE` | نعم |
| `V.TEMPORAL` | لا |
| `V.UNILATERAL` | لا |
| `V.GENERIC_TEMPLATE` | لا |

`DEFEATING_FLAGS` في `tibyan.domain.vagueness` = `{V.HEDGE, V.DISCRETION, V.UNDEF_PARTNER, V.OPEN_LIST, V.OPEN_PURPOSE}`.

## 4. ما هي "محمولات الاتصال/المعرّفات"؟ (قرار هندسي B17، `doc/DECISIONS.md#D-ENG-B17-1`)

Analysis 5 §6.5.6 تستعمل العبارة بلا قائمة محمولات حرفية مرفقة. هذه الجلسة تفسّرها حرفياً بدلالة
اسم المحمول نفسه من `testable-predicates.schema.json` (القاموس المغلق الوحيد المتاح، I17 — لا اختراع):
كل محمول اسمه يتضمن "CONN" (اتصال) أو "ID" (معرّف):

- `P.NO_CONN_BEFORE_CONSENT` (اتصال)
- `P.NO_ID_TO_RECIPIENT`, `P.NO_ID_AFTER_REJECT`, `P.NO_CROSS_SITE_ID`, `P.NO_FINGERPRINTING` (معرّفات)

**مستبعَد صراحة** (ليست عن اتصال/معرّف): `P.RECIPIENT_DISCLOSED`، `P.COOKIE_CATEGORY_DISCLOSED`،
`P.STOPS_AFTER_WITHDRAW`، `P.CONSENT_HONORED`، `P.NONE_TESTABLE` (تُعالَج أصلاً قبل هذا الفرع في البوابة، I13).

هذا تفسير هندسي معلَن لا نص تحليل حرفي — **ابتدائي يُعاير** (نفس عبارة `gates.md`)، قابل للمراجعة إن
ظهر نص تحليل لاحق أدق.

## 5. المعجم المعجمي (عربي/إنجليزي) — ابتدائي، يُعاير (B17، لا قائمة حرفية في التحليل)

كل علَم له عبارات محفِّزة حرفية (substring)، تُطابَق بعد تطبيع مسافات بسيطة (lowercase للإنجليزية،
بلا تطبيع عربي إضافي — المطابقة على `quote_text` الحرفي كما يَرِد، لتفادي أي قفزة عن التحقق الحرفي I2):

| العلَم | أمثلة عربية | أمثلة إنجليزية |
|---|---|---|
| `V.HEDGE` | قد، ربما، يجوز أن، من الممكن | may, might, could, possibly |
| `V.DISCRETION` | وفق تقديرنا، حسب تقديرنا المطلق، نحتفظ بحق تحديد | at our sole discretion, as we deem appropriate, in our discretion |
| `V.UNDEF_PARTNER` | شركاؤنا، أطراف أخرى، جهات خارجية (بلا تسمية) | our partners, third parties, affiliates (unnamed) |
| `V.OPEN_LIST` | وما شابه، على سبيل المثال لا الحصر، وغيرها | including but not limited to, and others, such as |
| `V.OPEN_PURPOSE` | أغراض تجارية أخرى، أغراض متنوعة | for other business purposes, for various purposes |
| `V.TEMPORAL` | لمدة غير محددة، حسب الحاجة | for an undetermined period, as needed |
| `V.UNILATERAL` | نحتفظ بحق تعديل هذه السياسة في أي وقت دون إشعار | we may change this policy at any time without notice |
| `V.GENERIC_TEMPLATE` | (لا كاشف معجمي موثوق اليوم — يُترك فارغاً عمداً، `doc/OPEN_QUESTIONS.md`) | idem |

القائمة الكاملة الحرفية في `tibyan.domain.vagueness.LEXICON` (كود، لا نثر) — هذا الجدول ملخّص توثيقي فقط.

## 6. قاعدة "تأكيد علَم النموذج" (Analysis 4 §5.3هـ.4)

حين يصل استخراج LLM حقيقي (محجوب اليوم بنفاد الرصيد، `doc/OPEN_QUESTIONS.md#37`)، أي علَم يقترحه
النموذج **لا يُعتمد** إلا إذا وُجد نص محفِّزه حرفياً داخل الاقتباس — `tibyan.domain.vagueness.
confirm_model_flag(flag, trigger_text, quote_text)` يُنفّذ هذا التحقق الحرفي (substring)، بلا أي
اعتماد على ثقة النموذج (I6/I12 لا علاقة لهما، لكن المبدأ نفسه: القاعدة المعجمية تتغلب دائماً).

## 7. الحدود المُعلَنة

- المعجم أحادي اللهجة (فصحى + إنجليزية عامة)، لا يغطي كل لهجة/صياغة قانونية محتملة — **ابتدائي يُعاير**
  (نفس تحفظ `gates.md` على عتبة 0.92 وقائمة الأعلام المُسقِطة).
- `V.GENERIC_TEMPLATE` بلا كاشف معجمي حقيقي اليوم (يحتاج مقارنة مع نصوص قوالب معروفة، خارج نطاق B17
  المعجمي الصرف) — العلم موجود في القاموس المغلق لكنه لا يُنتَج أبداً من `detect_vagueness_flags` اليوم،
  مُفصَح عنه صراحة، لا مُخترَع.

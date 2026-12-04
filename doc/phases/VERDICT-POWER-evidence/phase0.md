# Phase 0 — قياس أنماط الادعاءات (بيانات حقيقية، لا تخمين)

مصدر البيانات: استعلام مباشر على `core.claims` / `core.claim_predicates` / `core.verdicts` لثلاثة
تدقيقات حقيقية منجزة:

- un.org — `33f65f19-04a2-4443-b76c-bf7c4324f1eb` (34 ادعاءً)
- google.com — `37a985a2-be50-4433-884a-5de19c99ee93` (14 ادعاءً، سياسة فرنسية)
- gov.sa (وزارة الصحة) — `e08fcb3d-a3e3-4b10-97c2-9a491170f8d7`

## النمط الأعلى: فئة A/B بلا predicate (فجوة إسناد، لا فجوة أدلة)

### un.org — 8 من 10 ادعاءات A/B بلا predicate
| polarity | condition_type | actions | مثالان |
|---|---|---|---|
| negative | **CONTRACT_NECESSITY** | SHARE | "We do not regularly share any personal data collected on the UN website to any third party" |
| negative | NONE | COMBINE | "Your IP address is not connected with any personal data." |
| negative | NONE | COLLECT | "In general, you can browse a UN website without telling us who you are..." |
| affirmative | CONSENT_REQUIRED | COLLECT | "Providing personal data on a UN website is optional." / "UN websites only collect personal data with your knowledge." |
| affirmative | DEIDENTIFIED | COLLECT | "Our systems automatically gather some anonymous information about visitors..." |
| affirmative | NONE | USE/USE+PROFILE | "Information such as the IP address..." / "Helping you quickly find information..." |

**السبب الجذري المؤكَّد من الكود (`predicate_assignment.py`):** الدالة تتعامل فقط مع
`condition_type in ("NONE", "CONSENT_REQUIRED")` للسالب، وتتعامل فقط مع `ID.COOKIE` للموجب — أي
`condition_type` آخر (مثل `CONTRACT_NECESSITY`، `LEGAL_OBLIGATION`، `DEIDENTIFIED`) أو أي فعل موجب
غير مرتبط بـ`ID.COOKIE` يسقط فوراً لـ `None`، بصرف النظر عن كون الادعاء من فئة A/B القابلة للرصد.

### google.com — 6 من 7 ادعاءات B بلا predicate
نفس النمط: `SHARE`/`SHARE+TRANSFER_XB` موجب بلا `ID.COOKIE`، و`COLLECT/USE/PROTECT` عامة — لا شيء
منها يطابق فرع `ID.COOKIE` الوحيد المتاح للموجب.

### gov.sa — 9 من 9 ادعاءات B بلا predicate (0%)
كل ادعاءات B هنا `COLLECT`/`USE`/`SHARE+TRANSFER_XB` بفئات بيانات عامة (`OTHER`, `CON.CONTACT`,
`LOC.APPROX`) — لا شيء منها `ID.COOKIE`. **هذا الموقع تحديداً يفضح الفجوة بالكامل: صفر من ادعاءات
B الموجبة وصلت لأي بوابة حكم.**

## النمطان القابلان للتنفيذ ضمن نطاق Phase 1 المصرَّح به

1. **`condition_type == "CONTRACT_NECESSITY"` مع فعل سالب لنقل بيانات (SHARE/SELL/...)** — نفس منطق
   فرع `NONE` تماماً (استثناء تعاقدي لا يغيّر الاختبار الملاحظ: "عدم مشاركة طرف ثالث"). امتداد آلي
   بسيط على `assign_predicate`، بلا predicate جديد.
2. **ادعاءات SHARE/SELL الموجبة** (تسمية جهة متلقية أو مشاركة عامة) **مقارنة بجهات الطرف الثالث
   المرصودة فعلياً** (`core.event_analysis`/`party_relation`، البيانات التي يبنيها
   `_build_what_we_observed` بالفعل لكل تدقيق) — هذا هو `P.RECIPIENT_DISCLOSED` المطلوب في
   Phase 1، ومدعوم ببيانات مُجمَّعة فعلاً اليوم.

## ما لا يمكن إصلاحه ضمن الصلاحية المحدودة لـ Phase 1 (صادق، بلا تخمين)

- أغلب فجوة gov.sa (`COLLECT`/`USE` لفئات بيانات عامة كالهوية الوطنية والحالة الاجتماعية) **لا
  predicate قائم أو مسموح إضافته هذه المرحلة يغطيها** — هذه ادعاءات عن *ما يُجمَع*، لا عن *مع من
  يُشارَك* أو *هل يُنقَل قبل الموافقة*؛ لا بيانات مرصودة اليوم تقارن "البيانات المعلَنة" بـ"البيانات
  المرصودة فعلياً من المتصفح" على مستوى الحقل. تبقى بلا predicate بصدق، لا إخفاء.
- `negative COMBINE` ("IP address is not connected with any personal data") يطابق فكرة
  `P.NO_CROSS_SITE_ID` المذكورة في الطلب، **لكن لا بيانات ربط عبر-المواقع (cross-site correlation)
  مُجمَّعة فعلياً اليوم** (راجع Phase 1 أدناه) — يبقى بلا predicate بصدق.
- `CONSENT_REQUIRED`/`DEIDENTIFIED` الموجبة بلا `ID.COOKIE` (مثل "anonymous information"،
  "collect with your knowledge") لا تطابق أياً من الاثنين الجديدين المصرَّح بهما (`P.RECIPIENT_DISCLOSED`،
  `P.NO_CROSS_SITE_ID`) — تبقى بلا predicate.

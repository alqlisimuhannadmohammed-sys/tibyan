# تقرير المرحلة B29 — Policy Acquisition (F3) + E1 Claim Extraction (F4) + دقّة المطابقة

**التاريخ:** 2026-11-27. لم يُكتب هذا الملف في جلسة B29 نفسها (قيد الوقت) — يُكتب الآن
ضمن مهمة B30 §0a كما طُلب، من سجل `doc/STATE.md`'s "آخر عمل (B29...)" الفعلي لتلك الجلسة
بلا أي تعديل جوهري على ما حدث فعلاً.

## Part A ☑ — Policy Acquisition (F3)، مكتملة ومُختبَرة بالكامل

`fetch_policy` حقيقي الآن بدل "خام عمداً" (B28): اكتشاف رابط السياسة من الصفحة الرئيسية
عند غياب `policy_url` (`tibyan_common.policy_link_lexicon`، معجم ar/en منقول حرفياً من
`apps/extension/src/core/lexicon.ts`)، جلب بـ`guarded_fetch` ثم سقوط حقيقي لمتصفح Chromium
(`capture.browser_session.render_page_html`) عند اكتشاف قالب JS فارغ
(`tibyan_common.html_to_text.looks_js_rendered`)، سقف حجم استجابة 10MB
(`fetch_gate.guarded_fetch`)، رفض PDF صادق (`policy_format_unsupported`)، تحويل HTML→نص
نظيف (`beautifulsoup4`/`soupsieve`، MIT، `doc/licenses.md`)، اكتشاف لغة حتمي بنسبة الأحرف.
`policy_text` المُرسَل من المستخدم يتجاوز الماسح كلياً (`source='user_text'`). `run_validate_target`
لم يعد يشترط `claim` حين غيابه كلياً من `scan_profile` (مسار E1). **الأدلة:** 20 وحدة نقية +
6 Chromium حقيقية + 4 DB حقيقية + اختبار عملية-إلى-عملية رابع (`test_b28_process_e2e.py::test_d`).

## Part B ☑ — E1 Claim Extraction (F4)، مكتملة بحدودها المُفصَحة

`LLMProvider.extract_claims` واجهة جديدة (Gemini/DeepSeek/Grok/Fake/Replay) +
`FallbackLLMClient.run_extraction`. `run_extract_claims` الحقيقي: تقسيم
(`domain.segmentation.segment_document`)، سقف 40 مقطعاً، تحقق حرفي للاقتباس
(`quote_method='exact'` فقط)، لا `failed` أبداً (`degraded` فقط). **إسناد المحمول (PA)
☑ كمسودة محدودة النطاق صراحة (نقطة توقف 5 — عولجت في B30 §0b):**
`doc/spec/predicate-assignment.md` (جديد) + `tibyan.domain.predicate_assignment.assign_predicate`
يُسنِد حتمياً فقط الأربعة المحمولات المبذورة فعلياً. `run_match`/`run_gate` ☑ مُعمَّمان لـN ادعاء
(كانا `LIMIT 1` منذ B8). **العائق الحقيقي:** القبول الحي المطلوب حرفياً نُفِّذ فعلاً
(`test_b29_e1_live_llm_acceptance.py`, `TIBYAN_RUN_LIVE_LLM=1`) — **الثلاثة مزوّدين معطَّلون
حياً** (Gemini 503 ازدحام، DeepSeek/Grok نفاد رصيد) — عائق مُسجَّل صراحة، لم يُستبدَل بـFake.

## Part C ☑ — دقّة المطابقة، ثغرة B28 §5-A مُغلَقة

`tibyan.domain.recipient_match.event_matches_claim_recipient` (نقي): يستبعد الطرف الأول
حتماً، ثم يطابق نوع المستقبِل الفعلي. استثناء مُفصَح: ادعاء بلا `recipient_scope`/
`recipient_types` معلَن ← `THIRD_PARTY_GENERIC` (توافق خلفي ضروري). سيناريوهان حقيقيان
(DB-wiring فقط، **ليسا موقعَي مختبر HTML جديدين كاملين** — تقليص نطاق مُفصَح بسبب الوقت،
عولج في B30 §4): (أ) طرف أول فقط ← لا Direct، (ب) طرف ثالث مستوى≥2 ← Direct. صفر انحدار
على الثمانية القديمة.

## الانحدار الكامل (كما سُجِّل في تلك الجلسة)

`PYTHONUTF8=1 uv run pytest -q -m "not live_llm"`: **4078 يمر + 5 مُستبعدة (الخامس هو اختبار
القبول الحي نفسه) + 5 فشلاً موجوداً مسبقاً بالضبط (`routes_audits.py` غير مودَع من جلسة
2026-11-25، خارج نطاق B29، لم يُلمَس — عولج لاحقاً في B30 §2/§3) + 13 عطلاً بيئياً سابق
الوجود غير مرتبط**. `ruff`/`mypy`/`lint-imports` نظيفة.

## العائق الرئيسي لهذه المرحلة

**لا مزوّد LLM حي متاح** (Gemini/DeepSeek/Grok الثلاثة معطَّلون وقت التشغيل) — Part B
بُنيت ومُختبَرة بالكامل بمزوّد Fake/Replay، والقبول الحي الحقيقي شُغِّل ووثَّق فشله الصادق
بدل تلفيق نجاح. **مسودة PA (نقطة توقف 5)** — جدول غير حصري في Analysis، أربعة محمولات فقط
من عشرة مبذورة أصلاً؛ عولجت رسمياً بموافقة قائد المشروع في B30 §0b (`doc/DECISIONS.md#D-OWNER-10`).
**تقليص نطاق (ب) في Part C** — سيناريوهان DB-wiring فقط، لا موقعا مختبر HTML حقيقيان كاملان
عبر E1 الحقيقي؛ عولج في B30 §4.

# B15b-report.md — المطابقة بمخرجات النموذج (MAT-03) + أداة القبول (AI-06)

**2026-11-21، ◐ جزئية بصدق — الآلية مبنية ومُختبَرة بالكامل، لا تشغيل حي كامل بعد.**

## الفحص الحي (قبل أي بناء)
`GEMINI_API_KEY` **صالح فعلياً** (`GET /v1beta/models` حقيقي ينجح، 200، ~2 ثانية). لكن ستة استدعاءات حقيقية لـ`generateContent` (نموذجا `gemini-flash-latest`/`gemini-3.8-flash`، عميلا httpx/PowerShell) فشلت جميعاً: غالباً `ReadTimeout` (حتى بمهلة 60 ثانية)، ومرة `HTTP 503 "experiencing high demand"` — **مُحمَّل فوق طاقته، لا نافد رصيد ولا مفتاح ميت**، تصنيف جديد ومختلف عن افتراض B12b السابق. `classify_status`/`classify_http_error` الموجودتان صنّفتاه بشكل صحيح `LLMUnavailableError`. DeepSeek (`HTTP 402`) وGrok (`HTTP 403`) لا يزالان نافدي الرصيد فعلياً، مطابقاً لـB12b حرفياً. **لا نجاح استخراج حي تم اليوم** — `doc/OPEN_QUESTIONS.md#37` محدَّث بالتفصيل الكامل.

## المُنجَز
- **MAT-03:** `tibyan.worker.stages.run_gate` يستدعي الآن `tibyan.adapters.llm.client.LLMClient.assess_match` فقط حين تبلغ القواعد الحتمية وحدها `Ceiling.DIRECT` (إشارة موثوقة: `rule_ceiling is DIRECT and "llm_unavailable" in unmet`) — صفر تعديل على `tibyan.domain.gates` (نقاء المجال محفوظ، البنية الموجودة منذ B4/B5 كافية تماماً). خلف علم تفعيل صريح `TIBYAN_LLM_GATE_ENABLED=1` (`_resolve_llm_client`) — بلا الإعلام، صفر خطر شبكي على أي اختبار/CI قائم (`doc/DECISIONS.md#D-ENG-B15b-2`). كل فشل مزوّد (`LLMProviderError`) يُلتقط ويعود `LlmResult(valid=False)` — تنزيل حتمي، لا استثناء يعطّل المراجعة (I1).
- **AI-06:** `tools/llm_probe.py` (CLI) + `tibyan.adapters.llm.probe` (القياس: صحة المخطط، الثبات بين تشغيلتين، تسرّب اقتباسات قانونية I3) + `tibyan.adapters.llm.probe_examples` (30 مثالاً عربياً/إنجليزياً، مبنية بقوالب — مُفصَح عنه، `doc/ASSUMPTIONS.md#A49`). يقيس كل مزوّد مُهيّأ على حدة (لا عبر سلسلة السقوط التلقائي).
- **اختبارات جديدة حقيقية (14):** `test_worker_llm_gate.py` (4)، `test_llm_probe.py` (4)، إضافة اختبار `direct_contradiction` حقيقي + تحديث اختبار قائم في `test_mat_wiring_db.py` (DB حقيقية — Testcontainers)، اختبار حي اختياري جديد في `test_llm_live_smoke.py`. **صفر انحدار حقيقي**: فحص شامل (`pytest -m "not live_llm"`) 3931 نجاح؛ 13 خطأ كلها بيئية سابقة الوجود (قفل صلاحيات مجلد temp في Windows، لا علاقة لها بهذا التغيير — طُولعت مباشرة، تمس ملفات لم تُمس هنا). `ruff`/`mypy`/`lint-imports` (7/7) نظيفة.

## غير مُنجَز (مُفصَح)
`provider_profile.json` الفعلي بأرقام حية (يحتاج مزوّداً مستقراً فعلياً، لم يتوفر اليوم). `TIBYAN_LLM_GATE_ENABLED` غير مُفعَّل في أي بيئة بعد (`doc/ASSUMPTIONS.md#A50`). سلسلة `extract_claims` متعددة الادعاءات تبقى خارج نطاق هذه المرحلة.

## التالي
B18 (تطبيق الويب R2) — غير معطَّلة بهذه المرحلة.

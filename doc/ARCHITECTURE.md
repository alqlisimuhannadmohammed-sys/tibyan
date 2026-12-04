# ARCHITECTURE.md — المعمارية كما هي **مخطَّطة** حتى الآن (لا شيء منفَّذ بعد)

**تنبيه:** هذا الملف يوثّق المعمارية **المقرَّرة في ملفات التحليل** كما فهمتها، وليس معمارية منفَّذة فعلياً. سيُحدَّث هذا الملف ليعكس الواقع المبني بدءاً من B1.

## 1. البنية العامة (Monolith معياري)

```
tibyan/
├─ apps/
│  ├─ api/          # FastAPI — policy | behavior | entities | matching | consent | evidence | regulatory
│  ├─ web/           # React + Vite, RTL
│  ├─ extension/     # MV3 + TS + Vite — "عدسة تبيان"
│  ├─ scanner/       # Playwright worker (لا دور قاعدة بيانات له إطلاقاً)
│  └─ renderer/      # توليد PDF عبر Chromium (page.pdf)
├─ packages/
│  ├─ schemas/       # مصدر الحقيقة الوحيد: JSON Schemas + taxonomy + testvectors + lexicons → توليد آلي
│  └─ tibyan-common/ # دوال نقية مشتركة بين scanner وapi (إنتروبيا، تنقيح، بصمة HMAC، تطبيع عربي)
├─ lab/              # مولّد مواقع مختبر + Ground Truth (غير مكتوب تفصيلياً بعد — فجوة مرحلة 10)
├─ benchmark/        # حالات + وسوم + مشغّلات تقييم (غير مكتوبة تفصيلياً بعد)
├─ data/
│  ├─ registry/      # سجل الجهات المبدئي (من tracker-radar/disconnect/open-cookie-database، موسوم بالترخيص)
│  └─ legal/         # staging/*.jsonl لخط tools/legal_import، كله pending_human_verification حالياً
└─ docs/ (doc/)       # ذاكرة المشروع التوثيقية
```

## 2. قاعدة البيانات: PostgreSQL، أربعة مخططات (موثَّقة فعلياً في Detailed Analysis 3 §4.5)
- **`ref`**: مرجعي بطيء التغيّر — `taxonomy_versions/terms`، `entities/entity_domains/entity_sources`، `legal_topics/legal_refs/topic_map`، `predicate_specs`، `entity_categories/category_recipient_map` (أُضيفت بتصحيح C4).
- **`core`**: مشتق/حالة — `targets/audits/audit_stages`، `claims/claim_predicates/dropped_claims/contradictions`، `matches/verdicts/verdict_evidence/verdict_legal_refs`، `human_reviews/observations/coverage`، `graph_nodes/graph_edges`، `manifests/reports`.
- **`evid`**: **مرصود فقط، append-only بالكامل** — `documents/sessions/events/value_observations/input_actions/artifacts/artifact_lifecycle/capture_receipts/chain_heads/ledger`، وجداول `lens_*` منفصلة لأدلة الإضافة (I11).
- **`ops`**: تشغيلي — `nodes/jobs/audit_progress/llm_calls/llm_cache/audit_log/purge_log/retention_policies/rate_events`.

**الحماية البنيوية الأهم:** Triggers فعلية — `ops.forbid_mutation()` (يمنع UPDATE/DELETE/TRUNCATE على `evid.*`)، `evid.guard_insert()` (يرفض أي إدراج بعد الختم)، `evid.guard_input_action()` (يفرض I14: لا إدخال في نافذة الصمت)، `core.verify_claim_quote()` (يفرض I2 ببحث substr)، `evid.append_ledger()` (سلسلة تجزئة `chain_hash = sha256(prev_hash‖row_hash)`)، `evid.seal_evidence()` (يختم الفحص ويحذف `ops.audit_secrets.fp_key` نهائياً). الأدوار: `tibyan_owner` (هجرات وتطهير فقط)، `tibyan_api`، `tibyan_worker`، `tibyan_readonly` — و**`apps/scanner` وapps/renderer لا يملكان أي دور قاعدة بيانات إطلاقاً** (يتواصلان عبر بروتوكول `/agent/v1` فقط، بـmTLS وتوقيع Ed25519).

## 3. خط سير الفحص (DAG لا تسلسل خطي)
```
validate_target → fetch_policy → {extract_claims → verify_quotes → detect_contradictions}
                               ‖ {run_sessions ×5 (baseline#1/#2, reject#1/#2, accept#1) → seal_evidence}
                → enrich_entities → match → gate → build_graph → build_report → render_pdf → finalize
```
طابور مخصَّص (~200 سطر) فوق PostgreSQL نفسه (`SELECT ... FOR UPDATE SKIP LOCKED`) بنمط lease/heartbeat/reaper/fencing، وبث تقدّم عبر `LISTEN/NOTIFY` إلى SSE مع fallback بالاستطلاع. **قاعدة الفشل الجزئي:** فشل مرحلة فرعية واحدة لا يُسقط الفحص كله — الحالة الطبيعية هي `completed_with_limitations`، و`failed` فقط عند فشل `validate_target`/`fetch_policy`/كل الجلسات معاً.

## 4. محرك الحكم "قرينة" (المسار الحرج)
`FactSheet → مُقيِّم محمولات حتمي → مسح استثناءات (معجمي، القسم نفسه+المجاورة) → assess_match (مرتان مستقلتان، يُؤخذ الأدنى) → دالة بوابة نقية → الحكم = min(سقف القواعد، مخرج النموذج)`. البوابة نفسها دالة Python نقية بلا I/O (طبقة `domain`)، مرآتها قيود CHECK فعلية في PostgreSQL (`i1_direct`, `potential_gate`, `consistent_gate`, `missing_gate` بعد تطبيق تصحيحات C1–C12) — أي اتفاق الشيفرة مع قاعدة البيانات **قابل للاختبار مباشرة**، لا افتراضاً.

## 5. طبقة الذكاء الاصطناعي (`LLMProvider`)
واجهة واحدة `generate_structured(schema, prompt, inputs) → validated_json`. **قرار محدَّد صراحة في `tools.txt.txt`:** ترتيب احتياطي ديناميكي Gemini (أساسي) ← DeepSeek (احتياطي أول) ← Grok/xAI (احتياطي ثانٍ)، قابل للتبديل بتغيير مفتاح أو إضافة مزوّد جديد دون تعديل المستدعين. هذا يحتاج تصميم Adapter Pattern صريح (كل مزوّد يطبّق نفس الواجهة) + منطق Circuit-Breaker/Retry يكتشف "رصيد غير كافٍ/غير متاح" وينتقل تلقائياً للاحتياطي التالي، مسجَّلاً في `provider_profile.json` ضمن manifest كل فحص (I10). `FakeProvider`/`ReplayProvider` للاختبارات دون أي اتصال شبكي فعلي.

## 6. الواجهتان: الموقع (نظام السجل) والإضافة (بوابة التقاط)
الموقع REST+SSE كامل تحت `/api/v1` (أخطاء RFC 9457، OpenAPI من Pydantic). الإضافة MV3+TS+Vite، بروتوكول رسائل مغلق (DETECT_REQUEST/RESULT، START_AUDIT، OBSERVE_START/STOP…)، وتصل للخادم عبر نقاط مخصَّصة (`POST /api/v1/audits` بـ`source=lens`، `POST /api/v1/lens/submissions`). أدلتها معزولة في `evid.lens_*` ولا تُقرأ أبداً من محرك قرينة عند حساب حكم مباشر (I11).

## 7. الفجوات المعمارية المعروفة (لم تُحسم بعد)
- **الأمن التشغيلي الكامل (SSRF الدقيق، عزل الحاوية، سياسة الحذف)**: غير موثَّق في أي ملف تحليل (مرحلة 9 غائبة) — **يحتاج `doc/spec/security-ops.md` قبل B3/B7**.
- **المختبر الفعلي (مولّد المواقع البرمجي، Ground Truth JSON)**: غير موثَّق تفصيلياً (مرحلة 10 غائبة) — **يحتاج `doc/spec/lab-and-benchmark.md` قبل B6**.
- **اختيار مكتبة الطابور**: الوثائق تختار طابوراً مخصَّصاً صراحة بدل Procrastinate (قرار معمارٍ مُسجَّل، لكن جدوى Procrastinate "لم تُفحص حالة مشروعه الحالية" بتصريح الوثيقة نفسها) — يحتاج تحققاً فعلياً عند B8.

# AGENTS.md — تبيان (Tibyan)

**ابدأ كل جلسة بقراءة `doc/STATE.md`**، ثم القسم ذا الصلة من `doc/PLAN.md`، ثم ملفات `Analysis/` المرتبطة بالمهمة الجارية (لا تعتمد على ملخصاتك السابقة وحدها).

## ما هو تبيان
أداة تدقيق تتحقق بالأدلة من اتساق سياسة الخصوصية المعلَنة مع السلوك التقني المرصود فعلياً، على مستوى كل ادعاء وحسب حالة الموافقة. **قرينة (Qarina)** اسم داخلي لمحرك الحكم والبوابات فقط، وليس اسماً للمنتج. الشعار: «ما يقولونه… مقابل ما يفعلونه» / «وحين لا نستطيع الإثبات، نقول ذلك».

## الأحكام الستة (لا سابع، ولا درجة)
تناقض مباشر (Direct Contradiction) · عدم اتساق محتمل (Potential Inconsistency) · إفصاح غائب (Missing Disclosure) · إفصاح غامض (Ambiguous Disclosure) · متسق مع الأدلة المرصودة (Consistent) · أدلة غير كافية (Insufficient Evidence).

## الثوابت I1–I19 (كل واحد = اختبار/قيد فعلي، تفصيل كامل في `doc/INVARIANTS.md`)
I1 لا Direct إلا باجتياز كل شروط البوابة · I2 كل اقتباس محقَّق الوجود حرفياً · I3 النموذج لا يخترع اسم نظام/رقم مادة (من `legal_refs` فقط) · I4 جهة Inferred/Unknown لا تدخل Direct/Potential · I5 حدود استنتاج غير فارغة لكل حكم · I6 لا درجة/score/rating/grade/risk أبداً · I7 لا قيم كوكيز/توكن خام (بصمة+طول فقط) · I8 لا فحص هدف قبل SSRF+تفويض · I9 الأدلة append-only+سلسلة تجزئة · I10 manifest لإعادة التشغيل · I11 أدلة الإضافة = "أدلة مستخدم"، معزولة هيكلياً، لا ترفع لـDirect قبل تأكيد فحص نظيف · I12 ممنوع "مخالفة/باطل/غرامة" وعكسها "متوافق نظامياً" (`doc/spec/banned-phrases.md`) · I13 فئة قابلية التحقق A–D (C لا تصل لـDirect/Potential/Consistent أبداً) · I14 نافذة الصمت بلا إدخال مُثبَت بالسجل · I15 الجغرافيا بأساس وثقة لا كحقيقة نقل · I16 ادعاء مرتبط بغرض يحتاج PA2 ليبلغ Direct · I17 قواميس مغلقة فقط، لا اختراع أكواد · I18 الملاحظات (Observations) لا تدخل الأحكام ولا التغطية · I19 لا Sec-GPC/DNT ولا فروق ترويسات بين الجلسات إلا ما يُعلنه ملف الفحص.

## مفردات أساسية (عربي ⇄ إنجليزي، معجم كامل في Analysis 1 §0.7)
ادعاء=Claim · دليل=Evidence · حالة الموافقة=Consent State · جهة مستقبِلة=Recipient · تغطية الأدلة=Evidence Coverage · سجل الأدلة المترابط=Evidence Graph · حدود الاستنتاج=Limitations · الصلة التنظيمية=Regulatory Relevance · حزمة التدقيق=Audit Bundle.

## قواعد الطبقات (تُفرض بـimport-linter في CI)
`domain` (نقي، بلا I/O، بلا إطار عمل) ← `engines` ← `adapters/ports`. المحركات الثمانية: E1 فهم السياسة · E2 راصد السلوك · E3 أتمتة الموافقة · E4 محلّل المعرّفات · E5 ذكاء الجهات · E6 قرينة (الحكم) · E7 سجل الأدلة · E8 مُصدِر التقرير. الدوال المشتركة بين الماسح وAPI (الإنتروبيا، البصمة HMAC، التطبيع، تنقيح المسار) في `packages/tibyan-common` حصراً — مصدر واحد للحقيقة (DRY). المفردات المغلقة والمخططات في `packages/schemas` وتُولَّد منها آلياً كل الباقي؛ لا تعديل يدوي لملف مولَّد أبداً.

## قاعدة بيانات
**PostgreSQL فقط** (لا SQLite). أربعة مخططات: `ref` (مرجعي)، `core` (مشتق)، `evid` (مرصود، append-only بالكامل)، `ops` (تشغيلي). لا Mock لقاعدة البيانات في الاختبارات — PostgreSQL حقيقي (Testcontainers) دائماً. فخ: قيد CHECK يمر عند NULL — استعمل `IS TRUE` صراحة.

## مرفوض نهائياً (لا تقترحه ولا تنفّذه مهما طُلب)
درجة 0–100 · "بند باطل نظاماً" أو أي حكم قانوني آلي · SQLite · Redis · pgvector/RAG في مسار الحكم · تطبيق جوّال/OCR · `--no-sandbox` في الإنتاج · وصول Docker socket · حل CAPTCHA · fallback صامت من عقدة `sa`.

## الذكاء الاصطناعي: محوّل مزوّدين (ديناميكي، من `.env`)
الأولوية: **Gemini** ← (عند نفاد الرصيد/عدم التوفر) **DeepSeek** ← **Grok/xAI**. التصميم يجب أن يسمح بتبديل أي مفتاح أو إضافة مزوّد جديد دون تعديل المستدعين (`LLMProvider` واجهة واحدة). النموذج **لا يرفع حكماً أبداً** — فقط القواعد الحتمية ترفع، والنموذج يفسّر أو يخفِّض.

## الأوامر الشائعة (مثبَّتة فعلياً، مُشغَّلة من جذر المستودع، Windows يحتاج `PYTHONUTF8=1`)
- `uv run pytest -q` — كل اختبارات بايثون (123 اختباراً بعد B3؛ اختبارات `apps/api/tests/db/` تُتخطّى تلقائياً بلا PostgreSQL حقيقي متاح عبر `TIBYAN_TEST_DATABASE_URL` أو Docker).
- `uv run ruff check .` / `uv run mypy` / `PYTHONUTF8=1 uv run lint-imports` — الجودة الساكنة.
- `python packages/schemas/codegen/generate.py [--check]` — توليد/تحقق Pydantic+TS من `packages/schemas/src/schema/**`.
- `cd apps/api && TIBYAN_MIGRATE_DATABASE_URL=postgresql://... uv run alembic -c alembic.ini upgrade head` — تطبيق هجرات B3 (SQL يدوي، لا autogenerate) على PostgreSQL حقيقي.
- `uv run python tools/check_db_banned_columns.py <dsn>` — فحص I6 الحقيقي (`information_schema.columns`).
- `npm run typecheck` / `npm run lint` / `npm run format:check` / `npx jscpd --config .jscpd.json` — جودة TypeScript/الويب/الإضافة.
- `docker compose up -d postgres` — PostgreSQL 16 للتطوير المحلي على المنفذ `5433` (لا `5432`، راجع `doc/DECISIONS.md#D-ENG-B3-7`).

## المراجع الحاكمة عند التعارض (الأعلى أولاً)
1. ملفات `Analysis/` — المرجع الأعلى لجوهر المنتج.
2. هذا الملف وتوجيهات الجلسة — يحكمان طريقة العمل، ويخسران أمام التحليل عند تعارض جوهري (يُسجَّل في `doc/DECISIONS.md`).
3. عند تعارض بين ملفات التحليل: **الأحدث يفوز** (ترتيب الأسبقية الفعلي في `doc/DECISIONS.md#D-ENG-1`).
4. ما لا يذكره التحليل لا يُخترع — يُسجَّل في `doc/OPEN_QUESTIONS.md` أو `doc/ASSUMPTIONS.md`.

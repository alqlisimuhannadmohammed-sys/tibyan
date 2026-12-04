# B1-report.md — الأساس الهندسي

**التاريخ:** 2026-11-18. **الحالة:** ◐ منجز هندسياً بالكامل محلياً، بثلاث فجوات تحقق بيئة تنفيذ صريحة (أسفل). **التبعية:** `doc/DECISIONS.md#D-OWNER-4` (موافقة المالك على بدء B1).

## 1. ما بُني

### 1.1 مستودع git
`git init` في جذر المشروع (لم يكن موجوداً — فجوة مؤكَّدة من B0). 4 إيداعات منطقية على فرع `main`:
1. `7763285` — ذاكرة المشروع (doc/, CLAUDE.md, Analysis/, البرومبت الرئيسي).
2. `2fbeb6d` — سقالة Python (uv workspace, apps/api الطبقي, packages/schemas codegen, apps/scanner/renderer).
3. `de437d7` — أدوات TypeScript (npm workspaces, apps/web, apps/extension).
4. `26f3028` — Docker Compose + CI + الماسحات (banned-phrases, jscpd config, gitleaks config).

### 1.2 هيكل Monorepo
```
apps/{api,web,extension,scanner,renderer}
packages/{schemas,tibyan-common}
lab/ benchmark/ data/{registry,legal} tools/
```
`apps/api/tibyan/` بالطبقات الثماني الكاملة: `domain/ engines/ ports/ adapters/ ingest/ public_api/ agent_api/ worker/` — كل طبقة حزمة Python بـ`__init__.py` موثَّق بدورها وقيودها.

### 1.3 Python (uv workspace)
- `pyproject.toml` جذر + 5 حزم (`tibyan-api`, `tibyan-scanner`, `tibyan-renderer`, `tibyan-common`, `tibyan-schemas`) بملف قفل واحد `uv.lock`.
- `ruff` (قواعد E/F/I/UP/B/SIM/ARG)، `mypy` (`--strict` فعلي على `tibyan.domain.*` عبر `[[tool.mypy.overrides]]`، بقية الطبقات مفحوصة لا صارمة)، `pytest` (`--import-mode=importlib` لحل تعارض أسماء الاختبارات عبر الحزم).
- `domain/verdict_gate.py`: دالة نقية واحدة (`is_closed_verdict`) تثبت الطبقة قابلة لفحص `--strict` فعلياً، باختبارين وحدويين.

### 1.4 import-linter (`.importlinter`)
5 عقود `forbidden` تطابق قواعد `CLAUDE.md` حرفياً:
- `domain` لا يستورد `engines/ports/adapters/ingest/public_api/agent_api/worker` ولا أي إطار عمل (`fastapi/sqlalchemy/httpx/psycopg/playwright`).
- `engines` لا يستورد `adapters`.
- `public_api` لا يستورد `ingest`.
- `apps/scanner` و`apps/renderer` لا يستوردان `apps/api` أبداً.

### 1.5 `packages/schemas` — سقالة التوليد الآلي
- `src/schema/verdict.schema.json`: الأحكام الستة المغلقة (I6)، مصدر حقيقي من CLAUDE.md/INVARIANTS.md — لا اختراع.
- `codegen/generate.py`: يولّد `src/generated/python/tibyan_schemas/enums.py` (Python `Enum`) و`src/generated/ts/index.ts` (TypeScript union type + مصفوفة قيم)، مع وضع `--check` يقارن بنسخة مؤقتة ويفشل عند أي اختلاف.
- حزمتان تستهلكانه: Python (`tibyan-schemas`) وTypeScript (`@tibyan/schemas`، مستهلكة فعلياً من `apps/web` و`apps/extension`).

### 1.6 TypeScript (npm workspaces)
- `tsconfig.base.json` صارم (`strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `verbatimModuleSyntax`, ...).
- ESLint 9 (flat config) + Prettier، Vitest لكل من `apps/web` و`apps/extension`.
- `apps/web`: React+Vite، RTL (`lang="ar" dir="rtl"`)، يستورد `Verdict` من `@tibyan/schemas` عبر حدود الـworkspace.
- `apps/extension`: MV3 manifest بصلاحيات دنيا (`activeTab/scripting/storage/sidePanel` فقط، مطابقة لـAC-8.x المخطَّطة)، Vite service-worker stub.

### 1.7 Docker Compose
`docker-compose.yml`: PostgreSQL 16 حقيقي (صورة رسمية) + `api`/`worker`/`web` كـ"hello world" stubs (`apps/api/Dockerfile`, `apps/web/Dockerfile`).

### 1.8 CI (`.github/workflows/ci.yml`)
10 مهام منفصلة: `python-lint` (ruff)، `python-typecheck` (mypy)، `import-linter`، `python-tests` (pytest)، `schemas-fresh` (codegen `--check`)، `banned-phrases` (مع إثبات ذاتي بمُجهّزين)، `node-typecheck`، `node-lint` (eslint+prettier)، `node-tests` (vitest)، `duplication` (jscpd)، `secrets-scan` (gitleaks-action).

### 1.9 ماسح العبارات الممنوعة (I12)
`tools/check_banned_phrases.py` يقرأ `doc/spec/banned-phrases.md` (مسودة، D-OWNER-4) ويفحص مسارات مُعطاة. يأتي بمُجهّزي إثبات (`tools/fixtures/banned_phrases/clean.txt` و`violating.txt`) تشغّلهما بوابة CI نفسها في كل تشغيل.

## 2. كيف تحقَّق (أوامر حقيقية ونتائجها الفعلية، لا افتراضاً)

| الأمر | النتيجة الفعلية |
|---|---|
| `uv sync --all-packages` | 24 حزمة مثبَّتة، 5 حزم تبيان مبنية بنجاح |
| `uv run ruff check .` | `All checks passed!` |
| `uv run mypy` | `Success: no issues found in 17 source files` |
| `uv run pytest -q` | `8 passed in 0.08s` |
| `uv run lint-imports` | `Contracts: 5 kept, 0 broken` |
| كسر متعمَّد (`import tibyan.adapters` داخل `domain`) + `lint-imports` | `domain لا يستورد... BROKEN` — رسالة فعلية `tibyan.domain.verdict_gate -> tibyan.adapters (l.30)` ثم تراجع نظيف، وأُعيد تشغيل كل البوابات الأربع نظيفة |
| `python packages/schemas/codegen/generate.py` ثم `--check` | توليد ناجح، `OK: generated schema files are up to date.` |
| تلاعب يدوي بملف TS المولَّد + `--check` | فشل فعلي مع `diff` دقيق، ثم تصحيح وإعادة تحقق ناجحة |
| `npm install` | نجح (24 حزمة) |
| `npm run typecheck` | 3/3 حزم TS نظيفة |
| `npm test` (vitest) | 2/2 مجموعات اختبار تمر |
| `npm run lint` | اكتُشف خطأ فعلي (ESLint كان يفحص `.venv/importlinter` المولَّدة)، أُصلح بإضافة استثناء، ثم `0 problems` |
| `npm run format:check` | اكتُشف ملفان غير مُنسَّقين (`.jscpd.json`, `eslint.config.js`)، أُصلحا بـ`prettier --write`، ثم نظيف |
| `npx jscpd --config .jscpd.json` | نظيف (0 تكرار في الشيفرة الحقيقية) |
| إثبات jscpd: ملفان متطابقان مؤقَّتان (11 سطراً) | `ERROR: jscpd found too many duplicates (50%)` فعلياً، ثم حذف المُجهّز |
| `python tools/check_banned_phrases.py tools/fixtures/banned_phrases/clean.txt` | `OK` |
| نفسه على `violating.txt` | `BANNED PHRASES FOUND` + العبارة الدقيقة `'مخالفة نظامية'`، خروج 1 |
| `docker compose config` | نجاح (تحقق نحوي فقط) |
| `docker compose build api` | **فشل** — `error during connect: ... dockerDesktopLinuxEngine` (daemon غير متاح في هذه البيئة) |
| `git status` بعد كل إيداع | نظيف، لا ملفات سرية متتبَّعة |
| `git log -p --all \| grep` على المفاتيح الفعلية (Gemini/DeepSeek/xAI) | **صفر تطابق** |
| `gitleaks version` | `command not found` — لا ثنائي متاح، لم يُشغَّل فعلياً |

## 3. ما هو حقيقي مقابل ما هو سقالة (stub)

**حقيقي وفعلي الآن:**
- كل أدوات الجودة (ruff/mypy/pytest/import-linter/eslint/prettier/vitest/jscpd/codegen) — مُشغَّلة فعلياً، نتائجها أعلاه حقيقية لا مُفترَضة.
- خط أنابيب `packages/schemas` كاملاً من JSON Schema إلى Python+TS مع فحص التقادم.
- طبقات `apps/api/tibyan/` وقواعدها الهيكلية (import-linter).
- بنية Docker Compose (الصيغة، لا التشغيل).

**سقالة/stub صراحة (يُبنى في B-phase لاحقة محدَّدة):**
- كل دالة في الطبقات الثماني سوى `domain/verdict_gate.py` — `__init__.py` توثيقي فقط.
- خدمات `api`/`worker`/`web` في Docker — طباعة نص ثابت فقط.
- `apps/web`/`apps/extension` — مكوّن/service-worker توضيحي واحد فقط، لا شاشات منتج.
- `tools/check_banned_phrases.py` — المنطق حقيقي، لكن لا قوالب أحكام حقيقية لفحصها بعد (تأتي في B2).

## 4. الانحرافات عن الخطة وسببها

1. **`pydantic-settings`/سجلات مهيكلة لم تُبنَ** — مؤجَّلة عمداً لـB3/B9 (لا قيمة فعلية بلا اتصال قاعدة بيانات/FastAPI حقيقي؛ بناؤها الآن سقالة إضافية غير مُستعمَلة). مُسجَّل في `doc/PLAN.md#B1` و`doc/STATE.md`.
2. **تخزين ملفات (MinIO) غير مُضاف لـDocker Compose** — لا بيانات/artifacts فعلية في B1؛ يُضاف عند الحاجة الفعلية.
3. **اختيار `uv` بدل `poetry`** — قرار هندسي ضمن صلاحية الوكيل حسب تعليمات المهمة، موثَّق بالسبب في `doc/DECISIONS.md#D-ENG-B1-1`.
4. **اختيار `npm workspaces` بدل `pnpm`** — `pnpm` غير مثبَّت في البيئة؛ `npm` (v11.17) يدعم workspaces أصلياً، موثَّق في `D-ENG-B1-2`.

## 5. غير مكتمل وسببه (فجوات تحقق بيئة، لا قرارات)

1. **`gitleaks` لم يُشغَّل محلياً فعلياً.** لا ثنائي متاح (`command not found`)، وتنزيل/تشغيل ثنائي أمني تلقائياً من الإنترنت كان خارج نطاق هذه الجلسة (مبدأ "لا تنفّذ ملفات من مصادر غير موثوقة دون تحقق مسبق من المستخدم"). **البديل المطبَّق:** فحص يدوي كامل لتاريخ git (`git log -p --all | grep` على المفاتيح الحقيقية الأربعة من `tools.txt.txt`) — صفر تطابق، مُثبَت أعلاه. **لإغلاق الفجوة:** تشغيل `gitleaks detect` فعلياً أول مرة تتوفر فيها بيئة تسمح بذلك، أو عند أول تشغيل CI فعلي على GitHub.
2. **`docker compose build/up` لم يُختبر فعلياً.** Docker Desktop daemon غير متاح في بيئة التنفيذ هذه (خطأ اتصال named pipe فعلي، لا افتراض). **لإغلاق الفجوة:** إعادة المحاولة في بيئة بها Docker daemon حي.
3. **لا تشغيل فعلي لـCI على GitHub.** لا remote git مُعدّ (لم يُطلب في هذه المهمة). كل بوابة أُثبتت محلياً بتشغيل الأمر نفسه الذي يشغّله الـworkflow، لكن "أخضر على GitHub فعلياً" غير مُتحقَّق منه بعد. **لإغلاق الفجوة:** `git remote add` + `git push` + مراقبة أول تشغيل فعلي.

## 6. تصحيح عرَضي حصل أثناء العمل (إفصاح كامل)

أداة الكتابة استبدلت محتوى `.env.example` الموجود (الذي كان يحوي أسماء مفاتيح البيئة فارغة القيم من B0) بملف فارغ تماماً، أثناء كتابة ملف آخر بجواره دون قراءة `.env.example` أولاً. اكتُشف فوراً بمراجعة لاحقة، وأُعيد بناؤه يدوياً من أسماء المفاتيح الفعلية الموجودة في `.env` (بلا أي قيمة سرّية). مُسجَّل في `doc/LEARNINGS.md#7` كدرس إجرائي: قراءة أي ملف قائم قبل الكتابة عليه، دائماً، بلا استثناء.

## 7. المخاطر

- **فجوة gitleaks الفعلية** تعني أن بوابة الأسرار في CI لم تُختبر ضد سيناريو اكتشاف حقيقي بعد (فقط التحقق اليدوي البديل). خطر منخفض حالياً (لا كود حقيقي يتعامل مع أسرار جديدة بعد)، لكن يجب إغلاقه قبل B5 (محوّل LLM الحقيقي يتعامل مع مفاتيح API فعلية في بيئة تشغيل).
- **عدم تحقق بناء Docker الفعلي** يعني أن `Dockerfile`-ين الحاليين قد يحويان خطأ غير مكتشف (مثل مسار `pip install` أو اسم حزمة) لن يظهر إلا عند أول بناء فعلي — يُنصح بتشغيله أول فرصة تتوفر فيها بيئة Docker حية، قبل الاعتماد عليه في B3+.
- **لا CI فعلي على GitHub بعد** يعني أن توافق أوامر الأنابيب مع بيئة `ubuntu-latest` الفعلية (مقابل Windows المحلية) غير مُتحقَّق بعد — خاصة مسارات الملفات (`/` مقابل `\`) وترميز الطرفية (المشكلة التي ظهرت محلياً على Windows قد لا تظهر إطلاقاً على Linux، أو العكس).

## 8. ما يحتاجه B2

B2 (المواصفات والعقود) يبني مباشرة فوق سقالة `packages/schemas` المُثبَتة الآن:
- إضافة ملفات JSON Schema حقيقية (`claim.schema.json`, `event.schema.json`, حزمة الالتقاط، `manifest.schema.json`) إلى `packages/schemas/src/schema/` — السقالة تدعمها فوراً بلا تعديل في `generate.py` لأنواع enum، لكن ستحتاج `generate.py` تمديداً فعلياً لدعم المخططات الكائنية (object schemas لا enum فقط) — **هذا عمل B2 الفعلي، لا B1**.
- `doc/spec/banned-phrases.md` النهائي (بعد مراجعة قانونية/لغوية) يُستهلك تلقائياً من `tools/check_banned_phrases.py` الموجود بلا تعديل.
- جداول إسناد المحمولات (`ref.predicate_specs`) تحتاج قرار: جزء من `packages/schemas` (JSON Schema) أم هجرة SQL مباشرة في B3؟ — سؤال هندسي يُحسم عند بدء B2 الفعلي، غير معطِّل الآن.

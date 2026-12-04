# Tibyan (تبيان) — Privacy Audit Platform

**ما يقولونه… مقابل ما يفعلونه**
**What they say… versus what they do**

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![React](https://img.shields.io/badge/React-18-61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1)
![Playwright](https://img.shields.io/badge/Playwright-Chromium-45ba4b)
![License](https://img.shields.io/badge/license-Proprietary-lightgrey)

---

## نظرة عامة / Overview

كل موقع إلكتروني تقريباً ينشر سياسة خصوصية طويلة، لكن لا توجد أداة عملية تتحقق من أن
**السلوك التقني الفعلي** لذلك الموقع (الاتصالات بأطراف ثالثة، الكوكيز، عناصر التخزين،
توقيت ذلك مقابل الموافقة) **يتسق فعلاً** مع ما تقوله تلك السياسة. هذه الفجوة بين النص
والسلوك هي ما يسميه هذا المشروع **فجوة الاتساق بين الإفصاح والسلوك
(Disclosure-Behavior Consistency Gap)**.

Almost every website publishes a long privacy policy, but no practical tool actually
verifies whether that site's **real technical behavior** (third-party connections,
cookies, local storage, timing relative to consent) is **consistent** with what the
policy says. Existing tools only cover half the problem: **ToS;DR** judges the wording
of a policy without ever observing real behavior; **Blacklight** observes real behavior
without ever reading the policy text it should be compared against; **PolicyGapper**
is a research concept for gap detection, not a working claim-level tool with evidence
you can audit. **Tibyan closes that gap**: it pairs every individual claim in the
policy with real, captured evidence, and issues one of six plain, non-numeric verdicts
— never a score.

---

## الخصائص الرئيسية / Key Features

- ✅ **ستة أحكام مبنية على أدلة، بلا أي درجة رقمية** — Six evidence-based verdicts, no
  numerical scores anywhere
- ✅ **مطابقة على مستوى كل ادّعاء**، لا ملخص عام للسياسة — Claim-level matching, not
  summary-level
- ✅ **مصفوفة حالات الموافقة** (قبل / بعد الرفض / بعد إعادة التحميل / بعد القبول) —
  Consent-state matrix (before/after-reject/reload/after-accept)
- ✅ **سجل أدلة لا رجعة فيه بسلسلة تجزئة SHA-256** — Immutable, append-only evidence
  ledger with a hash chain
- ✅ **معالجة عربية أولاً** — تطبيع نصي مع خريطة إزاحة ثنائية الاتجاه، دعم RTL كامل —
  Arabic-first NLP (normalization, bidirectional offset maps, full RTL)
- ✅ **سجل جهات حقيقي** مبني من تقاطع مصادر مفتوحة، بمستويات ثقة صريحة — Entity registry
  with explicit trust levels
- ✅ **حزمة تدقيق قابلة للتنزيل (ZIP)** لإعادة إنتاج أي فحص — Downloadable audit bundle
  for reproducibility
- ✅ **طبقة صلة تنظيمية سعودية** (نظام حماية البيانات الشخصية) — Saudi regulatory layer
  (PDPL)

---

## البنية التقنية / Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│  الويب (Web)       React + TypeScript, RTL, دارك مود   │
├─────────────────────────────────────────────────────┤
│  المنطق (Logic)    FastAPI + محركات حتمية (E1-E8)      │
├─────────────────────────────────────────────────────┤
│  الذكاء (AI)        Gemini → DeepSeek → Grok (استخراج فقط)│
├─────────────────────────────────────────────────────┤
│  البيانات (Data)    PostgreSQL 16 + سجل أدلة لا رجعة فيه │
└─────────────────────────────────────────────────────┘
```

**Modular monolith** — one deployed application, but strict layer boundaries enforced
**automatically** in CI via `import-linter` (`domain` → `engines` → `adapters/ports`),
not by convention alone. The AI layer never decides a verdict — it only reads and
extracts; every verdict is produced by deterministic rule gates.

---

## المكدس التقني / Tech Stack

| الطبقة | التقنية |
|---|---|
| **Backend** | Python 3.11+, FastAPI, psycopg3 (direct, no ORM), Pydantic v2, Alembic |
| **Frontend** | React 18, TypeScript, Vite, Vitest |
| **Database** | PostgreSQL 16 (also doubles as the job queue — `SELECT … FOR UPDATE SKIP LOCKED`, no Redis) |
| **Scanner** | Playwright, headless Chromium, a custom `/agent/v1` claim/dispatch protocol |
| **AI** | Google Gemini → DeepSeek → Grok/xAI (fallback chain, extraction only) |
| **Quality** | ruff, mypy, import-linter, pytest (real PostgreSQL via Testcontainers, never mocked) |

---

## هيكل المشروع / Project Structure

```
apps/
  api/          # FastAPI backend, domain engines, worker, migrations
  web/          # React frontend (RTL, dark/light theme)
  scanner/      # Playwright-based capture daemon (SSRF-guarded)
  renderer/     # PDF report renderer (shared data with the web report)
packages/
  schemas/      # Closed-vocabulary JSON Schemas (source of truth) + codegen
  tibyan-common/# Shared pure functions (normalization, hashing, eTLD+1, ...)
lab/            # Controlled lab fixture sites for deterministic scenarios
doc/            # Architecture, invariants, phase reports, decisions log
```

---

## التشغيل السريع محلياً / Quick Start (Local Development)

**المتطلبات / Prerequisites:** Docker, Python 3.11+, Node.js 20+, [`uv`](https://docs.astral.sh/uv/)

```bash
git clone https://github.com/<owner>/tibyan.git
cd tibyan
cp .env.example .env.local   # ثم عبّئ المفاتيح الحقيقية — fill in real API keys
./scripts/start-local.sh
```

بعد الإقلاع / once up:
- الواجهة / Web app: `http://localhost:3000`
- وثائق الـ API / API docs: `http://localhost:8000/docs`

---

## الأحكام الستة / The Six Verdicts

| Arabic | English |
|---|---|
| تناقض مباشر | Direct Contradiction |
| عدم اتساق محتمل | Potential Inconsistency |
| إفصاح غائب | Missing Disclosure |
| إفصاح غامض | Ambiguous Disclosure |
| متسق مع الأدلة المرصودة | Consistent with Observed Evidence |
| أدلة غير كافية | Insufficient Evidence |

لا سابع، ولا درجة رقمية بينها بأي شكل. / No seventh verdict, and no numerical ranking
between them, ever.

---

## الثوابت I1–I19 / Invariants

| # | المضمون المختصر |
|---|---|
| I1 | لا "تناقض مباشر" إلا باجتياز كل شروط البوابة الصارمة |
| I2 | كل اقتباس مُتحقَّق حرفياً من وجوده في نص الوثيقة الأصلي |
| I3 | النموذج اللغوي لا يخترع اسم نظام أو مادة قانونية |
| I4 | جهة بثقة "مُستنتَجة/غير معروفة" لا تدخل حكماً حاسماً |
| I5 | كل حكم يحمل قائمة حدود استنتاج غير فارغة |
| I6 | **لا درجة ولا تقييم رقمي في أي مكان — أبداً** |
| I7 | لا قيم كوكيز/رمز خام يُخزَّن — بصمة وطول فقط |
| I8 | لا فحص هدف قبل بوابة SSRF والتفويض الصريح |
| I9 | سجل الأدلة append-only بسلسلة تجزئة SHA-256 |
| I10 | بيان (manifest) حقيقي لإعادة تشغيل أي فحص |
| I11 | أدلة الإضافة معزولة هيكلياً، لا ترفع لحكم حاسم مباشرة |
| I12 | ممنوع ألفاظ "مخالف نظاماً/باطل/غرامة" وعكسها |
| I13 | فئة قابلية التحقق A–D — فئتا C/D لا تصلان لحكم حاسم |
| I14 | لا إدخال ضمن نافذة الصمت إلا بإثبات السجل |
| I15 | الموقع الجغرافي بأساس وثقة، لا كحقيقة مؤكَّدة |
| I16 | ادّعاء مرتبط بغرض يحتاج شرط PA2 ليبلغ حكماً حاسماً |
| I17 | قواميس مغلقة فقط — لا اختراع كود جديد |
| I18 | الملاحظات (Observations) لا تدخل أي حكم ولا حساب التغطية |
| I19 | لا فروق ترويسات بين الجلسات إلا ما يُعلنه ملف الفحص صراحة |

---

## المعالم / Milestones

| المرحلة | الحالة |
|---|---|
| **R0 — الأسس** | ✅ مكتملة |
| **R1 — الشريحة الرقيقة** | ✅ مكتملة |
| **R2 — العمق** | ✅ مكتملة |
| **R3 — التمايز** | 🔶 قيد التنفيذ |
| **R4 — المنصة** | ⏳ مؤجَّلة |

---

## الوثائق / Documentation

- [`doc/PLAN.md`](doc/PLAN.md) — خطة المشروع
- [`doc/INVARIANTS.md`](doc/INVARIANTS.md) — تفصيل كامل للثوابت I1–I19
- [`doc/DECISIONS.md`](doc/DECISIONS.md) — سجل القرارات الهندسية الحية
- [`doc/phases/`](doc/phases) — تقارير كل مرحلة عمل
- [`PROJECT_DESCRIPTION.md`](PROJECT_DESCRIPTION.md) — نموذج وصف المشروع الكامل

---

## الفريق / Team

- **يحيى الحداد** — Backend & Infrastructure Engineer
- **مهند القليسي** — AI & Frontend Engineer

بُني لـ**هاكاثون شراع 2026** / Built for the **Shira'a Hackathon 2026**.

---

## الترخيص / License

Proprietary — Internal Hackathon Prototype.

---

## شكر وتقدير / Acknowledgments

- **هاكاثون شراع** على إتاحة هذه الفرصة.
- مجتمع المصادر المفتوحة الذي استُعين بمنهجيته: Disconnect, DuckDuckGo Tracker Radar,
  OpenWPM.
- **سدايا (SDAIA)** على النصوص التنظيمية الرسمية.

---

*تبيان — معلومات تقنية مرصودة، وليست رأياً قانونياً.*

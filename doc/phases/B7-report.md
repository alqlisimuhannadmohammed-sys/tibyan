# تقرير المرحلة B7 — الماسح وegress-guard والبروتوكول

**التاريخ:** 2026-11-19. **الحالة:** ◐ منجزة جزئياً ومتحقَّقة محلياً فعلياً — egress-guard/I8/I7/I19/البروتوكول/تحقق الموضع وأول تكامل حقيقي مبنيّة ومُختبَرة؛ Chromium/Playwright الفعلي ومحرك أتمتة الموافقة (E3) مفتوحان لسبب بيئة تنفيذ مُفصَح عنه، لا تصميماً ناقصاً.

## 0. الخطوة الأولى: اعتماد `doc/spec/security-ops.md`

قبل أي شيفرة، سُجِّل اعتماد المالك النهائي للمواصفة في `doc/DECISIONS.md#D-OWNER-5` — المواصفة لم تعد مسودة عمل خاضعة لإعادة نظر عند B7 كما كانت تُعامَل في B3/B6.

## 1. القراءة الفعلية قبل البناء (لا اعتماداً على ملخص سابق)

قُرئت كاملة في هذه الجلسة: `CLAUDE.md`، `doc/spec/security-ops.md`/`gates.md`، `doc/STATE.md`/`PLAN.md#B7`/`DECISIONS.md`/`OPEN_QUESTIONS.md`/`ASSUMPTIONS.md`/`LEARNINGS.md`، **`Analysis/Detailed Analysis 3.txt` بالكامل (1296 سطراً)** — بما فيها الأقسام الحاسمة للماسح: 4.0 (I19/`vantage_datacenter`)، 4.2 (حدود الخدمات)، 4.4 الكامل (عقدة الفحص: SSRF بطبقتين §4.4.4، التنقيح عند المصدر §4.4.2، ملف الفحص §4.4.3، العزل §4.4.5، تحقق الموضع §4.4.6، بروتوكول `/agent/v1` §4.4.7)، 4.5.4 (مخطط `evid.*` الحرفي)، 4.7.5، و4.12 (مصفوفة إنفاذ الثوابت). كذلك `lab/tibyan_lab/harness.py`/`capability.py`/`scenario.py`/`scenarios/s1_honors_reject.py`/`generator.py`/`site_config.py` (B6)، `apps/api/tibyan/domain/predicates.py`/`gates.py` (شكل `Phenomenon`/`FwdFacts`)، `apps/api/migrations/sql/0002_core.sql`/`0003_evid.sql` (الأعمدة الحرفية)، و`doc/licenses.md` (تأكيد: OpenWPM GPLv3 — استلهام فقط، لا نسخ شيفرة؛ tracker-radar-collector Apache-2.0 أقرب مرجع تقني).

## 2. عطل بيئة تنفيذ حقيقي اكتُشف قبل أي كتابة شيفرة: لا Chromium قابل للتثبيت

`pip install playwright` نجح فوراً (PyPI متاح). `python -m playwright install chromium` و`--with-deps` (محاولتان منفصلتان) فشلتا كلتاهما بخطأ شبكة حقيقي:
```
Error: getaddrinfo ENOTFOUND cdn.playwright.dev
Error: read ECONNRESET
```
الخلاصة: الشبكة المتاحة تسمح بالوصول لـPyPI لكن تحظر CDN توزيع ثنائيات Chromium تحديداً. **القرار الهندسي الناتج (`doc/DECISIONS.md#D-ENG-B7-4`):** لا تُكتب شيفرة Playwright غير قابلة للتحقق فعلياً في هذه الجلسة؛ يُسلَّم بدلاً عنه محرّك التقاط HTTP ثابت حقيقي بالكامل في حدوده (`tibyan_scanner.capture`)، مع إفصاح صريح في كل docstring ذي صلة.

## 3. ما بُني فعلياً

### 3.1 `packages/tibyan-common/` — الدوال المشتركة (DRY، CLAUDE.md حرفياً)
`entropy.py` (Shannon bits → `entropy_millibits` صحيح)، `fingerprint.py` (`HMAC-SHA256(fp_key, value)[:16]`)، `charset.py` (تصنيف `evid.value_observations.charset_class` الستة المغلقة حرفياً)، `path_redaction.py`، `etld1.py` (مبسَّطة مُفصَح عنها، `doc/ASSUMPTIONS.md#A14`)، و**`lab_mode.py`** — منقول حرفياً من `lab/tibyan_lab/capability.py` (الذي أصبح يعيد تصديره فقط، بلا تغيير سلوكي، وكل اختبارات B6 القديمة ما زالت تمر دون تعديل). النقل فرضه تعارض بنيوي حقيقي: المهمة طلبت من الماسح احترام علم B6 "لا تكراره"، لكن عقد `.importlinter#production-never-imports-lab` يمنع `tibyan_scanner` من استيراد `tibyan_lab` إطلاقاً — فالحل الوحيد البنيوي هو مصدر حقيقة مشترك في طبقة أدنى (`doc/DECISIONS.md#D-ENG-B7-1`).

### 3.2 `apps/scanner/tibyan_scanner/` — لم يعد Stub
- **`ssrf.py`:** `resolve_and_pin()` — حل DNS حقيقي (`socket.getaddrinfo`)، تصنيف كل عنوان أعادته DNS (لا الأول فقط)، رفض أي مخطط غير `http`/`https`، واستثناء `*.lab` الوحيد المشروط بـ`lab_mode_enabled()` المُفحَّص حياً في كل استدعاء (لا متغيّر مخزَّن).
- **`authorization.py`:** `TargetAuthorization` — نصف I8، تفويض النطاق الأعلى فقط (`doc/DECISIONS.md#D-ENG-B7-2`).
- **`fetch_gate.py`:** `guarded_fetch()` — الدالة العامة الوحيدة القادرة على فتح اتصال في كل الحزمة؛ تُنفِّذ التفويض ثم SSRF ثم الاتصال المثبَّت، وتُعيد الفحصين من الصفر عند كل إعادة توجيه (`Location`). لا دالة اتصال أدنى مصدَّرة (`__all__` لا تحوي شيئاً سوى `guarded_fetch`/`FetchResult`/الثوابت).
- **`redaction.py`:** `RedactedValue` (أربعة حقول فقط، بلا حقل قيمة خام إطلاقاً) و`FpKeyScope` (دورة حياة فعلية: `redact_value`→...→`destroy()`، يرفع `FpKeyDestroyedError` بعدها).
- **`scan_profile.py`:** `ScanProfile`/`build_headers()` — I19، يرفض `Sec-GPC`/`DNT` عند الإنشاء **وأيضاً** عند بناء الـheaders (دفاع مزدوج).
- **`vantage.py`:** `verify_vantage()` — لا تراجع صامت؛ يحتاج `allow_fallback_vantage` **و** `accept_fallback` منفصلين (`doc/DECISIONS.md#D-ENG-B7-7`).
- **`protocol/`:** `signing.py` (Ed25519 حقيقي، `cryptography`)، `models.py` (سبعة أشكال طلب/استجابة)، `client.py` (`AgentV1Client` — سبعة مسارات `/agent/v1` فوق `http.client`، بلا أي استيراد من `tibyan`).
- **`capture/`:** `html_links.py` (مكتشف موارد فرعية بـ`html.parser` القياسية)، `session.py` (`run_session()` — يجلب نقطة الدخول والموارد الفرعية كلها عبر `guarded_fetch`، بلا أي استنتاج هوية/تحليل — A1 حرفياً، ومُنفَذ هذا الفصل بنيوياً لا اتفاقياً عبر عقد `scanner-never-imports-api`).

### 3.3 `lab/tibyan_lab/generator.py` — إضافة واحدة فقط
`render_index_html_for_consent_state()` تُضيف قدرة حقيقية لم تكن موجودة: تضمين `<img>` حقيقي لأول نطاق جهة ثالثة حسب حالة الموافقة المطلوبة (مبنية من حقلي `SiteConfig` الموجودين، بلا حقل جديد). `render_index_html`/`generate_site`/`harness.py`/`scenarios/registry.py` **لم تتغيّر حرفاً واحداً** (`doc/DECISIONS.md#D-ENG-B7-3`؛ تحقَّق فعلياً أن `lab/tests/test_generator.py` التسعة اختبارات القديمة تمر دون تعديل).

## 4. نتائج التحقق الفعلية (مطلوبة في التقرير بالتحديد)

### 4.1 حظر SSRF — أربع هجمات حقيقية، بلا شبكة إنترنت حقيقية مطلوبة
```python
http://169.254.169.254/latest/meta-data/   -> BLOCKED address_class_blocked
http://127.0.0.1/                          -> BLOCKED address_class_blocked
http://[::1]/                              -> BLOCKED address_class_blocked
http://localhost/   (DNS فعلي -> loopback) -> BLOCKED address_class_blocked
```
زائد: إعادة توجيه حقيقية من خادم HTTP محلي حقيقي إلى `169.254.169.254` وإلى `127.0.0.1:1` كلتاهما **لم تُتبَع** — رُفضت عند إعادة الفحص قبل أي اتصال فعلي بالوجهة الجديدة (`apps/scanner/tests/test_ssrf.py::test_redirect_to_private_target_is_blocked_not_followed`، معاملان).

### 4.2 ترتيب بوابتي I8 — إثبات هيكلي وسلوكي
- هيكلياً: `tibyan_scanner.fetch_gate.__all__ == ["DEFAULT_TIMEOUT_S", "MAX_REDIRECTS", "FetchResult", "guarded_fetch"]` — لا دالة اتصال أدنى مصدَّرة.
- سلوكياً: تجسُّس (`monkeypatch`) على نداءي `TargetAuthorization.require`/`ssrf.resolve_and_pin` يثبت الترتيب الفعلي `["authorization", "ssrf"]` في كل استدعاء ناجح، وفشل أي من الاثنين يمنع الوصول لدالة الاتصال كلياً (`test_fetch_gate.py`، ثلاثة اختبارات).

### 4.3 التنقيح عند المصدر (I7) — grep فعلي على الناتج المُسلسَل
سرّ اصطناعي شبيه الشكل (`4f9a3c2e8b1d7f6a0c5e9b2d4f8a1c3e`، **ليس سراً حقيقياً**) رُدِّج وسُلسِل إلى JSON يمثّل ما يغادر العقدة فعلياً، ثم فُحص: `_SYNTHETIC_SECRET.decode() not in wire_payload` و`_SYNTHETIC_SECRET.hex() not in wire_payload` — **صفر تطابق** (`test_redaction.py::test_serialized_output_contains_no_raw_secret_substring`).

### 4.4 عزل `fp_key` بين "مراجعتين"
نفس القيمة الخام، مفتاحان مختلفان (عشوائيان) → بصمتان مختلفتان (`test_two_audits_fingerprint_identical_value_differently`)؛ نفس المفتاح → بصمة متطابقة عبر استدعاءين (يثبت قابلية مقارنة داخل المراجعة الواحدة). `scope.destroy()` يمنع أي استعمال لاحق (`FpKeyDestroyedError`).

### 4.5 I19 — تطابق الـheaders بين تشغيلتين
`build_headers(SA_VISITOR_V1)` مرتين مستقلتين → متطابقتان بايتياً. محاولة تهريب `Sec-GPC`/`DNT` عبر `headers_extra` تُرفَض عند الإنشاء (`ForbiddenProfileHeaderError`)، وحتى لو جرى تجاوز ذلك يدوياً (`object.__setattr__`) فـ`build_headers` نفسها تُصفّيها (دفاع مزدوج، مُختبَر).

### 4.6 بروتوكول `/agent/v1` — توقيع Ed25519 وخادم مرجعي حقيقي فوق مقبس حقيقي
```
test_sign_then_verify_roundtrip_succeeds            PASSED
test_verify_rejects_tampered_body                   PASSED
test_verify_rejects_wrong_public_key                PASSED
test_verify_rejects_replayed_request_against_different_path  PASSED
test_verify_rejects_stale_timestamp                  PASSED
test_heartbeat_round_trip                            PASSED
test_full_job_lifecycle_round_trip                   PASSED  (claim→heartbeat→upload→complete)
test_fail_job_records_closed_vocabulary_code         PASSED
test_egress_echo_round_trip                          PASSED
test_unregistered_signing_key_is_rejected  (401)     PASSED
test_artifact_upload_sha256_mismatch_is_rejected (409) PASSED
```
الخادم المرجعي (`apps/scanner/tests/_agent_v1_test_server.py`) طرف اختبار فقط — العميل الحقيقي (`protocol/client.py`) هو تسليم B7.

### 4.7 تحقق الموضع / `pool='sa'` — لا تراجع صامت
```
test_mismatched_vantage_raises_by_default_no_silent_substitution          PASSED (VantageMismatchError)
test_mismatched_vantage_with_flag_but_no_explicit_accept_still_refuses    PASSED (FallbackVantageNotAllowedError)
test_mismatched_vantage_with_flag_and_explicit_accept_is_logged_not_silent PASSED (used_fallback=True, مسجَّل لا صامت)
```
(GeoIP وهمي مُفصَح عنه — لا خدمة GeoIP حقيقية متاحة في هذه البيئة، `doc/phases/B7-report.md§2` ونمط B5/B3.)

### 4.8 التكامل الحقيقي من طرف لطرف — الأول في المشروع
`apps/scanner/tests/test_lab_integration.py::test_s1_honors_reject_through_real_scanner_capture_into_real_gates` **PASSED**:
خادم HTTP محلي حقيقي يخدم `s1-honors-reject.lab`/`ads.lab` حسب ترويسة `Host` ← `tibyan_scanner.capture.session.run_session` (عبر `guarded_fetch` الحقيقي، استثناء Lab Mode، تفويض حقيقي) لخمس جلسات `before` وجلستين `after_reject` ← تحويلها إلى `tibyan.domain.predicates.Phenomenon` حقيقية (لا مُركَّبة يدوياً؛ `matches_recipient` مُشتقَّة فعلياً من هل وصل طلب حقيقي لـ`ads.lab`، وكانت النتيجة `False` في كل الحالات — **حقيقة مرصودة لا مفترضة**) ← `evaluate_predicate`/`classify_verifiability`/`states_complete_and_min_runs` الحقيقية ← `lab.harness.run_scenario` **غير المعدَّل** ← `decide_forward` الحقيقية → `consistent`، مطابق تماماً لحقيقة B6 المرجعية.

## 5. الانحدار الكامل

```
uv run ruff check .      → All checks passed!
uv run mypy              → Success: no issues found in 78 source files
uv run lint-imports      → Contracts: 7 kept, 0 broken  (api-never-imports-scanner الجديد من ضمنها)
npx jscpd --config .jscpd.json → 0 تكرار (threshold 1%)
npm run format:check     → All matched files use Prettier code style!
uv run pytest -q         → 2259 passed, 3 skipped (live_llm), 0 failed
```
2259 = 2204 (B6) + 55 اختباراً جديداً حقيقياً من B7 (`apps/scanner/tests/`)، تطابق مباشر بلا انجراف.

**عطل بيئة تنفيذ حقيقي اكتُشف وأُصلح أثناء هذه الجلسة:** دليل `pytest` المؤقت الافتراضي على Windows (`%TEMP%\pytest-of-Muhannad Mohammed`) رفض `os.scandir` نفسه بـ`PermissionError [WinError 5]` بشكل حتمي متكرر عبر تشغيلتين كاملتين متتاليتين، تحديداً لـ13 اختباراً تستعمل `tmp_path` (`lab/tests/test_generator.py`، `apps/api/tests/test_adapters_llm_doubles.py` — كلاهما من مراحل سابقة، لا من B7). التشخيص الفعلي الذي أثبت أنه عطل بيئة لا انحداراً في الشيفرة: نفس 13 اختباراً + كامل المجموعة كلاهما نجح 100% مع `--basetemp` صريح بدليل أنشأته الجلسة نفسها. تفصيل كامل في `doc/LEARNINGS.md#34`.

## 6. فحص الأسرار قبل أي إيداع

`git status --short` على كل الملفات الجديدة/المُعدَّلة، ثم مقارنة كل محتواها ببصمات المفاتيح الحقيقية الأربع المُستخرَجة من `tools.txt.txt` (بلا طباعة القيم نفسها) — **صفر تطابق**. لا قيمة خام لكوكي/توكن اصطناعي حتى (الاختبارات تستعمل نصوصاً شبيهة الشكل فقط، أُعلنت صراحة "اصطناعية" في كل تعليق).

## 7. ما لم يُبنَ عمداً (مُفصَح عنه، `doc/PLAN.md#B7`/`doc/OPEN_QUESTIONS.md#32-33`)

- Chromium/Playwright الفعلي (§2 أعلاه) — وبالتبعية: تنفيذ JavaScript، محرك أتمتة الموافقة الحقيقي (E3/Consent-O-Matic)، لقطات الشاشة، CDP الحقيقي، نافذة الصمت (I14) بمعناها الزمني الفعلي (آلية DB `zero_window_*` موجودة من B3، لكن لا جلسة متصفح حقيقية تقيسها بعد).
- mTLS حقيقي (شهادات اختبار Ed25519 محلية فقط — توقيع/تحقق الطلبات نفسها حقيقي ومُختبَر، النقل الآمن للمستمع المنفصل خارج النطاق).
- `packages/schemas/agent/*.schema.json` (العقد الرسمي JSON Schema لحزم `/agent/v1`) — العقد الفعلي بُني في شيفرة `protocol/models.py` فقط، لا كمخطط JSON منفصل بعد؛ فجوة توثيقية صريحة يُنصَح بسدّها مبكراً في B8.
- `agent_api` الحقيقي في `apps/api` (الطرف المستقبِل الفعلي لبروتوكول B7) — غير مبني بعد؛ العميل والخادم المرجعي للاختبار فقط.
- ستة من سبعة سيناريوهات B6 المتبقية (`s2`-`s8`) لم تُوصَل بتكامل حقيقي — تحتاج تمثيلاً أغنى من اختيار صفحة بمعامل استعلام (مثل محاكاة أزرار فعلية، أو انتظار سحب الموافقة).

## 8. التوصية لـB8

**B8 — الطابور وخط الأنابيب والمحركات الأساسية** هو التالي منطقياً (`doc/PLAN.md#B8`). أولوية مقترحة: (أ) الطابور الخفيف على PostgreSQL (4.6: `FOR UPDATE SKIP LOCKED`، العقد/fencing، reaper) لأن بروتوكول B7 يفترض وجوده خلف `jobs/claim`؛ (ب) `agent_api` الحقيقي في `apps/api` يستهلك عقد B7 من طرف الخادم الحقيقي (لا المرجعي)، مع كتابة `packages/schemas/agent/*.schema.json` أولاً كمصدر حقيقة رسمي بدل الاكتفاء بالأشكال في `protocol/models.py`؛ (ج) **إن توفرت بيئة تنفيذ بوصول شبكي لـCDN Playwright قبل B8** — إكمال التقاط Chromium حقيقي هو الأعلى عائداً من كل ما تبقّى (يفتح E3 وبقية السيناريوهات الستة دفعة واحدة)، ويُنصَح بتجربته أولاً بمعزل عن بقية B8 إن أمكن.

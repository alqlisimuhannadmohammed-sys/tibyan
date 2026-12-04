# Disconnect (disconnect-tracking-protection)

**الترخيص المتحقَّق:** **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)**. **غير تجاري صراحة** — هذا قيد حقيقي، وليس افتراضاً.

**ما وجدته فعلاً:** الجذر: `Domain/` (على الأرجح تصنيف نطاقات)، `entities.json`، `services.json`، `test_tracking_protection_lists.py`، `LICENSE`، `README.md`، `.github/`. هذا يؤكد أنها قائمة بيانات تصنيف (نطاق ← جهة/فئة) باختبارات بسيطة مرفقة، لا منطق تنفيذي معقد.

**ما لم أتحقق منه:** لم أفتح محتوى `entities.json` أو `services.json` (المخطط الداخلي الفعلي للحقول).

**ما سنأخذه:** يُستعمل **كمصدر ثانٍ مستقل في سجل الجهات** (ENT-05) لرفع درجة الثقة من Documented إلى Verified عند تقاطعه مع مصدر مستقل آخر (مثل Tracker Radar)، **بوسم صريح `license=CC-BY-NC-SA-4.0` و`commercial_use=false`** على كل صف مستورَد منه في `entity_sources`. لا يُستخدم وحده لإنتاج حكم Direct/Potential (أصلاً يحتاج توثيقاً من مصدرين لذلك حسب القسم 3.6.3 من التحليل).

**ما لن نأخذه:** أي استعمال "تجاري" للقائمة ذاتها بمعزل عن الكود الذي يستهلكها (مثل بيعها أو إعادة توزيعها كمنتج بيانات مستقل) دون ترخيص تجاري منفصل من Disconnect — **هذه نقطة توقف فعلية إن قرر المنتج لاحقاً نموذج تسعير** (القسم 8.3.3 من البرومبت الرئيسي).

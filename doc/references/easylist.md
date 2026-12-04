# EasyList / EasyPrivacy

**الترخيص المتحقَّق:** لا يوجد ملف LICENSE داخل الأرشيف نفسه (تحقَّق بالجرد؛ يوجد فقط قسم "## Licence" في `README.md` يحيل لصفحة خارجية). فُتحت الصفحة الرسمية فعلياً عبر WebFetch (`easylist.to/pages/licence.html`، بتاريخ هذا الجرد 2026-11-18): **ترخيص مزدوج، يختار المستخدم أحدهما: GPL v3، أو Creative Commons Attribution-ShareAlike 3.0 Unported**. كلاهما يسمح بالاستعمال التجاري، وكلاهما Copyleft/Share-Alike (أي توزيع لنسخة معدَّلة يلزم نفس الترخيص)، ويُشترط الإسناد: "The EasyList authors (https://easylist.to/)". الصفحة لا تذكر قيداً تجارياً صريحاً.

**ما وجدته فعلاً:** مستودع ضخم (10.34 ميغابايت) نشط جداً (`.github/workflows/` فيه `domain-checker.yml`، `easylist-monitor.yml`، `secure-check.yml`؛ `.husky/` لخطافات git)، فيه `easylist/` و`easylist_cookie/` (كلاهما بملفات README منفصلة — EasyPrivacy واضح أنه ضمن نفس المستودع لا مستودعاً منفصلاً)، وملفات قوالب (`easylist.template`, `easylist-cookie.template`)، وقوائم نزاعات (`disputes/`) وقرارات تحكيم (`dispute_resolution.md`). النطاق يتجاوز حجب الإعلانات إلى منع "أنماط موافقة مخادعة" أيضاً (مذكور صراحة في `README.md`: "Consent messages using any of these techniques").

**ما سنأخذه:** **اعتماد بيانات EasyPrivacy كمصدر تصنيف متتبعات ثانٍ مستقل** (تقاطع المصادر يرفع ثقة الجهة من Documented إلى Verified، القسم 5.3 من البرومبت)، **مع الإسناد الإلزامي الحرفي** في `doc/references/` وفي أي واجهة تعرض مصدر البيانات. أي نسخة مُعدَّلة من بيانات القائمة نوزّعها لاحقاً (لو حدث) يجب أن تحمل نفس الترخيص (GPLv3 أو CC BY-SA 3.0).

**ما لن نأخذه:** منطق حجب الإعلانات نفسه (خارج نطاقنا، تبيان ليس مانع إعلانات — محظور صراحة في البرومبت الرئيسي)، وأدوات البناء الخاصة بهم (`FOP.py`, إلخ).

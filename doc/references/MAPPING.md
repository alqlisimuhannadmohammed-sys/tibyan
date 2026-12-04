# مطابقة أسماء الأرشيفات الفعلية بأسماء القسم 5 من البرومبت الرئيسي

تحقق فعلي عبر `unzip -l` على كل أرشيف في `references/repos/`. كل الأسماء الآتية **مطابقة مباشرة** لما ورد في البرومبت، فلم تظهر أي تسمية مغايرة تحتاج تخمين مطابقة.

| اسم الأرشيف الفعلي | المشروع المقصود في القسم 5 | الحجم |
|---|---|---|
| `Consent-O-Matic-master.zip` | Consent-O-Matic | 909 KB |
| `Open-Cookie-Database-master.zip` | Open Cookie Database | 509 KB |
| `OpenWPM-master.zip` | OpenWPM | 3.24 MB |
| `PolicyGapper-main.zip` | Mobile-IoT-Security-Lab/PolicyGapper | 586 MB |
| `TOS-Summary-main.zip` | edwarddjss/TOS-Summary | 117 KB |
| `TOSRoberta-master.zip` | HimanshuMohanty-Git24/TOSRoberta | 6.65 KB |
| `Terms-and-Conditions-Summarizer-main.zip` | JustinBenito/Terms-and-Conditions-Summarizer | 5.1 KB |
| `disconnect-tracking-protection-master.zip` | Disconnect | 132 KB |
| `easylist-master.zip` | EasyList / EasyPrivacy | 10.34 MB |
| `exodus-1.zip` | Exodus Privacy | 10.06 MB |
| `tos-analyzer-main.zip` | herakles-dev/tos-analyzer (FinePrint) | 992 KB |
| `tracker-radar-collector-main.zip` | DuckDuckGo tracker-radar-collector | 186 KB |
| `tracker-radar-main.zip` | DuckDuckGo Tracker Radar (بيانات) | 127.03 MB |

**غير موجود فعلياً في `references/repos/` رغم ذكره في البرومبت (فجوة جرد):**
- `ToS;DR` (`tosdr/*`, `browser-extensions`, `tosdr-android`, `DocBot`) — **غير محمَّل**. لا يمكن التحقق من تصنيف الحالات ولا من ترخيصه حتى يُنزَّل.
- `Pixel Defence` — **غير محمَّل**. مكتبة أنماط الغموض ستُبنى من الصفر استلهاماً من الوصف فقط (غير موثق).
- `ToS about` / `S&S AI Privacy Policy Summarizer` / `TOS Red-Flag Finder` — **غير محمَّلة**.
- `webXray` — **غير محمَّل**.
- `WhoTracks.me` — **غير محمَّل** (منفصل عن tracker-radar).
- `Blacklight` (The Markup) — **غير محمَّل** (مصدر مغلق أصلاً، منهجية فقط بحسب الوثيقة).
- أبحاث `PoliCheck` / `PolicyLint` / `PoliGraph` / `MAPS` / `OPP-115` / `PrivacyQA` — أوراق بحثية/مجموعات بيانات، لا مستودعات شيفرة؛ لا يوجد ملف محمَّل لها هنا.

هذه كلها تدخل `doc/OPEN_QUESTIONS.md` كفجوة غير معطِّلة — لا تمنع B0 لكنها تحتاج قراراً قبل R2/R3 حين نحتاجها فعلياً (ENT-02 خاصة Tracker Radar موجود، لكن ToS;DR وPixel Defence مطلوبان لـ POL-08/POL-01 في R1/R2).

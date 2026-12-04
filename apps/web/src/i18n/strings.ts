/**
 * Centralized Arabic UI copy (AC-7.8's intent: "no Arabic text outside
 * packages/i18n and server labels" — a real standalone `packages/i18n`
 * package does not exist yet, B1-B9 never created one, and starting one
 * now for a single consuming app would be premature infrastructure ahead
 * of a second consumer; `doc/DECISIONS.md#D-ENG-B10-*` records this as a
 * disclosed, narrower stand-in: one module, not scattered JSX literals).
 * Every string a human reads that did NOT come from the server
 * (`label_ar`, `detail`, `sentence_ar`-shaped text) lives here, so a
 * single grep finds all client-authored copy. I12 (no categorical legal
 * judgments) and I6 (no score/grade/rating/risk wording) apply to every
 * value in this file, same as server strings.
 */
export const strings = {
  appName: "تبيان",
  tagline: "ما يقولونه… مقابل ما يفعلونه",

  nav: {
    submit: "بدء تدقيق",
    list: "تدقيقاتي",
  },

  shell: {
    skip: "تخطَّ إلى المحتوى",
    sidebarLabel: "التنقّل في تبيان",
    navigationLabel: "مساحة العمل",
    brandSubtitle: "ما يقولونه… مقابل ما يفعلونه",
    sidebarNote: "وحين لا نستطيع الإثبات، نقول ذلك. لا درجات امتثال ولا أحكام قانونية آلية.",
    footerStatus: "واجهة متصلة بخدمات تبيان",
    privacyChip: "أدلة وحدود واضحة",
    newAudit: "بدء تدقيق",
    footer: "تبيان — معلومات تقنية مرصودة، وليست رأياً قانونياً.",
    mobileMenuOpen: "فتح القائمة",
    mobileMenuClose: "إغلاق القائمة",
    pages: {
      home: "الرئيسية",
      submit: "الرئيسية · بدء تدقيق",
      status: "متابعة الفحص",
      result: "تقرير التدقيق",
      list: "تدقيقاتي",
      demo: "إعادة عرض تدقيق محفوظ",
      evidence: "تفاصيل الأدلة",
      regulatory: "الصلة التنظيمية",
      methodology: "كيف يعمل تبيان؟",
      about: "حول المشروع والثوابت",
    },
    nav: {
      group: "عن تبيان",
      home: "الرئيسية",
      newScan: "فحص جديد",
      history: "سجل الفحوصات",
      methodology: "كيف يعمل تبيان؟",
      about: "حول المشروع والثوابت",
      reportGroup: "التقرير النشط حالياً",
      reportSummary: "ملخص التقرير",
      evidenceDetails: "تفاصيل الأدلة",
      regulatoryRelevance: "الصلة التنظيمية",
    },
    home: {
      eyebrow: "منصة تدقيق اتساق الخصوصية",
      title: "ما يقولونه…",
      titleAccent: "مقابل ما يفعلونه.",
      description:
        "يفحص تبيان سياسة الخصوصية والسلوك التقني الذي أمكن رصده في المتصفح، ويربط كل نتيجة بما يدعمها من أدلة وحدود استنتاج.",
      principle: "وحين لا نستطيع الإثبات، نقول ذلك.",
      scopeHeading: "ما الذي يقدمه تبيان؟",
      scopePolicy: "قراءة الإفصاحات في سياسة الخصوصية وربطها بادعاء محدد.",
      scopeBrowser: "عرض السلوك الذي رُصد فعلياً ضمن جلسات الفحص فقط.",
      scopeLimits: "لا يرى ما يحدث على الخوادم ولا يصدر رأياً قانونياً.",
      verdictHeading: "أنواع النتائج",
      verdicts: [
        "تناقض مباشر",
        "عدم اتساق محتمل",
        "إفصاح غائب",
        "إفصاح غامض",
        "متسق مع الأدلة المرصودة",
        "أدلة غير كافية",
      ],
      whatItChecksHeading: "ما الذي يفحصه تبيان؟",
      whatItChecksBody:
        "يفتح تبيان موقعك كما يفتحه الزائر، ويقرأ سياسة الخصوصية، ثم يقارن ما تقوله السياسة بما يحدث فعلًا في المتصفح: الاتصالات بجهات خارجية، الكوكيز، والتخزين. يستغرق الفحص عادةً من دقيقة إلى ثلاث دقائق.",
      scopeNoticeHeading: "حدود الفحص",
      scopeNoticeBody:
        "يُفحص ما يظهر للزائر قبل أي موافقة. لا يُختبر تسجيل الدخول ولا حالة رفض الموافقة، ولا يُرصد ما يجري على خوادم الموقع. النتائج معلومات تقنية وليست رأيًا قانونيًا.",
    },
    methodology: {
      heading: "كيف يعمل تبيان",
      intro:
        "يفصل تبيان بين ما تقوله سياسة الخصوصية وما يحدث فعليًا في المتصفح، ثم يقارن بينهما وفق قواعد ثابتة. النموذج اللغوي لا يصدر الأحكام؛ الأحكام تصدر عن قواعد ثابتة فقط.",
      stages: [
        {
          title: "استقبال الموقع والتحقق منه",
          description:
            "يتحقق تبيان من عنوان الموقع وموافقتك على إجراء الفحص قبل أي خطوة أخرى، ويرفض أي عنوان داخلي أو غير آمن.",
        },
        {
          title: "قراءة سياسة الخصوصية",
          description:
            "يقرأ تبيان سياسة الخصوصية (من رابطها أو من نص تلصقه) ويستخرج منها الادعاءات، كل ادعاء مرتبط باقتباس حرفي من النص نفسه.",
        },
        {
          title: "رصد السلوك في المتصفح",
          description:
            "يرصد تبيان ما يحدث فعلًا أثناء تصفح الموقع: الاتصالات بجهات خارجية، والكوكيز، والتخزين — ضمن ما يظهر للزائر فقط.",
        },
        {
          title: "ربط الأدلة بالادعاءات",
          description:
            "يربط تبيان كل ادعاء بما رُصد فعليًا، ويوضح مدى قوة الدليل وحدوده.",
        },
        {
          title: "تطبيق قواعد الحكم",
          description:
            "تُطبَّق قواعد ثابتة على كل ادعاء لتحديد مدى اتساقه مع ما رُصد — بلا تقدير بشري وبلا تقدير من نموذج لغوي.",
        },
        {
          title: "عرض التقرير",
          description:
            "يعرض التقرير النتائج وأدلتها وحدود الفحص، مع إمكانية تنزيله كاملًا.",
        },
      ],
      boundaryHeading: "ما الذي لا يستنتجه تبيان؟",
      boundaries: [
        "لا يصف نتيجة بأنها رأي قانوني أو امتثال نظامي.",
        "لا يستنتج ما يحدث على الخادم من ملاحظة المتصفح وحدها.",
        "غياب حدث مرصود لا يثبت غياب السلوك خارج نطاق الفحص.",
      ],
    },
    about: {
      heading: "حول مشروع تبيان والثوابت",
      intro:
        "تبيان أداة تدقيق تقارن ادعاءات سياسة الخصوصية بالسلوك التقني المرصود فعلياً، لكل ادعاء وحسب حالة الموافقة. «قرينة» اسم داخلي لمحرك الحكم والبوابات، وليس اسم المنتج.",
      tagline: "ما يقولونه… مقابل ما يفعلونه.",
      principle: "وحين لا نستطيع الإثبات، نقول ذلك.",
      rulesHeading: "ضوابط لا يتجاوزها النظام",
      rulesEyebrow: "ثوابت المنتج",
      rules: [
        { code: "I1", text: "لا يصدر حكم التناقض المباشر إلا بعد اجتياز جميع شروط بوابته." },
        { code: "I2", text: "كل اقتباس معروض يُتحقق من وجوده حرفياً في الوثيقة." },
        {
          code: "I3",
          text: "أسماء الأنظمة وأرقام المواد لا تُنشأ؛ مصدرها سجل المراجع القانونية فقط.",
        },
        {
          code: "I4",
          text: "الجهة المستدل عليها أو غير المعروفة لا تدخل في حكم تناقض مباشر أو عدم اتساق محتمل.",
        },
        { code: "I5", text: "لكل حكم حدود استنتاج غير فارغة تُعرض بوضوح." },
        { code: "I6", text: "لا درجة أو مجموع أو ترتيب امتثال؛ النتائج ستة أحكام وصفية مستقلة." },
        {
          code: "I7",
          text: "لا تُعرض قيم Cookies أو Tokens الخام؛ تقتصر البيانات على البصمة والطول.",
        },
        { code: "I8", text: "لا يبدأ فحص هدف قبل ضوابط SSRF والتحقق من التفويض." },
        { code: "I9", text: "سجل الأدلة لا يُعدَّل بعد تسجيله، ومترابط ببصمات للتحقق من سلامته." },
        {
          code: "I10",
          text: "كل حزمة تدقيق تتضمن manifest يتيح معرفة إعدادات الفحص وإعادة تتبعه.",
        },
        {
          code: "I11",
          text: "أدلة Lens موسومة كأدلة مستخدم ومعزولة، ولا ترفع الحكم قبل تأكيدها بفحص نظيف.",
        },
        {
          code: "I12",
          text: "لا يصدر النظام حكماً قانونياً آلياً أو يصف نتيجة بعبارات قانونية قاطعة.",
        },
        {
          code: "I13",
          text: "تصنيف قابلية التحقق A–D مغلق؛ الفئة C لا تصل إلى التناقض المباشر أو عدم الاتساق المحتمل أو المتسق.",
        },
        { code: "I14", text: "لا تُسجّل نافذة الصمت كإدخال إذا لم يثبت في السجل حدوث إدخال." },
        {
          code: "I15",
          text: "المؤشر الجغرافي يُعرض مع أساسه وثقته، ولا يُعامل كحقيقة عن مكان نقل البيانات.",
        },
        {
          code: "I16",
          text: "الادعاء المرتبط بغرض يحتاج إلى PA2 قبل أن يبلغ حكم التناقض المباشر.",
        },
        {
          code: "I17",
          text: "أنواع المراحل والأحكام والأدلة تأتي من قواميس مغلقة ولا تُخترع في الواجهة.",
        },
        { code: "I18", text: "الملاحظات الوصفية لا تدخل في الأحكام ولا في حساب تغطية الأدلة." },
        {
          code: "I19",
          text: "لا تُرسل Sec-GPC أو DNT، ولا تختلف ترويسات الجلسات إلا وفق ملف الفحص المعلن.",
        },
      ],
      verdictHeading: "الأحكام الستة المعتمدة",
      verdicts: [
        "تناقض مباشر",
        "عدم اتساق محتمل",
        "إفصاح غائب",
        "إفصاح غامض",
        "متسق مع الأدلة المرصودة",
        "أدلة غير كافية",
      ],
      statusHeading: "التزامنا",
      statusText: "هذه الثوابت تحكم كل فحص يُجريه تبيان، بلا استثناء.",
    },
  },

  /**
   * Task 3 — the real "الرئيسية" (home) landing page, distinct from
   * `shell.home` above (which still backs the `submit` route's own
   * hero/home-grid layout in App.tsx and is left untouched here). Every
   * verdict label below is copied verbatim from `shell.about.verdicts`
   * (same order as `VERDICT_KIND_VALUES` in `@tibyan/schemas`) — never
   * re-authored — and the six short descriptions stay consistent with
   * CLAUDE.md's definitions and I6 (no score/grade/rating/risk wording).
   */
  homePage: {
    eyebrow: "منصة تدقيق اتساق الخصوصية",
    heading: "تبيان يقارن بين ما تقوله سياسة الخصوصية وما يُرصد فعلياً",
    description:
      "يقرأ تبيان ادعاءات سياسة الخصوصية، ويربطها بالسلوك التقني الذي أمكن رصده في المتصفح فعلياً، ثم يعرض النتيجة مع أدلتها وحدود استنتاجها — بلا درجة امتثال وبلا رأي قانوني.",
    principle: "وحين لا نستطيع الإثبات، نقول ذلك.",
    ctaStartScan: "ابدأ فحصًا",
    howItWorksHeading: "كيف يعمل تبيان؟",
    howItWorksIntro: "ست مراحل من استقبال الهدف حتى عرض التقرير وحزمة الأدلة.",
    howItWorksReadMore: "اقرأ التفاصيل",
    verdictsHeading: "الأحكام الستة",
    verdictsIntro: "لا سابع ولا درجة — كل فحص ادعاء ينتهي إلى واحد من هذه الأحكام الستة فقط.",
    verdictDescriptions: [
      "دليل موثَّق يناقض نص الادعاء مباشرة، بعد اجتياز كل شروط بوابته الحتمية.",
      "مؤشرات تستدعي المراجعة دون اكتمال كل شروط التناقض المباشر.",
      "سلوك رُصد فعلياً دون أن تذكره السياسة في الادعاء المقابل له.",
      "صياغة الادعاء غامضة بما يمنع مطابقتها بدقة بما رُصد.",
      "ما رُصد متسق مع نص الادعاء ضمن حدود الفحص المعلنة.",
      "الأدلة المتاحة لا تكفي لإصدار أي من الأحكام الأخرى.",
    ] as readonly string[],
    trustHeading: "ثوابت لا نتجاوزها",
    trustPrinciples: [
      "النموذج اللغوي لا يرفع حكماً أبداً — فقط البوابات والقواعد الحتمية ترفع الحكم.",
      "لا درجة أو تصنيف امتثال رقمي؛ النتائج ستة أحكام وصفية مستقلة فقط.",
      "سجل الأدلة لا يُعدَّل بعد تسجيله، ويمكن التحقق من سلامته لاحقًا.",
      "كل حكم يُعرض معه حدود استنتاجه، ولا يُقدَّم كرأي قانوني أو حكم نظامي آلي.",
    ] as readonly string[],
    recordedOutputsHeading: "مخرجات حقيقية مسجّلة",
    recordedOutputsIntro:
      "تدقيقات حية مكتملة فعلاً ضد نطاقات اختبار (.lab) ثابتة — ليست سيناريو مُحاكى، ونتائجها مأخوذة حرفياً من تقارير محفوظة.",
    recordedOutputsBadge: "مخرجات حقيقية مسجّلة",
    recordedOutputsDateLabel: "تاريخ الإصدار",
    recordedOutputsHashLabel: "بصمة SHA-256 (مختصرة)",
    recordedOutputsHostLabel: "نطاق الفحص",
    recordedOutputsVerdictLabel: "الحكم المسجَّل",
    recordedOutputsSourceNote:
      "المصدر: doc/phases/TRY-IT-evidence/ — تقرير PDF حقيقي صادر عن مسار الفحص الحي الكامل.",
  },

  submit: {
    heading: "بدء تدقيق جديد",
    modeLabel: "طريقة الفحص",
    modeLive: "موقع حقيقي",
    modeLab: "مختبر (بيانات تجريبية)",
    urlLabel: "عنوان الموقع المراد فحصه",
    urlPlaceholder: "https://example.com",
    policyUrlLabel: "رابط سياسة الخصوصية (اختياري)",
    policyTextLabel: "أو ألصق نص سياسة الخصوصية مباشرة (اختياري، يتجاوز اكتشاف الرابط التلقائي)",
    policyBothWarning:
      "أدخل رابط السياسة أو الصقه نصاً، وليس كليهما معاً — النص المُلصَق إن وُجد يتجاوز الرابط.",
    // B35 (OWNER DECISION, doc/DECISIONS.md): open-target mode's wording --
    // "the user confirms the scan is for demonstrating the model and
    // accepts responsibility for the requested scan" -- sent as
    // ack_version "2026-1-open-targets" for live-mode submissions.
    ackLabel:
      "أقرّ بأن هذا الفحص يُجرى لأغراض عرض نموذج تبيان التجريبي، وأتحمّل مسؤولية الفحص الذي طلبته",
    submitButton: "ابدأ الفحص",
    submitting: "جارٍ الإرسال…",
    idempotencyNote: "كل محاولة إرسال تحمل معرّفاً فريداً يمنع تكرار نفس الطلب عن طريق الخطأ.",
    labEtld1: "النطاق (المختبر)",
    labSiteUrl: "رابط الموقع (المختبر)",
    labPolicyUrl: "رابط السياسة (المختبر)",
    labClaimJson: "ادعاء المختبر (JSON) — يطابق الحقل الحقيقي الذي يتطلبه الخادم لوضع المختبر",
    exampleChipsLabel: "جرّب:",
    demoDisclosureSummary: "عرض توضيحي (اختياري)",
    tryItHeading: "جرّب سيناريو جاهزاً",
    tryItBadge: "بيانات اختبار (مختبر)",
    tryItIntro: "يملأ هذا الزر حقول النموذج ببيانات تجريبية جاهزة؛ لا يزال الإرسال فعلك أنت.",
    tryItScenarioAButton: "سيناريو أ — موقع من طرف أول فقط",
    tryItScenarioADescription: "النتيجة المتوقَّعة: أدلة غير كافية للحكم.",
    tryItScenarioBButton: "سيناريو ب — مشاركة موثَّقة مع طرف ثالث",
    tryItScenarioBDescription: "النتيجة المتوقَّعة: عدم اتساق بين السياسة وما رُصد فعليًا.",
    duplicateHeading: "يوجد فحص سابق لهذا الموقع",
    duplicateExplanation:
      "سبق لهذا المتصفح أن أرسل فحصاً بنفس عنوان الموقع (ورابط السياسة إن وُجد) اليوم.",
    duplicateViewLatest: "عرض آخر نتيجة",
    duplicateRescan: "تجاهل والمتابعة بفحص جديد",
  },

  status: {
    heading: "سير الفحص الحيّ",
    liveRegionLabel: "حالة الفحص الحيّة",
    connecting: "جارٍ الاتصال بتدفّق الأحداث…",
    stagesHeading: "مراحل الفحص",
    waitingForStage: "بانتظار بدء المراحل…",
    queuedWaitingPrefix: "في قائمة الانتظار — عدد الفحوصات قبل هذا الفحص:",
    queuedWaitingSuffix: "",
    liveClaimExtractionUnavailable:
      "لم يُجمع أي دليل لهذا التدقيق: استخراج الادعاءات من سياسة الخصوصية غير متاح بعد. لم يبدأ جلب السياسة أو فحص الموقع.",
    outcome: {
      completed: "اكتمل الفحص",
      completed_with_limitations: "اكتمل الفحص (بحدود استنتاج مسجَّلة)",
      failed: "تعذّر إكمال الفحص",
      canceled: "أُلغي الفحص",
    } as Record<string, string>,
    viewReport: "عرض التقرير",
    cancelButton: "إلغاء هذا الفحص",
    namedImpact: "الأثر المسمّى",
    queuedPlain: "في الانتظار",
    elapsedPrefix: "الوقت المنقضي:",
    retryButton: "إعادة المحاولة",
    genericStageFailure: "حدث خطأ أثناء هذه المرحلة.",
    policyNotFoundHeading: "تعذّر العثور على سياسة الخصوصية",
    policyNotFoundExplanation:
      "لم يتمكّن الفحص من العثور على رابط سياسة الخصوصية تلقائياً على هذا الموقع. يمكنك لصق الرابط الصحيح يدوياً ثم إعادة الفحص.",
    policyUrlInputLabel: "رابط سياسة الخصوصية",
    rescanButton: "أعد الفحص",
    rescanSubmitting: "جارٍ إرسال الفحص الجديد…",
    policyUrlRequired: "الرجاء لصق رابط سياسة الخصوصية أولاً.",
    policyUrlInvalid: "هذا لا يبدو رابطاً صالحاً. تأكّد من كتابته كاملاً (مثال: https://example.com/privacy).",
    policyUrlMustBeHttps: "يجب أن يبدأ الرابط بـ https:// لأسباب تتعلق بالأمان.",
    rescanNeedsOriginalTarget:
      "تعذّر إعادة الفحص تلقائياً لأن عنوان الموقع الأصلي غير متاح في هذه الجلسة (مثلاً بعد إعادة تحميل الصفحة). افتح فحصاً جديداً وأدخل عنوان الموقع ورابط السياسة يدوياً.",
    auditIdLabel: "معرّف الفحص:",
    elapsedLabel: "الوقت المنقضي:",
    progressLabel: "التقدّم:",
    statusChip: {
      queued: "قيد الانتظار",
      running: "جارٍ التنفيذ",
      completed: "اكتمل",
      completed_with_limitations: "اكتمل (بحدود)",
      failed: "فشل",
      canceled: "أُلغي",
    } as Record<string, string>,
    reportPreparing: "يجري إعداد التقرير…",
    queuedTooLong: "الفحص ينتظر دوره، الخدمة مشغولة حاليًا.",
  },

  result: {
    heading: "تقرير التدقيق",
    zeroActionEgressHeading: "ما خرج دون أي إجراء منك",
    observationsEmpty: "لم يُرصد شيء من هذا النوع في هذا الفحص.",
    observationsDisclaimer: "هذه ملاحظات للاطلاع فقط ولا تدخل في أي حكم.",
    observationsLimitationsLabel: "حدود",
    verdictsHeading: "الأحكام",
    noVerdictsYet: "لا أحكام مسجَّلة لهذا الفحص حتى الآن.",
    quoteHeading: "الاقتباس",
    gateChecklistHeading: "ما الذي دعم هذا الحكم",
    limitationsHeading: "حدود الاستنتاج",
    limitationsAlwaysShown: "تُعرض حدود الاستنتاج دائماً لكل حكم، بغض النظر عن نوعه.",
    ambiguityBasisHeading: "أساس الغموض",
    ambiguityBasisEmpty:
      "لا أساس غموض مسجَّل لهذا الحكم (هذا القسم يظهر فقط عند حكم «إفصاح غامض»).",
    vaguenessFlagsHeading: "أعلام الغموض في هذا الاقتباس",
    evidenceHeading: "الأدلة",
    evidenceEmpty: "لا أدلة مرتبطة بهذا الحكم.",
    humanReviewHeading: "المراجعة البشرية",
    humanReviewUnreviewed: "لم تُراجَع بعد",
    regulatoryHeading: "الصلة التنظيمية",
    regulatoryEmpty: "لا صلة تنظيمية مسجَّلة لهذا الحكم.",
    // REG-03/04 (B16، Analysis 6 §7.7.9): العبارة الثابتة الظاهرة دائماً
    // عند عرض أي صلة تنظيمية — معلومة للاطلاع وليست رأياً قانونياً.
    regulatoryDisclaimer: "معلومة تنظيمية للاطلاع فقط، ولا تمثل رأياً قانونياً.",
    // موضوع مطابَق بلا مرجع موثَّق بعد في ref.legal_refs (نص Analysis 6
    // §7.7.9 الحرفي) — لا يُخترع مرجع، ولا يُخفى الموضوع نفسه.
    regulatoryNoRefYet: "لا مرجع منظّم موثّق بعد لهذا الموضوع في قاعدتنا.",
    regulatoryVerifiedAtLabel: "تاريخ التحقق",
    regulatorySourceLink: "المصدر",
    // REG-04: تسمية الطبقات الثلاث المعروضة منفصلة داخل كل بطاقة حكم
    // (تقني ← اتساق ← صلة تنظيمية، Preliminary analysis §9.1).
    layerTechnicalLabel: "الطبقة الأولى: الدليل التقني",
    layerConsistencyLabel: "الطبقة الثانية: الاتساق مع الأدلة",
    layerRegulatoryLabel: "الطبقة الثالثة: الصلة التنظيمية",
    ceilingLabel: "سقف الحكم",
    directionLabel: "اتجاه الحكم",
    directionForward: "من الادعاء إلى الحدث",
    directionReverse: "من الحدث إلى الادعاء",
    graphHeading: "سجل الأدلة المترابط",
    graphUnavailable: "لا تتوفر بيانات لهذا القسم بعد لهذا الفحص.",
    graphEmpty: "لا عُقد مسجَّلة في سجل الأدلة لهذا الفحص.",
    graphLegend:
      "كل عقدة تمثّل عنصراً مرصوداً فعلياً (ادعاء/حدث/جهة/حكم/حدّ استنتاج/...)، وكل حافة علاقة مسمّاة صراحة بينها — لا درجة ولا وزن رقمي على أي عقدة أو حافة.",
    downloadBundleButton: "تنزيل حزمة التدقيق (ZIP)",
    consentMatrixHeading: "مصفوفة حالات الموافقة",
    consentMatrixLegend:
      "الصفوف ظواهر مرصودة فعلياً (وجهة × نوع حدث × معرّفات)، والأعمدة حالات الموافقة الأربع. التمييز بين «لم يُرصد» و«لم يُختبر» إلزامي — الثانية لا تعني أن الظاهرة غير موجودة، بل أن هذه الحالة لم تُفحص أصلاً.",
    consentMatrixEmpty: "لا صفوف مصفوفة بعد لهذا الفحص.",
    consentPersistenceHeading: "ثبات الرفض بعد إعادة التحميل",
    cellObserved: "رُصد",
    cellNotObserved: "لم يُرصد",
    cellNotTested: "لم تُختبر هذه الحالة",
    cellInvalidSession: "جلسة غير صالحة",
    cellOutOfClaimScope: "لا يدحض ولا يثبت",
    consentStateBefore: "قبل",
    consentStateAfterReject: "بعد الرفض",
    consentStateReloadAfterReject: "بعد إعادة التحميل عقب الرفض",
    consentStateAfterAccept: "بعد القبول",
    persistenceHonored: "ثابت",
    persistenceRecurred: "عاد للظهور بعد إعادة التحميل",
    persistenceCannotDetermine: "تعذّر التحديد",
    downloadReportPdfButton: "تنزيل تقرير PDF",
    downloadReportPdfPending: "جارٍ تجهيز ملف PDF…",
    downloadReportPdfDone: "اكتمل تنزيل ملف PDF.",
    downloadBundlePending: "جارٍ تجهيز الحزمة…",
    downloadBundleUnavailable: "حزمة التدقيق غير متاحة بعد لهذا الفحص (لم تكتمل المراجعة بعد).",
    downloadBundleDone: "اكتمل تنزيل حزمة التدقيق.",
    // EVD-07 (B13 بنت الواجهة الخلفية، B18 يبني عرضها — Analysis 6 §7.7.8).
    coverageHeading: "تغطية الأدلة",
    coverageDisclaimer: "تقيس هذه الكسور قابلية التحقق، لا الامتثال.",
    coverageEmpty: "لا صفوف تغطية بعد لهذا الفحص.",
    coverageNotApplicable: "لا ينطبق",
    coverageMetricClaim: "الادعاءات",
    coverageMetricEvent: "الأحداث",
    coverageMetricIdentity: "الهوية",
    coverageScopeAll: "الكل",
    coverageScopeZeroAction: "ما خرج دون أي إجراء",
    // WEB-10 — وضع الإعادة (Analysis 6 §7.7.13/AC-7.15): شريط ثابت غير
    // قابل للطي، يوضّح صراحة أن هذا عرض لتدقيق محفوظ فعلاً ولا فحص حيّ الآن.
    demoBannerLabel: "إشعار وضع الإعادة",
    demoBannerPrefix: "عرض مُعاد لتدقيق محفوظ بتاريخ",
    demoBannerSuffix: "لا يجري فحص الآن.",
    demoSyntheticSiteBadge: "عرض توضيحي ببيانات اختبار.",
    // B32a Part B: ملخّص سلسلة التجزئة/البيان (manifest) الحقيقي من
    // GET /audits/{id}/report، وملاحظة منهجية قصيرة تُعرَّف قرينة فيها
    // كاسم داخلي لمحرك الحكم فقط (D-OWNER-3) — لا كاسم منتج.
    manifestHeading: "ملخّص سلسلة التجزئة",
    manifestUnavailable: "لم يكتمل التقرير النهائي لهذا الفحص بعد.",
    manifestFormatLabel: "الصيغة",
    manifestTemplateVersionLabel: "إصدار القالب",
    manifestHashLabel: "بصمة SHA-256",
    manifestCreatedAtLabel: "وقت الإصدار",
    manifestOpenButton: "عرض ملخّص سلسلة التجزئة",
    manifestCloseButton: "إغلاق",
    // B36: الملخص التنفيذي بالحالات الوصفية الثلاث — لا حالة رابعة، ولا
    // عبارة "آمن"/"الموقع آمن" في أي مكان (ممنوع نهائياً حتى هنا).
    executiveSummaryHeading: "الملخص التنفيذي",
    executiveSummaryRisksObserved:
      "رُصدت إشارات تستدعي الانتباه ضمن نطاق الفحص — راجع الأحكام أدناه لتفاصيل كل حالة.",
    executiveSummaryNoRisksObserved: "لم يُرصد وجود مخاطر ضمن نطاق الفحص",
    executiveSummaryInsufficientEvidence:
      "الأدلة المرصودة غير كافية لتكوين استنتاج ضمن نطاق هذا الفحص.",
    verdictDistributionHeading: "توزيع الأحكام",
    // الصياغة هنا تكرّر حرفياً ما يعرضه LimitationList لنفس الكودين، حتى لا
    // يتعارض الملخص التنفيذي مع قائمة حدود الاستنتاج التقنية أدناه.
    limitationNotePolicyFromRelatedDomain:
      "⚠ السياسة المحللة تعود لنطاق آخر مرتبط، وليس النطاق المفحوص مباشرة",
    limitationNoteExtractionBudgetExhausted:
      "⚠ تم تحليل جزء من السياسة فقط بسبب حدود المعالجة",
    methodologyNoteHeading: "ملاحظة منهجية",
    // REPORT-REWRITE: no internal engine name here anymore — a reader of
    // the report has no reason to know what the backend calls its own
    // judgment engine internally (that stays an implementation detail,
    // documented elsewhere for the team itself).
    methodologyNote:
      "الأحكام أعلاه تصدر عن قواعد حتمية فقط، لا عن تقدير بشري ولا عن نموذج لغوي — النموذج اللغوي المستخدم في هذا الفحص لا يرفع أي حكم بنفسه أبداً، دوره الوحيد تفسير نص أو تخفيف درجة يقين قاعدة حتمية سبق أن قررتها. النتائج ستة أحكام وصفية مستقلة فقط، بلا أي رقم أو تقييم كمّي في أي مكان من هذا التقرير.",
  },

  /** Task 4 — صفحة "تفاصيل الأدلة" (`#/evidence/:auditId`): مستكشف الأدلة
   * التقني لكل حكم على حدة. كل حقل معروض هنا مأخوذ حرفياً من
   * `VerdictDetailOut`/`ObservationsOut`/`ReportOut` الحقيقية — لا حقل
   * مُخترَع، ولا قيمة كوكيز خام (I7: اسم+طول/بصمة فقط، والواجهة الخلفية
   * الحقيقية أصلاً لا تُرجع قيمة الكوكيز الخام في أي استجابة). */
  evidence: {
    heading: "تفاصيل الأدلة",
    intro:
      "استكشاف الأدلة وراء كل حكم على حدة — الأحداث التقنية المرصودة، وما رُصد من كوكيز وتخزين وجهات خارجية، وبصمة التحقق من حزمة التدقيق.",
    filterLabel: "تصفية حسب نوع الحكم",
    filterAll: "كل الأحكام",
    findingSelectorLabel: "اختر ادعاءً لعرض أدلته",
    noFindingsForFilter: "لا توجد أحكام من هذا النوع لهذا الفحص.",
    noFindingsAtAll: "لا توجد أحكام مسجَّلة بعد لهذا الفحص.",
    selectedFindingHeading: "الأدلة التقنية للادعاء المحدَّد",
    eventsLogHeading: "الأحداث المرصودة",
    evidenceHashHeading: "بصمة التحقق",
    evidenceHashNote: "بصمة التحقق هذه لحزمة التدقيق الكاملة، وليست لكل حكم على حدة.",
    evidenceHashUnavailable: "لم يكتمل التقرير النهائي بعد — لا بصمة تحقق لعرضها.",
    technicalObservationsHeading: "ملاحظات السلوك التقني المرصود",
    technicalObservationsNote: "تُعرض هنا كل الملاحظات المرصودة لهذا الفحص.",
  },

  /** Task 5 — صفحة "الصلة التنظيمية" (`#/regulatory/:auditId`). كل حقل
   * معروض هنا مأخوذ حرفياً من `RegulatoryRelevanceOut`/`RegulatoryRefOut`
   * الحقيقية (B16, REG-03) — لا اسم نظام ولا رقم مادة مُخترَع (I3). */
  regulatory: {
    heading: "الصلة التنظيمية",
    intro:
      "عرض السياق التنظيمي الموثق المرتبط بموضوع كل ادعاء من المراجع الرسمية المدقَّقة فقط — ليس رأياً قانونياً ولا حكماً بمخالفة.",
    disclaimerHeading: "إخلاء مسؤولية ثابت",
    disclaimerText: "هذا المحتوى معلوماتي فقط وليس استشارة قانونية.",
    findingsHeading: "الأحكام وصلتها التنظيمية",
    noFindingsAtAll: "لا توجد أحكام مسجَّلة بعد لهذا الفحص — لا صلة تنظيمية لعرضها.",
    noRegulatoryDataForAudit: "لا يوجد ربط تنظيمي موثّق لأي من أحكام هذا الفحص بعد.",
    noDataForFinding: "لا يوجد ربط تنظيمي موثّق لهذا الادعاء.",
    lawNameLabel: "اسم النظام",
    articleRefLabel: "رقم المادة",
    excerptLabel: "المقتطف الرسمي الحرفي",
    sourceLabel: "المصدر الرسمي",
    sourceLinkText: "فتح بوابة المصدر الرسمي",
    verifiedAtLabel: "تاريخ التحقق والتوثيق",
  },

  /**
   * MY-AUDITS: "تدقيقاتي" rebuilt around a real, honest constraint — there
   * is no anonymous "list my audits" endpoint (`GET /api/v1/audits`
   * requires the placeholder bearer token, and there is no token-issuance
   * flow in this phase, `doc/DECISIONS.md#D-ENG-B9-2`/`#D-OWNER-6`) — so
   * this page is built from this browser's own remembered audit ids
   * (`lib/recentSubmissions.ts#listMyAudits`) plus one real
   * `GET /audits/{id}` per id. The word "token" and any login/rمز concept
   * are deliberately absent from this section now.
   */
  list: {
    heading: "تدقيقاتي",
    newScanButton: "فحص جديد",
    countLabel: "عدد الفحوص",
    browserScopeNote: "تظهر هنا الفحوص التي أجريتها من هذا المتصفح.",
    clearButton: "مسح القائمة من هذا المتصفح",
    clearNote: "هذا لا يحذف الفحوصات من الخادم — فقط من قائمة هذا المتصفح.",
    empty: "لا توجد تدقيقات مسجَّلة بعد في هذا المتصفح.",
    emptyCta: "ابدأ فحصًا",
    openDemo: "افتح كعرض مُعاد (Replay)",
    searchLabel: "ابحث بالنطاق",
    searchPlaceholder: "مثال: example.com",
    statusFilterLabel: "تصفية حسب الحالة",
    statusFilterAll: "جميع الحالات",
    sortLabel: "ترتيب حسب التاريخ",
    sortNewest: "الأحدث أولاً",
    sortOldest: "الأقدم أولاً",
    resultCountLabel: "عدد النتائج المطابقة",
    noResultsForFilters: "لا توجد تدقيقات مطابقة لخيارات البحث أو التصفية الحالية.",
    statusLoading: "جارٍ التحميل…",
    statusRunning: "جارٍ التنفيذ",
    viewReportButton: "عرض التقرير",
    downloadPdfButton: "تحميل PDF",
    continueProgressButton: "متابعة التقدم",
    rescanButton: "إعادة الفحص",
    rescanSubmitting: "جارٍ إرسال فحص جديد…",
    previousScansLabel: "فحوص سابقة",
    previousScansHide: "إخفاء الفحوص السابقة",
    outcomeRisksObserved: "مخاطر ملحوظة",
    outcomeNoRisksObserved: "لا مخاطر ملحوظة ضمن النطاق المفحوص",
    outcomeInsufficientEvidence: "أدلة غير كافية",
  },

  errors: {
    heading: "تعذّر إكمال الطلب",
    transport: "تعذّر الاتصال بالخادم. تحقّق من الاتصال وحاول مرة أخرى.",
    retryButton: "حاول مرة أخرى",
    genericLinkLabel: "رابط ذو صلة",
    recentAuditRetryHint: "يمكنك إعادة فحص هذا الموقع",
  },

  common: {
    loading: "جارٍ التحميل…",
    close: "إغلاق",
  },
} as const;

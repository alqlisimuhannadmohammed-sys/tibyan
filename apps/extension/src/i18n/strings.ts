/**
 * Centralized Arabic copy for عدسة تبيان's side panel — same disclosed
 * stand-in `apps/web/src/i18n/strings.ts` already established for
 * `packages/i18n` not existing yet (one module per app, not a shared
 * package, `doc/DECISIONS.md`). I6 (no score/grade/rating/risk) and I12
 * (no "مخالف/باطل" legal-violation language) apply to every string here —
 * verified by `src/__tests__/bannedPhrases.test.ts`, which scans this file
 * and every rendered screen.
 *
 * HARD RULE (CLAUDE.md/task): "قرينة"/"Qarina" must NEVER appear anywhere
 * in this file or any other user-facing string — grepped explicitly in
 * `bannedPhrases.test.ts`.
 */
export const strings = {
  appName: "عدسة تبيان",
  tagline: "ما يقولونه… مقابل ما يفعلونه",

  consent: {
    heading: "قبل أن نبدأ",
    weDoHeading: "ما تفعله هذه الإضافة",
    weDoList: [
      "تقرأ روابط سياسة الخصوصية ولافتة الموافقة في الصفحة المفتوحة فقط، عند نقرك.",
      "تعرض محلياً النطاقات الخارجية التي رأتها الصفحة بعد تحميلها.",
      "تبدأ فحصاً كاملاً في تبيان فقط بعد موافقتك الصريحة على كل محاولة.",
    ],
    weDontHeading: "ما لا تفعله أبداً",
    weDontList: [
      "لا تتتبّع تاريخ تصفحك ولا تستعلم عن مواقع لم تطلب فحصها.",
      "لا ترسل قيم الكوكيز أو الرموز الخام أبداً — بصمة وطول فقط عند الحاجة.",
      "لا تحكم بنفسها على أي موقع؛ الحكم يأتي من فحص تبيان النظيف فقط.",
    ],
    policyLink: "سياسة خصوصية الإضافة",
    acceptButton: "أوافق، ابدأ الاستخدام",
  },

  idle: {
    heading: "لم تُحلَّل هذه الصفحة بعد",
    analyzeButton: "حلّل هذه الصفحة",
  },

  detection: {
    heading: "نتيجة الكشف",
    policyCandidatesHeading: "روابط سياسة محتملة",
    noPolicyFound: "لم نجد رابط سياسة خصوصية في هذه الصفحة — هذا لا يعني بالضرورة غياب السياسة.",
    bannerFoundLabel: "عُثر على لافتة موافقة (كشف نصي فقط)",
    bannerNotFoundLabel: "لم نعثر على لافتة موافقة ظاهرة.",
    domainsHeading: "النطاقات التي رأيناها في هذه الصفحة بعد تحميلها",
    domainsEmpty: "لم نرصد نطاقات خارجية في هذه الصفحة.",
    domainsCaveat:
      "هذه رؤية محلية بعد تحميل الصفحة فقط، وقد تأثرت بتفاعل سابق لك مع هذا الموقع — وليست مراقبة لما قبل أي إجراء منك.",
    startFullAuditButton: "افحص هذا الموقع فحصاً كاملاً",
  },

  preview: {
    heading: "المعاينة والإقرار",
    payloadHeading: "ما الذي سيُرسل",
    attachEvidenceLabel: "أرفق ما رصدتُه (النطاقات الخارجية) — معطَّل افتراضياً",
    ackText: "أقرّ بأن بدء هذا الفحص يتم بعلمي ولأغراض تقييم اتساق السياسة المعلَنة فقط.",
    sendButton: "إرسال",
    cancelButton: "إلغاء",
  },

  progress: {
    heading: "جارٍ الفحص",
    cancelButton: "إلغاء هذا الفحص",
    outcome: {
      queued: "في الانتظار",
      running: "قيد التنفيذ",
      completed: "اكتمل الفحص",
      completed_with_limitations: "اكتمل الفحص (بحدود استنتاج مسجَّلة)",
      failed: "تعذّر إكمال الفحص",
      canceled: "أُلغي الفحص",
    } as Record<string, string>,
  },

  summary: {
    heading: "الملخّص",
    verdictCountsHeading: "عدد كل نوع من الأحكام",
    openFullReportButton: "افتح التقرير الكامل في تبيان",
    browserScopeNote: "ضمن ما يرصده المتصفح — انظر التقرير الكامل للتفاصيل والحدود.",
  },

  failure: {
    heading: "تعذّر إكمال الطلب",
    retryButton: "حاول مرة أخرى",
  },

  settings: {
    heading: "الإعدادات",
    versionLabel: "إصدار الإضافة",
    policyLink: "سياسة خصوصية الإضافة",
    clearLocalDataButton: "حذف السجل المحلي",
  },

  common: {
    loading: "جارٍ التحميل…",
    close: "إغلاق",
  },
} as const;

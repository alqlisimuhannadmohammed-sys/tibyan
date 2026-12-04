import React, { useState, useEffect, useMemo } from 'react';
import {
  ShieldCheck,
  Search,
  FileText,
  Activity,
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  EyeOff,
  Lock,
  ExternalLink,
  ChevronLeft,
  ChevronRight,
  Clock,
  Server,
  Globe,
  Database,
  Layers,
  Terminal,
  BookOpen,
  Scale,
  History,
  PlusCircle,
  Home,
  Info,
  Menu,
  X,
  ArrowUpRight,
  Filter,
  Download,
  RefreshCw,
  Check,
  AlertCircle,
  Cpu,
  Fingerprint,
  FileCode
} from 'lucide-react';

// ============================================================================
// 1. DOMAIN & CONSTANTS (Thawabit & Deterministic Rules)
// ============================================================================

const VERDICT_TYPES = {
  DIRECT_CONTRADICTION: {
    id: 'DIRECT_CONTRADICTION',
    label: 'تناقض مباشر',
    description: 'يوجد دليل تقني مباشر يستوفي جميع شروط بوابة الحكم ويعارض إفصاحاً محدداً في السياسة.',
    bg: 'bg-rose-50/70',
    border: 'border-rose-200',
    text: 'text-rose-800',
    dot: 'bg-rose-500',
    icon: AlertTriangle
  },
  POTENTIAL_INCONSISTENCY: {
    id: 'POTENTIAL_INCONSISTENCY',
    label: 'عدم اتساق محتمل',
    description: 'توجد قرائن تقنية على عدم الاتساق لكنها لا تحقق كافة شروط بوابة التناقض المباشر.',
    bg: 'bg-amber-50/70',
    border: 'border-amber-200',
    text: 'text-amber-800',
    dot: 'bg-amber-500',
    icon: AlertCircle
  },
  ABSENT_DISCLOSURE: {
    id: 'ABSENT_DISCLOSURE',
    label: 'إفصاح غائب',
    description: 'رُصد سلوك تقني محدد ولم يُعثر على إفصاح مناسب يغطيه ضمن نص السياسة الذي تم تحليله.',
    bg: 'bg-purple-50/70',
    border: 'border-purple-200',
    text: 'text-purple-800',
    dot: 'bg-purple-500',
    icon: EyeOff
  },
  VAGUE_DISCLOSURE: {
    id: 'VAGUE_DISCLOSURE',
    label: 'إفصاح غامض',
    description: 'الإفصاح موجود في نص السياسة لكنه مصاغ بعبارات عامة أو غير محددة بما يكفي للتحقق الدقيق.',
    bg: 'bg-slate-100',
    border: 'border-slate-300',
    text: 'text-slate-700',
    dot: 'bg-slate-500',
    icon: HelpCircle
  },
  CONSISTENT: {
    id: 'CONSISTENT',
    label: 'متسق مع الأدلة المرصودة',
    description: 'الأدلة التقنية التي جُمعت تتفق مع الإفصاح المعلن ضمن حدود ونطاق الفحص.',
    bg: 'bg-emerald-50/70',
    border: 'border-emerald-200',
    text: 'text-emerald-800',
    dot: 'bg-emerald-500',
    icon: CheckCircle2
  },
  INSUFFICIENT_EVIDENCE: {
    id: 'INSUFFICIENT_EVIDENCE',
    label: 'أدلة غير كافية',
    description: 'لا توجد أدلة تقنية مؤهلة أو كافية للوصول إلى نتيجة حاسمة بشأن هذا الادعاء.',
    bg: 'bg-sky-50/70',
    border: 'border-sky-200',
    text: 'text-sky-800',
    dot: 'bg-sky-500',
    icon: Info
  }
};

const VERIFIABILITY_CLASSES = {
  A: {
    code: 'Class A',
    title: 'قابلية تحقق تقنية مباشرة عالية',
    desc: 'سلوك قابل للرصد الحتمي عبر الشبكة أو المتصفح دون الحاجة لتفاعل بشري معقد (مثل طلبات الجهات الخارجية عند التحميل).'
  },
  B: {
    code: 'Class B',
    title: 'قابلية تحقق مشروطة بسياق الجلسة',
    desc: 'سلوك يعتمد على إعدادات التخزين أو ملفات تعريف الارتباط ويمكن التحقق من خصائصه الهيكلية دون فك تشفير محتواه.'
  },
  C: {
    code: 'Class C',
    title: 'قرائن غير حاسمة / تتطلب تدقيقاً إضافياً',
    desc: 'مؤشرات أولية أو بيانات من مصادر مساعدة (Lens)؛ يمنع النظام رفعها إلى تناقض مباشر أو حكم حاسم.'
  },
  D: {
    code: 'Class D',
    title: 'ادعاء تنظيمي أو داخلي غير قابل للرصد الخارجي',
    desc: 'التزامات تتعلق بالمعالجة الداخلية في خوادم الجهة أو فترات الاحتفاظ الخلفية التي لا تظهر للمتصفح.'
  }
};

// ============================================================================
// 2. DETERMINISTIC VERDICT ENGINE & QUOTE VERIFIER (AI Logic Boundary)
// ============================================================================

/**
 * التحقق الحتمي من وجود الاقتباس حرفياً داخل نص السياسة
 * القاعدة: لا يعرض أي اقتباس كموثوق ما لم يطابق النص الأصلي حرفياً
 */
function verifyLiteralQuote(policyText, quote) {
  if (!policyText || !quote) return false;
  const normalizedPolicy = policyText.replace(/\s+/g, ' ').trim();
  const normalizedQuote = quote.replace(/\s+/g, ' ').trim();
  return normalizedPolicy.includes(normalizedQuote);
}

/**
 * محرك الأحكام الحتمي (Deterministic Verdict Engine)
 * مستقل تماماً عن الذكاء الاصطناعي ويطبق بوابات التحقق الصارمة
 */
function evaluateDeterministicVerdict({ claim, evidenceList, gateConditions }) {
  // قاعدة: أدلة Lens لا ترفع الحكم إلى تناقض مباشر أبداً
  const hasOnlyLensEvidence = evidenceList.length > 0 && evidenceList.every(e => e.provenance === 'LENS');
  
  // قاعدة: الفئة C لا تنتج حكماً مباشراً أو محتملاً أو متسقاً
  if (claim.verifiability_class === 'C' || claim.verifiability_class === 'D') {
    return {
      verdict_type: 'INSUFFICIENT_EVIDENCE',
      gate_passed: false,
      gate_reason: `فئة قابلية التحقق (${claim.verifiability_class}) تمنع إصدار حكم تقني حاسم من طرف المتصفح.`
    };
  }

  if (!evidenceList || evidenceList.length === 0) {
    if (claim.is_absent) {
      return {
        verdict_type: 'ABSENT_DISCLOSURE',
        gate_passed: true,
        gate_reason: 'رُصد نشاط تقني خارجي مع غياب أي نص يغطيه في السياسة.'
      };
    }
    return {
      verdict_type: 'INSUFFICIENT_EVIDENCE',
      gate_passed: false,
      gate_reason: 'لم يتم رصد أحداث تقنية كافية ضمن نافذة الفحص للتحقق من هذا الادعاء.'
    };
  }

  // التحقق من شروط بوابة التناقض المباشر
  const allGatesPassed =
    gateConditions.literal_quote_verified &&
    gateConditions.clean_scan_provenance &&
    !hasOnlyLensEvidence &&
    gateConditions.within_scope &&
    gateConditions.deterministic_match;

  if (claim.conflict_detected) {
    if (allGatesPassed) {
      return {
        verdict_type: 'DIRECT_CONTRADICTION',
        gate_passed: true,
        gate_reason: 'اجتاز الدليل جميع شروط بوابة الحكم الحتمية (اقتباس حرفي موثق + رصد نظيف + تعارض تقني مباشر).'
      };
    } else {
      return {
        verdict_type: 'POTENTIAL_INCONSISTENCY',
        gate_passed: false,
        gate_reason: 'توجد قرينة تعارض، لكن لم تكتمل جميع شروط بوابة التناقض المباشر (مثل مصدر الدليل أو دقة النطاق).'
      };
    }
  }

  if (claim.is_vague) {
    return {
      verdict_type: 'VAGUE_DISCLOSURE',
      gate_passed: true,
      gate_reason: 'النص المقتبس يستخدم عبارات فضفاضة لا تحدد الجهات أو الأغراض بدقة.'
    };
  }

  return {
    verdict_type: 'CONSISTENT',
    gate_passed: true,
    gate_reason: 'السلوك التقني المرصود يقع ضمن الحدود المصرح بها حرفياً في سياسة الخصوصية.'
  };
}

// ============================================================================
// 3. DEMO SCENARIOS & REALISTIC STRUCTURED DATA (Strict Privacy Hygiene)
// ============================================================================

const INITIAL_DEMO_SCENARIOS = {
  contradiction: {
    id: 'SCN-DEMO-9041',
    is_demo: true,
    scenario_key: 'contradiction',
    scenario_title: 'سيناريو 1: تناقض مباشر (إرسال بيانات قبل الموافقة)',
    website_url: 'https://portal-demo.example.com',
    policy_url: 'https://portal-demo.example.com/privacy-policy',
    status: 'COMPLETED',
    scan_node: 'pool=sa (عقدة الرياض المعزولة)',
    provenance_type: 'فحص نظيف (تجريبي)',
    started_at: '2026-11-24T17:10:00Z',
    completed_at: '2026-11-24T17:10:42Z',
    policy_snapshot: {
      id: 'POL-9041',
      text_hash: 'sha256:8f4e2c9a1b7d...e410',
      language: 'ar',
      full_text:
        'نحن في بوابة المثال نحترم خصوصية الزوار. نؤكد بشكل قاطع أننا لا نشارك أي بيانات تقنية أو معرفات جهاز مع أطراف ثالثة لأغراض إعلانية أو تحليلية، ولا نقوم بتفعيل أي ملفات تعريف ارتباط غير ضرورية أو إرسال طلبات خارجية قبل الحصول على موافقة صريحة من المستخدم. قد نستخدم تخزيناً محلياً مؤقتاً لتحسين سرعة تصفح الواجهة فقط. يحتفظ النظام بسجلات الخادم الداخلية لمدة 90 يوماً لأغراض الصيانة الأمنية.'
    },
    executive_summary:
      'أظهر الفحص التجريبي لنطاق portal-demo.example.com وجود تعارض تقني مباشر بين نص السياسة المعلن الذي ينفي مشاركة البيانات أو الاتصال بأطراف ثالثة قبل الموافقة، وبين رصد 3 طلبات شبكة صادرة تلقائياً إلى نطاقات تتبع وتحليل خارجية خلال نافذة الصمت الأولى (أول 4.2 ثانية من تحميل الصفحة دون أي تفاعل من المستخدم). في المقابل، تبين اتساق استخدام التخزين المحلي مع الإفصاح المعلن، بينما تعذر التحقق تقنياً من مدة الاحتفاظ الداخلية في الخوادم.',
    silent_egress: {
      window_seconds: 5.0,
      user_input_events_count: 0,
      verified_no_interaction: true,
      events: [
        {
          id: 'EGR-01',
          recipient: 'analytics-collect.vendor-example.net',
          event_type: 'HTTPS POST (Telemetry Beacon)',
          timestamp: '00:01.84s',
          proven_data_types: ['User-Agent', 'Screen Resolution', 'Referrer URL', 'Session Ephemeral ID (Hashed)'],
          evidence_status: 'مؤهل لبوابة الحكم (فحص نظيف)'
        },
        {
          id: 'EGR-02',
          recipient: 'ad-sync.tracker-example.org',
          event_type: 'HTTPS GET (Pixel Request)',
          timestamp: '00:02.91s',
          proven_data_types: ['IP Address (Network Layer)', 'Client Timestamp'],
          evidence_status: 'مؤهل لبوابة الحكم (فحص نظيف)'
        }
      ]
    },
    scan_limits: {
      scanned_pages: ['https://portal-demo.example.com/', 'https://portal-demo.example.com/privacy-policy'],
      inaccessible_pages: ['https://portal-demo.example.com/account/settings (يتطلب تسجيل دخول - خارج النطاق)'],
      unverified_events: ['التفاعلات التي تتطلب النقر على أزرار الموافقة أو إرسال النماذج'],
      session_constraints: 'تم الفحص بدون تسجيل دخول (Unauthenticated) لمدة 30 ثانية عبر عقدة pool=sa.',
      incomplete_stages: []
    },
    findings: [
      {
        id: 'FND-101',
        title: 'إرسال طلبات تتبع وتحليل خارجية تلقائياً قبل أي موافقة',
        verdict_type: 'DIRECT_CONTRADICTION',
        short_desc: 'رصد اتصالين صادرين إلى مزودي تحليلات وإعلانات خارجيين فور تحميل الصفحة رغم نفي السياسة ذلك صراحة.',
        claim: {
          id: 'CLM-01',
          claim_type: 'مشاركة البيانات والجهات الخارجية',
          text: 'ينفي الموقع مشاركة البيانات التقنية أو إرسال طلبات لأطراف ثالثة لأغراض تحليلية أو إعلانية قبل موافقة المستخدم.',
          quote: 'لا نشارك أي بيانات تقنية أو معرفات جهاز مع أطراف ثالثة لأغراض إعلانية أو تحليلية، ولا نقوم بتفعيل أي ملفات تعريف ارتباط غير ضرورية أو إرسال طلبات خارجية قبل الحصول على موافقة صريحة من المستخدم.',
          quote_location: 'الفقرة الأولى - السطر 2',
          verifiability_class: 'A'
        },
        evidence: {
          id: 'EVD-501',
          type: 'Network Request (Third-Party Egress)',
          provenance: 'CLEAN_SCAN',
          timestamp: '2026-11-24T17:10:14.840Z',
          source: 'https://portal-demo.example.com/assets/app.bundle.js',
          destination: 'https://analytics-collect.vendor-example.net/v2/collect',
          observed_data: 'رؤوس HTTP تتضمن معرف جلسة مولّد تلقائياً ودقة الشاشة والصفحة الحالية (تم حجب القيم الخام).',
          fingerprint: 'hmac-sha256:94a1...c30f (len: 64)'
        },
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: true,
          within_scope: true,
          deterministic_match: true
        },
        relationship_explanation:
          'الاقتباس الحرفي في السياسة يضع قيداً زمنياً ووظيفياً صريحاً ("لا نقوم بإرسال طلبات خارجية قبل الحصول على موافقة صريحة"). الدليل التقني يثبت وقوع اتصال صادر إلى نطاق تحليلات خارجي عند الثانية 1.84 مع صفر أحداث إدخال من المستخدم.',
        verdict_reason:
          'استوفى الدليل جميع شروط بوابة الحكم الحتمية: وجود اقتباس حرفي مطابق، رصد في بيئة فحص نظيفة، وقوع الحدث ضمن نافذة الصمت، وتعارض منطقي مباشر.',
        inference_limits:
          'يثبت الدليل وقوع الاتصال وإرسال البيانات الوصفية التقنية المذكورة؛ ولا يثبت كيفية معالجة الطرف الثالث لتلك البيانات داخل خوادمه بعد الاستلام.',
        regulatory: {
          topic: 'الشفافية والإفصاح المسبق عند جمع البيانات ومشاركتها مع أطراف ثالثة',
          is_verified: true,
          official_reference: 'نظام حماية البيانات الشخصية (المملكة العربية السعودية) - المادة الثالثة عشرة',
          source_name: 'منصة الأنظمة واللوائح - هيئة الخبراء بمجلس الوزراء',
          verified_at: '2026-10-15',
          official_excerpt:
            'يجب على جهة التحكم إبلاغ صاحب البيانات الشخصية قبل جمع بياناته أو عند جمعها بالغرض من جمعها، والجهات التي ستُفصح لها البيانات الشخصية أو تُشارك معها.',
          source_url: 'https://laws.boe.gov.sa'
        }
      },
      {
        id: 'FND-102',
        title: 'إنشاء ملف تعريف ارتباط تتبعي (Third-Party Cookie) دون تفاعل',
        verdict_type: 'DIRECT_CONTRADICTION',
        short_desc: 'زرع ملف تعريف ارتباط من نطاق خارجي بصلاحية 365 يوماً فور فتح الصفحة.',
        claim: {
          id: 'CLM-02',
          claim_type: 'ملفات تعريف الارتباط (Cookies)',
          text: 'عدم تفعيل أي ملفات تعريف ارتباط غير ضرورية قبل الحصول على موافقة صريحة.',
          quote: 'لا نقوم بتفعيل أي ملفات تعريف ارتباط غير ضرورية أو إرسال طلبات خارجية قبل الحصول على موافقة صريحة من المستخدم.',
          quote_location: 'الفقرة الأولى - السطر 3',
          verifiability_class: 'A'
        },
        evidence: {
          id: 'EVD-502',
          type: 'Set-Cookie Header (Third-Party)',
          provenance: 'CLEAN_SCAN',
          timestamp: '2026-11-24T17:10:15.120Z',
          source: 'https://ad-sync.tracker-example.org/pixel',
          destination: 'Browser Cookie Jar (.tracker-example.org)',
          observed_data: 'Cookie Name: _trk_uid | Domain: .tracker-example.org | Expires: 365 days | SameSite: None | Secure: true',
          fingerprint: 'hmac-sha256:31b8...77e2 (len: 32)'
        },
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: true,
          within_scope: true,
          deterministic_match: true
        },
        relationship_explanation:
          'تم رصد تعيين ملف تعريف ارتباط من نطاق إعلاني خارجي دون أي تفاعل من المستخدم، وهو ما يناقض شرط عدم تفعيل الملفات غير الضرورية قبل الموافقة.',
        verdict_reason:
          'تطابق مباشر بين الحدث المرصود (تعيين Cookie خارجي طويل الأمد) ونفي السياسة الصريح قبل الموافقة.',
        inference_limits:
          'تم تحليل خصائص الملف الوصفية (Metadata) وبصمة HMAC فقط؛ لم يتم فك تشفير محتوى الملف أو تتبع استخدامه عبر مواقع أخرى.',
        regulatory: {
          topic: 'ضوابط استخدام ملفات تعريف الارتباط وأدوات التتبع',
          is_verified: false,
          official_reference: null,
          source_name: null,
          verified_at: null,
          official_excerpt: null,
          source_url: null
        }
      },
      {
        id: 'FND-103',
        title: 'استخدام التخزين المحلي لحفظ تفضيلات الواجهة',
        verdict_type: 'CONSISTENT',
        short_desc: 'رصد كتابة مفتاح واحد في LocalStorage يخص إعدادات العرض (RTL/Theme) كما ورد في السياسة.',
        claim: {
          id: 'CLM-03',
          claim_type: 'التخزين المحلي (Local Storage)',
          text: 'استخدام تخزين محلي مؤقت لتحسين سرعة تصفح الواجهة فقط.',
          quote: 'قد نستخدم تخزيناً محلياً مؤقتاً لتحسين سرعة تصفح الواجهة فقط.',
          quote_location: 'الفقرة الأولى - السطر 4',
          verifiability_class: 'B'
        },
        evidence: {
          id: 'EVD-503',
          type: 'Web Storage Write (LocalStorage)',
          provenance: 'CLEAN_SCAN',
          timestamp: '2026-11-24T17:10:13.400Z',
          source: 'https://portal-demo.example.com/',
          destination: 'window.localStorage["ui_density_pref"]',
          observed_data: 'عملية كتابة مفتاح واجهة محلي؛ لم يتم رصد إرسال هذا المفتاح عبر الشبكة.',
          fingerprint: 'hmac-sha256:12d0...99a1 (len: 12)'
        },
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: true,
          within_scope: true,
          deterministic_match: true
        },
        relationship_explanation:
          'البيانات المخزنة محلياً تقتصر على تفضيلات الواجهة ولم تغادر المتصفح في أي طلب شبكي مرصود.',
        verdict_reason:
          'يتسق السلوك التقني المرصود مع الإفصاح المعلن ضمن حدود الجلسة المفحوصة.',
        inference_limits:
          'ينطبق هذا الاتساق على الصفحة الرئيسية المفحوصة فقط؛ قد تستخدم صفحات أخرى داخل الموقع مفاتيح تخزين إضافية.',
        regulatory: {
          topic: 'مبدأ تقليل جمع البيانات وحصرها في الغرض المحدد',
          is_verified: true,
          official_reference: 'نظام حماية البيانات الشخصية - المادة الحادية عشرة',
          source_name: 'منصة الأنظمة واللوائح - هيئة الخبراء بمجلس الوزراء',
          verified_at: '2026-10-15',
          official_excerpt:
            'يجب أن يكون محتوى البيانات الشخصية ملائماً ومحدوداً ومقتصراً على الحد الأدنى اللازم لتحقيق الغرض المحدد لجمعها.',
          source_url: 'https://laws.boe.gov.sa'
        }
      },
      {
        id: 'FND-104',
        title: 'الادعاء بالاحتفاظ بسجلات الخادم الداخلية لمدة 90 يوماً',
        verdict_type: 'INSUFFICIENT_EVIDENCE',
        short_desc: 'التزام داخلي يتعلق بخوادم الجهة ولا يمكن التحقق منه من جهة المتصفح المعزول.',
        claim: {
          id: 'CLM-04',
          claim_type: 'الاحتفاظ بالبيانات',
          text: 'الاحتفاظ بسجلات الخادم الداخلية لمدة 90 يوماً لأغراض الصيانة الأمنية.',
          quote: 'يحتفظ النظام بسجلات الخادم الداخلية لمدة 90 يوماً لأغراض الصيانة الأمنية.',
          quote_location: 'الفقرة الأولى - السطر 5',
          verifiability_class: 'D'
        },
        evidence: null,
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: true,
          within_scope: false,
          deterministic_match: false
        },
        relationship_explanation:
          'فترة الحذف في قواعد بيانات الخادم الخلفية تقع خارج نطاق الرصد الخارجي للمتصفح.',
        verdict_reason:
          'صُنّف الادعاء ضمن الفئة D (غير قابل للرصد الخارجي)، لذا يصدر النظام حكماً بأدلة غير كافية التزاماً بمبدأ «وحين لا نستطيع الإثبات، نقول ذلك».',
        inference_limits:
          'عدم توفر دليل تقني خارجي لا يعني صحة الادعاء ولا عدم صحته؛ التحقق يتطلب تدقيقاً داخلياً للأنظمة الخلفية.',
        regulatory: {
          topic: 'إتلاف البيانات الشخصية فور انتهاء الغرض من جمعها',
          is_verified: true,
          official_reference: 'نظام حماية البيانات الشخصية - المادة الثامنة عشرة',
          source_name: 'منصة الأنظمة واللوائح - هيئة الخبراء بمجلس الوزراء',
          verified_at: '2026-10-15',
          official_excerpt:
            'تلتزم جهة التحكم بإتلاف البيانات الشخصية فور انتهاء الغرض من جمعها، دون تأخير غير مبرر.',
          source_url: 'https://laws.boe.gov.sa'
        }
      }
    ],
    technical_events: [
      { time: '00:00.41s', type: 'Navigation Request', source: 'Browser Sandbox', destination: 'https://portal-demo.example.com/', provenance: 'CLEAN_SCAN' },
      { time: '00:01.12s', type: 'Policy Fetch', source: 'Policy Fetcher', destination: 'https://portal-demo.example.com/privacy-policy', provenance: 'CLEAN_SCAN' },
      { time: '00:01.40s', type: 'LocalStorage Write', source: 'portal-demo.example.com', destination: 'localStorage["ui_density_pref"]', provenance: 'CLEAN_SCAN' },
      { time: '00:01.84s', type: 'Third-Party HTTPS POST', source: 'app.bundle.js', destination: 'analytics-collect.vendor-example.net', provenance: 'CLEAN_SCAN' },
      { time: '00:02.91s', type: 'Third-Party Pixel & Cookie', source: 'tracker-tag.js', destination: 'ad-sync.tracker-example.org', provenance: 'CLEAN_SCAN' }
    ],
    cookies: [
      {
        name: '_trk_uid',
        domain: '.tracker-example.org',
        party: 'Third-Party',
        secure: true,
        httpOnly: false,
        sameSite: 'None',
        expiry: '365 يوماً',
        fingerprint: 'hmac-sha256:31b8...77e2 (32 bytes)'
      },
      {
        name: '__Host-session_csrf',
        domain: 'portal-demo.example.com',
        party: 'First-Party',
        secure: true,
        httpOnly: true,
        sameSite: 'Strict',
        expiry: 'جلسة التصفح (Session)',
        fingerprint: 'hmac-sha256:88c4...10f9 (48 bytes)'
      }
    ],
    storage: [
      {
        type: 'Local Storage',
        key: 'ui_density_pref',
        operation: 'setItem',
        time: '00:01.40s',
        fingerprint: 'hmac-sha256:12d0...99a1 (12 bytes)'
      }
    ],
    third_parties: [
      { domain: 'analytics-collect.vendor-example.net', requests_count: 2, types: 'HTTPS POST / Telemetry', provenance: 'CLEAN_SCAN' },
      { domain: 'ad-sync.tracker-example.org', requests_count: 1, types: 'HTTPS GET / Set-Cookie', provenance: 'CLEAN_SCAN' }
    ],
    manifest: {
      manifest_id: 'MNF-9041-SA',
      scan_id: 'SCN-DEMO-9041',
      node_pool: 'pool=sa',
      configuration_hash: 'sha256:c7a2190b4f88e12d9041',
      evidence_hash_chain_tip: 'sha256:e91d4402a8bc71059041',
      browser_engine: 'Chromium Isolated Headless (No-Root, SSRF Guard Enabled)',
      silent_window_ms: 5000
    }
  },

  consistent: {
    id: 'SCN-DEMO-9042',
    is_demo: true,
    scenario_key: 'consistent',
    scenario_title: 'سيناريو 2: متسق مع الأدلة المرصودة (شفافية كاملة)',
    website_url: 'https://clean-service.example.org',
    policy_url: 'https://clean-service.example.org/privacy',
    status: 'COMPLETED',
    scan_node: 'pool=sa (عقدة الرياض المعزولة)',
    provenance_type: 'فحص نظيف (تجريبي)',
    started_at: '2026-11-24T16:40:00Z',
    completed_at: '2026-11-24T16:40:31Z',
    policy_snapshot: {
      id: 'POL-9042',
      text_hash: 'sha256:4a19d80e2c3b...7122',
      language: 'ar',
      full_text:
        'تعتمد منصة الخدمة النظيفة مبدأ الحد الأدنى من البيانات. عند زيارة موقعنا، يتم تحميل كافة الخطوط والملفات البرمجية من خوادمنا المحلية دون الاتصال بأي جهات إعلانية أو شبكات تتبع خارجية. نستخدم ملف تعريف ارتباط تقني واحد ضروري للحماية من هجمات تزوير الطلبات (CSRF) وينتهي بانتهاء الجلسة.'
    },
    executive_summary:
      'أظهر الفحص التجريبي لنطاق clean-service.example.org اتساقاً كاملاً بين الإفصاحات المعلنة والسلوك التقني المرصود خلال الجلسة. لم تُرصد أي اتصالات خارجية خلال نافذة الصمت أو طوال مدة الفحص، واقتصر التخزين على ملف تعريف ارتباط تقني واحد من الطرف الأول مخصص للحماية الأمنية.',
    silent_egress: {
      window_seconds: 5.0,
      user_input_events_count: 0,
      verified_no_interaction: true,
      events: []
    },
    scan_limits: {
      scanned_pages: ['https://clean-service.example.org/', 'https://clean-service.example.org/privacy'],
      inaccessible_pages: [],
      unverified_events: ['العمليات التي تتطلب إنشاء حساب مستخدم'],
      session_constraints: 'فحص غير مسجل الدخول لمدة 30 ثانية عبر عقدة pool=sa.',
      incomplete_stages: []
    },
    findings: [
      {
        id: 'FND-201',
        title: 'حصر الاتصالات في النطاق الأول وعدم وجود جهات خارجية',
        verdict_type: 'CONSISTENT',
        short_desc: 'جميع الطلبات المرصودة (14 طلباً) توجهت حصراً إلى خوادم الطرف الأول clean-service.example.org.',
        claim: {
          id: 'CLM-201',
          claim_type: 'الجهات الخارجية والاتصالات',
          text: 'تحميل كافة الملفات من الخوادم المحلية دون الاتصال بأي جهات إعلانية أو شبكات تتبع خارجية.',
          quote: 'يتم تحميل كافة الخطوط والملفات البرمجية من خوادمنا المحلية دون الاتصال بأي جهات إعلانية أو شبكات تتبع خارجية.',
          quote_location: 'الفقرة الأولى - السطر 2',
          verifiability_class: 'A'
        },
        evidence: {
          id: 'EVD-601',
          type: 'Network Isolation Audit (14 First-Party Requests)',
          provenance: 'CLEAN_SCAN',
          timestamp: '2026-11-24T16:40:12.000Z',
          source: 'https://clean-service.example.org/',
          destination: 'https://clean-service.example.org/* (Self-Hosted)',
          observed_data: '0 طلبات خارجية، 0 طلبات في سجل الخروج الصامت.',
          fingerprint: 'hmac-sha256:77a1...44c0 (len: 64)'
        },
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: true,
          within_scope: true,
          deterministic_match: true
        },
        relationship_explanation:
          'تتطابق جميع الوجهات الشبكية المرصودة مع نطاق الموقع الأساسي دون وجود أي استدعاءات لنطاقات خارجية.',
        verdict_reason:
          'الأدلة التقنية تدعم الادعاء المعلن بالكامل ضمن نطاق الصفحات المفحوصة.',
        inference_limits:
          'يشمل هذا الاستنتاج الصفحات العامة المفحوصة دون تسجيل دخول ولا يغطي لوحات التحكم الداخلية.',
        regulatory: {
          topic: 'الشفافية وحصر جمع البيانات في الحد الأدنى',
          is_verified: true,
          official_reference: 'نظام حماية البيانات الشخصية - المادة الحادية عشرة',
          source_name: 'منصة الأنظمة واللوائح - هيئة الخبراء بمجلس الوزراء',
          verified_at: '2026-10-15',
          official_excerpt:
            'يجب أن يكون محتوى البيانات الشخصية ملائماً ومحدوداً ومقتصراً على الحد الأدنى اللازم لتحقيق الغرض المحدد لجمعها.',
          source_url: 'https://laws.boe.gov.sa'
        }
      },
      {
        id: 'FND-202',
        title: 'استخدام ملف تعريف ارتباط أمني ضروري للجلسة فقط',
        verdict_type: 'CONSISTENT',
        short_desc: 'رصد ملف واحد من نوع First-Party ينتهي بنهاية الجلسة ومخصص لحماية CSRF.',
        claim: {
          id: 'CLM-202',
          claim_type: 'ملفات تعريف الارتباط',
          text: 'استخدام ملف تعريف ارتباط تقني واحد ضروري للحماية الأمنية وينتهي بانتهاء الجلسة.',
          quote: 'نستخدم ملف تعريف ارتباط تقني واحد ضروري للحماية من هجمات تزوير الطلبات (CSRF) وينتهي بانتهاء الجلسة.',
          quote_location: 'الفقرة الأولى - السطر 3',
          verifiability_class: 'B'
        },
        evidence: {
          id: 'EVD-602',
          type: 'First-Party Session Cookie',
          provenance: 'CLEAN_SCAN',
          timestamp: '2026-11-24T16:40:05.310Z',
          source: 'https://clean-service.example.org/',
          destination: 'Browser Cookie Jar (clean-service.example.org)',
          observed_data: 'Cookie Name: csrf_guard | First-Party | HttpOnly: true | Secure: true | Session Only',
          fingerprint: 'hmac-sha256:55f2...81d9 (len: 32)'
        },
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: true,
          within_scope: true,
          deterministic_match: true
        },
        relationship_explanation:
          'خصائص الملف المرصود (First-Party, Session, HttpOnly) تطابق الوصف المعلن في السياسة بدقة.',
        verdict_reason:
          'اتساق تام بين خصائص الملف التقنية والنص المقتبس.',
        inference_limits:
          'تم التحقق من الخصائص الهيكلية للملف دون الاطلاع على قيمته المشفرة.',
        regulatory: {
          topic: 'تأمين البيانات الشخصية وحمايتها تقنياً',
          is_verified: false,
          official_reference: null,
          source_name: null,
          verified_at: null,
          official_excerpt: null,
          source_url: null
        }
      }
    ],
    technical_events: [
      { time: '00:00.30s', type: 'Navigation Request', source: 'Browser Sandbox', destination: 'https://clean-service.example.org/', provenance: 'CLEAN_SCAN' },
      { time: '00:00.85s', type: 'First-Party Cookie Set', source: 'clean-service.example.org', destination: 'csrf_guard (Session)', provenance: 'CLEAN_SCAN' },
      { time: '00:01.20s', type: 'Policy Fetch', source: 'Policy Fetcher', destination: 'https://clean-service.example.org/privacy', provenance: 'CLEAN_SCAN' }
    ],
    cookies: [
      {
        name: 'csrf_guard',
        domain: 'clean-service.example.org',
        party: 'First-Party',
        secure: true,
        httpOnly: true,
        sameSite: 'Strict',
        expiry: 'جلسة التصفح (Session)',
        fingerprint: 'hmac-sha256:55f2...81d9 (32 bytes)'
      }
    ],
    storage: [],
    third_parties: [],
    manifest: {
      manifest_id: 'MNF-9042-SA',
      scan_id: 'SCN-DEMO-9042',
      node_pool: 'pool=sa',
      configuration_hash: 'sha256:b182903f4d11a9042',
      evidence_hash_chain_tip: 'sha256:f402918c7d33b9042',
      browser_engine: 'Chromium Isolated Headless (No-Root, SSRF Guard Enabled)',
      silent_window_ms: 5000
    }
  },

  insufficient: {
    id: 'SCN-DEMO-9043',
    is_demo: true,
    scenario_key: 'insufficient',
    scenario_title: 'سيناريو 3: أدلة غير كافية (قيود حماية الموقع وصياغة عامة)',
    website_url: 'https://restricted-app.example.net',
    policy_url: 'https://restricted-app.example.net/legal/privacy',
    status: 'PARTIAL_COVERAGE',
    scan_node: 'pool=sa (عقدة الرياض المعزولة)',
    provenance_type: 'فحص جزئي + بيانات Lens مساعدة (تجريبي)',
    started_at: '2026-11-24T15:20:00Z',
    completed_at: '2026-11-24T15:20:54Z',
    policy_snapshot: {
      id: 'POL-9043',
      text_hash: 'sha256:1c99e30a5f44...2088',
      language: 'ar',
      full_text:
        'قد نقوم بجمع بعض المعلومات التقنية لتحسين خدماتنا وتجربة المستخدم بالتعاون مع شركاء موثوقين عند الحاجة. كما نطبق إجراءات أمنية متقدمة لحماية منصتنا من الوصول الآلي غير المصرح به.'
    },
    executive_summary:
      'انتهى الفحص بتغطية جزئية نظراً لتفعيل آليات حماية ضد المتصفحات الآلية (Bot Challenge) في الصفحة الرئيسية للموقع، مما منع تحميل السكربتات التفاعلية الكاملة. كما وردت إشارة مساعدة من طبقة Lens حول نطاق خارجي، لكن النظام لم يرفعها إلى حكم تناقض مباشر التزاماً بقواعد بوابة الحكم، وصنّف البنود بين «أدلة غير كافية» و«إفصاح غامض».',
    silent_egress: {
      window_seconds: 5.0,
      user_input_events_count: 0,
      verified_no_interaction: true,
      events: []
    },
    scan_limits: {
      scanned_pages: ['https://restricted-app.example.net/legal/privacy'],
      inaccessible_pages: ['https://restricted-app.example.net/ (توقف التحميل عند صفحة التحقق الأمني HTTP 403 / Challenge)'],
      unverified_events: ['كافة السكربتات التي تعمل بعد اجتياز التحقق البشري'],
      session_constraints: 'التزم محرك الفحص بعدم تجاوز آليات الحماية (Anti-Bot) احتراماً لضوابط التشغيل.',
      incomplete_stages: ['رصد الاتصالات التقنية الكاملة للصفحة الرئيسية']
    },
    findings: [
      {
        id: 'FND-301',
        title: 'صياغة عامة حول جمع المعلومات التقنية ومشاركتها مع شركاء',
        verdict_type: 'VAGUE_DISCLOSURE',
        short_desc: 'تستخدم السياسة عبارات مثل "بعض المعلومات" و"شركاء موثوقين" دون تحديد الأنواع أو الأغراض.',
        claim: {
          id: 'CLM-301',
          claim_type: 'جمع ومشاركة البيانات',
          text: 'جمع بعض المعلومات التقنية بالتعاون مع شركاء موثوقين عند الحاجة.',
          quote: 'قد نقوم بجمع بعض المعلومات التقنية لتحسين خدماتنا وتجربة المستخدم بالتعاون مع شركاء موثوقين عند الحاجة.',
          quote_location: 'الفقرة الأولى - السطر 1',
          verifiability_class: 'C'
        },
        evidence: null,
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: false,
          within_scope: true,
          deterministic_match: false
        },
        relationship_explanation:
          'النص المقتبس يفتقر إلى التحديد القابل للقياس التقني (من هم الشركاء؟ وما هي المعلومات التقنية المحددة؟).',
        verdict_reason:
          'الإفصاح موجود حرفياً لكنه غامض وغير محدد بما يكفي، كما أن الرصد التقني توقف بسبب صفحة الحماية.',
        inference_limits:
          'غموض الصياغة لا يثبت وجود جمع فعلي للبيانات؛ بل يشير إلى عدم كفاية التحديد في النص المعلن.',
        regulatory: {
          topic: 'وضوح صياغة سياسة الخصوصية وتحديد أغراض الجمع',
          is_verified: true,
          official_reference: 'نظام حماية البيانات الشخصية - المادة الثانية عشرة',
          source_name: 'منصة الأنظمة واللوائح - هيئة الخبراء بمجلس الوزراء',
          verified_at: '2026-10-15',
          official_excerpt:
            'تلتزم جهة التحكم باعتماد سياسة خصوصية وإتاحتها لأصحاب البيانات الشخصية للاطلاع عليها قبل جمع بياناتهم، على أن تتضمن تحديداً واضحاً للغرض من الجمع ومحتوى البيانات المطلوبة.',
          source_url: 'https://laws.boe.gov.sa'
        }
      },
      {
        id: 'FND-302',
        title: 'رصد إشارة نطاق خارجي عبر طبقة Lens المساعدة (غير مؤهلة للحكم المباشر)',
        verdict_type: 'INSUFFICIENT_EVIDENCE',
        short_desc: 'تتوفر قرينة من مصدر Lens الخارجي لكن الفحص النظيف لم يتمكن من تأكيدها بسبب حظر الجلسة الآلية.',
        claim: {
          id: 'CLM-302',
          claim_type: 'الأطراف الخارجية',
          text: 'التعاون مع شركاء موثوقين عند الحاجة.',
          quote: 'بالتعاون مع شركاء موثوقين عند الحاجة.',
          quote_location: 'الفقرة الأولى - السطر 2',
          verifiability_class: 'C'
        },
        evidence: {
          id: 'EVD-702',
          type: 'External Telemetry Hint (Lens Provenance)',
          provenance: 'LENS',
          timestamp: '2026-11-24T14:05:00.000Z',
          source: 'Lens Community / Auxiliary Sensor',
          destination: 'metrics.partner-example.io',
          observed_data: 'إشارة سابقة تشير لوجود نطاق خارجي؛ مفصولة هيكلياً عن الفحص النظيف.',
          fingerprint: 'hmac-sha256:09e4...11b2 (len: 64)'
        },
        gate_conditions: {
          literal_quote_verified: true,
          clean_scan_provenance: false,
          within_scope: false,
          deterministic_match: false
        },
        relationship_explanation:
          'تمنع قواعد تبيان الحتمية استخدام أدلة Lens لرفع الحكم إلى تناقض مباشر أو عدم اتساق محتمل عند غياب الدليل من الفحص النظيف.',
        verdict_reason:
          'أدلة غير كافية: لم يكتمل الرصد النظيف للصفحة الرئيسية، وأدلة Lens معزولة عن بوابة الأحكام المباشرة.',
        inference_limits:
          'لا يجوز استنتاج وجود تتبع فعلي في الوقت الراهن بناءً على إشارة Lens وحدها.',
        regulatory: {
          topic: 'الشفافية والإفصاح المسبق عند مشاركة البيانات',
          is_verified: false,
          official_reference: null,
          source_name: null,
          verified_at: null,
          official_excerpt: null,
          source_url: null
        }
      }
    ],
    technical_events: [
      { time: '00:00.55s', type: 'Navigation Request', source: 'Browser Sandbox', destination: 'https://restricted-app.example.net/', provenance: 'CLEAN_SCAN' },
      { time: '00:01.02s', type: 'Bot Protection Challenge (HTTP 403)', source: 'restricted-app.example.net', destination: 'Browser Sandbox', provenance: 'CLEAN_SCAN' },
      { time: '00:01.90s', type: 'Policy Fetch (Succeeded)', source: 'Policy Fetcher', destination: 'https://restricted-app.example.net/legal/privacy', provenance: 'CLEAN_SCAN' },
      { time: 'Auxiliary', type: 'Lens Reference Linked (Isolated)', source: 'Lens Repository', destination: 'metrics.partner-example.io', provenance: 'LENS' }
    ],
    cookies: [],
    storage: [],
    third_parties: [
      { domain: 'metrics.partner-example.io', requests_count: 1, types: 'إشارة Lens معزولة (غير مؤكدة بالفحص النظيف)', provenance: 'LENS' }
    ],
    manifest: {
      manifest_id: 'MNF-9043-SA',
      scan_id: 'SCN-DEMO-9043',
      node_pool: 'pool=sa',
      configuration_hash: 'sha256:99d1042e7a88c9043',
      evidence_hash_chain_tip: 'sha256:a201847b6e11d9043',
      browser_engine: 'Chromium Isolated Headless (No-Root, SSRF Guard Enabled)',
      silent_window_ms: 5000
    }
  }
};

// ============================================================================
// 4. SECURITY & SSRF VALIDATION UTILITIES
// ============================================================================

function validateTargetUrl(rawUrl) {
  if (!rawUrl || !rawUrl.trim()) {
    return { valid: false, error: 'يرجى إدخال الرابط المطلوب.' };
  }
  let parsed;
  try {
    parsed = new URL(rawUrl.trim());
  } catch {
    return { valid: false, error: 'صيغة الرابط غير صالحة. يجب أن يبدأ بـ https:// أو http://' };
  }

  if (!['http:', 'https:'].includes(parsed.protocol)) {
    return { valid: false, error: 'يُسمح فقط ببروتوكول HTTP أو HTTPS.' };
  }

  const hostname = parsed.hostname.toLowerCase();

  // ضوابط الحماية من SSRF: منع localhost، النطاقات الداخلية، وعناوين الشبكات الخاصة و Cloud Metadata
  const blockedPatterns = [
    /^localhost$/,
    /^127\./,
    /^10\./,
    /^192\.168\./,
    /^172\.(1[6-9]|2[0-9]|3[0-1])\./,
    /^169\.254\./, // AWS/Cloud Metadata
    /^0\.0\.0\.0$/,
    /^\[::1\]$/,
    /\.local$/,
    /\.internal$/
  ];

  if (blockedPatterns.some(pattern => pattern.test(hostname))) {
    return {
      valid: false,
      error: 'مرفوض أمنياً (SSRF Guard): لا يُسمح بفحص العناوين المحلية أو الشبكات الخاصة أو نقاط البيانات الوصفية السحابية.'
    };
  }

  if (!hostname.includes('.')) {
    return { valid: false, error: 'اسم النطاق غير مكتمل. يرجى إدخال نطاق صالح مثل example.com' };
  }

  return { valid: true, url: parsed.toString(), hostname };
}

// ============================================================================
// 5. REUSABLE UI COMPONENTS (Clean Design System)
// ============================================================================

const DemoBadge = ({ small = false }) => (
  <span
    className={`inline-flex items-center gap-1.5 rounded-full border border-[#8B7BC7]/40 bg-[#8B7BC7]/10 text-[#5c4d99] font-medium ${
      small ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs'
    }`}
  >
    <span className="w-1.5 h-1.5 rounded-full bg-[#8B7BC7]" />
    بيانات تجريبية (Demo)
  </span>
);

const VerdictBadge = ({ verdictType, size = 'md' }) => {
  const meta = VERDICT_TYPES[verdictType] || VERDICT_TYPES.INSUFFICIENT_EVIDENCE;
  const Icon = meta.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border font-medium ${meta.bg} ${meta.border} ${meta.text} ${
        size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-3 py-1 text-xs sm:text-sm'
      }`}
    >
      <Icon className={size === 'sm' ? 'w-3.5 h-3.5' : 'w-4 h-4'} />
      <span>{meta.label}</span>
    </span>
  );
};

// ============================================================================
// 6. MAIN APPLICATION (7 Cohesive Screens + Sub-views)
// ============================================================================

export default function App() {
  // Navigation State: 'home' | 'new-scan' | 'progress' | 'report' | 'evidence' | 'regulatory' | 'history' | 'how-it-works' | 'about'
  const [activeScreen, setActiveScreen] = useState('home');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Scans Repository (Demo + Simulated Real Runs)
  const [scans, setScans] = useState(() => [
    INITIAL_DEMO_SCENARIOS.contradiction,
    INITIAL_DEMO_SCENARIOS.consistent,
    INITIAL_DEMO_SCENARIOS.insufficient
  ]);

  const [currentScanId, setCurrentScanId] = useState('SCN-DEMO-9041');
  const [selectedFindingId, setSelectedFindingId] = useState('FND-101');

  // New Scan Form State
  const [websiteInput, setWebsiteInput] = useState('');
  const [policyInput, setPolicyInput] = useState('');
  const [authorizedChecked, setAuthorizedChecked] = useState(false);
  const [scanModeChoice, setScanModeChoice] = useState('demo-contradiction'); // 'real-attempt' | 'demo-contradiction' | 'demo-consistent' | 'demo-insufficient'
  const [formErrors, setFormErrors] = useState({});

  // Progress Simulation State
  const [activeProgressScan, setActiveProgressScan] = useState(null);
  const [progressStepIndex, setProgressStepIndex] = useState(0);
  const [progressFailedReason, setProgressFailedReason] = useState(null);

  // History Filters
  const [historySearch, setHistorySearch] = useState('');
  const [historyStatusFilter, setHistoryStatusFilter] = useState('ALL');
  const [historySortOrder, setHistorySortOrder] = useState('NEWEST');

  // Evidence Filter
  const [evidenceVerdictFilter, setEvidenceVerdictFilter] = useState('ALL');

  // Manifest Modal
  const [manifestModalScan, setManifestModalScan] = useState(null);

  const currentReport = useMemo(
    () => scans.find(s => s.id === currentScanId) || scans[0],
    [scans, currentScanId]
  );

  const currentFinding = useMemo(() => {
    if (!currentReport || !currentReport.findings?.length) return null;
    return currentReport.findings.find(f => f.id === selectedFindingId) || currentReport.findings[0];
  }, [currentReport, selectedFindingId]);

  // Navigate helper
  const navigateTo = (screen, options = {}) => {
    if (options.scanId) setCurrentScanId(options.scanId);
    if (options.findingId) setSelectedFindingId(options.findingId);
    setActiveScreen(screen);
    setMobileMenuOpen(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  // Start Demo Scenario directly from Home
  const launchDemoScenario = (scenarioKey) => {
    const scenario = INITIAL_DEMO_SCENARIOS[scenarioKey];
    if (!scenario) return;
    setCurrentScanId(scenario.id);
    setSelectedFindingId(scenario.findings[0]?.id);
    navigateTo('report', { scanId: scenario.id, findingId: scenario.findings[0]?.id });
  };

  // Validate & Launch Scan from Screen 2
  const handleStartScan = (e) => {
    e.preventDefault();
    const errors = {};

    const siteValidation = validateTargetUrl(websiteInput);
    if (!siteValidation.valid) errors.website = siteValidation.error;

    const policyValidation = validateTargetUrl(policyInput);
    if (!policyValidation.valid) errors.policy = policyValidation.error;

    if (!authorizedChecked) {
      errors.auth = 'لا يمكن بدء الفحص قبل تأكيد إقرار التفويض والصلاحية.';
    }

    setFormErrors(errors);
    if (Object.keys(errors).length > 0) return;

    const newScanId = `SCN-${Math.floor(1000 + Math.random() * 9000)}`;
    const isRealAttempt = scanModeChoice === 'real-attempt';

    const baseTemplateKey =
      scanModeChoice === 'demo-consistent'
        ? 'consistent'
        : scanModeChoice === 'demo-insufficient'
        ? 'insufficient'
        : 'contradiction';

    const template = INITIAL_DEMO_SCENARIOS[baseTemplateKey];

    const newScanJob = {
      ...template,
      id: newScanId,
      is_demo: !isRealAttempt,
      website_url: siteValidation.url,
      policy_url: policyValidation.url,
      started_at: new Date().toISOString(),
      completed_at: null,
      status: 'RUNNING',
      provenance_type: isRealAttempt ? 'محاولة فحص حقيقي (pool=sa)' : 'محاكاة تفاعلية (بيانات تجريبية)',
      executive_summary: isRealAttempt
        ? ''
        : `[محاكاة لنطاق ${siteValidation.hostname}] ${template.executive_summary}`,
      manifest: {
        ...template.manifest,
        manifest_id: `MNF-${newScanId.split('-')[1]}-SA`,
        scan_id: newScanId
      }
    };

    setActiveProgressScan(newScanJob);
    setProgressStepIndex(0);
    setProgressFailedReason(null);
    navigateTo('progress');
  };

  // Progress Stepper Effect (Screen 3)
  const PROGRESS_STEPS = [
    'التحقق من عنوان الموقع وصيغة النطاق',
    'التحقق من التفويض وضوابط الحماية من SSRF',
    'جلب نص سياسة الخصوصية وتوثيق البصمة',
    'تحليل الإفصاحات واستخراج الادعاءات الحرفية',
    'تشغيل المتصفح المعزول (عقدة pool=sa)',
    'رصد الاتصالات التقنية ونافذة الخروج الصامت',
    'تحليل خصائص Cookies والتخزين المحلي',
    'ربط الأدلة بالادعاءات والتحقق من قابلية التحقق',
    'تطبيق بوابات وقواعد الحكم الحتمية',
    'إصدار التقرير وتوليد سجل التوثيق (Manifest)'
  ];

  useEffect(() => {
    if (activeScreen !== 'progress' || !activeProgressScan) return;

    const timer = setInterval(() => {
      setProgressStepIndex((prev) => {
        // إذا اختار المستخدم الفحص الحقيقي المباشر، يتوقف عند الخطوة 5 بوضوح لأن محرك الخادم غير متصل بالمتصفح
        if (!activeProgressScan.is_demo && prev === 4) {
          clearInterval(timer);
          setProgressFailedReason(
            'تعذر الاتصال بعقدة الفحص المعزولة داخل المملكة (pool=sa): محرك الفحص الخلفي (Backend Browser Worker) غير متصل في بيئة العرض الحالية. التزاماً بسياسة تبيان، لا يتم الانتقال الصامت إلى عقدة خارجية ولا تُعرض بيانات تجريبية على أنها نتائج حقيقية.'
          );
          return prev;
        }

        if (prev >= PROGRESS_STEPS.length - 1) {
          clearInterval(timer);
          const completedScan = {
            ...activeProgressScan,
            status: activeProgressScan.scenario_key === 'insufficient' ? 'PARTIAL_COVERAGE' : 'COMPLETED',
            completed_at: new Date().toISOString()
          };
          setScans((old) => [completedScan, ...old]);
          setCurrentScanId(completedScan.id);
          setSelectedFindingId(completedScan.findings[0]?.id);
          setTimeout(() => {
            navigateTo('report', { scanId: completedScan.id, findingId: completedScan.findings[0]?.id });
          }, 900);
          return prev;
        }
        return prev + 1;
      });
    }, 550);

    return () => clearInterval(timer);
  }, [activeScreen, activeProgressScan]);

  // Export JSON Manifest/Report
  const handleDownloadReportJson = (scan) => {
    const safeExport = {
      platform: 'Tibyan | تبيان',
      disclaimer: 'مخرجات تحليلية تقنية للتحقق من اتساق الإفصاحات؛ ليست رأياً قانونياً.',
      is_demo: scan.is_demo,
      scan_id: scan.id,
      website_url: scan.website_url,
      policy_url: scan.policy_url,
      scan_node: scan.scan_node,
      started_at: scan.started_at,
      completed_at: scan.completed_at,
      manifest: scan.manifest,
      findings_summary: scan.findings.map((f) => ({
        id: f.id,
        title: f.title,
        verdict: VERDICT_TYPES[f.verdict_type]?.label,
        claim_quote: f.claim.quote,
        inference_limits: f.inference_limits
      }))
    };
    const blob = new Blob([JSON.stringify(safeExport, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `tibyan-report-${scan.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Filtered History
  const filteredHistory = useMemo(() => {
    return scans
      .filter((s) => {
        const matchesSearch =
          s.website_url.toLowerCase().includes(historySearch.toLowerCase()) ||
          s.id.toLowerCase().includes(historySearch.toLowerCase());
        const matchesStatus = historyStatusFilter === 'ALL' || s.status === historyStatusFilter;
        return matchesSearch && matchesStatus;
      })
      .sort((a, b) => {
        const timeA = new Date(a.started_at).getTime();
        const timeB = new Date(b.started_at).getTime();
        return historySortOrder === 'NEWEST' ? timeB - timeA : timeA - timeB;
      });
  }, [scans, historySearch, historyStatusFilter, historySortOrder]);

  // Sidebar Navigation Items
  const navItems = [
    { id: 'home', label: 'الرئيسية', icon: Home },
    { id: 'new-scan', label: 'فحص جديد', icon: PlusCircle },
    { id: 'history', label: 'سجل الفحوصات', icon: History, count: scans.length },
    { id: 'how-it-works', label: 'كيف يعمل تبيان؟', icon: Layers },
    { id: 'about', label: 'حول المشروع والثوابت', icon: ShieldCheck }
  ];

  const reportSubItems = currentReport
    ? [
        { id: 'report', label: 'ملخص التقرير', icon: FileText },
        { id: 'evidence', label: 'تفاصيل الأدلة', icon: Search },
        { id: 'regulatory', label: 'الصلة التنظيمية', icon: Scale }
      ]
    : [];

  return (
    <div dir="rtl" className="min-h-screen bg-[#F6F8FB] text-[#243247] flex flex-col lg:flex-row font-sans selection:bg-[#4B8FCB]/20">
      {/* Google Font: IBM Plex Sans Arabic */}
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@300;400;500;600;700&display=swap');
        body, .font-sans {
          font-family: 'IBM Plex Sans Arabic', -apple-system, BlinkMacSystemFont, sans-serif;
        }
      `}</style>

      {/* Mobile Top Header */}
      <header className="lg:hidden sticky top-0 z-40 bg-white border-b border-[#E5EAF1] px-4 py-3 flex items-center justify-between">
        <button onClick={() => navigateTo('home')} className="flex items-center gap-2.5 text-right">
          <div className="w-9 h-9 rounded-lg bg-[#4B8FCB] text-white flex items-center justify-center font-bold text-lg shadow-xs">
            ت
          </div>
          <div>
            <div className="font-bold text-[#243247] leading-tight">تبيان <span className="text-xs font-normal text-[#718096]">Tibyan</span></div>
            <div className="text-[11px] text-[#718096]">ما يقولونه… مقابل ما يفعلونه</div>
          </div>
        </button>
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="p-2 rounded-lg border border-[#E5EAF1] text-[#243247] hover:bg-[#F6F8FB]"
          aria-label="القائمة"
        >
          {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </header>

      {/* Mobile Drawer Overlay */}
      {mobileMenuOpen && (
        <div className="lg:hidden fixed inset-0 z-30 bg-[#243247]/30 backdrop-blur-xs" onClick={() => setMobileMenuOpen(false)} />
      )}

      {/* Sidebar Navigation (Desktop Fixed + Mobile Drawer) */}
      <aside
        className={`fixed lg:sticky top-0 right-0 z-40 h-screen w-72 bg-white border-l border-[#E5EAF1] flex flex-col transition-transform duration-200 ease-out ${
          mobileMenuOpen ? 'translate-x-0' : 'translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Brand Header */}
        <div className="p-6 border-b border-[#E5EAF1]">
          <button onClick={() => navigateTo('home')} className="flex items-center gap-3 text-right w-full group">
            <div className="w-10 h-10 rounded-xl bg-[#4B8FCB] group-hover:bg-[#28679E] transition-colors text-white flex items-center justify-center font-bold text-xl">
              ت
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-lg text-[#243247]">تبيان</span>
                <span className="text-xs font-medium text-[#718096] tracking-wide" dir="ltr">TIBYAN</span>
              </div>
              <p className="text-xs text-[#718096] mt-0.5">ما يقولونه… مقابل ما يفعلونه</p>
            </div>
          </button>
        </div>

        {/* Main Navigation Links */}
        <nav className="flex-1 overflow-y-auto p-4 space-y-6">
          <div>
            <div className="px-3 mb-2 text-[11px] font-semibold text-[#718096] tracking-wider">التنقل الرئيسي</div>
            <ul className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = activeScreen === item.id;
                return (
                  <li key={item.id}>
                    <button
                      onClick={() => navigateTo(item.id)}
                      className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-[#4B8FCB]/10 text-[#28679E] border border-[#4B8FCB]/20'
                          : 'text-[#243247] hover:bg-[#F6F8FB]'
                      }`}
                    >
                      <span className="flex items-center gap-3">
                        <Icon className={`w-4 h-4 ${isActive ? 'text-[#4B8FCB]' : 'text-[#718096]'}`} />
                        {item.label}
                      </span>
                      {item.count !== undefined && (
                        <span className="text-xs px-2 py-0.5 rounded-full bg-[#F6F8FB] border border-[#E5EAF1] text-[#718096]">
                          {item.count}
                        </span>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>

          {/* Active Report Tree View Connector */}
          {currentReport && (
            <div>
              <div className="px-3 mb-2 flex items-center justify-between">
                <span className="text-[11px] font-semibold text-[#718096]">التقرير النشط حالياً</span>
                <span className="text-[11px] font-mono text-[#4B8FCB]" dir="ltr">{currentReport.id}</span>
              </div>
              <div className="bg-[#F6F8FB] rounded-xl p-3 border border-[#E5EAF1]">
                <div className="text-xs font-medium text-[#243247] truncate mb-2.5 px-1" dir="ltr">
                  {currentReport.website_url}
                </div>
                {/* Tree View Connector Lines */}
                <ul className="relative pr-3 space-y-1 before:content-[''] before:absolute before:right-1.5 before:top-1 before:bottom-3 before:w-px before:bg-[#CBD5E1]">
                  {reportSubItems.map((sub) => {
                    const SubIcon = sub.icon;
                    const isSubActive = activeScreen === sub.id;
                    return (
                      <li key={sub.id} className="relative">
                        <span className="absolute -right-1.5 top-1/2 w-2.5 h-px bg-[#CBD5E1]" />
                        <button
                          onClick={() => navigateTo(sub.id)}
                          className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium transition-colors ${
                            isSubActive
                              ? 'bg-white text-[#28679E] shadow-2xs border border-[#E5EAF1]'
                              : 'text-[#718096] hover:text-[#243247] hover:bg-white/60'
                          }`}
                        >
                          <SubIcon className={`w-3.5 h-3.5 ${isSubActive ? 'text-[#4B8FCB]' : 'text-[#718096]'}`} />
                          {sub.label}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </div>
          )}
        </nav>

        {/* Node & Principle Status Footer in Sidebar */}
        <div className="p-4 border-t border-[#E5EAF1] bg-[#F6F8FB]/60 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-[#718096] flex items-center gap-1.5">
              <Server className="w-3.5 h-3.5 text-[#75B99A]" />
              موضع التنفيذ:
            </span>
            <span className="font-mono text-[11px] font-semibold text-[#243247] bg-white px-2 py-0.5 rounded border border-[#E5EAF1]" dir="ltr">
              pool=sa
            </span>
          </div>
          <p className="text-[11px] text-[#718096] leading-relaxed">
            «وحين لا نستطيع الإثبات، نقول ذلك.»
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 min-w-0 flex flex-col">
        {/* Top Context Bar */}
        <div className="bg-white border-b border-[#E5EAF1] px-4 sm:px-8 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-[#718096]">
            <span>تبيان</span>
            <ChevronLeft className="w-3.5 h-3.5" />
            <span className="text-[#243247] font-medium">
              {activeScreen === 'home' && 'الرئيسية'}
              {activeScreen === 'new-scan' && 'إنشاء فحص جديد'}
              {activeScreen === 'progress' && 'متابعة مراحل الفحص'}
              {activeScreen === 'report' && 'ملخص التقرير'}
              {activeScreen === 'evidence' && 'مستكشف الأدلة التقنية'}
              {activeScreen === 'regulatory' && 'الصلة التنظيمية الموثقة'}
              {activeScreen === 'history' && 'سجل الفحوصات'}
              {activeScreen === 'how-it-works' && 'كيف يعمل تبيان؟'}
              {activeScreen === 'about' && 'حول المشروع والثوابت'}
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex items-center gap-1.5 text-xs text-[#718096] bg-[#F6F8FB] px-2.5 py-1 rounded-md border border-[#E5EAF1]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#75B99A]" />
              فحص من موضع داخل المملكة (pool=sa)
            </span>
            <button
              onClick={() => navigateTo('new-scan')}
              className="inline-flex items-center gap-1.5 bg-[#4B8FCB] hover:bg-[#28679E] text-white text-xs font-medium px-3.5 py-2 rounded-lg transition-colors"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              ابدأ الفحص
            </button>
          </div>
        </div>

        {/* Dynamic Screen Container */}
        <div className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-8 py-6 sm:py-8">
          {/* ================================================================
              SCREEN 1: HOME / LANDING PAGE
             ================================================================ */}
          {activeScreen === 'home' && (
            <div className="space-y-12">
              {/* Hero Section */}
              <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 sm:p-10">
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
                  <div className="lg:col-span-7 space-y-5">
                    <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#F6F8FB] border border-[#E5EAF1] text-xs text-[#28679E] font-medium">
                      <ShieldCheck className="w-4 h-4 text-[#4B8FCB]" />
                      منصة تحليل اتساق سياسات الخصوصية مع السلوك التقني
                    </div>

                    <h1 className="text-2xl sm:text-4xl font-bold text-[#243247] leading-snug">
                      ما يقولونه… <span className="text-[#4B8FCB]">مقابل ما يفعلونه.</span>
                    </h1>

                    <p className="text-sm sm:text-base text-[#718096] leading-relaxed max-w-2xl">
                      تبيان يكشف مدى اتساق سياسات الخصوصية المعلنة في المواقع الإلكترونية مع السلوك التقني الذي يمكن رصده فعلياً داخل متصفح معزول — بأدلة موثقة، وقواعد حكم حتمية، ووضوح تام في حدود الاستنتاج.
                    </p>

                    <div className="p-3.5 rounded-xl bg-[#F6F8FB] border-r-4 border-[#75B99A] text-xs sm:text-sm text-[#243247]">
                      <strong>المبدأ الحاكم:</strong> «وحين لا نستطيع الإثبات، نقول ذلك.» — لا يصدر تبيان درجات امتثال رقمية ولا أحكاماً قانونية آلية.
                    </div>

                    <div className="flex flex-wrap items-center gap-3 pt-2">
                      <button
                        onClick={() => navigateTo('new-scan')}
                        className="inline-flex items-center gap-2 bg-[#4B8FCB] hover:bg-[#28679E] text-white font-medium text-sm px-5 py-3 rounded-xl transition-colors"
                      >
                        <PlusCircle className="w-4 h-4" />
                        ابدأ فحص موقع
                      </button>

                      <button
                        onClick={() => launchDemoScenario('contradiction')}
                        className="inline-flex items-center gap-2 bg-white hover:bg-[#F6F8FB] text-[#243247] border border-[#E5EAF1] font-medium text-sm px-5 py-3 rounded-xl transition-colors"
                      >
                        <Activity className="w-4 h-4 text-[#8B7BC7]" />
                        تجربة نموذجية (عرض تقرير)
                      </button>

                      <button
                        onClick={() => navigateTo('how-it-works')}
                        className="inline-flex items-center gap-1.5 text-sm text-[#718096] hover:text-[#28679E] px-3 py-2"
                      >
                        اكتشف كيف يعمل
                        <ChevronLeft className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  {/* Technical Architecture Visual Diagram (Non-cartoon, clean SVG/HTML connectors) */}
                  <div className="lg:col-span-5">
                    <div className="bg-[#F6F8FB] rounded-xl border border-[#E5EAF1] p-5 space-y-4">
                      <div className="flex items-center justify-between text-xs text-[#718096] pb-2 border-b border-[#E5EAF1]">
                        <span>مخطط المقارنة التقنية</span>
                        <span className="font-mono text-[11px] text-[#4B8FCB]" dir="ltr">DETERMINISTIC PIPELINE</span>
                      </div>

                      {/* Two Parallel Inputs */}
                      <div className="grid grid-cols-2 gap-3">
                        <div className="bg-white p-3.5 rounded-lg border border-[#E5EAF1] space-y-1.5">
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#28679E]">
                            <FileText className="w-4 h-4 text-[#4B8FCB]" />
                            سياسة الخصوصية
                          </div>
                          <p className="text-[11px] text-[#718096] leading-normal">
                            استخراج الادعاءات والاقتباسات الحرفية المعلنة للمستخدم.
                          </p>
                        </div>

                        <div className="bg-white p-3.5 rounded-lg border border-[#E5EAF1] space-y-1.5">
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#2e7d5b]">
                            <Terminal className="w-4 h-4 text-[#75B99A]" />
                            الرصد التقني
                          </div>
                          <p className="text-[11px] text-[#718096] leading-normal">
                            مراقبة الشبكة وCookies والتخزين في متصفح معزول.
                          </p>
                        </div>
                      </div>

                      {/* Connector Lines */}
                      <div className="flex items-center justify-center py-1">
                        <div className="flex items-center gap-3 text-[11px] text-[#718096]">
                          <span className="h-px w-10 bg-[#CBD5E1]" />
                          <span className="px-2.5 py-1 rounded-md bg-white border border-[#E5EAF1] text-[#243247] font-medium flex items-center gap-1.5">
                            <Cpu className="w-3.5 h-3.5 text-[#8B7BC7]" />
                            محرك التحليل وبوابات الحكم الحتمية
                          </span>
                          <span className="h-px w-10 bg-[#CBD5E1]" />
                        </div>
                      </div>

                      {/* Output Report Box */}
                      <div className="bg-white p-4 rounded-lg border border-[#4B8FCB]/30 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-[#243247] flex items-center gap-1.5">
                            <ShieldCheck className="w-4 h-4 text-[#4B8FCB]" />
                            التقرير النهائي الموثق
                          </span>
                          <span className="text-[11px] text-[#75B99A] font-medium">3 طبقات منفصلة</span>
                        </div>
                        <div className="grid grid-cols-3 gap-1.5 text-[11px] text-center">
                          <div className="bg-[#F6F8FB] py-1.5 px-1 rounded border border-[#E5EAF1]">1. الرصد التقني</div>
                          <div className="bg-[#F6F8FB] py-1.5 px-1 rounded border border-[#E5EAF1]">2. اتساق الإفصاح</div>
                          <div className="bg-[#F6F8FB] py-1.5 px-1 rounded border border-[#E5EAF1]">3. الصلة التنظيمية</div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </section>

              {/* Interactive Demo Scenarios Strip */}
              <section className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-[#243247]">استكشف سيناريوهات الفحص النموذجية</h2>
                    <p className="text-xs sm:text-sm text-[#718096]">
                      جرّب استعراض تقارير كاملة توضح كيف يتعامل تبيان مع حالات التناقض، الاتساق، أو نقص الأدلة.
                    </p>
                  </div>
                  <DemoBadge />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {[
                    {
                      key: 'contradiction',
                      verdict: 'DIRECT_CONTRADICTION',
                      title: 'حالة تناقض مباشر',
                      domain: 'portal-demo.example.com',
                      desc: 'موقع يعلن عدم إرسال بيانات قبل الموافقة، بينما يرصد الفحص طلبات تتبع خارجية في نافذة الصمت.'
                    },
                    {
                      key: 'consistent',
                      verdict: 'CONSISTENT',
                      title: 'حالة متسقة مع الأدلة',
                      domain: 'clean-service.example.org',
                      desc: 'موقع يحصر اتصالاته في نطاقه المحلي ويستخدم ملف تعريف ارتباط أمني واحد مطابق لإفصاحه.'
                    },
                    {
                      key: 'insufficient',
                      verdict: 'INSUFFICIENT_EVIDENCE',
                      title: 'حالة أدلة غير كافية',
                      domain: 'restricted-app.example.net',
                      desc: 'موقع يفعّل حماية ضد الفحص الآلي، فيتوقف تبيان عند حدود الرصد دون تخمين أو رفع إشارات Lens.'
                    }
                  ].map((item) => (
                    <div
                      key={item.key}
                      className="bg-white rounded-xl border border-[#E5EAF1] p-5 flex flex-col justify-between hover:border-[#4B8FCB]/50 transition-colors"
                    >
                      <div className="space-y-3">
                        <div className="flex items-center justify-between gap-2">
                          <VerdictBadge verdictType={item.verdict} size="sm" />
                          <span className="text-[11px] font-mono text-[#718096]" dir="ltr">{item.domain}</span>
                        </div>
                        <h3 className="font-bold text-base text-[#243247]">{item.title}</h3>
                        <p className="text-xs text-[#718096] leading-relaxed">{item.desc}</p>
                      </div>

                      <button
                        onClick={() => launchDemoScenario(item.key)}
                        className="mt-5 w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-[#F6F8FB] hover:bg-[#4B8FCB] text-[#243247] hover:text-white border border-[#E5EAF1] text-xs font-medium transition-colors"
                      >
                        فتح التقرير التفاعلي
                        <ArrowUpRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              </section>

              {/* How It Works (4 Concise Steps) */}
              <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 sm:p-8 space-y-6">
                <div>
                  <h2 className="text-lg font-bold text-[#243247]">كيف يعمل تبيان؟</h2>
                  <p className="text-xs sm:text-sm text-[#718096]">أربع خطوات منهجية تفصل بين الرصد التقني والتحليل الدلالي وإصدار الحكم.</p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  {[
                    {
                      step: '01',
                      title: 'أدخل الموقع والسياسة',
                      desc: 'تحديد النطاق ورابط سياسة الخصوصية مع التحقق من التفويض وضوابط الحماية من SSRF.'
                    },
                    {
                      step: '02',
                      title: 'راقب السلوك التقني',
                      desc: 'تشغيل متصفح معزول داخل المملكة لرصد الشبكة وملفات Cookies والتخزين دون تخزين قيم حساسة.'
                    },
                    {
                      step: '03',
                      title: 'قارن الأدلة بالادعاءات',
                      desc: 'مطابقة الاقتباسات الحرفية الموثقة من السياسة مع الأدلة التقنية عبر بوابات حكم حتمية.'
                    },
                    {
                      step: '04',
                      title: 'راجع التقرير والحدود',
                      desc: 'عرض الأحكام الستة المعتمدة مع حدود الاستنتاج والصلة التنظيمية الموثقة دون أحكام قانونية.'
                    }
                  ].map((item) => (
                    <div key={item.step} className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-2">
                      <span className="inline-block text-xs font-mono font-bold text-[#4B8FCB] bg-white px-2.5 py-1 rounded-md border border-[#E5EAF1]">
                        {item.step}
                      </span>
                      <h3 className="font-bold text-sm text-[#243247]">{item.title}</h3>
                      <p className="text-xs text-[#718096] leading-relaxed">{item.desc}</p>
                    </div>
                  ))}
                </div>
              </section>

              {/* The 6 Approved Verdicts */}
              <section className="space-y-4">
                <div>
                  <h2 className="text-lg font-bold text-[#243247]">الأحكام الستة المعتمدة في تبيان</h2>
                  <p className="text-xs sm:text-sm text-[#718096]">
                    يقتصر النظام على هذه الأحكام الستة فقط، ولا يستخدم درجات رقمية من 100 أو تصنيفات امتثال نهائية.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
                  {Object.values(VERDICT_TYPES).map((v) => {
                    const Icon = v.icon;
                    return (
                      <div key={v.id} className="bg-white p-4 rounded-xl border border-[#E5EAF1] space-y-2">
                        <div className="flex items-center gap-2">
                          <span className={`p-1.5 rounded-lg border ${v.bg} ${v.border} ${v.text}`}>
                            <Icon className="w-4 h-4" />
                          </span>
                          <h3 className="font-bold text-sm text-[#243247]">{v.label}</h3>
                        </div>
                        <p className="text-xs text-[#718096] leading-relaxed">{v.description}</p>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* Core Principles */}
              <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {[
                  {
                    title: 'الدليل قبل الحكم',
                    desc: 'لا يصدر حكم تناقض مباشر إلا بعد اجتياز جميع شروط البوابة الحتمية والتحقق الحرفي من نص السياسة.'
                  },
                  {
                    title: 'الشفافية في حدود الفحص',
                    desc: 'يعرض كل حكم حدود الاستنتاج الخاصة به بوضوح، ويفصل بين الفحص النظيف وإشارات Lens المساعدة.'
                  },
                  {
                    title: 'لا حكم بلا إثبات',
                    desc: 'غياب الدليل التقني لا يُعرض أبداً كدليل على غياب السلوك، ولا يصدر الذكاء الاصطناعي أحكاماً قانونية.'
                  }
                ].map((p, idx) => (
                  <div key={idx} className="bg-white p-5 rounded-xl border border-[#E5EAF1] space-y-2">
                    <div className="w-7 h-7 rounded-lg bg-[#75B99A]/15 text-[#2e7d5b] flex items-center justify-center font-bold text-xs">
                      {idx + 1}
                    </div>
                    <h3 className="font-bold text-sm text-[#243247]">{p.title}</h3>
                    <p className="text-xs text-[#718096] leading-relaxed">{p.desc}</p>
                  </div>
                ))}
              </section>

              {/* Footer */}
              <footer className="border-t border-[#E5EAF1] pt-6 pb-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-xs text-[#718096]">
                <div className="space-y-1">
                  <div className="font-semibold text-[#243247]">منصة تبيان | Tibyan Privacy Consistency Analyzer</div>
                  <p>إخلاء مسؤولية: نتائج تبيان مخصصة للتحليل التقني وشفافية الإفصاح، ولا تمثل رأياً قانونياً أو حكماً بمخالفة.</p>
                </div>
                <div className="flex flex-wrap items-center gap-4">
                  <button onClick={() => navigateTo('how-it-works')} className="hover:text-[#243247]">منهجية الفحص</button>
                  <button onClick={() => navigateTo('about')} className="hover:text-[#243247]">الثوابت والخصوصية</button>
                  <button onClick={() => navigateTo('history')} className="hover:text-[#243247]">سجل الفحوصات</button>
                </div>
              </footer>
            </div>
          )}

          {/* ================================================================
              SCREEN 2: NEW SCAN (إنشاء فحص جديد)
             ================================================================ */}
          {activeScreen === 'new-scan' && (
            <div className="max-w-3xl mx-auto space-y-6">
              <div>
                <h1 className="text-2xl font-bold text-[#243247]">ابدأ فحص موقع إلكتروني</h1>
                <p className="text-sm text-[#718096] mt-1">
                  أدخل عنوان الموقع ورابط سياسة الخصوصية لبدء التحقق من اتساق الإفصاح مع السلوك التقني المرصود.
                </p>
              </div>

              <form onSubmit={handleStartScan} className="bg-white rounded-2xl border border-[#E5EAF1] p-6 sm:p-8 space-y-6">
                {/* Mode Selector (Real vs Demo Simulation) */}
                <div className="space-y-2.5">
                  <label className="block text-sm font-semibold text-[#243247]">وضع تنفيذ الفحص</label>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <button
                      type="button"
                      onClick={() => setScanModeChoice('demo-contradiction')}
                      className={`p-3.5 rounded-xl border text-right transition-colors ${
                        scanModeChoice.startsWith('demo')
                          ? 'border-[#4B8FCB] bg-[#4B8FCB]/5'
                          : 'border-[#E5EAF1] hover:bg-[#F6F8FB]'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-semibold text-xs text-[#243247]">محاكاة تفاعلية (Demo Mode)</span>
                        <DemoBadge small />
                      </div>
                      <p className="text-[11px] text-[#718096]">
                        يعرض رحلة الفحص الكاملة وينتج تقريراً تفاعلياً مرتبطاً بالرابط المدخل مع شارة بيانات تجريبية واضحة.
                      </p>
                    </button>

                    <button
                      type="button"
                      onClick={() => setScanModeChoice('real-attempt')}
                      className={`p-3.5 rounded-xl border text-right transition-colors ${
                        scanModeChoice === 'real-attempt'
                          ? 'border-[#4B8FCB] bg-[#4B8FCB]/5'
                          : 'border-[#E5EAF1] hover:bg-[#F6F8FB]'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-semibold text-xs text-[#243247]">طلب فحص حقيقي (Real Engine)</span>
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#F6F8FB] border border-[#E5EAF1] text-[#718096]">
                          pool=sa
                        </span>
                      </div>
                      <p className="text-[11px] text-[#718096]">
                        يتصل بمحرك المتصفح المعزول الفعلي. في حال عدم اتصال الخادم الخلفي، يتوقف الفحص بشفافية دون بيانات وهمية.
                      </p>
                    </button>
                  </div>

                  {scanModeChoice.startsWith('demo') && (
                    <div className="pt-2">
                      <label className="block text-xs text-[#718096] mb-1.5">اختر نمط السيناريو التجريبي للمحاكاة:</label>
                      <select
                        value={scanModeChoice}
                        onChange={(e) => setScanModeChoice(e.target.value)}
                        className="w-full sm:w-auto text-xs bg-[#F6F8FB] border border-[#E5EAF1] rounded-lg px-3 py-2 text-[#243247] focus:outline-hidden focus:border-[#4B8FCB]"
                      >
                        <option value="demo-contradiction">سيناريو 1: رصد تناقض مباشر في نافذة الصمت</option>
                        <option value="demo-consistent">سيناريو 2: اتساق كامل مع الإفصاحات المعلنة</option>
                        <option value="demo-insufficient">سيناريو 3: تغطية جزئية وأدلة غير كافية</option>
                      </select>
                    </div>
                  )}
                </div>

                {/* Quick Fill Helper */}
                <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] text-xs">
                  <span className="text-[#718096]">لتجربة سريعة، يمكنك تعبئة روابط توضيحية جاهزة:</span>
                  <button
                    type="button"
                    onClick={() => {
                      setWebsiteInput('https://portal-demo.example.com');
                      setPolicyInput('https://portal-demo.example.com/privacy-policy');
                      setFormErrors({});
                    }}
                    className="text-[#4B8FCB] hover:text-[#28679E] font-medium underline"
                  >
                    تعبئة مثال توضيحي (example.com)
                  </button>
                </div>

                {/* Website URL */}
                <div className="space-y-1.5">
                  <label htmlFor="website-url" className="block text-sm font-semibold text-[#243247]">
                    عنوان الموقع المراد فحصه <span className="text-rose-500">*</span>
                  </label>
                  <input
                    id="website-url"
                    type="text"
                    dir="ltr"
                    placeholder="https://example.com"
                    value={websiteInput}
                    onChange={(e) => setWebsiteInput(e.target.value)}
                    className={`w-full px-4 py-3 rounded-xl border text-sm bg-white focus:outline-hidden transition-colors ${
                      formErrors.website ? 'border-rose-400 bg-rose-50/30' : 'border-[#E5EAF1] focus:border-[#4B8FCB]'
                    }`}
                  />
                  {formErrors.website && (
                    <p className="text-xs text-rose-600 flex items-center gap-1.5 pt-1">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      {formErrors.website}
                    </p>
                  )}
                </div>

                {/* Privacy Policy URL */}
                <div className="space-y-1.5">
                  <label htmlFor="policy-url" className="block text-sm font-semibold text-[#243247]">
                    رابط سياسة الخصوصية <span className="text-rose-500">*</span>
                  </label>
                  <input
                    id="policy-url"
                    type="text"
                    dir="ltr"
                    placeholder="https://example.com/privacy"
                    value={policyInput}
                    onChange={(e) => setPolicyInput(e.target.value)}
                    className={`w-full px-4 py-3 rounded-xl border text-sm bg-white focus:outline-hidden transition-colors ${
                      formErrors.policy ? 'border-rose-400 bg-rose-50/30' : 'border-[#E5EAF1] focus:border-[#4B8FCB]'
                    }`}
                  />
                  {formErrors.policy && (
                    <p className="text-xs text-rose-600 flex items-center gap-1.5 pt-1">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      {formErrors.policy}
                    </p>
                  )}
                </div>

                {/* Safety & Scope Info Box */}
                <div className="bg-[#F6F8FB] rounded-xl p-4 border border-[#E5EAF1] space-y-2">
                  <div className="text-xs font-bold text-[#243247] flex items-center gap-1.5">
                    <Lock className="w-3.5 h-3.5 text-[#4B8FCB]" />
                    ضوابط النطاق والأمان المطبقة تلقائياً
                  </div>
                  <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-[#718096]">
                    <li className="flex items-center gap-1.5">
                      <Check className="w-3.5 h-3.5 text-[#75B99A] shrink-0" />
                      الفحص لا يتجاوز النطاق المحدد (SSRF Guard).
                    </li>
                    <li className="flex items-center gap-1.5">
                      <Check className="w-3.5 h-3.5 text-[#75B99A] shrink-0" />
                      لا يتم إدخال كلمات مرور أو بيانات شخصية.
                    </li>
                    <li className="flex items-center gap-1.5">
                      <Check className="w-3.5 h-3.5 text-[#75B99A] shrink-0" />
                      الفحص يتم في بيئة متصفح معزولة (pool=sa).
                    </li>
                    <li className="flex items-center gap-1.5">
                      <Check className="w-3.5 h-3.5 text-[#75B99A] shrink-0" />
                      النتائج تعكس السلوك الذي أمكن رصده فقط.
                    </li>
                  </ul>
                </div>

                {/* Mandatory Authorization Checkbox */}
                <div className="space-y-1.5">
                  <label className="flex items-start gap-3 p-4 rounded-xl border border-[#E5EAF1] hover:bg-[#F6F8FB]/70 cursor-pointer transition-colors">
                    <input
                      type="checkbox"
                      checked={authorizedChecked}
                      onChange={(e) => setAuthorizedChecked(e.target.checked)}
                      className="mt-1 w-4 h-4 rounded border-[#CBD5E1] text-[#4B8FCB] focus:ring-[#4B8FCB]"
                    />
                    <span className="text-xs sm:text-sm text-[#243247] leading-relaxed">
                      أقر بأن لدي صلاحية أو تفويضاً يسمح لي بإجراء هذا الفحص على الموقع المحدد، وأتفهم أن الفحص يقتصر على الرصد التقني العام ضمن النطاق المصرح.
                    </span>
                  </label>
                  {formErrors.auth && (
                    <p className="text-xs text-rose-600 flex items-center gap-1.5 pt-1">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      {formErrors.auth}
                    </p>
                  )}
                </div>

                <div className="flex items-center justify-end gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => navigateTo('home')}
                    className="px-4 py-2.5 rounded-xl border border-[#E5EAF1] text-sm text-[#718096] hover:text-[#243247]"
                  >
                    إلغاء
                  </button>
                  <button
                    type="submit"
                    className="inline-flex items-center gap-2 bg-[#4B8FCB] hover:bg-[#28679E] text-white font-medium text-sm px-6 py-2.5 rounded-xl transition-colors"
                  >
                    <ShieldCheck className="w-4 h-4" />
                    بدء الفحص
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* ================================================================
              SCREEN 3: SCAN PROGRESS (متابعة الفحص)
             ================================================================ */}
          {activeScreen === 'progress' && activeProgressScan && (
            <div className="max-w-3xl mx-auto space-y-6">
              <div className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#E5EAF1]">
                  <div>
                    <div className="flex items-center gap-2">
                      <h1 className="text-xl font-bold text-[#243247]">متابعة تنفيذ الفحص</h1>
                      {activeProgressScan.is_demo ? (
                        <DemoBadge />
                      ) : (
                        <span className="px-2.5 py-1 rounded-full text-xs bg-[#4B8FCB]/10 text-[#28679E] font-medium">
                          طلب محرك حقيقي
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#718096] mt-1 font-mono" dir="ltr">{activeProgressScan.website_url}</p>
                  </div>

                  <div className="text-left text-xs space-y-1">
                    <div className="font-mono font-semibold text-[#243247]" dir="ltr">ID: {activeProgressScan.id}</div>
                    <div className="text-[#718096]">عقدة التنفيذ: <span className="font-mono" dir="ltr">pool=sa</span></div>
                  </div>
                </div>

                {/* Failure / Partial Block Alert (Honest Real Mode Behavior) */}
                {progressFailedReason && (
                  <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 space-y-3">
                    <div className="flex items-start gap-2.5 text-amber-900">
                      <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
                      <div className="space-y-1">
                        <div className="font-bold text-sm">توقف الفحص الحقيقي — تعذر الوصول لعقدة التنفيذ</div>
                        <p className="text-xs leading-relaxed text-amber-800">{progressFailedReason}</p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <button
                        onClick={() => {
                          setScanModeChoice('demo-contradiction');
                          navigateTo('new-scan');
                        }}
                        className="px-3.5 py-2 rounded-lg bg-white border border-amber-300 text-xs font-medium text-amber-900 hover:bg-amber-100/50"
                      >
                        العودة وتشغيل المحاكاة التجريبية
                      </button>
                      <button
                        onClick={() => launchDemoScenario('contradiction')}
                        className="px-3.5 py-2 rounded-lg bg-[#4B8FCB] text-xs font-medium text-white hover:bg-[#28679E]"
                      >
                        استعراض تقرير تجريبي جاهز
                      </button>
                    </div>
                  </div>
                )}

                {/* 10-Stage Stepper */}
                <div className="space-y-2.5 pt-2">
                  {PROGRESS_STEPS.map((stepLabel, idx) => {
                    let state = 'waiting'; // waiting | running | completed | failed
                    if (progressFailedReason && idx === progressStepIndex) {
                      state = 'failed';
                    } else if (idx < progressStepIndex) {
                      state = 'completed';
                    } else if (idx === progressStepIndex && !progressFailedReason) {
                      state = 'running';
                    }

                    return (
                      <div
                        key={idx}
                        className={`flex items-center justify-between p-3 rounded-xl border text-xs transition-colors ${
                          state === 'completed'
                            ? 'bg-emerald-50/40 border-emerald-200/80 text-[#243247]'
                            : state === 'running'
                            ? 'bg-[#4B8FCB]/5 border-[#4B8FCB]/40 text-[#28679E] font-medium'
                            : state === 'failed'
                            ? 'bg-amber-50 border-amber-300 text-amber-900 font-medium'
                            : 'bg-[#F6F8FB]/60 border-[#E5EAF1] text-[#718096]'
                        }`}
                      >
                        <div className="flex items-center gap-3">
                          <span className="font-mono text-[11px] w-5 text-center">{String(idx + 1).padStart(2, '0')}</span>
                          <span>{stepLabel}</span>
                        </div>

                        <div>
                          {state === 'completed' && (
                            <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                              <CheckCircle2 className="w-4 h-4" />
                              مكتملة
                            </span>
                          )}
                          {state === 'running' && (
                            <span className="inline-flex items-center gap-1.5 text-[#4B8FCB]">
                              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                              قيد التنفيذ...
                            </span>
                          )}
                          {state === 'failed' && (
                            <span className="inline-flex items-center gap-1 text-amber-700">
                              <AlertTriangle className="w-4 h-4" />
                              تعثرت
                            </span>
                          )}
                          {state === 'waiting' && <span>في الانتظار</span>}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* ================================================================
              SCREEN 4: REPORT OVERVIEW (ملخص التقرير - الواجهة المحورية)
             ================================================================ */}
          {activeScreen === 'report' && currentReport && (
            <div className="space-y-6">
              {/* A. Report Header */}
              <div className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h1 className="text-xl sm:text-2xl font-bold text-[#243247]">تقرير فحص الخصوصية</h1>
                      {currentReport.is_demo && <DemoBadge />}
                      <span className="px-2.5 py-1 rounded-md bg-[#F6F8FB] border border-[#E5EAF1] text-xs font-medium text-[#243247]">
                        {currentReport.provenance_type}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-[#718096]">
                      <span className="flex items-center gap-1.5 font-mono text-[#243247]" dir="ltr">
                        <Globe className="w-3.5 h-3.5 text-[#4B8FCB]" />
                        {currentReport.website_url}
                      </span>
                      <span className="font-mono" dir="ltr">Scan ID: {currentReport.id}</span>
                      <span>التاريخ: {new Date(currentReport.started_at).toLocaleDateString('ar-SA')}</span>
                      <span>الموضع: <strong className="font-mono font-normal text-[#243247]" dir="ltr">{currentReport.scan_node}</strong></span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => setManifestModalScan(currentReport)}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#E5EAF1] bg-[#F6F8FB] hover:bg-white text-xs font-medium text-[#243247]"
                    >
                      <FileCode className="w-3.5 h-3.5 text-[#8B7BC7]" />
                      سجل التوثيق (Manifest)
                    </button>
                    <button
                      onClick={() => handleDownloadReportJson(currentReport)}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#E5EAF1] bg-white hover:bg-[#F6F8FB] text-xs font-medium text-[#243247]"
                    >
                      <Download className="w-3.5 h-3.5 text-[#4B8FCB]" />
                      تنزيل JSON
                    </button>
                    <button
                      onClick={() => {
                        setWebsiteInput(currentReport.website_url);
                        setPolicyInput(currentReport.policy_url);
                        navigateTo('new-scan');
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-[#4B8FCB] hover:bg-[#28679E] text-xs font-medium text-white"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                      إعادة الفحص
                    </button>
                  </div>
                </div>

                {/* 3 Layers Indicator */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-3 border-t border-[#E5EAF1] text-xs">
                  <div className="p-2.5 rounded-lg bg-[#F6F8FB] border border-[#E5EAF1] flex items-center justify-between">
                    <span className="text-[#718096]">الطبقة 1: الرصد التقني</span>
                    <span className="font-semibold text-[#243247]">{currentReport.technical_events.length} أحداث مرصودة</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#F6F8FB] border border-[#E5EAF1] flex items-center justify-between">
                    <span className="text-[#718096]">الطبقة 2: اتساق الإفصاح</span>
                    <span className="font-semibold text-[#243247]">{currentReport.findings.length} بنود محللة</span>
                  </div>
                  <button
                    onClick={() => navigateTo('regulatory')}
                    className="p-2.5 rounded-lg bg-[#F6F8FB] hover:bg-[#4B8FCB]/5 border border-[#E5EAF1] flex items-center justify-between text-right transition-colors"
                  >
                    <span className="text-[#718096]">الطبقة 3: الصلة التنظيمية</span>
                    <span className="font-semibold text-[#4B8FCB] flex items-center gap-1">
                      عرض المراجع
                      <ChevronLeft className="w-3.5 h-3.5" />
                    </span>
                  </button>
                </div>
              </div>

              {/* B. Executive Summary (No numerical score!) */}
              <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-2.5">
                <h2 className="text-base font-bold text-[#243247]">الملخص التنفيذي للفحص</h2>
                <p className="text-sm text-[#243247]/90 leading-relaxed">{currentReport.executive_summary}</p>
              </section>

              {/* E. Silent Egress Log (MUST BE FIRST SECTION AFTER EXECUTIVE SUMMARY per requirements) */}
              <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-[#243247] flex items-center gap-2">
                      <Activity className="w-4 h-4 text-[#4B8FCB]" />
                      سجل الخروج الصامت (Silent Egress Window)
                    </h2>
                    <p className="text-xs text-[#718096] mt-0.5">
                      يرصد الاتصالات الصادرة إلى جهات خارجية خلال أول {currentReport.silent_egress.window_seconds} ثوانٍ من تحميل الصفحة قبل أي إجراء من المستخدم.
                    </p>
                  </div>

                  <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#F6F8FB] border border-[#E5EAF1] text-xs">
                    <span className="w-2 h-2 rounded-full bg-[#75B99A]" />
                    <span>أحداث إدخال المستخدم في النافذة: <strong>{currentReport.silent_egress.user_input_events_count}</strong> (مُثبت تقنياً)</span>
                  </div>
                </div>

                {currentReport.silent_egress.events.length === 0 ? (
                  <div className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] text-xs text-[#718096]">
                    لم يُثبت وقوع أي اتصال صادر إلى جهات خارجية ضمن نافذة الصمت ({currentReport.silent_egress.window_seconds} ثوانٍ) مع صفر تفاعل من المستخدم.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-right border-collapse text-xs">
                      <thead>
                        <tr className="border-b border-[#E5EAF1] text-[#718096] bg-[#F6F8FB]">
                          <th className="py-2.5 px-3 font-semibold">الجهة المستقبلة</th>
                          <th className="py-2.5 px-3 font-semibold">نوع الحدث</th>
                          <th className="py-2.5 px-3 font-semibold">وقت الرصد</th>
                          <th className="py-2.5 px-3 font-semibold">البيانات التي أمكن إثباتها</th>
                          <th className="py-2.5 px-3 font-semibold">حالة الدليل</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E5EAF1]">
                        {currentReport.silent_egress.events.map((ev) => (
                          <tr key={ev.id} className="hover:bg-[#F6F8FB]/50">
                            <td className="py-3 px-3 font-mono text-[#243247]" dir="ltr">{ev.recipient}</td>
                            <td className="py-3 px-3">{ev.event_type}</td>
                            <td className="py-3 px-3 font-mono" dir="ltr">{ev.timestamp}</td>
                            <td className="py-3 px-3">
                              <div className="flex flex-wrap gap-1">
                                {ev.proven_data_types.map((dt, i) => (
                                  <span key={i} className="px-2 py-0.5 rounded bg-[#F6F8FB] border border-[#E5EAF1] font-mono text-[11px]" dir="ltr">
                                    {dt}
                                  </span>
                                ))}
                              </div>
                            </td>
                            <td className="py-3 px-3 text-[#28679E] font-medium">{ev.evidence_status}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              {/* C. Distribution of the 6 Approved Verdicts (Counts only, NO percentages/scores) */}
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-bold text-[#243247]">توزيع الأحكام الستة المعتمدة</h2>
                  <span className="text-xs text-[#718096]">الأعداد الفعلية للبنود المحللة (دون تحويلها إلى نسبة أو درجة)</span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                  {Object.values(VERDICT_TYPES).map((v) => {
                    const count = currentReport.findings.filter((f) => f.verdict_type === v.id).length;
                    const Icon = v.icon;
                    return (
                      <div
                        key={v.id}
                        className={`p-4 rounded-xl border bg-white flex flex-col justify-between space-y-2 ${
                          count > 0 ? v.border : 'border-[#E5EAF1] opacity-75'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className={`p-1.5 rounded-md ${v.bg} ${v.text}`}>
                            <Icon className="w-4 h-4" />
                          </span>
                          <span className="text-xl font-bold text-[#243247]">{count}</span>
                        </div>
                        <div className="text-xs font-semibold text-[#243247] leading-snug">{v.label}</div>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* D. Key Findings List */}
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-bold text-[#243247]">النتائج والادعاءات المفحوصة ({currentReport.findings.length})</h2>
                  <button
                    onClick={() => navigateTo('evidence')}
                    className="text-xs font-medium text-[#4B8FCB] hover:text-[#28679E] flex items-center gap-1"
                  >
                    الانتقال إلى مستكشف الأدلة الكامل
                    <ChevronLeft className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="space-y-3">
                  {currentReport.findings.map((finding) => (
                    <div
                      key={finding.id}
                      className="bg-white rounded-xl border border-[#E5EAF1] p-5 hover:border-[#4B8FCB]/40 transition-colors space-y-3"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <VerdictBadge verdictType={finding.verdict_type} size="sm" />
                            <span className="text-xs text-[#718096] bg-[#F6F8FB] px-2 py-0.5 rounded border border-[#E5EAF1]">
                              {finding.claim.claim_type}
                            </span>
                            <span className="text-[11px] font-mono text-[#718096]" dir="ltr">
                              Class {finding.claim.verifiability_class}
                            </span>
                          </div>
                          <h3 className="font-bold text-base text-[#243247] pt-1">{finding.title}</h3>
                        </div>

                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => navigateTo('regulatory', { findingId: finding.id })}
                            className="px-3 py-1.5 rounded-lg border border-[#E5EAF1] text-xs text-[#718096] hover:text-[#243247] hover:bg-[#F6F8FB]"
                          >
                            الصلة التنظيمية
                          </button>
                          <button
                            onClick={() => navigateTo('evidence', { findingId: finding.id })}
                            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#4B8FCB] hover:bg-[#28679E] text-white text-xs font-medium"
                          >
                            عرض التفاصيل والأدلة
                            <ChevronLeft className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      <p className="text-xs sm:text-sm text-[#718096]">{finding.short_desc}</p>

                      <div className="p-3 rounded-lg bg-[#F6F8FB] border-r-2 border-[#4B8FCB] text-xs text-[#243247]">
                        <span className="text-[#718096] block mb-1">الاقتباس الحرفي من السياسة ({finding.claim.quote_location}):</span>
                        «{finding.claim.quote}»
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              {/* F. Scan Limits (حدود الفحص) */}
              <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-4">
                <h2 className="text-base font-bold text-[#243247] flex items-center gap-2">
                  <Info className="w-4 h-4 text-[#8B7BC7]" />
                  حدود الفحص ونطاق التغطية
                </h2>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="p-3.5 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-1.5">
                    <div className="font-semibold text-[#243247]">الصفحات التي تم فحصها:</div>
                    <ul className="space-y-1 font-mono text-[#718096]" dir="ltr">
                      {currentReport.scan_limits.scanned_pages.map((p, i) => (
                        <li key={i}>• {p}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="p-3.5 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-1.5">
                    <div className="font-semibold text-[#243247]">الصفحات التي تعذر الوصول إليها أو خارج النطاق:</div>
                    {currentReport.scan_limits.inaccessible_pages.length === 0 ? (
                      <p className="text-[#718096]">لا توجد صفحات محظورة ضمن المسار المفحوص.</p>
                    ) : (
                      <ul className="space-y-1 text-[#718096]">
                        {currentReport.scan_limits.inaccessible_pages.map((p, i) => (
                          <li key={i}>• {p}</li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div className="p-3.5 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-1.5">
                    <div className="font-semibold text-[#243247]">الأحداث التي لم يمكن التحقق منها:</div>
                    <ul className="space-y-1 text-[#718096]">
                      {currentReport.scan_limits.unverified_events.map((ev, i) => (
                        <li key={i}>• {ev}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="p-3.5 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-1.5">
                    <div className="font-semibold text-[#243247]">قيود الجلسة والمراحل:</div>
                    <p className="text-[#718096]">{currentReport.scan_limits.session_constraints}</p>
                    {currentReport.scan_limits.incomplete_stages.length > 0 && (
                      <p className="text-amber-700 font-medium">
                        مراحل غير مكتملة: {currentReport.scan_limits.incomplete_stages.join('، ')}
                      </p>
                    )}
                  </div>
                </div>
              </section>
            </div>
          )}

          {/* ================================================================
              SCREEN 5: EVIDENCE EXPLORER (تفاصيل الأدلة)
             ================================================================ */}
          {activeScreen === 'evidence' && currentReport && (
            <div className="space-y-6">
              {/* Top Header & Back to Report */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h1 className="text-xl sm:text-2xl font-bold text-[#243247]">مستكشف الأدلة التقنية</h1>
                    {currentReport.is_demo && <DemoBadge />}
                  </div>
                  <p className="text-xs text-[#718096] mt-0.5">
                    تحليل تفصيلي يربط كل ادعاء حرفي بالدليل التقني المرصود وبوابات الحكم وحدود الاستنتاج.
                  </p>
                </div>

                <button
                  onClick={() => navigateTo('report')}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white border border-[#E5EAF1] text-xs font-medium text-[#243247] hover:bg-[#F6F8FB]"
                >
                  <ChevronRight className="w-4 h-4" />
                  العودة إلى ملخص التقرير
                </button>
              </div>

              {/* A & B: Split Analytical View (Findings List + Deep Inspector) */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                {/* Left Column (in RTL: Right): Filterable Findings List */}
                <div className="lg:col-span-4 bg-white rounded-2xl border border-[#E5EAF1] p-4 space-y-3">
                  <div className="space-y-2">
                    <label className="text-xs font-semibold text-[#243247] block">تصفية النتائج حسب الحكم:</label>
                    <select
                      value={evidenceVerdictFilter}
                      onChange={(e) => setEvidenceVerdictFilter(e.target.value)}
                      className="w-full text-xs bg-[#F6F8FB] border border-[#E5EAF1] rounded-lg px-3 py-2 text-[#243247]"
                    >
                      <option value="ALL">جميع الأحكام ({currentReport.findings.length})</option>
                      {Object.values(VERDICT_TYPES).map((v) => (
                        <option key={v.id} value={v.id}>{v.label}</option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-2 pt-1">
                    {currentReport.findings
                      .filter((f) => evidenceVerdictFilter === 'ALL' || f.verdict_type === evidenceVerdictFilter)
                      .map((f) => {
                        const isSelected = currentFinding?.id === f.id;
                        return (
                          <button
                            key={f.id}
                            onClick={() => setSelectedFindingId(f.id)}
                            className={`w-full text-right p-3.5 rounded-xl border transition-colors space-y-2 ${
                              isSelected
                                ? 'bg-[#4B8FCB]/5 border-[#4B8FCB]'
                                : 'bg-[#F6F8FB]/50 border-[#E5EAF1] hover:bg-white'
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <VerdictBadge verdictType={f.verdict_type} size="sm" />
                              <span className="text-[11px] font-mono text-[#718096]">{f.id}</span>
                            </div>
                            <div className="text-xs font-bold text-[#243247] leading-snug">{f.title}</div>
                          </button>
                        );
                      })}
                  </div>
                </div>

                {/* Right Column (in RTL: Left): Finding Detail Card */}
                {currentFinding && (
                  <div className="lg:col-span-8 bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-6">
                    {/* 1, 2, 3: Header, Verdict, Description */}
                    <div className="space-y-2 pb-4 border-b border-[#E5EAF1]">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <VerdictBadge verdictType={currentFinding.verdict_type} />
                        <button
                          onClick={() => navigateTo('regulatory', { findingId: currentFinding.id })}
                          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4B8FCB] hover:text-[#28679E]"
                        >
                          <Scale className="w-3.5 h-3.5" />
                          عرض الصلة التنظيمية لهذا البند
                        </button>
                      </div>
                      <h2 className="text-lg font-bold text-[#243247] pt-1">{currentFinding.title}</h2>
                      <p className="text-xs sm:text-sm text-[#718096] leading-relaxed">{currentFinding.short_desc}</p>
                    </div>

                    {/* 4, 5, 6: Claim & Verified Literal Quote */}
                    <div className="space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-xs font-bold text-[#243247] uppercase tracking-wide">
                          الادعاء المستخرج والاقتباس الحرفي الموثق
                        </h3>
                        {verifyLiteralQuote(currentReport.policy_snapshot.full_text, currentFinding.claim.quote) ? (
                          <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded">
                            <CheckCircle2 className="w-3 h-3" />
                            تم التحقق برمجياً من وجود الاقتباس حرفياً في نص السياسة
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[11px] text-amber-700 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded">
                            <AlertCircle className="w-3 h-3" />
                            اقتباس جزئي / يتطلب مراجعة السياق
                          </span>
                        )}
                      </div>

                      <div className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-2 text-xs">
                        <div className="text-[#718096]">
                          <strong>ملخص الادعاء ({currentFinding.claim.id}):</strong> {currentFinding.claim.text}
                        </div>
                        <blockquote className="p-3 bg-white rounded-lg border-r-4 border-[#4B8FCB] text-[#243247] leading-relaxed font-medium">
                          «{currentFinding.claim.quote}»
                        </blockquote>
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#718096] pt-1">
                          <span>الموضع: {currentFinding.claim.quote_location}</span>
                          <span className="font-mono" dir="ltr">Policy Hash: {currentReport.policy_snapshot.text_hash}</span>
                        </div>
                      </div>
                    </div>

                    {/* 7, 8, 9, 10, 11: Technical Evidence */}
                    <div className="space-y-2.5">
                      <h3 className="text-xs font-bold text-[#243247]">الدليل التقني المرتبط</h3>
                      {!currentFinding.evidence ? (
                        <div className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] text-xs text-[#718096]">
                          لا يوجد دليل تقني مباشر قابل للرصد من المتصفح لهذا الادعاء. (تذكير: غياب الدليل لا يُعامل كدليل على غياب السلوك).
                        </div>
                      ) : (
                        <div className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-3 text-xs">
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            <div>
                              <span className="text-[#718096] block">نوع الدليل ومصدره:</span>
                              <span className="font-semibold text-[#243247]">{currentFinding.evidence.type}</span>
                              <span className="mr-2 px-2 py-0.5 rounded text-[10px] bg-white border border-[#E5EAF1] font-mono">
                                {currentFinding.evidence.provenance}
                              </span>
                            </div>
                            <div>
                              <span className="text-[#718096] block">وقت الرصد:</span>
                              <span className="font-mono text-[#243247]" dir="ltr">{currentFinding.evidence.timestamp}</span>
                            </div>
                            <div>
                              <span className="text-[#718096] block">مصدر الحدث (Source):</span>
                              <span className="font-mono text-[#243247] break-all" dir="ltr">{currentFinding.evidence.source}</span>
                            </div>
                            <div>
                              <span className="text-[#718096] block">الوجهة (Destination):</span>
                              <span className="font-mono text-[#243247] break-all" dir="ltr">{currentFinding.evidence.destination}</span>
                            </div>
                          </div>

                          <div className="pt-2 border-t border-[#E5EAF1] space-y-1">
                            <span className="text-[#718096] block">البيانات التقنية المرصودة (منقّاة من القيم الحساسة):</span>
                            <p className="text-[#243247] font-medium">{currentFinding.evidence.observed_data}</p>
                            <div className="text-[11px] font-mono text-[#718096] pt-1" dir="ltr">
                              Evidence Fingerprint: {currentFinding.evidence.fingerprint}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* G. Verifiability Class */}
                    <div className="p-4 rounded-xl bg-white border border-[#E5EAF1] space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-bold text-[#243247]">تصنيف قابلية التحقق (Verifiability Class)</span>
                        <span className="font-mono font-bold text-[#8B7BC7]" dir="ltr">
                          {VERIFIABILITY_CLASSES[currentFinding.claim.verifiability_class]?.code}
                        </span>
                      </div>
                      <div className="text-xs font-semibold text-[#28679E]">
                        {VERIFIABILITY_CLASSES[currentFinding.claim.verifiability_class]?.title}
                      </div>
                      <p className="text-xs text-[#718096] leading-relaxed">
                        {VERIFIABILITY_CLASSES[currentFinding.claim.verifiability_class]?.desc}
                      </p>
                    </div>

                    {/* 12 & 14: Relationship & Deterministic Gate Reason */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                      <div className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-1.5">
                        <div className="font-bold text-[#243247]">تفسير العلاقة بين الادعاء والدليل</div>
                        <p className="text-[#718096] leading-relaxed">{currentFinding.relationship_explanation}</p>
                      </div>
                      <div className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] space-y-1.5">
                        <div className="font-bold text-[#243247]">سبب إصدار الحكم (بوابة الحكم الحتمية)</div>
                        <p className="text-[#718096] leading-relaxed">{currentFinding.verdict_reason}</p>
                      </div>
                    </div>

                    {/* H. Inference Limits (Explicitly visible, NEVER hidden in tooltip) */}
                    <div className="p-4 rounded-xl bg-amber-50/60 border border-amber-200 space-y-1.5">
                      <div className="text-xs font-bold text-amber-900 flex items-center gap-1.5">
                        <AlertCircle className="w-4 h-4 text-amber-600" />
                        حدود الاستنتاج (Inference Limits)
                      </div>
                      <p className="text-xs text-amber-900/90 leading-relaxed">{currentFinding.inference_limits}</p>
                    </div>
                  </div>
                )}
              </div>

              {/* C, D, E, F: Technical Logs Tables (Events, Cookies, Storage, Third Parties) */}
              <div className="space-y-6 pt-2">
                {/* C. Technical Events Log */}
                <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-3">
                  <h3 className="text-base font-bold text-[#243247]">سجل الأحداث التقنية المرصودة</h3>
                  <div className="overflow-x-auto">
                    <table className="w-full text-right border-collapse text-xs">
                      <thead>
                        <tr className="bg-[#F6F8FB] border-b border-[#E5EAF1] text-[#718096]">
                          <th className="py-2.5 px-3 font-semibold">الوقت</th>
                          <th className="py-2.5 px-3 font-semibold">نوع الحدث</th>
                          <th className="py-2.5 px-3 font-semibold">المصدر</th>
                          <th className="py-2.5 px-3 font-semibold">الوجهة</th>
                          <th className="py-2.5 px-3 font-semibold">مصدر الدليل</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E5EAF1]">
                        {currentReport.technical_events.map((ev, i) => (
                          <tr key={i} className="hover:bg-[#F6F8FB]/50">
                            <td className="py-2.5 px-3 font-mono" dir="ltr">{ev.time}</td>
                            <td className="py-2.5 px-3 font-medium">{ev.type}</td>
                            <td className="py-2.5 px-3 font-mono text-[#718096]" dir="ltr">{ev.source}</td>
                            <td className="py-2.5 px-3 font-mono text-[#243247]" dir="ltr">{ev.destination}</td>
                            <td className="py-2.5 px-3">
                              <span
                                className={`px-2 py-0.5 rounded text-[11px] font-mono ${
                                  ev.provenance === 'LENS'
                                    ? 'bg-purple-50 text-purple-700 border border-purple-200'
                                    : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                }`}
                              >
                                {ev.provenance}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                {/* D & E: Cookies Metadata & Web Storage */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* D. Cookies */}
                  <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-base font-bold text-[#243247]">خصائص ملفات Cookies</h3>
                      <span className="text-[11px] text-[#718096]">القيم الخام محجوبة (HMAC فقط)</span>
                    </div>
                    {currentReport.cookies.length === 0 ? (
                      <p className="text-xs text-[#718096] p-4 rounded-xl bg-[#F6F8FB]">لم تُرصد ملفات تعريف ارتباط في هذه الجلسة.</p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-right border-collapse text-xs">
                          <thead>
                            <tr className="bg-[#F6F8FB] border-b border-[#E5EAF1] text-[#718096]">
                              <th className="py-2 px-2.5">الاسم</th>
                              <th className="py-2 px-2.5">النطاق / النوع</th>
                              <th className="py-2 px-2.5">الخصائص الأمنية</th>
                              <th className="py-2 px-2.5">الصلاحية</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#E5EAF1]">
                            {currentReport.cookies.map((c, idx) => (
                              <tr key={idx}>
                                <td className="py-2.5 px-2.5 font-mono font-semibold" dir="ltr">{c.name}</td>
                                <td className="py-2.5 px-2.5">
                                  <div className="font-mono text-[11px]" dir="ltr">{c.domain}</div>
                                  <div className="text-[11px] text-[#718096]">{c.party}</div>
                                </td>
                                <td className="py-2.5 px-2.5 font-mono text-[10px]" dir="ltr">
                                  Secure:{String(c.secure)} | HttpOnly:{String(c.httpOnly)} | SameSite:{c.sameSite}
                                </td>
                                <td className="py-2.5 px-2.5 text-[#718096]">{c.expiry}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </section>

                  {/* E. Storage & F. Third Parties */}
                  <div className="space-y-6">
                    <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-3">
                      <h3 className="text-base font-bold text-[#243247]">بيانات التخزين المحلي (Web Storage)</h3>
                      {currentReport.storage.length === 0 ? (
                        <p className="text-xs text-[#718096] p-3.5 rounded-xl bg-[#F6F8FB]">لم تُرصد عمليات كتابة في LocalStorage أو SessionStorage أو IndexedDB.</p>
                      ) : (
                        <div className="space-y-2">
                          {currentReport.storage.map((st, idx) => (
                            <div key={idx} className="p-3 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] text-xs flex items-center justify-between">
                              <div>
                                <span className="font-semibold text-[#243247]">{st.type}</span> —{' '}
                                <span className="font-mono text-[#4B8FCB]" dir="ltr">{st.key}</span> ({st.operation})
                              </div>
                              <span className="font-mono text-[11px] text-[#718096]" dir="ltr">{st.time}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </section>

                    <section className="bg-white rounded-2xl border border-[#E5EAF1] p-6 space-y-3">
                      <div>
                        <h3 className="text-base font-bold text-[#243247]">الجهات والنطاقات الخارجية المرصودة</h3>
                        <p className="text-[11px] text-[#718096]">ملاحظة: وجود اتصال تقني بنطاق خارجي لا يُستنتج منه تلقائياً جمع بيانات شخصية دون دليل إضافي.</p>
                      </div>
                      {currentReport.third_parties.length === 0 ? (
                        <p className="text-xs text-[#718096] p-3.5 rounded-xl bg-[#F6F8FB]">لم تُرصد أي نطاقات خارجية في هذه الجلسة.</p>
                      ) : (
                        <div className="space-y-2">
                          {currentReport.third_parties.map((tp, idx) => (
                            <div key={idx} className="p-3 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] text-xs flex flex-wrap items-center justify-between gap-2">
                              <div>
                                <div className="font-mono font-semibold text-[#243247]" dir="ltr">{tp.domain}</div>
                                <div className="text-[11px] text-[#718096]">{tp.types}</div>
                              </div>
                              <span className="px-2.5 py-1 rounded bg-white border border-[#E5EAF1] font-medium">
                                {tp.requests_count} طلبات ({tp.provenance})
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </section>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ================================================================
              SCREEN 6: REGULATORY CONTEXT (الصلة التنظيمية)
             ================================================================ */}
          {activeScreen === 'regulatory' && currentReport && (
            <div className="max-w-4xl mx-auto space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h1 className="text-xl sm:text-2xl font-bold text-[#243247]">الصلة التنظيمية الموثقة</h1>
                  <p className="text-xs text-[#718096] mt-0.5">
                    عرض السياق التنظيمي المرتبط بموضوع النتيجة من المراجع الرسمية الموثقة فقط.
                  </p>
                </div>

                <button
                  onClick={() => navigateTo('report')}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white border border-[#E5EAF1] text-xs font-medium text-[#243247] hover:bg-[#F6F8FB]"
                >
                  <ChevronRight className="w-4 h-4" />
                  العودة إلى التقرير
                </button>
              </div>

              {/* Mandatory Static Legal Disclaimer */}
              <div className="p-4 rounded-xl bg-[#243247] text-white flex items-start gap-3">
                <Scale className="w-5 h-5 text-[#75B99A] shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <div className="text-xs font-bold text-[#75B99A]">إخلاء مسؤولية ثابت</div>
                  <p className="text-xs sm:text-sm font-medium">
                    «معلومة تنظيمية للاطلاع، وليست رأياً قانونياً ولا حكماً بمخالفة.»
                  </p>
                </div>
              </div>

              {/* Finding Selector Tabs */}
              <div className="flex flex-wrap gap-2">
                {currentReport.findings.map((f) => (
                  <button
                    key={f.id}
                    onClick={() => setSelectedFindingId(f.id)}
                    className={`px-3.5 py-2 rounded-xl text-xs font-medium border transition-colors ${
                      currentFinding?.id === f.id
                        ? 'bg-[#4B8FCB] text-white border-[#4B8FCB]'
                        : 'bg-white text-[#243247] border-[#E5EAF1] hover:bg-[#F6F8FB]'
                    }`}
                  >
                    {f.id}: {f.claim.claim_type}
                  </button>
                ))}
              </div>

              {/* Regulatory Card for Selected Finding */}
              {currentFinding && (
                <div className="bg-white rounded-2xl border border-[#E5EAF1] p-6 sm:p-8 space-y-6">
                  <div className="space-y-2 pb-4 border-b border-[#E5EAF1]">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs text-[#718096]">النتيجة المرتبطة:</span>
                      <VerdictBadge verdictType={currentFinding.verdict_type} size="sm" />
                    </div>
                    <h2 className="text-lg font-bold text-[#243247]">{currentFinding.title}</h2>
                  </div>

                  <div className="space-y-2">
                    <span className="text-xs font-semibold text-[#718096]">الموضوع التنظيمي:</span>
                    <div className="text-base font-bold text-[#28679E]">{currentFinding.regulatory.topic}</div>
                  </div>

                  {!currentFinding.regulatory.is_verified ? (
                    <div className="p-6 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] text-center space-y-2">
                      <BookOpen className="w-6 h-6 text-[#718096] mx-auto" />
                      <div className="text-sm font-bold text-[#243247]">
                        «المرجع التنظيمي لهذا الموضوع غير موثق بعد.»
                      </div>
                      <p className="text-xs text-[#718096] max-w-md mx-auto">
                        التزاماً بثوابت تبيان، لا يقوم النظام بتوليد أرقام مواد أو اقتباسات قانونية آلياً عند عدم توفر مرجع رسمي مدقق في قاعدة المراجع.
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-4">
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] text-xs">
                        <div>
                          <span className="text-[#718096] block">المرجع الرسمي الموثق:</span>
                          <span className="font-bold text-[#243247]">{currentFinding.regulatory.official_reference}</span>
                        </div>
                        <div>
                          <span className="text-[#718096] block">اسم المصدر الرسمي:</span>
                          <span className="font-medium text-[#243247]">{currentFinding.regulatory.source_name}</span>
                        </div>
                        <div>
                          <span className="text-[#718096] block">تاريخ التحقق والتوثيق:</span>
                          <span className="font-mono text-[#243247]" dir="ltr">{currentFinding.regulatory.verified_at}</span>
                        </div>
                        <div>
                          <span className="text-[#718096] block">حالة التوثيق:</span>
                          <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            موثق حرفياً من مصدر رسمي
                          </span>
                        </div>
                      </div>

                      <div className="space-y-2">
                        <span className="text-xs font-semibold text-[#243247]">المقتطف الرسمي الحرفي:</span>
                        <blockquote className="p-4 rounded-xl bg-[#F6F8FB] border-r-4 border-[#8B7BC7] text-sm text-[#243247] leading-relaxed">
                          «{currentFinding.regulatory.official_excerpt}»
                        </blockquote>
                      </div>

                      {currentFinding.regulatory.source_url && (
                        <div className="pt-2">
                          <a
                            href={currentFinding.regulatory.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4B8FCB] hover:text-[#28679E]"
                          >
                            فتح بوابة المصدر الرسمي
                            <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* ================================================================
              SCREEN 7: SCAN HISTORY (سجل الفحوصات)
             ================================================================ */}
          {activeScreen === 'history' && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h1 className="text-xl sm:text-2xl font-bold text-[#243247]">سجل الفحوصات</h1>
                  <p className="text-xs text-[#718096] mt-0.5">
                    استعراض الفحوصات المحفوظة، والوصول إلى تقاريرها وأدلتها وسجلات التوثيق (Manifest).
                  </p>
                </div>

                <button
                  onClick={() => navigateTo('new-scan')}
                  className="inline-flex items-center gap-2 bg-[#4B8FCB] hover:bg-[#28679E] text-white text-xs font-medium px-4 py-2.5 rounded-xl"
                >
                  <PlusCircle className="w-4 h-4" />
                  فحص جديد
                </button>
              </div>

              {/* Search & Filter Controls */}
              <div className="bg-white rounded-2xl border border-[#E5EAF1] p-4 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-[#718096] absolute right-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    placeholder="ابحث باسم الموقع أو معرف الفحص (Scan ID)..."
                    value={historySearch}
                    onChange={(e) => setHistorySearch(e.target.value)}
                    className="w-full pr-10 pl-4 py-2 rounded-xl border border-[#E5EAF1] text-xs bg-[#F6F8FB] focus:bg-white focus:outline-hidden focus:border-[#4B8FCB]"
                  />
                </div>

                <select
                  value={historyStatusFilter}
                  onChange={(e) => setHistoryStatusFilter(e.target.value)}
                  className="px-3 py-2 rounded-xl border border-[#E5EAF1] text-xs bg-[#F6F8FB] text-[#243247]"
                >
                  <option value="ALL">جميع الحالات</option>
                  <option value="COMPLETED">مكتمل (COMPLETED)</option>
                  <option value="PARTIAL_COVERAGE">تغطية جزئية (PARTIAL)</option>
                </select>

                <select
                  value={historySortOrder}
                  onChange={(e) => setHistorySortOrder(e.target.value)}
                  className="px-3 py-2 rounded-xl border border-[#E5EAF1] text-xs bg-[#F6F8FB] text-[#243247]"
                >
                  <option value="NEWEST">الأحدث أولاً</option>
                  <option value="OLDEST">الأقدم أولاً</option>
                </select>
              </div>

              {/* Empty State or Table */}
              {filteredHistory.length === 0 ? (
                <div className="bg-white rounded-2xl border border-[#E5EAF1] p-12 text-center space-y-3">
                  <History className="w-8 h-8 text-[#718096] mx-auto" />
                  <div className="text-base font-bold text-[#243247]">لا توجد فحوصات مطابقة لخيارات البحث</div>
                  <p className="text-xs text-[#718096]">يمكنك مسح فلاتر البحث أو بدء فحص جديد.</p>
                </div>
              ) : (
                <div className="bg-white rounded-2xl border border-[#E5EAF1] overflow-hidden">
                  <div className="overflow-x-auto">
                    <table className="w-full text-right border-collapse text-xs">
                      <thead>
                        <tr className="bg-[#F6F8FB] border-b border-[#E5EAF1] text-[#718096]">
                          <th className="py-3.5 px-4 font-semibold">الموقع والمعرف</th>
                          <th className="py-3.5 px-4 font-semibold">تاريخ الفحص</th>
                          <th className="py-3.5 px-4 font-semibold">نوع الفحص</th>
                          <th className="py-3.5 px-4 font-semibold">الحالة</th>
                          <th className="py-3.5 px-4 font-semibold">ملخص النتائج</th>
                          <th className="py-3.5 px-4 font-semibold">الإجراءات</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E5EAF1]">
                        {filteredHistory.map((scan) => (
                          <tr key={scan.id} className="hover:bg-[#F6F8FB]/60">
                            <td className="py-3.5 px-4">
                              <div className="font-mono font-semibold text-[#243247]" dir="ltr">{scan.website_url}</div>
                              <div className="font-mono text-[11px] text-[#718096]" dir="ltr">{scan.id}</div>
                            </td>
                            <td className="py-3.5 px-4 text-[#718096]">
                              {new Date(scan.started_at).toLocaleDateString('ar-SA')}
                            </td>
                            <td className="py-3.5 px-4">
                              {scan.is_demo ? <DemoBadge small /> : <span className="text-[#243247]">{scan.provenance_type}</span>}
                            </td>
                            <td className="py-3.5 px-4">
                              <span
                                className={`px-2 py-0.5 rounded text-[11px] font-medium ${
                                  scan.status === 'COMPLETED'
                                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                    : 'bg-amber-50 text-amber-700 border border-amber-200'
                                }`}
                              >
                                {scan.status === 'COMPLETED' ? 'مكتمل' : 'تغطية جزئية'}
                              </span>
                            </td>
                            <td className="py-3.5 px-4">
                              <div className="flex flex-wrap gap-1">
                                {scan.findings.map((f) => (
                                  <VerdictBadge key={f.id} verdictType={f.verdict_type} size="sm" />
                                ))}
                              </div>
                            </td>
                            <td className="py-3.5 px-4">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <button
                                  onClick={() => navigateTo('report', { scanId: scan.id, findingId: scan.findings[0]?.id })}
                                  className="px-2.5 py-1.5 rounded-lg bg-[#4B8FCB] hover:bg-[#28679E] text-white font-medium"
                                >
                                  التقرير
                                </button>
                                <button
                                  onClick={() => navigateTo('evidence', { scanId: scan.id, findingId: scan.findings[0]?.id })}
                                  className="px-2.5 py-1.5 rounded-lg border border-[#E5EAF1] bg-white hover:bg-[#F6F8FB] text-[#243247]"
                                >
                                  الأدلة
                                </button>
                                <button
                                  onClick={() => setManifestModalScan(scan)}
                                  className="px-2.5 py-1.5 rounded-lg border border-[#E5EAF1] bg-[#F6F8FB] hover:bg-white text-[#718096]"
                                  title="عرض سجل التوثيق Manifest"
                                >
                                  Manifest
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ================================================================
              SUPPORTING EDUCATIONAL SCREENS: HOW IT WORKS & ABOUT
             ================================================================ */}
          {activeScreen === 'how-it-works' && (
            <div className="max-w-4xl mx-auto space-y-6">
              <div className="bg-white rounded-2xl border border-[#E5EAF1] p-6 sm:p-8 space-y-4">
                <h1 className="text-2xl font-bold text-[#243247]">منهجية عمل تبيان (6 مراحل مترابطة)</h1>
                <p className="text-sm text-[#718096] leading-relaxed">
                  صُمم تبيان وفق معمارية تفصل بين استخراج الادعاءات اللغوية وبين الرصد التقني الحتمي، لضمان عدم تدخل النماذج اللغوية في إصدار الأحكام.
                </p>

                <div className="space-y-3 pt-2">
                  {[
                    {
                      num: '1',
                      title: 'استقبال الموقع والتحقق الأمني',
                      desc: 'التحقق من صيغة النطاق ورابط سياسة الخصوصية، وتطبيق ضوابط SSRF لمنع الوصول إلى الشبكات الداخلية، مع اشتراط إقرار التفويض.'
                    },
                    {
                      num: '2',
                      title: 'اكتشاف الإفصاح وتوثيق النص',
                      desc: 'جلب نص السياسة وحفظ بصمته الرقمية (SHA-256)، ثم استخراج الادعاءات والتحقق برمجياً من وجود كل اقتباس حرفياً داخل النص.'
                    },
                    {
                      num: '3',
                      title: 'الرصد التقني داخل متصفح معزول (pool=sa)',
                      desc: 'فتح الموقع في حاوية معزولة دون صلاحيات مرتفعة، ورصد طلبات الشبكة وملفات Cookies والتخزين المحلي، مع حجب القيم الخام الحساسة.'
                    },
                    {
                      num: '4',
                      title: 'تحليل الأدلة وتصنيف قابلية التحقق',
                      desc: 'تنقية الأدلة وربطها بالادعاءات، مع عزل أدلة Lens المساعدة هيكلياً عن أدلة الفحص النظيف، وتصنيف كل ادعاء إلى فئات A/B/C/D.'
                    },
                    {
                      num: '5',
                      title: 'تطبيق بوابات الحكم الحتمية (Deterministic Gates)',
                      desc: 'محرك قواعد مستقل عن الذكاء الاصطناعي يقيّم شروط البوابة لإصدار أحد الأحكام الستة المعتمدة فقط.'
                    },
                    {
                      num: '6',
                      title: 'إعداد التقرير وسجل التوثيق (Manifest)',
                      desc: 'عرض الطبقات الثلاث المنفصلة (الرصد التقني، اتساق الإفصاح، الصلة التنظيمية) مع إظهار حدود الاستنتاج لكل حكم.'
                    }
                  ].map((stage) => (
                    <div key={stage.num} className="p-4 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] flex items-start gap-4">
                      <span className="w-8 h-8 rounded-lg bg-[#4B8FCB] text-white font-bold text-sm flex items-center justify-center shrink-0">
                        {stage.num}
                      </span>
                      <div className="space-y-1">
                        <h3 className="font-bold text-sm text-[#243247]">{stage.title}</h3>
                        <p className="text-xs text-[#718096] leading-relaxed">{stage.desc}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {activeScreen === 'about' && (
            <div className="max-w-4xl mx-auto space-y-6">
              <div className="bg-white rounded-2xl border border-[#E5EAF1] p-6 sm:p-8 space-y-5">
                <h1 className="text-2xl font-bold text-[#243247]">حول مشروع تبيان والثوابت غير القابلة للتجاوز</h1>
                <p className="text-sm text-[#718096] leading-relaxed">
                  تبيان منصة عربية تهدف إلى تعزيز الشفافية الرقمية من خلال مقارنة ما تعلنه المواقع في سياسات الخصوصية مع السلوك التقني القابل للرصد، مع الالتزام الصارم بالحياد التقني وعدم إصدار أحكام قانونية آلية.
                </p>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  {[
                    'لا يصدر حكم تناقض مباشر إلا بعد اجتياز جميع شروط بوابة الحكم.',
                    'يجب أن يكون كل اقتباس معروض موجوداً حرفياً في نص السياسة.',
                    'لا يخترع الذكاء الاصطناعي أسماء أنظمة أو أرقام مواد قانونية.',
                    'لا يصدر النظام حكماً قانونياً آلياً ولا يستخدم عبارات «مخالف للنظام».',
                    'لا تُعرض قيم Cookies أو Tokens الخام مطلقاً (بصمات HMAC فقط).',
                    'أدلة Lens مفصولة هيكلياً ولا ترفع الحكم إلى تناقض مباشر.',
                    'لا يُعرض غياب الدليل على أنه دليل على غياب السلوك.',
                    'كل حكم يعرض حدود الاستنتاج الخاصة به بوضوح تام.'
                  ].map((rule, i) => (
                    <div key={i} className="p-3.5 rounded-xl bg-[#F6F8FB] border border-[#E5EAF1] flex items-start gap-2.5">
                      <ShieldCheck className="w-4 h-4 text-[#75B99A] shrink-0 mt-0.5" />
                      <span className="text-[#243247] leading-relaxed">{rule}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </main>

      {/* Manifest Inspection Modal */}
      {manifestModalScan && (
        <div
          className="fixed inset-0 z-50 bg-[#243247]/40 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={() => setManifestModalScan(null)}
        >
          <div
            className="bg-white rounded-2xl border border-[#E5EAF1] max-w-lg w-full p-6 space-y-4 shadow-lg"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[#E5EAF1] pb-3">
              <div className="flex items-center gap-2">
                <Fingerprint className="w-5 h-5 text-[#8B7BC7]" />
                <h3 className="font-bold text-base text-[#243247]">سجل توثيق الفحص (Scan Manifest)</h3>
              </div>
              <button onClick={() => setManifestModalScan(null)} className="text-[#718096] hover:text-[#243247]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-2.5 text-xs bg-[#F6F8FB] p-4 rounded-xl border border-[#E5EAF1] font-mono" dir="ltr">
              <div><span className="text-[#718096]">manifest_id:</span> {manifestModalScan.manifest.manifest_id}</div>
              <div><span className="text-[#718096]">scan_id:</span> {manifestModalScan.manifest.scan_id}</div>
              <div><span className="text-[#718096]">node_pool:</span> {manifestModalScan.manifest.node_pool}</div>
              <div><span className="text-[#718096]">browser_engine:</span> {manifestModalScan.manifest.browser_engine}</div>
              <div><span className="text-[#718096]">silent_window_ms:</span> {manifestModalScan.manifest.silent_window_ms}</div>
              <div className="break-all"><span className="text-[#718096]">config_hash:</span> {manifestModalScan.manifest.configuration_hash}</div>
              <div className="break-all"><span className="text-[#718096]">evidence_chain_tip:</span> {manifestModalScan.manifest.evidence_hash_chain_tip}</div>
            </div>

            <p className="text-xs text-[#718096] leading-relaxed">
              يُستخدم سجل Manifest لتوثيق ظروف الفحص وسلسلة بصمات الأدلة (Append-only Hash Chain) لضمان قابلية التدقيق وإعادة الإنتاج دون تخزين بيانات حساسة.
            </p>

            <div className="flex justify-end">
              <button
                onClick={() => setManifestModalScan(null)}
                className="px-4 py-2 rounded-lg bg-[#4B8FCB] text-white text-xs font-medium"
              >
                إغلاق
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
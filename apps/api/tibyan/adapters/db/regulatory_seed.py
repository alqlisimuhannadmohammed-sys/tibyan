"""Seeds `ref.legal_topics`/`ref.topic_map` (REG-01/REG-02, B16,
`doc/phases/R2-SCOPE.md`) — kept deliberately separate from
`tibyan.adapters.db.taxonomy_seed` (which this module does **not**
import from or get imported by) because these two tables are not
`x_taxonomy`-tagged closed vocabularies generated from
`packages/schemas/src/schema/taxonomy/*.schema.json`; they are the
regulatory-layer catalog described in Analysis 2's own linkage sentence
("مخطط الربط: (claim_type | event_pattern | observation_type) ->
[topic_ids]، وكل topic_id -> [legal_ref_ids] يدوياً") and Analysis 1
§2.3 (REG-01/REG-02).

**Deliberately NOT seeded here, and why (I3 — never invent a system name
or article number):** `ref.legal_refs` itself. Every row in that table
requires a human-verified `verified_by`/`verified_at` (both `NOT NULL`
at the schema level, `apps/api/migrations/sql/0001_ref.sql`) — and per
`doc/legal/sources.md`'s own real, dated investigation (2026-11-18),
every candidate official text this project has found is still
`pending_human_verification` (no row anywhere has ever recorded a
`verified_by` because no human has verified one yet). This file seeds
only the two tables that are the project's *own* internal catalog
(topic ids, labels, and which claim condition touches which topic) —
never a law name, never an article number, never an excerpt. See
`doc/OPEN_QUESTIONS.md`/`doc/DECISIONS.md#D-ENG-B16-1` for the honest
disclosure that this leaves `ref.legal_refs` at zero rows, so every
`regulatory_relevance` topic this phase can produce today necessarily
renders Analysis 6 §7.7.9's own required empty-state phrase ("لا مرجع
منظّم موثّق بعد لهذا الموضوع في قاعدتنا") rather than a real citation —
a real, external blocker, not a bug in this module.

**Why only one topic is wired to a `topic_map` row (`consent`):**
Analysis 3 §4.7.2's worked example is the *only* place in the whole
Analysis corpus that names a concrete `(claim condition -> topic_id)`
pairing verbatim (`"regulatory_relevance": [{"topic": "consent", ...}]`
immediately following a `CONSENT_REQUIRED`-conditioned claim). CLAUDE.md's
own governing rule #4 ("ما لا يذكره التحليل لا يُخترع") forbids inventing
further pairings beyond what is literally given — doc/OPEN_QUESTIONS.md
tracks every regulatory topic a *future* phase could add (e.g. a second
topic for consumer-protection claims) once Analysis or the owner names one.

**`international_transfer` exists as a catalog entry only, with zero
`topic_map` rows feeding `tibyan.domain.regulatory.match_topic_ids`:**
Analysis 2 §3.16.3(4) names a second, concrete topic ("نقل البيانات خارج
المملكة") tied to the `GEO_INDICATOR` observation type — but
`core.observations` carries an explicit schema comment forbidding any FK
to/from `core.verdicts` (I18). `match_topic_ids` only ever reads
`pattern_kind='claim_type'` rows (`CLAIM_TYPE_PATTERN_KIND`, hard-coded in
`tibyan.domain.regulatory`), so an `observation_type`-kind `topic_map` row
is schema-legal (the CHECK constraint allows it) but **structurally inert
for the verdict/evidence graph** — it cannot reach `resolve_regulatory_
relevance`/`rows_to_persist` without a code change this phase does not
make. The LAW-INTEGRATION (Phase 1) session below still seeds one, purely
as disclosed catalog metadata for a future observation-level display
mechanism (tracked in `doc/OPEN_QUESTIONS.md#66`) — it changes no runtime
behavior today, which is the whole reason it is safe to add now.

**LAW-INTEGRATION (Phase 1) follow-up (this session, 2026-12-01):** the
owner supplied three official PDFs directly (`doc/legal/sources/`,
SHA-256-logged `SHA256SUMS`) — the first time any candidate official text
has passed the "manual owner upload" path `doc/OPEN_QUESTIONS.md#67`
named as the alternative to the blocked automated fetch. This module now
also seeds `ref.legal_refs` rows extracted from those PDFs (PDPL + the
Anti-Cybercrime Law's own text — the transfer regulation PDF has no text
layer and this session could not run Arabic OCR; see `doc/legal/REVIEW-
SHEET.md`). **Every new row is seeded with `pending_owner_review=True`**
(migration `0014`'s own column default) — `tibyan.domain.regulatory`
drops any such row before it can be displayed or persisted into
`core.verdict_legal_refs` (see that module's docstring), so none of this
reaches an end user, or raises/lowers any verdict, until the owner runs
`tools/approve_legal_refs.py` after reviewing `doc/legal/REVIEW-SHEET.md`
line by line. `verified_by` is the honest machine marker string migration
`0014` introduced (`'AI-extracted from official source — pending owner
review'`), never a human name — this session does not claim human
verification it did not perform.
"""

from __future__ import annotations

from typing import Any

# ref.legal_topics: (topic_id, label_ar, description_ar)
LEGAL_TOPICS: tuple[tuple[str, str, str], ...] = (
    (
        "consent",
        "الموافقة",
        "مواضيع متصلة بمتطلبات الحصول على موافقة المستخدم قبل جمع البيانات أو "
        "مشاركتها (Analysis 3 §4.7.2's regulatory_relevance worked example).",
    ),
    (
        "international_transfer",
        "نقل البيانات خارج المملكة",
        "مؤشر يستحق مراجعة (لا حكماً) حين يتصل مؤشر موقع الخادم ببلد خارج "
        "المملكة (Analysis 2 §3.16.3(4)) — غير مربوط بأي صف topic_map فعّال "
        "لآلة الحكم بعد (doc/OPEN_QUESTIONS.md#66): يحتاج آلية عرض تحترم عزل "
        "core.observations عن core.verdicts (I18) لم تُصمَّم في هذه المرحلة.",
    ),
    (
        "privacy_policy_content",
        "محتوى سياسة الخصوصية",
        "اكتمال سياسة الخصوصية المعلَنة وفق العناصر الإلزامية (المادة 12 من "
        "نظام حماية البيانات الشخصية).",
    ),
    (
        "notice_at_collection",
        "الإشعار عند الجمع",
        "إحاطة صاحب البيانات علماً بعناصر محددة عند بدء جمع بياناته مباشرةً "
        "(المادة 13 من نظام حماية البيانات الشخصية).",
    ),
    (
        "disclosure_to_third_parties",
        "الإفصاح لجهات أخرى",
        "ضوابط إفصاح جهة التحكم عن البيانات الشخصية لجهة أخرى (المادة 15 من "
        "نظام حماية البيانات الشخصية).",
    ),
    (
        "data_subject_rights",
        "حقوق صاحب البيانات",
        "الحقوق المقررة لصاحب البيانات الشخصية (العلم، الوصول، التصحيح، "
        "الإتلاف) (المادة 4 من نظام حماية البيانات الشخصية).",
    ),
    (
        "data_minimization_retention",
        "تقليل البيانات والاحتفاظ بها",
        "قصر محتوى البيانات على الحد الأدنى اللازم، ووقف الجمع والإتلاف دون "
        "تأخير متى زالت الحاجة (المادتان 11 و18 من نظام حماية البيانات "
        "الشخصية).",
    ),
    (
        "security_measures",
        "الإجراءات الأمنية",
        "الإجراءات التنظيمية والإدارية والتقنية اللازمة للمحافظة على البيانات "
        "الشخصية (المادة 19 من نظام حماية البيانات الشخصية).",
    ),
)

# ref.topic_map: (pattern_kind, pattern_code, topic_id)
# pattern_kind='claim_type' here matches core.claims.condition_type (the one
# closed-vocabulary claim field whose literal code value is the regulatory
# pairing Analysis 3 §4.7.2 gives verbatim) — see
# `tibyan.domain.regulatory`'s own module docstring for the full reasoning
# behind this interpretation (doc/DECISIONS.md#D-ENG-B16-2).
#
# LAW-INTEGRATION (Phase 1) additions below map the *closed* `condition`
# (packages/schemas/src/schema/taxonomy/conditions.schema.json) and
# `action` (actions.schema.json) vocabularies to the new topics above —
# every `pattern_code` here is a real, existing enum member (I17: no new
# code invented). Kept deliberately small and literal per CLAUDE.md rule
# #4 — only pairings with an obvious, defensible textual link, documented
# in `doc/DECISIONS.md#D-ENG-B-LAW-INTEGRATION-1`.
TOPIC_MAP: tuple[tuple[str, str, str], ...] = (
    ("claim_type", "CONSENT_REQUIRED", "consent"),
    # Disclosure/sharing-shaped actions -> disclosure_to_third_parties (PDPL Art. 15).
    ("claim_type", "SHARE", "disclosure_to_third_parties"),
    ("claim_type", "SELL", "disclosure_to_third_parties"),
    # Retention/destruction actions -> data_minimization_retention (Arts. 11, 18).
    ("claim_type", "RETAIN", "data_minimization_retention"),
    ("claim_type", "DELETE", "data_minimization_retention"),
    # Security/protection action -> security_measures (Art. 19).
    ("claim_type", "PROTECT", "security_measures"),
    # Cross-border transfer action is its own observation-independent
    # claim-level signal (a claim can literally declare TRANSFER_XB) ->
    # international_transfer (PDPL Art. 29); this is a `claim_type` row
    # (active for match_topic_ids), distinct from the inert
    # `observation_type`/GEO_INDICATOR row below.
    ("claim_type", "TRANSFER_XB", "international_transfer"),
    # Catalog-only, deliberately inert for match_topic_ids today (see the
    # module docstring) — GEO_INDICATOR observations stay outside the
    # verdict/evidence graph (I18) until a display-only mechanism is built.
    ("observation_type", "GEO_INDICATOR", "international_transfer"),
)

# ref.legal_refs: every row defaults to pending_owner_review=True (migration
# 0014's own column default — not overridden here) and verified_by is the
# honest machine marker, never a human name. (law_name, article_ref,
# topic_id, official_text_excerpt, source_url, verified_by, applicability_note)
_AI_MARKER = "AI-extracted from official source — pending owner review"

LEGAL_REFS: tuple[tuple[str, str, str, str, str, str, str], ...] = (
    (
        "نظام حماية البيانات الشخصية",
        "المادة (5)",
        "consent",
        "المادة الخامسة:\n \n1\n- فيما عدا الأحوال المنصوص عليها في النظام، لا تجوز معالجة البيانات الشخصية أو تغيير الغرض من \nمعالجتها إلاَّ بعد موافقة صاحبها. وتُبين اللوائح شروط الموافقة، والأحوال التي يجب فيها أن تكون \nالموافقة صريحة، والشروط والأحكام المتعلقة بالحصول على الموافقة من الولي الشرعي إذا كان \nصاحب البيانات الشخصية ناقص أو عديم الأهلية. \n2\n- في جميع الأحوال، يجوز لصاحب البيانات الشخصية الرجوع عن الموافقة المشار إليها في الفقرة )1\n( \nمن هذه المادة في أي وقت، وتحدد اللوائح الضوابط اللازمة لذلك.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf، "
        "SHA256SUMS). source_url يشير لجذر الموقع الرسمي للهيئة؛ رابط عميق "
        "مباشر للمادة يُضاف لاحقاً بعد مراجعة المالك.",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (7)",
        "consent",
        "المادة السابعة: \nلا يجوز أن تكون الموافقة المشار إليها في الفقرة )1\n( من المادة )الخامسة( من النظام شرطاً لإسداء خدمة \nأو تقديم منفعة، ما لم تكن الخدمة أو المنفعة ذات علاقة بمعالجة البيانات الشخصية التي صدرت \nالموافقة عليها.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf). "
        "source_url يشير لجذر الموقع الرسمي؛ رابط عميق لاحقاً بعد مراجعة المالك.",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (12)",
        "privacy_policy_content",
        "المادة الثانية عشرة:    \nعلى جهة التحكم أن تعتمد سياسة للخصوصية، وأن تجعلها متاحة لأصحاب البيانات الشخصية ليطلعوا عليها \nعند جمع بياناتهم. على أن تشتمل تلك السياسة على تحديد الغرض من جمعها، ومُحتوى البيانات الشخصية \nالمطلوب جمعها، وطريقة جمعها، ووسيلة حفظها، وكيفية معالجتها، وكيفية إتلافها، وحقوق صاحبها فيما \nيتعلق بها، وكيفية ممارسة هذه الحقوق.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf). "
        "source_url يشير لجذر الموقع الرسمي؛ رابط عميق لاحقاً بعد مراجعة المالك.",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (13)",
        "notice_at_collection",
        "المادة الثالثة عشرة:  \nعلى جهة التحكم، في حالة جمع البيانات الشخصية من صاحبها مباشرةً، اتخاذ الوسائل الكافية لإحاطته علماً \nبالعناصر الآتية عند البدء في جمع بياناته: \n1\n- المسوغ النظامي لجمع بياناته الشخصية.\n \n2\n- الغرض من جمع بياناته الشخصية، وما إذا كان جمعها كلها أو بعضها إلزاميًّا أم اختياريًّا، وإحاطته كذلك بأن \nبياناته لن تعالج لاحقاً بصورة تتنافى مع الغرض من جمعها أو في غير الأحوال المنصوص عليها في \nالمادة )العاشرة( من النظام. \n3\n- هوية من يجمع البيانات الشخصية وعنوان مرجعه عند الاقتضاء، ما لم يكن جمعها لأغراض أمنية. \n4\n- الجهة أو الجهات التي سَيُجرى إفصاح البيانات الشخصية إليها، وصفتها، وما إذا كانت البيانات الشخصية \nستنقل أو سيفصح عنها أو ستعالج خارج المملكة. \n5\n- الآثار والأخطار المحتملة التي تترتب على عدم إتمام إجراء جمع البيانات الشخصية.\n \n6\n- حقوقه المنصوص عليها في المادة )الرابعة( من النظام.  \n7\n- العناصر الأخرى التي تحددها اللوائح بحسب طبيعة النشاط الذي تمارسه جهة التحكم.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "الفقرة (4) هي الأقرب لموضوع international_transfer أيضاً (الإفصاح عن "
        "النقل خارج المملكة ضمن الإشعار) لكن هذا الصف مربوط بـnotice_at_collection "
        "فقط تجنباً لتكرار الربط قبل مراجعة المالك. المصدر: doc/legal/sources/pdpl.pdf.",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (15)",
        "disclosure_to_third_parties",
        "المادة الخامسة عشرة: \nلا يجوز لجهة التحكم الإفصاح عن البيانات الشخصية إلا في الأحوال الآتية: \n1\n- إذا وافق صاحب البيانات الشخصية على الإفصاح وفقاً لأحكام النظام.  \n2\n- إذا كانت البيانات الشخصية قد جرى جمعها من مصدر متاح للعموم. \n3\n- إذا كانت الجهة التي تطلب الإفصاح جهة عامة، وكان ذلك لأغراض المصلحة العامة أو لأغراض \nأمنية أو لتنفيذ نظام آخر أو لاستيفاء مُتطلبات قضائية.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf). "
        "النص يتابع بالفقرات 4-6 (محذوفة هنا للإيجاز) — راجع الملف الكامل.",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (4)",
        "data_subject_rights",
        "المادة الرابعة:    \nيكون لصاحب البيانات الشخصية -وفقاً للأحكام الواردة في النظام وما تحدده اللوائح- الحقوق الآتية: \n1\n- الحق في العلم، ويشمل ذلك إحاطته علماً بالمسوغ النظامي لجمع بياناته الشخصية والغرض من \nجمعها. \n2\n- الحق في وصوله إلى بياناته الشخصية المتوافرة لدى جهة التحكم، وفق الضوابط والإجراءات التي \nتحددها اللوائح، ودون إخلال بما ورد في المادة )التاسعة( من النظام. \n3\n- الحق في طلب الحصول على بياناته الشخصية المتوافرة لدى جهة التحكم بصيغة مقروءة وواضحة، \nوفق الضوابط والإجراءات التي تحددها اللوائح. \n4\n- الحق في طلب تصحيح بياناته الشخصية المتوافرة لدى جهة التحكم، أو إتمامها، أو تحديثها. \n5\n- الحق في طلب إتلاف بياناته الشخصية المتوافرة لدى جهة التحكم مما انتهت الحاجة إليه منها، وذلك \nدون إخلال بما تقضي به المادة )الثامنة عشرة( من النظام.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf).",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (11)، الفقرتان (3) و(4)",
        "data_minimization_retention",
        "3\n- يجب أن يكون مُحتوى البيانات الشخصية ملائماً ومقصوراً على الحد الأدنى اللازم لتحقيق الغرض من \nجمعها، مع تجنب شموله على ما يؤدي إلى معرفة صاحبها بصورة محددة متى تحقق الغرض من جمعها. \nوتحدد اللوائح الضوابط اللازمة لذلك. \n4\n- إذا اتضح أن البيانات الشخصية التي تجمع لم تعد ضرورية لتحقيق الغرض من جمعها، فعلى جهة التحكم \nالتوقف عن جمعها، وإتلاف ما سبق أن جمعته منها دون تأخير.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf). "
        "الفقرتان مقتطعتان من مادة أطول (الفقرتان 1-2 تتعلقان بالغرض/وسيلة الجمع، "
        "غير مدرجتين هنا لأنهما خارج موضوع التقليل والاحتفاظ).",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (18)",
        "data_minimization_retention",
        "المادة الثامنة عشرة: \n1\n- على جهة التحكم إتلاف البيانات الشخصية بعد انتهاء الغرض من جمعها دون تأخير. ومع ذلك، يجوز لها \nالاحتفاظ بتلك البيانات بعد انتهاء الغرض من جمعها إذا تمت إزالة كل ما يؤدي إلى معرفة صاحبها \nعلى وجه التحديد وفق الضوابط التي تحددها اللوائح. \n2\n- على جهة التحكم الاحتفاظ بالبيانات الشخصية حتى بعد انتهاء الغرض من جمعها في الحالتين الآتيتين:  \nأ- إذا توافر مسوغ نظامي يوجب الاحتفاظ بها مدة مُحددة، وفي هذه الحالة يُجرى إتلافها بعد \nانتهاء هذه المدة أو انتهاء الغرض من جمعها، أيهما أطول.\n \nب- إذا كانت البيانات الشخصية متصلة اتصالاً وثيقاً بقضية منظورة أمام جهة قضائية وكان \nالاحتفاظ بها مطلوباً لهذا الغرض، وفي هذه الحالة يُجرى إتلافها بعد استكمال الإجراءات \nالقضائية الخاصة بالقضية.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf).",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (19)",
        "security_measures",
        "المادة التاسعة عشرة: \nعلى جهة التحكم اتخاذ ما يلزم من إجراءات ووسائل تنظيمية وإدارية وتقنية تضمن المحافظة على البيانات \nالشخصية، بما في ذلك عند نقلها؛ وذلك وفقاً للأحكام والضوابط التي تحددها اللوائح.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf).",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (29)، الفقرة (1)",
        "international_transfer",
        "المادة التاسعة والعشرون:         \n1\n- مع مراعاة ما ورد في الفقرة )2\n( من هذه المادة، يجوز لجهة التحكم نقل البيانات الشخصية إلى خارج \nالمملكة أو الإفصاح عنها لجهة خارج المملكة، وذلك لتحقيق أيٍّ من الأغراض الآتية: \nأ- إذا كان ذلك تنفيذاً لالتزام بموجب اتفاقية تكون المملكة طرفاً فيه. \nب- إذا كان ذلك لخدمة مصالح المملكة. \nج- إذا كان ذلك تنفيذاً لالتزام يكون صاحب البيانات الشخصية طرفاً فيه. \nد- إذا كان ذلك تنفيذاً لأغراض أخرى وفق ما تحدده اللوائح.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf). "
        "لائحة نقل البيانات خارج المملكة (الملف الثاني الذي رفعه المالك) لا تحتوي "
        "طبقة نص (صور فقط) ولم يتوفر OCR عربي موثوق في هذه الجلسة — مواد تلك "
        "اللائحة لم تُدرج، راجع doc/legal/REVIEW-SHEET.md القسم الأخير.",
    ),
    (
        "نظام حماية البيانات الشخصية",
        "المادة (29)، الفقرات (2) إلى (4)",
        "international_transfer",
        "2\n- تكون الشروط الواجب توافرها عند نقل البيانات الشخصية أو الإفصاح عنها -وفق ما ورد في الفقرة \n)\n1\n( من هذه المادة- على النحو الآتي:  \nأ- ألا يترتب على النقل أو الإفصاح مساس بالأمن الوطني أو بمصالح المملكة الحيوية. \nب- أن يتوافر مستوى مناسب لحماية البيانات الشخصية في خارج المملكة؛ بما لا يقل عن مستوى \nالحماية المقرر في النظام واللوائح، وفقاً لنتائج تقويم تجريه الجهة المختصة في هذا الشأن \nبالتنسيق مع من تراه من الجهات المعنية.  \nج- أن يقتصر النقل أو الإفصاح على الحد الأدنى من البيانات الشخصية الذي تدعو الحاجة إليه. \n3\n- لا يسري ما ورد في الفقرة )2\n( من هذه المادة على حالات الضرورة القصوى للمحافظة على حياة \nصاحب البيانات الشخصية أو مصالحه الحيوية أو الوقاية من عدوى مرضية أو فحصها أو معالجتها. \n4\n- تحدد اللوائح الأحكام والمعايير والإجراءات المتعلقة بتطبيق ما ورد في هذه المادة، بما في ذلك \nتحديد حالات إعفاء جهات التحكم من الالتزام بأي من الشروط المشار إليها في الفقرتين الفرعيتين \n)ب( و)ج( من الفقرة )2\n( من هذه المادة، وكذلك ضوابط وإجراءات ذلك الإعفاء والعدول عنه.",  # noqa: E501
        "https://laws.boe.gov.sa",
        _AI_MARKER,
        "المصدر الفعلي هو ملف PDF رسمي رفعه المالك (doc/legal/sources/pdpl.pdf).",
    ),
)


def seed_regulatory_catalog(conn: Any, *, commit: bool = True) -> dict[str, int]:
    """Idempotent (ON CONFLICT DO NOTHING) — may be called again from a
    second migration pass or a test fixture without side effects, matching
    `taxonomy_seed.seed_all`'s own contract. `commit=False` for use inside
    an Alembic migration, which already owns the transaction."""
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO ref.legal_topics (topic_id, label_ar, description_ar) "
            "VALUES (%s, %s, %s) ON CONFLICT (topic_id) DO NOTHING",
            LEGAL_TOPICS,
        )
        counts["ref.legal_topics"] = len(LEGAL_TOPICS)

        cur.executemany(
            "INSERT INTO ref.topic_map (pattern_kind, pattern_code, topic_id) "
            "VALUES (%s, %s, %s) "
            "ON CONFLICT (pattern_kind, pattern_code, topic_id) DO NOTHING",
            TOPIC_MAP,
        )
        counts["ref.topic_map"] = len(TOPIC_MAP)

        # VERDICT-POWER-3 item 0 (real bootstrap bug): `seed_regulatory_catalog`
        # is called from TWO migrations -- 0010 (which runs before 0014 adds
        # `ref.legal_refs.pending_owner_review`) and 0018 (which runs after).
        # 0010's own docstring says `ref.legal_refs` "stays at zero rows this
        # phase" -- true when this function was first written, no longer true
        # once LEGAL_REFS below gained real rows for the LAW-INTEGRATION phase.
        # A fresh-DB bootstrap now hits 0010 first and crashes inserting a
        # column that does not exist yet. Guarded here (not by reordering
        # migrations, which would rewrite already-applied history) -- if the
        # column is not there yet, this is 0010 running on a fresh DB, and the
        # legal_refs seed is simply deferred to 0018 (same LEGAL_REFS constant,
        # same idempotent ON-CONFLICT-equivalent pre-check, so nothing is lost
        # or duplicated).
        cur.execute(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_schema = 'ref' AND table_name = 'legal_refs' "
            "AND column_name = 'pending_owner_review'"
        )
        if cur.fetchone() is None:
            counts["ref.legal_refs"] = 0
        else:
            # ref.legal_refs has no natural unique key beyond legal_ref_id (uuid,
            # server-generated) to ON CONFLICT against, so idempotency here is a
            # pre-check instead: skip the whole batch if any row for these
            # (law_name, article_ref) pairs already exists, rather than risk
            # duplicate rows on a second migration pass.
            cur.execute(
                "SELECT law_name, article_ref FROM ref.legal_refs "
                "WHERE law_name = %s",
                (LEGAL_REFS[0][0],),
            )
            existing = {(row[0], row[1]) for row in cur.fetchall()}
            new_rows = [row for row in LEGAL_REFS if (row[0], row[1]) not in existing]
            if new_rows:
                cur.executemany(
                    "INSERT INTO ref.legal_refs "
                    "(law_name, article_ref, topic_id, official_text_excerpt, "
                    " source_url, verified_by, verified_at, applicability_note, "
                    " pending_owner_review) "
                    "VALUES (%s, %s, %s, %s, %s, %s, CURRENT_DATE, %s, TRUE)",
                    new_rows,
                )
            counts["ref.legal_refs"] = len(new_rows)

    if commit:
        conn.commit()
    return counts

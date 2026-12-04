"""REPORT-REWRITE: a single, shared builder for the human-readable report
— the exact same structured content the PDF renderer (`tibyan_renderer.
render`) and the on-screen report page (`GET /audits/{id}/report-view`,
`apps/web`'s `ResultPage`) both consume, so the two can never drift apart
(the whole point of this rewrite). Everything here is built from real,
already-computed `core.*`/`evid.*` rows — never invented text, and no
"safe"/numeric-score wording anywhere (I6/I12, checked again at render
time by `tibyan_renderer.render`'s own banned-substring guard).

Plain dataclasses throughout (mirrors `tibyan_renderer.render`'s existing
style) so the PDF renderer can keep importing zero `tibyan`/`core.*`
symbols (`.importlinter`'s `renderer-never-imports-api` contract).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import psycopg

from tibyan.adapters.llm.gloss import gloss_quote
from tibyan.domain.normalize import normalize
from tibyan.domain.party_relation import classify_party_relation
from tibyan.public_api.labels import (
    entity_category_label,
    label_for,
    labels_for_codes,
    verdict_kind_label,
)

# ---------------------------------------------------------------------------
# Global vs. finding-specific limitation codes.
# ---------------------------------------------------------------------------
# REPORT-REWRITE's own real defect #1: the backend attaches the SAME
# audit-wide limitation codes (vantage/consent/auth-state/server-side/page-
# scope) to every single verdict, so the old renderer repeated the exact
# same 5-6 bullets under all eight verdicts. These codes describe the whole
# AUDIT's scope, not any one finding, so they now surface exactly ONCE (the
# "حدود هذا الفحص" box, §E of the task) instead. Every other limitation code
# genuinely describes one specific claim/entity's own evidence quality, and
# stays attached to that one finding's own card. This split is new
# PRESENTATION logic only — it changes nothing about which codes a verdict
# actually carries in `core.verdicts.limitations` (I5 untouched).
GLOBAL_LIMITATION_CODES: frozenset[str] = frozenset(
    {
        "server_side_unobservable",
        "no_authenticated_state",
        "consent_state_not_tested",
        "vantage_unverified",
        "vantage_datacenter",
        "scope_pages_limited",
        "scope_documents_limited",
        "zero_window_capped",
        "capture_truncated",
        "synthetic_site",
        "bot_wall",
        "banner_not_found",
        "reject_unavailable",
        "automation_uncertain",
        "single_run",
    }
)

# Order findings should render in (task item D): contradiction first, then
# descending severity, consistent and insufficient last (insufficient is
# handled separately, grouped — never one card each).
_FINDING_ORDER: tuple[str, ...] = (
    "direct_contradiction",
    "potential_inconsistency",
    "missing_disclosure",
    "ambiguous_disclosure",
    "consistent",
)

_RISK_TRIGGER_KINDS: frozenset[str] = frozenset(
    {"direct_contradiction", "potential_inconsistency", "missing_disclosure"}
)

_ARABIC_MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)
_ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"


def _to_arabic_digits(s: str) -> str:
    return "".join(_ARABIC_DIGITS[int(ch)] if ch.isdigit() else ch for ch in s)


def format_arabic_datetime(dt: datetime, *, tz_name: str = "Asia/Riyadh") -> str:
    """e.g. "٣٠ نوفمبر ٢٠٢٦، ١٠:٠٧ م" — never an ISO string anywhere in the
    report body (task defect #7)."""
    local = dt.astimezone(ZoneInfo(tz_name))
    month = _ARABIC_MONTHS[local.month - 1]
    hour12 = local.hour % 12 or 12
    suffix = "م" if local.hour >= 12 else "ص"
    date_part = _to_arabic_digits(f"{local.day} {month} {local.year}")
    time_part = _to_arabic_digits(f"{hour12}:{local.minute:02d}")
    return f"{date_part}، {time_part} {suffix}"


# VERDICT-POWER-3 item 6: plain-Arabic rewording for the MAIN limits box
# only (never the appendix, which keeps the real closed-vocabulary code's
# own `label_ar` unchanged) -- these two closed codes' official labels still
# read like internal jargon to a lay visitor.
_PLAIN_GLOBAL_LABEL_OVERRIDE: dict[str, str] = {
    "vantage_unverified": "لم نتحقق من موقع جهاز الفحص الجغرافي",
    "zero_window_capped": "الموقع ظلّ يُرسل طلبات حتى نهاية مدة المراقبة",
}

_OUTCOME_TEXT_AR = {
    "risks_observed": "رُصدت إشارات تستدعي الانتباه ضمن نطاق الفحص.",
    "no_risks_observed": "لم يُرصد وجود مخاطر ضمن نطاق الفحص.",
    "insufficient_evidence": "الأدلة المرصودة غير كافية لتكوين استنتاج ضمن نطاق هذا الفحص.",
}
_OUTCOME_GUIDANCE_AR = {
    "risks_observed": "راجع الحالات أدناه، مرتبة حسب الأهمية، لتفاصيل كل إشارة ودليلها.",
    "no_risks_observed": (
        "لم تُسجَّل حالة تستدعي الانتباه ضمن ما فُحص فعلياً — راجع حدود الفحص أدناه "
        "لمعرفة ما لم يُفحص."
    ),
    "insufficient_evidence": (
        "أغلب الادعاءات هنا غير قابلة للتحقق التقني أصلاً (مثل وعود أمنية داخلية) — "
        "راجع الجدول أدناه لمعرفة السبب في كل حالة."
    ),
}


def compute_outcome_state(verdict_counts: dict[str, int]) -> str:
    """The same three-state rule `apps/web`'s own
    `computeExecutiveSummaryState` used to compute independently (now the
    one source of truth, read by both the PDF and the web page — see
    module docstring)."""
    if any(verdict_counts.get(k, 0) > 0 for k in _RISK_TRIGGER_KINDS):
        return "risks_observed"
    total = sum(verdict_counts.values())
    insufficient = verdict_counts.get("insufficient_evidence", 0)
    if total == 0 or insufficient * 2 > total:
        return "insufficient_evidence"
    return "no_risks_observed"


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?\n])\s+")


def extend_to_full_sentence(document_text: str, span_start: int, span_end: int) -> str | None:
    """Defect #4 (quotes cut mid-sentence): widen `[span_start, span_end)`
    to the full sentence it sits inside of, walking outward to the nearest
    sentence-ending punctuation/newline on each side (or the document's own
    start/end). Returns `None` only if the span itself is out of range —
    never alters the stored quote, only what surrounds it for display.
    """
    if not (0 <= span_start <= span_end <= len(document_text)):
        return None
    start = span_start
    while start > 0 and document_text[start - 1] not in ".!?\n":
        start -= 1
    end = span_end
    while end < len(document_text) and document_text[end - 1] not in ".!?\n":
        end += 1
    return document_text[start:end].strip()


@dataclass(frozen=True)
class ReportHeader:
    site_domain: str
    site_url: str
    policy_url: str | None
    policy_source_ar: str  # "عُثر عليه تلقائياً" | "قدَّمه المستخدم" | "—"
    generated_at_ar: str
    audit_id_short: str


@dataclass(frozen=True)
class VerdictCountRow:
    kind: str
    label_ar: str
    count: int
    meaning_ar: str
    highlighted: bool


@dataclass(frozen=True)
class CoverageBucketRow:
    label_ar: str
    count: int


@dataclass(frozen=True)
class ReportSummary:
    outcome: str
    outcome_text_ar: str
    guidance_ar: str
    claims_analyzed: int
    verdict_counts: tuple[VerdictCountRow, ...]
    # Part C item 2: an honest explanation for a real, disclosed gap — not
    # every extracted claim reaches a verdict (`tibyan.domain.
    # predicate_assignment.assign_predicate` only covers a bounded, drafted
    # set of claim shapes today; a claim it returns `None` for gets zero
    # `core.claim_predicates` rows and therefore zero `core.verdicts` rows,
    # by that module's own documented design, not a crash or a silent
    # drop). `None` when every analysed claim already produced at least
    # one verdict — never shown with nothing to explain.
    claims_breakdown_ar: str | None = None
    # VERDICT-POWER-2 item 1: replaces the old, misleading coverage
    # sentence (POLISH-3 item B, which only ever counted class A/B claims
    # as "N" — e.g. said "من 4 ادعاءً" on a 25-claim audit). The denominator
    # is now `claims_analyzed` (every real extracted claim), split into
    # four mutually-exclusive, DB-derived buckets (never estimated; see
    # `_build_coverage_buckets`). `None`/`()` only when `claims_analyzed`
    # itself is 0.
    coverage_sentence_ar: str | None = None
    coverage_buckets: tuple[CoverageBucketRow, ...] = ()


@dataclass(frozen=True)
class QuoteView:
    text_original: str
    text_context: str | None  # full surrounding sentence, if resolvable
    gloss_ar: str | None  # None if unavailable -- never blocks the report


@dataclass(frozen=True)
class LabeledCodeView:
    code: str
    label_ar: str


@dataclass(frozen=True)
class FindingCard:
    verdict_id: str
    kind: str
    label_ar: str
    quote: QuoteView | None
    observed_ar: str
    meaning_ar: str
    confidence_ar: str
    finding_limitations: tuple[LabeledCodeView, ...]


@dataclass(frozen=True)
class InsufficientRow:
    topic_ar: str
    quote: QuoteView
    reason_ar: str


@dataclass(frozen=True)
class GlobalLimitsBox:
    sentences_ar: tuple[str, ...]
    codes: tuple[LabeledCodeView, ...]


@dataclass(frozen=True)
class AppendixInfo:
    audit_id: str
    mode: str
    template_version: str
    sha256_hex: str
    created_at_ar: str
    codes_glossary: tuple[LabeledCodeView, ...]
    terms_glossary: tuple[tuple[str, str], ...]
    methodology_ar: str


# FINAL-POLISH-2 item 3 (REPORT v3) — three new, independent sections, each
# present only when real data exists for it (never a fabricated/empty
# placeholder row):


@dataclass(frozen=True)
class ScopeInfo:
    """"ما الذي فُحص" — one plain line, built entirely from real rows
    already written by the pipeline (`evid.sessions`/`core.audits`),
    never a new measurement."""

    pages_opened: int
    visitor_state_ar: str
    duration_ar: str | None
    # VERDICT-POWER phase 2: real numbers from this audit's own
    # `extract_claims` stage detail (`ops.audit_progress`'s own event for
    # that stage — never re-derived or estimated), so a time-budget-
    # truncated extraction run is disclosed on the report itself, not only
    # buried in `ops.audit_progress`. `None` when that stage event is
    # missing entirely (should not happen for any completed audit, but
    # never fabricated if it is).
    segments_analyzed_ar: str | None = None


@dataclass(frozen=True)
class ExternalPartyRow:
    domain: str
    organisation_ar: str | None
    is_first_party: bool
    connections: int


@dataclass(frozen=True)
class WhatWeObservedSection:
    parties: tuple[ExternalPartyRow, ...]
    cookie_count: int
    local_storage_count: int


@dataclass(frozen=True)
class ReportView:
    header: ReportHeader
    summary: ReportSummary
    findings: tuple[FindingCard, ...]
    insufficient: tuple[InsufficientRow, ...]
    global_limits: GlobalLimitsBox
    appendix: AppendixInfo
    is_demo_sample: bool = False
    scope: ScopeInfo | None = None
    what_we_observed: WhatWeObservedSection | None = None
    # One neutral, non-legal-advice line per DISTINCT verdict kind actually
    # present (count > 0) in this audit's own verdict_counts -- never a
    # generic list unrelated to what this specific audit actually found.
    action_guidance: tuple[str, ...] = ()


# Fixed glossary (task item H) — 8 plain terms, reviewed once here.
_TERMS_GLOSSARY: tuple[tuple[str, str], ...] = (
    ("كوكيز (Cookie)", "ملف صغير يخزّنه المتصفح لتذكّر معلومات عن الزائر بين الزيارات."),
    ("طرف ثالث", "جهة غير الموقع نفسه تتلقى بيانات أو تتصل بها أثناء تصفح الموقع."),
    ("بصمة الجهاز (Fingerprint)", "مجموعة خصائص تقنية تُستخدم للتعرّف على جهاز الزائر دون كوكيز."),
    ("حالة الموافقة", "ما إذا كانت موافقة الزائر على التتبع قد قُبلت أو رُفضت أو لم تُختبر بعد."),
    ("الاقتباس الحرفي", "نص منسوخ حرفياً من سياسة الخصوصية، مُتحقَّق من وجوده فعلياً في الوثيقة."),
    ("نافذة الصمت", "الفترة التي تُرصد فيها اتصالات الموقع قبل أي تفاعل من الزائر."),
    ("حدود الاستنتاج", "ما لا يستطيع هذا الفحص إثباته أو نفيه، رغم ما رُصد فعلياً."),
    ("سقف الحكم", "أعلى درجة يقين يسمح بها هذا الحكم تحديداً وفق أدلته الفعلية."),
)

_METHODOLOGY_AR = (
    "الأحكام أعلاه تصدر عن قواعد حتمية فقط، لا عن تقدير بشري ولا عن نموذج لغوي — "
    "النموذج اللغوي المستخدم في هذا الفحص لا يرفع أي حكم بنفسه أبداً، دوره الوحيد "
    "تفسير نص أو تخفيف درجة يقين قاعدة حتمية سبق أن قررتها. النتائج ستة أحكام وصفية "
    "مستقلة فقط، بلا أي رقم أو تقييم كمّي في أي مكان من هذا التقرير."
)

_INSUFFICIENT_UNVERIFIABLE_AR = (
    # VERDICT-POWER-3 item 6: used to name specific examples (encryption/
    # internal security practices) even when the claims actually listed
    # below it were about something else entirely (retention, internal
    # access controls, ...) -- genuinely misleading. Kept generic now.
    "هذا النوع من الادعاءات (وعود أو ممارسات داخلية لدى الجهة المفحوصة) لا يمكن "
    "التحقق منه تقنياً من متصفح خارجي — الفحص لا يملك وصولاً لما يجري داخل خوادم "
    "الجهة المفحوصة."
)


def _verdict_meaning_ar(kind: str) -> str:
    return {
        "direct_contradiction": "ما ترصده السياسة يناقض صراحةً سلوكاً رُصد فعلياً.",
        "potential_inconsistency": "إشارات لتعارض محتمل، لم تكتمل كل شروط الجزم به.",
        "missing_disclosure": "سلوك رُصد فعلياً، دون أي إفصاح عنه في السياسة.",
        "ambiguous_disclosure": "السياسة تذكر الموضوع بصياغة غامضة لا تحسم الأمر.",
        "consistent": "ما رُصد فعلياً يتسق مع ما تقوله السياسة.",
        "insufficient_evidence": "لا يوجد دليل تقني كافٍ لإصدار أي من الأحكام الأخرى.",
    }.get(kind, kind)


def build_report_view(
    conn: psycopg.Connection,
    audit_id: str,
    *,
    template_version: str,
    sha256_hex: str,
    created_at: datetime,
    with_gloss: bool = True,
) -> ReportView:
    audit_row = conn.execute(
        """
        SELECT a.mode, t.etld1, a.scan_profile ->> 'site_url', a.scan_profile ->> 'policy_url'
        FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE a.audit_id = %s
        """,
        (audit_id,),
    ).fetchone()
    mode, etld1, site_url, scan_profile_policy_url = audit_row or ("live", "", "", None)

    doc_row = conn.execute(
        "SELECT url, source FROM evid.documents WHERE audit_id = %s ORDER BY fetched_at LIMIT 1",
        (audit_id,),
    ).fetchone()
    policy_url, policy_source = (doc_row[0], doc_row[1]) if doc_row else (scan_profile_policy_url, None)

    # Part C item 5: the real list of documents this audit actually
    # analysed — used below to fill in `scope_documents_limited`'s own
    # "[القائمة]" placeholder (`packages/schemas/.../limitation-codes.
    # schema.json`'s literal `label_ar`) with real URLs instead of leaving
    # the bracket text unresolved in the rendered report.
    document_urls: tuple[str, ...] = tuple(
        str(r[0])
        for r in conn.execute(
            "SELECT DISTINCT url FROM evid.documents WHERE audit_id = %s AND url IS NOT NULL "
            "ORDER BY url",
            (audit_id,),
        ).fetchall()
    )
    policy_source_ar = {
        "user_url": "قدَّمه المستخدم",
        "user_text": "نص ألصقه المستخدم مباشرة",
        "auto_discovered": "عُثر عليه تلقائياً",
    }.get(str(policy_source), "—")

    header = ReportHeader(
        site_domain=str(etld1),
        site_url=str(site_url or f"https://{etld1}"),
        policy_url=str(policy_url) if policy_url else None,
        policy_source_ar=policy_source_ar,
        generated_at_ar=format_arabic_datetime(created_at),
        audit_id_short=audit_id.split("-")[0],
    )

    verdict_rows = conn.execute(
        "SELECT verdict_id, verdict, ceiling, claim_id, limitations FROM core.verdicts "
        "WHERE audit_id = %s ORDER BY created_at",
        (audit_id,),
    ).fetchall()

    verdict_counts: dict[str, int] = {}
    for _vid, verdict, _ceiling, _claim_id, _limitations in verdict_rows:
        verdict_counts[str(verdict)] = verdict_counts.get(str(verdict), 0) + 1

    outcome = compute_outcome_state(verdict_counts)
    verdict_table = tuple(
        VerdictCountRow(
            kind=kind,
            label_ar=(verdict_kind_label(kind) or {"label_ar": kind})["label_ar"],
            count=verdict_counts.get(kind, 0),
            meaning_ar=_verdict_meaning_ar(kind),
            highlighted=verdict_counts.get(kind, 0) > 0,
        )
        for kind in (
            "direct_contradiction", "potential_inconsistency", "missing_disclosure",
            "ambiguous_disclosure", "consistent", "insufficient_evidence",
        )
    )

    global_codes_seen: set[str] = set()
    all_codes_seen: dict[str, str] = {}  # code -> label_ar, for the appendix glossary

    findings: list[FindingCard] = []
    insufficient_by_text: dict[str, InsufficientRow] = {}

    def _quote_view(document_id: str | None, text_original: str, span_start: int | None, span_end: int | None) -> QuoteView:
        context = None
        if document_id is not None and span_start is not None and span_end is not None:
            doc_text_row = conn.execute(
                "SELECT text_original FROM evid.documents WHERE document_id = %s", (document_id,)
            ).fetchone()
            if doc_text_row is not None:
                context = extend_to_full_sentence(str(doc_text_row[0]), span_start, span_end)
        gloss = gloss_quote(text_original) if with_gloss else None
        return QuoteView(text_original=text_original, text_context=context, gloss_ar=gloss)

    for verdict_id, verdict, ceiling, claim_id, limitations in verdict_rows:
        verdict = str(verdict)
        label = (verdict_kind_label(verdict) or {"label_ar": verdict})["label_ar"]

        limitation_labels = labels_for_codes("limitation", list(limitations or ()))
        for c in limitation_labels:
            all_codes_seen[c["code"]] = c["label_ar"]
        finding_codes = tuple(
            LabeledCodeView(code=c["code"], label_ar=c["label_ar"])
            for c in limitation_labels
            if c["code"] not in GLOBAL_LIMITATION_CODES
        )
        for c in limitation_labels:
            if c["code"] in GLOBAL_LIMITATION_CODES:
                global_codes_seen.add(c["code"])

        claim_row = None
        if claim_id is not None:
            claim_row = conn.execute(
                "SELECT quote_text, document_id, span_start, span_end FROM core.claims "
                "WHERE claim_id = %s",
                (claim_id,),
            ).fetchone()

        evidence_rows = conn.execute(
            """
            SELECT e.event_id, ve.role, e.target_etld1,
                   ae.snapshot -> 'entity' ->> 'service_name',
                   ae.snapshot -> 'entity' ->> 'category'
            FROM core.verdict_evidence ve
            JOIN evid.events e ON e.event_id = ve.event_id
            LEFT JOIN core.event_analysis ea ON ea.event_id = e.event_id
            LEFT JOIN core.audit_entities ae ON ae.audit_entity_id = ea.audit_entity_id
            WHERE ve.verdict_id = %s ORDER BY e.event_id
            """,
            (verdict_id,),
        ).fetchall()

        if verdict == "insufficient_evidence":
            if claim_row is None:
                # A reverse-direction insufficient verdict with no claim at
                # all is not representable in the grouped table (which is
                # keyed on claim text) -- real but rare; skip rather than
                # invent a row. Not observed in any audit checked this phase.
                continue
            quote_text = str(claim_row[0])
            key = quote_text.strip().casefold()
            if key not in insufficient_by_text:
                topic = quote_text.strip().split()
                topic_ar = " ".join(topic[:8]) + ("…" if len(topic) > 8 else "")
                insufficient_by_text[key] = InsufficientRow(
                    topic_ar=topic_ar,
                    quote=_quote_view(str(claim_row[1]), quote_text, claim_row[2], claim_row[3]),
                    reason_ar=_INSUFFICIENT_UNVERIFIABLE_AR,
                )
            continue

        quote_view = (
            _quote_view(str(claim_row[1]), str(claim_row[0]), claim_row[2], claim_row[3])
            if claim_row is not None
            else None
        )

        if evidence_rows:
            # Part C item 1: name the observed party per finding —
            # "اتصل الموقع بـ <domain> (<organisation/category>)" + a real
            # event count — grouped by the event's own real destination
            # domain (`e.target_etld1`), not one flat flattened list. The
            # real pre-existing bug this fixes: the snapshot path read here
            # used to be `snapshot ->> 'name'`, a key that never actually
            # exists in the real snapshot JSON (`{"entity": {"service_
            # name": ...}}`, written by `enrich_entities`) — always NULL,
            # so every finding silently fell through to the generic
            # "رُصد N حدثاً تقنياً" sentence below instead.
            domain_counts: dict[str, int] = {}
            domain_org: dict[str, str | None] = {}
            for _event_id, _role, target_etld1, service_name, category in evidence_rows:
                domain = str(target_etld1) if target_etld1 else "نطاق غير معروف"
                domain_counts[domain] = domain_counts.get(domain, 0) + 1
                if domain not in domain_org:
                    category_label = entity_category_label(category) if category else None
                    org_label = service_name or (
                        category_label.get("label_ar") if category_label else None
                    )
                    domain_org[domain] = org_label

            clauses = []
            for domain in sorted(domain_counts):
                count = domain_counts[domain]
                org = domain_org.get(domain)
                suffix = f" ({org})" if org else ""
                clauses.append(f"اتصل الموقع بـ{domain}{suffix} ({count} حدثاً مرصوداً)")
            observed_ar = "، ".join(clauses) + "."
        else:
            observed_ar = "لم يُرصد سلوك مرتبط ضمن نطاق الفحص."

        meaning_ar = _verdict_meaning_ar(verdict)
        confidence_ar = {
            "direct": "ثقة عالية — اجتازت كل شروط البوابة الصارمة.",
            "potential": "ثقة متوسطة — بعض شروط الجزم لم تكتمل بعد.",
            "insufficient": "ثقة محدودة — أدلة الفحص وحدها غير كافية للجزم.",
        }.get(str(ceiling), f"سقف الحكم: {ceiling}.")

        findings.append(
            FindingCard(
                verdict_id=str(verdict_id),
                kind=verdict,
                label_ar=label,
                quote=quote_view,
                observed_ar=observed_ar,
                meaning_ar=meaning_ar,
                confidence_ar=confidence_ar,
                finding_limitations=finding_codes,
            )
        )

    order_index = {k: i for i, k in enumerate(_FINDING_ORDER)}
    findings.sort(key=lambda f: order_index.get(f.kind, len(_FINDING_ORDER)))
    findings = _dedupe_overlapping_findings(findings)

    # Part C item 5: `scope_documents_limited`'s catalogue label is a
    # TEMPLATE ("اقتصر الفحص على الوثائق: [القائمة]"), not a finished
    # sentence -- it must never reach the rendered report with its
    # "[القائمة]" bracket still literally unresolved. Filled in with the
    # real analysed-document URLs when there are any; dropped entirely
    # (both the limits box AND the appendix glossary) when there are none,
    # rather than rendered with an empty/placeholder list.
    def _resolved_global_label(code: str) -> str | None:
        label = (label_for("limitation", code) or {"label_ar": code})["label_ar"]
        if code == "scope_documents_limited":
            if not document_urls:
                return None
            return label.replace("[القائمة]", "، ".join(document_urls))
        return label

    resolved_global_codes = sorted(global_codes_seen)
    global_sentences_list: list[str] = []
    global_codes_list: list[LabeledCodeView] = []
    for code in resolved_global_codes:
        resolved = _resolved_global_label(code)
        if resolved is None:
            all_codes_seen.pop(code, None)
            continue
        # VERDICT-POWER-3 item 6: the main limits box is read by a lay
        # visitor; the closed-vocabulary technical term (I17) stays exactly
        # as `resolved` in the appendix (`global_codes_list`/`codes_glossary`
        # below) -- only the plain-language sentence shown in the MAIN box
        # is reworded for the handful of codes whose official label_ar still
        # carries internal jargon ("نافذة الصمت", "عقدة الفحص").
        global_sentences_list.append(_PLAIN_GLOBAL_LABEL_OVERRIDE.get(code, resolved))
        global_codes_list.append(LabeledCodeView(code=code, label_ar=resolved))
        all_codes_seen[code] = resolved
    global_limits = GlobalLimitsBox(
        sentences_ar=tuple(sorted(global_sentences_list)),
        codes=tuple(global_codes_list),
    )

    claims_total_row = conn.execute(
        "SELECT count(*) FROM core.claims WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    claims_analyzed = int(claims_total_row[0]) if claims_total_row else 0

    coverage_sentence_ar, coverage_buckets, n_observed = _build_coverage_buckets(
        conn, audit_id, claims_analyzed
    )

    # VERDICT-POWER-4 item 4: "فحص محدود" is a statement about SCAN
    # completeness (did extraction actually finish analysing the policy),
    # not about how many claims got a verdict -- those are different real
    # facts (a fully-analysed policy can still be mostly class C/D, which is
    # not a scan limitation). `< 0.9` mirrors the >=90%-analysed target;
    # unavailable segment data is treated conservatively as limited (never
    # claim completeness we cannot show).
    segments_completed, segments_total = _segments_completed_and_total(conn, audit_id)
    scan_is_limited = (
        segments_total is None
        or segments_completed is None
        or segments_total == 0
        or segments_completed < 0.9 * segments_total
    )
    outcome_text_ar = _OUTCOME_TEXT_AR[outcome]
    if outcome == "no_risks_observed" and claims_analyzed > 0:
        if scan_is_limited:
            outcome_text_ar = "فحص محدود: لم نتمكن من الحكم على معظم ادعاءات السياسة."
        elif coverage_buckets:
            # Factual composition, no weak/dramatic framing, real numbers
            # only, zero-count buckets already omitted by coverage_buckets.
            clauses = [f"{b.count} {b.label_ar}" for b in coverage_buckets]
            outcome_text_ar = (
                f"فُحص سلوك الموقع الفعلي مقابل {claims_analyzed} ادعاءً: " + "، و".join(clauses) + "."
            )

    summary = ReportSummary(
        outcome=outcome,
        outcome_text_ar=outcome_text_ar,
        guidance_ar=_OUTCOME_GUIDANCE_AR[outcome],
        claims_analyzed=claims_analyzed,
        verdict_counts=verdict_table,
        claims_breakdown_ar=None,
        coverage_sentence_ar=coverage_sentence_ar,
        coverage_buckets=coverage_buckets,
    )

    appendix = AppendixInfo(
        audit_id=audit_id,
        mode=str(mode),
        template_version=template_version,
        sha256_hex=sha256_hex,
        created_at_ar=format_arabic_datetime(created_at),
        codes_glossary=tuple(
            LabeledCodeView(code=c, label_ar=all_codes_seen[c]) for c in sorted(all_codes_seen)
        ),
        terms_glossary=_TERMS_GLOSSARY,
        methodology_ar=_METHODOLOGY_AR,
    )

    scope = _build_scope_info(conn, audit_id)
    what_we_observed = _build_what_we_observed(conn, audit_id, own_etld1=str(etld1))
    action_guidance = tuple(
        _ACTION_GUIDANCE_AR[kind] for kind in _FINDING_ORDER if verdict_counts.get(kind, 0) > 0
    )

    return ReportView(
        header=header,
        summary=summary,
        findings=tuple(findings),
        insufficient=tuple(
            sorted(insufficient_by_text.values(), key=lambda r: r.topic_ar)
        ),
        global_limits=global_limits,
        appendix=appendix,
        is_demo_sample=False,
        scope=scope,
        what_we_observed=what_we_observed,
        action_guidance=action_guidance,
    )


# VERDICT-POWER-2 item 1: verdict kinds that mean a real observation was
# actually compared against the claim (never just "no evidence at all").
_OBSERVED_VERDICT_KINDS = frozenset(
    {"consistent", "potential_inconsistency", "direct_contradiction",
     "missing_disclosure", "ambiguous_disclosure"}
)
# `core.verdicts.unmet_conditions` codes meaning "testable, but the specific
# consent state/run count/evidence level this scan actually produced wasn't
# enough" -- as opposed to "not testable at all" (class C/D).
_CONSENT_STATE_UNMET_CODES = frozenset(
    {"condition_not_satisfied", "single_run", "level_below_required"}
)


def _build_coverage_buckets(
    conn: psycopg.Connection, audit_id: str, claims_analyzed: int
) -> tuple[str | None, tuple[CoverageBucketRow, ...], int]:
    """One real sentence + a 4-row table, built entirely from this audit's
    own `core.claims`/`core.claim_predicates`/`core.verdicts` rows — the
    denominator is EVERY extracted claim (`claims_analyzed`), never just
    the class A/B subset the old `coverage.py`-based sentence used (that
    was the real bug: it said "من 4 ادعاءً" on a 25-claim audit because it
    only ever counted class A/B as "N"). Four mutually-exclusive buckets,
    checked in this order so every claim lands in exactly one:
      (c) class C/D — not observable from a browser at all (I13).
      (b) class A/B but no predicate assigned yet — a real tool gap
          (`assign_predicate` has no pattern for this claim shape today),
          not an evidence gap.
      (a) class A/B, predicate assigned, verdict is one of the five
          observation-based kinds — a real verdict, not "insufficient".
      (d) everything else: class A/B, predicate assigned, but the verdict
          came back `insufficient_evidence` because the specific consent
          state/run count/evidence level this scan produced wasn't enough
          (`condition_not_satisfied`/`single_run`/`level_below_required`)
          — testable in principle, just not proven in THIS scan.
    """
    if claims_analyzed == 0:
        return None, (), 0
    rows = conn.execute(
        """
        SELECT c.verifiability, cp.predicate_id IS NOT NULL, v.verdict
        FROM core.claims c
        LEFT JOIN core.claim_predicates cp ON cp.claim_id = c.claim_id
        LEFT JOIN core.verdicts v ON v.claim_id = c.claim_id
        WHERE c.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    n_observed = n_tool_gap = n_not_observable = n_consent_state_unmet = 0
    for verifiability, has_predicate, verdict in rows:
        if verifiability in ("C", "D"):
            n_not_observable += 1
        elif not has_predicate:
            n_tool_gap += 1
        elif verdict in _OBSERVED_VERDICT_KINDS:
            n_observed += 1
        else:
            n_consent_state_unmet += 1
    total = n_observed + n_tool_gap + n_not_observable + n_consent_state_unmet
    assert total == claims_analyzed, (
        f"coverage buckets {total} != claims_analyzed {claims_analyzed} for audit {audit_id}"
    )

    bucket_specs = (
        ("أنتجت حكماً مبنياً على رصد فعلي", n_observed),
        ("قابلة للاختبار من المتصفح، لكن لا اختبار آلي لها بعد (حد أداة حالي)", n_tool_gap),
        ("وعود أو أذونات لا يمكن رصدها من المتصفح أصلاً", n_not_observable),
        ("قابلة للاختبار، لكن حالة الموافقة/التكرار اللازمة لم تُختبَر في هذا الفحص", n_consent_state_unmet),
    )
    buckets = tuple(CoverageBucketRow(label_ar=label, count=n) for label, n in bucket_specs if n > 0)

    clauses = [f"{n} {label}" for label, n in bucket_specs if n > 0]
    sentence = f"من أصل {claims_analyzed} ادعاءً مستخرَجاً من السياسة: " + "، و".join(clauses) + "."
    return sentence, buckets, n_observed


def _dedupe_overlapping_findings(findings: list[FindingCard]) -> list[FindingCard]:
    """VERDICT-POWER-4 item 2: a real defect found live (Facebook audit) --
    two findings whose quote was the identical sentence (one extracted
    twice, from overlapping segment boundaries) rendered as two separate
    cards with identical text and explanation. Merges any finding whose
    normalized quote is CONTAINED IN another finding's normalized quote
    (same normalize() the rest of the pipeline already uses for matching,
    I2-safe: this never touches which text is STORED, only which rendered
    cards are shown) -- keeps the longer quote's card, folds the shorter
    one's `observed_ar` evidence sentence into it (never silently drops
    evidence), never merges two findings of different `kind` (a
    direct_contradiction must never be merged into/hidden by a
    potential_inconsistency just because the quotes overlap).
    """
    normalized: list[str | None] = [
        normalize(f.quote.text_original).normalized if f.quote is not None else None
        for f in findings
    ]
    dropped: set[int] = set()
    extra_observed: dict[int, list[str]] = {}
    for i, f_i in enumerate(findings):
        norm_i = normalized[i]
        if i in dropped or norm_i is None:
            continue
        for j, f_j in enumerate(findings):
            norm_j = normalized[j]
            if j <= i or j in dropped or norm_j is None or f_i.kind != f_j.kind:
                continue
            shorter, longer, shorter_norm, longer_norm = (
                (i, j, norm_i, norm_j) if len(norm_i) <= len(norm_j) else (j, i, norm_j, norm_i)
            )
            if shorter_norm in longer_norm:
                dropped.add(shorter)
                extra_observed.setdefault(longer, []).append(findings[shorter].observed_ar)

    merged: list[FindingCard] = []
    for i, f in enumerate(findings):
        if i in dropped:
            continue
        extra = extra_observed.get(i)
        if extra:
            combined_observed = f.observed_ar + " " + " ".join(
                o for o in extra if o not in f.observed_ar
            )
            f = FindingCard(
                verdict_id=f.verdict_id, kind=f.kind, label_ar=f.label_ar, quote=f.quote,
                observed_ar=combined_observed.strip(), meaning_ar=f.meaning_ar,
                confidence_ar=f.confidence_ar, finding_limitations=f.finding_limitations,
            )
        merged.append(f)
    return merged


def _build_scope_info(conn: psycopg.Connection, audit_id: str) -> ScopeInfo | None:
    """"ما الذي فُحص" — pages opened (distinct real sessions actually
    recorded), the fixed real visitor state this phase's pipeline always
    tests (before any consent action — I14/consent-automation is not
    built yet, disclosed honestly elsewhere, never claimed here), and the
    real wall-clock duration from `core.audits` timestamps when both ends
    are known. `None` entirely when there is not even one real session
    row yet (nothing real to report)."""
    row = conn.execute(
        "SELECT count(*), min(started_at), max(COALESCE(ended_at, started_at)) "
        "FROM evid.sessions WHERE audit_id = %s",
        (audit_id,),
    ).fetchone()
    if not row or not row[0]:
        return None
    pages_opened, min_started, max_finished = row
    duration_ar = None
    if min_started is not None and max_finished is not None and max_finished > min_started:
        total_seconds = int((max_finished - min_started).total_seconds())
        minutes, seconds = divmod(max(total_seconds, 0), 60)
        duration_ar = f"{minutes:02d}:{seconds:02d}"
    return ScopeInfo(
        pages_opened=int(pages_opened),
        visitor_state_ar="قبل أي إجراء على إشعار الموافقة",
        duration_ar=duration_ar,
        segments_analyzed_ar=_build_segments_analyzed_sentence(conn, audit_id),
    )


def _segments_completed_and_total(
    conn: psycopg.Connection, audit_id: str
) -> tuple[int | None, int | None]:
    row = conn.execute(
        "SELECT data FROM ops.audit_progress WHERE audit_id = %s AND kind = 'stage' "
        "AND data->>'stage' = 'extract_claims' ORDER BY id DESC LIMIT 1",
        (audit_id,),
    ).fetchone()
    if not row:
        return None, None
    error = row[0].get("error") if isinstance(row[0], dict) else None
    if not isinstance(error, dict):
        return None, None
    completed = error.get("segments_completed")
    total = error.get("segments_total")
    return (
        completed if isinstance(completed, int) else None,
        total if isinstance(total, int) else None,
    )


def _build_segments_analyzed_sentence(conn: psycopg.Connection, audit_id: str) -> str | None:
    """VERDICT-POWER-3 item 4: shown ONLY when the extraction run genuinely
    did not finish analysing every relevant segment before the time budget
    ran out (`segments_completed < segments_total`) -- real numbers from
    this audit's own `extract_claims` stage detail, never an estimate; `None`
    (no sentence at all) the moment the run WAS complete, rather than always
    printing a sentence that would otherwise say "100% analysed"."""
    row = conn.execute(
        "SELECT data FROM ops.audit_progress WHERE audit_id = %s AND kind = 'stage' "
        "AND data->>'stage' = 'extract_claims' ORDER BY id DESC LIMIT 1",
        (audit_id,),
    ).fetchone()
    if not row:
        return None
    error = row[0].get("error") if isinstance(row[0], dict) else None
    if not isinstance(error, dict):
        return None
    total = error.get("segments_total")
    completed = error.get("segments_completed")
    skipped_irrelevant = error.get("segments_skipped_irrelevant")
    if not isinstance(total, int) or not isinstance(completed, int) or total <= 0:
        return None
    if completed >= total:
        return None
    pct = round(100 * completed / total)
    sentence = (
        f"حُلِّل {completed} من {total} جزءًا ({pct}%) من السياسة؛ لم يتّسع وقت الفحص "
        "لبقيتها، فقد توجد ادعاءات لم تُفحص."
    )
    if isinstance(skipped_irrelevant, int) and skipped_irrelevant > 0:
        sentence += f" ({skipped_irrelevant} جزءاً من هذه الأجزاء لم يُحلَّل أصلاً لعدم وجود أي مفردات تخص الخصوصية فيه.)"
    return sentence


def _build_what_we_observed(
    conn: psycopg.Connection, audit_id: str, *, own_etld1: str
) -> WhatWeObservedSection | None:
    """"ما رصدناه عن الموقع" — a compact, claim-independent table of real
    external parties contacted (domain/organisation/category/party
    relation/connection count) plus real cookie and local-storage counts.
    Reuses the exact same registry lookup + same-organisation rule
    (`tibyan.domain.party_relation`, via the already-written `core.
    audit_entities`/`core.event_analysis` rows) report-builder item 1
    (Part B) already fixed -- never a second, independently-maintained
    first/third-party classification. `None` entirely when there is not
    one real event recorded yet."""
    own_entity_row = conn.execute(
        "SELECT registry_entity_id::text FROM core.audit_entities WHERE audit_id = %s AND etld1 = %s",
        (audit_id, own_etld1),
    ).fetchone()
    own_registry_entity_id = own_entity_row[0] if own_entity_row else None

    rows = conn.execute(
        """
        SELECT e.target_etld1, count(*), ae.registry_entity_id::text,
               ent.service_name, ent.category
        FROM evid.events e
        LEFT JOIN core.audit_entities ae ON ae.audit_id = e.audit_id AND ae.etld1 = e.target_etld1
        LEFT JOIN ref.entities ent ON ent.entity_id = ae.registry_entity_id
        WHERE e.audit_id = %s
        GROUP BY e.target_etld1, ae.registry_entity_id, ent.service_name, ent.category
        ORDER BY e.target_etld1
        """,
        (audit_id,),
    ).fetchall()
    if not rows:
        return None

    parties = tuple(
        ExternalPartyRow(
            domain=str(domain),
            organisation_ar=service_name
            or ((entity_category_label(category) or {}).get("label_ar") if category else None),
            is_first_party=classify_party_relation(
                own_etld1=own_etld1,
                target_etld1=str(domain),
                own_registry_entity_id=own_registry_entity_id,
                target_registry_entity_id=registry_entity_id,
            )
            == "first_party",
            connections=int(count),
        )
        for domain, count, registry_entity_id, service_name, category in rows
    )

    counts_row = conn.execute(
        "SELECT source_kind, count(*) FROM evid.value_observations WHERE audit_id = %s GROUP BY 1",
        (audit_id,),
    ).fetchall()
    counts_by_kind = {str(k): int(n) for k, n in counts_row}
    cookie_count = counts_by_kind.get("cookie_jar", 0)
    local_storage_count = counts_by_kind.get("local_storage", 0) + counts_by_kind.get(
        "session_storage", 0
    )

    return WhatWeObservedSection(
        parties=parties, cookie_count=cookie_count, local_storage_count=local_storage_count
    )


# FINAL-POLISH-2 item 3(iii): one neutral, non-legal-advice sentence per
# verdict kind -- information, never a recommendation/legal opinion (I12).
_ACTION_GUIDANCE_AR: dict[str, str] = {
    "direct_contradiction": "راجع الحالات المذكورة أعلاه ومصدرها قبل اتخاذ أي قرار.",
    "potential_inconsistency": "قد يفيد التواصل مع الموقع لتوضيح هذه النقاط.",
    "missing_disclosure": "يمكنك سؤال الموقع عن هذا السلوك إن أردت توضيحًا أكثر.",
    "ambiguous_disclosure": "قد تحتاج لقراءة هذا الجزء من السياسة بنفسك لفهم المقصود بدقة.",
    "consistent": "لا إجراء مطلوب بخصوص هذه الحالات.",
    "insufficient_evidence": "هذه النقاط تحتاج أدلة لا يستطيع فحص متصفح وحده توفيرها.",
}


__all__ = [
    "AppendixInfo",
    "FindingCard",
    "GLOBAL_LIMITATION_CODES",
    "GlobalLimitsBox",
    "InsufficientRow",
    "LabeledCodeView",
    "QuoteView",
    "ReportHeader",
    "ReportSummary",
    "ReportView",
    "VerdictCountRow",
    "build_report_view",
    "compute_outcome_state",
    "extend_to_full_sentence",
    "format_arabic_datetime",
]

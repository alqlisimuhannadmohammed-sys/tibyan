"""The audit bundle ZIP export (EVD-05/06, R2-SCOPE.md#B14) —
`GET /audits/{id}/bundle` in `routes_audits.py` is a thin wrapper around
`build_bundle_zip` below.

**This is a read-only export, never a new mutation path (I7/I9's own
discipline, explicit in this phase's task brief):** every byte in the
ZIP is read straight out of rows a real worker stage already committed
(`core.claims`, `core.verdicts`, `core.coverage`, `core.graph_nodes`/
`core.graph_edges`, `core.manifests`) — this module issues zero `INSERT`/
`UPDATE`/`DELETE` statements, matches every one of those tables' own
`ops.forbid_mutation` append-only discipline by simply never touching it.

**I7 (no raw secret/cookie/token value, ever):** nothing in `core.claims`/
`core.verdicts`/`core.coverage`/`core.graph_nodes`/`core.manifests` carries
a raw identifier value in the first place (`evid.events`/`evid.identifier_
findings` are where fingerprint+length+entropy redaction already happened,
B7; this bundle never reads those raw tables, only the already-derived
`core.*` rows and the graph's `event`/`session` NODE IDENTIFIERS, which are
opaque database-internal integers/UUIDs, never a cookie/token value
itself). `apps/api/tests/test_bundle_export.py::test_bundle_contains_no_raw_secret_value`
greps the actual unzipped bytes against a realistic synthetic secret run
through the real redaction pipeline to prove this, not just by inspection.

**I12 (no illegal/void/fine language) / I6 (no score/rating/grade/risk):**
`README_TEXT` below is the one piece of free-form prose this bundle adds
(everything else is already-validated JSON) — scanned by the same literal
text-scan test pattern `apps/web`'s `bannedPhrases.test.tsx` already uses,
ported to this file in `test_bundle_export.py`.
"""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import psycopg

from tibyan.public_api.errors import NotFoundError
from tibyan.public_api.graph import fetch_graph
from tibyan.public_api.labels import labels_for_codes, verdict_kind_label

README_TEXT = """حزمة تدقيق تبيان (Tibyan Audit Bundle)
======================================

هذه حزمة تصدير للقراءة فقط لمراجعة واحدة سبق إنجازها بالكامل عبر خط أنابيب
تبيان الحقيقي. كل ملف هنا نسخة مباشرة من صفوف قاعدة بيانات مرصودة فعلياً
(append-only) — لا توليد جديد ولا تعديل وقت التصدير.

محتويات الحزمة:
- manifest.json   — مانيفست إعادة التشغيل الحقيقي لهذه المراجعة (I10):
                     إصدارات القواعد/التصنيف، تجزئة ختم الأدلة، ملف الفحص.
- claims.json      — الادعاءات المستخرجة من وثيقة السياسة (اقتباس حرفي
                     موثَّق الموضع)، كما استخرجها خط الأنابيب فعلياً.
- verdicts.json    — الأحكام الستة الممكنة فقط (تناقض مباشر / عدم اتساق
                     محتمل / إفصاح غائب / إفصاح غامض / متسق مع الأدلة
                     المرصودة / أدلة غير كافية) — لا درجة ولا تصنيف رقمي.
- coverage.json    — تغطية الأدلة كنسب (num/den)، لا كنسبة مئوية ولا لون.
- graph.json       — سجل الأدلة المترابط: عُقد (ادعاء/حدث/جهة/حكم/حدود
                     الاستنتاج/...) وحواف تربطها بعلاقات مسمّاة صراحة.
- README.txt       — هذا الملف.

ملاحظات مهمة:
- هذه الحزمة لا تمثّل رأياً قانونياً ولا فتوى — فقط اتساق ما أعلنته السياسة
  مع ما رُصد تقنياً، بالأدلة المتاحة، على مستوى كل ادعاء وحسب حالة الموافقة.
- حيثما تعذّر إثبات شيء بالأدلة المتاحة، يُسجَّل ذلك صراحة كـ"أدلة غير
  كافية" أو كحدّ من حدود الاستنتاج، لا كتخمين.
- كل القيم المعرِّفة (كوكيز/توكنات) التي قد تظهر أصلاً في الأدلة المرصودة
  محذوفة ومُستبدَلة ببصمة وطول فقط منذ لحظة الرصد — هذه الحزمة لا تضيف ولا
  تزيل من ذلك الالتزام.
"""


def _fetch_claims(conn: psycopg.Connection, audit_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT claim_id, document_id, seq, quote_text, span_start, span_end,
               verifiability, condition_type, language, claim_type, polarity, modality,
               actions, data_categories
        FROM core.claims WHERE audit_id = %s ORDER BY document_id, seq
        """,
        (audit_id,),
    ).fetchall()
    return [
        {
            "claim_id": str(claim_id),
            "seq": seq,
            "quote": {
                "text_original": quote_text,
                "document_id": str(document_id),
                "span": [span_start, span_end],
            },
            "verifiability": verifiability,
            "condition": condition_type,
            "language": language,
            "claim_type": claim_type,
            "polarity": polarity,
            "modality": modality,
            "actions": list(actions),
            "data_categories": list(data_categories),
        }
        for (
            claim_id, document_id, seq, quote_text, span_start, span_end,
            verifiability, condition_type, language, claim_type, polarity, modality,
            actions, data_categories,
        ) in rows
    ]


def _fetch_verdicts(conn: psycopg.Connection, audit_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT verdict_id, verdict, ceiling, direction, claim_id,
               unmet_conditions, limitations, created_at
        FROM core.verdicts WHERE audit_id = %s ORDER BY created_at, verdict_id
        """,
        (audit_id,),
    ).fetchall()
    out = []
    for (
        verdict_id, verdict, ceiling, direction, claim_id,
        unmet_conditions, limitations, created_at,
    ) in rows:
        label = verdict_kind_label(str(verdict)) or {"label_ar": verdict, "label_en": verdict}
        out.append(
            {
                "verdict_id": str(verdict_id),
                "verdict": str(verdict),
                "label_ar": label["label_ar"],
                "label_en": label["label_en"],
                "ceiling": str(ceiling),
                "direction": direction,
                "claim_id": str(claim_id) if claim_id else None,
                "unmet_conditions": labels_for_codes("unmet_condition", list(unmet_conditions)),
                "limitations": labels_for_codes("limitation", list(limitations)),
                "created_at": created_at.isoformat(),
            }
        )
    return out


def _fetch_coverage(conn: psycopg.Connection, audit_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT metric, scope, verif_class, num, den, detail
        FROM core.coverage WHERE audit_id = %s
        ORDER BY metric, scope, COALESCE(verif_class, '-')
        """,
        (audit_id,),
    ).fetchall()
    return [
        {
            "metric": metric, "scope": scope, "verif_class": verif_class,
            "num": num, "den": den, "detail": detail,
        }
        for metric, scope, verif_class, num, den, detail in rows
    ]


def _fetch_manifest(conn: psycopg.Connection, audit_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT manifest FROM core.manifests WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError()
    manifest: dict[str, Any] = row[0]
    return manifest


def build_bundle_zip(conn: psycopg.Connection, audit_id: str) -> bytes:
    """Assembles the real ZIP bytes. Raises `NotFoundError` (404, via the
    manifest read — `finalize` is the DAG's terminal stage, so "no
    manifest yet" is the single honest gate for "this audit has not
    finished its real pipeline run yet", exactly like `get_report`'s own
    `core.reports` gate) rather than silently exporting a partial bundle
    for an audit still `queued`/`running`.
    """
    manifest = _fetch_manifest(conn, audit_id)
    claims = _fetch_claims(conn, audit_id)
    verdicts = _fetch_verdicts(conn, audit_id)
    coverage = _fetch_coverage(conn, audit_id)
    graph = fetch_graph(conn, audit_id).model_dump(mode="json")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)
        )
        zf.writestr(
            "claims.json",
            json.dumps(
                {"audit_id": audit_id, "claims": claims},
                ensure_ascii=False, indent=2, sort_keys=True,
            ),
        )
        zf.writestr(
            "verdicts.json",
            json.dumps(
                {"audit_id": audit_id, "verdicts": verdicts},
                ensure_ascii=False, indent=2, sort_keys=True,
            ),
        )
        zf.writestr(
            "coverage.json",
            json.dumps(
                {"audit_id": audit_id, "rows": coverage},
                ensure_ascii=False, indent=2, sort_keys=True,
            ),
        )
        zf.writestr("graph.json", json.dumps(graph, ensure_ascii=False, indent=2, sort_keys=True))
        zf.writestr("README.txt", README_TEXT)
    return buf.getvalue()


__all__ = ["README_TEXT", "build_bundle_zip"]

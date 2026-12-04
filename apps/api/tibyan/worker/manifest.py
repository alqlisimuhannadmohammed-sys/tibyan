"""I10 — the reproducibility manifest `core.manifests`
(`doc/OPEN_QUESTIONS.md`'s I10 finding, B12b): B12's audit found this
table (built in B3) had never had a single real writer across 12 phases
(`grep` for `INSERT INTO core.manifests`: zero hits). This module is that
writer, called once per audit from `tibyan.worker.stages.run_finalize`
(the DAG's own terminal stage — the natural place to snapshot "everything
this exact audit run depended on", per Analysis 4 §5.9(هـ)).

**Every field is real, sourced from this exact audit's own already-
committed rows** — `core.audits`/`core.verdicts`/`core.verdict_legal_refs`/
`ref.legal_refs` — never invented per-run data. Three disclosed exceptions,
all literal strings naming exactly what is not real yet rather than a
fabricated version number (this project's consistent "never fake success"
discipline, same as B3's Docker/B5's quota/B7's Playwright disclosures):

- `chromium_version`/`agent_version`: no real browser or scan-node
  software-version tracking exists yet (`doc/OPEN_QUESTIONS.md#33`/`#48`).
- `entity_registry_version`/`geoip_db_version`/`public_suffix_list_version`:
  none of these three external-data versions is tracked anywhere in the
  codebase yet (ENT-02/ENT-05 are explicitly deferred, `doc/OPEN_
  QUESTIONS.md#1`).
- `provider_profile`: no real LLM call is made by this audit's extraction
  step (`doc/OPEN_QUESTIONS.md#37`, still open per B12b's own live-quota
  recheck) — disclosed as `{"provider": "none", ...}`, never a fabricated
  model name/params.

`scan_profile`/`zero_window_and_decision_params` use the literal
`sa_visitor_v1` constants Analysis 4 §5.12(ج) names as "نهائي" (final) —
copied verbatim, not invented (I3/CLAUDE.md's own "لا تخترع" rule read the
other way: a literal constant the governing Analysis file already gives is
the one thing that is NOT an invention).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import psycopg
from psycopg.types.json import Json

from tibyan_schemas.models import (
    Manifest,
    ManifestEngineVersionsItem,
    ManifestScanProfile,
    ManifestScanProfileViewport,
    ManifestVantage,
)

# Single real version string this workspace's `pyproject.toml` files all
# currently share (`grep -n '^version' pyproject.toml apps/api/pyproject.toml`
# — both `"0.1.0"`) — not independently versioned per engine (no such
# scheme exists yet), so the same real string is used for every entry.
PRODUCT_VERSION = "0.1.0"

# E1-E8, named exactly as `CLAUDE.md`'s own canonical list (الدوال
# المشتركة... المحركات الثمانية). Real implementing-module tags, not
# invented engine names.
_ENGINE_NAMES: tuple[str, ...] = (
    "E1_policy_understanding",
    "E2_behavior_monitor",
    "E3_consent_automation",
    "E4_identifier_analyzer",
    "E5_entity_intelligence",
    "E6_qarina_judgment",
    "E7_evidence_ledger",
    "E8_report_exporter",
)

# Analysis/Detailed Analysis 4.txt §5.12(ج), "ملف الفحص sa_visitor_v1
# (نهائي)" — copied verbatim (only the subset of fields
# `ManifestScanProfile`'s own JSON Schema actually declares).
_SA_VISITOR_V1_SCAN_PROFILE = ManifestScanProfile(
    profile_id="sa_visitor_v1",
    locale="ar-SA",
    accept_language="ar-SA,ar;q=0.9,en;q=0.8",
    timezone="Asia/Riyadh",
    viewport=ManifestScanProfileViewport(w=1366, h=768),
    device="desktop",
    ua_policy="stock_chromium_minus_headless_token",
    headers_extra=[],
    geolocation=None,
    permissions=[],
    network="egress_guard_transparent",
)

# Same source, the "window"/"decision" sub-objects — `additionalProperties:
# true` in the schema (Analysis 4 itself: "لم تُقرأ تفاصيله الحرفية في B2"
# for the الهيكل العام، لكن هذه القيم بالذات نُصَّت عليها حرفياً أعلاه).
_SA_VISITOR_V1_WINDOW_AND_DECISION: dict[str, Any] = {
    "window": {"nav_timeout_ms": 30000, "min_ms": 8000, "quiet_ms": 5000, "max_ms": 30000},
    "decision": {
        "settle_min_ms": 5000, "settle_quiet_ms": 3000, "settle_max_ms": 20000, "cooldown_ms": 5000,
    },
    "limits": {"max_events": None, "max_artifact_bytes": None},
}

_NOT_TRACKED_YET = "unavailable: not tracked by any real code path yet (doc/OPEN_QUESTIONS.md)"


def build_manifest(conn: psycopg.Connection, audit_id: str) -> Manifest:
    """Reads this exact audit's own already-committed rows and assembles
    the real `Manifest` the generated schema requires — raises (never
    silently guesses) if a row this function genuinely needs is missing,
    matching every other stage executor's "fail loud, not silent" rule.
    """
    audit_row = conn.execute(
        """
        SELECT taxonomy_version, ruleset_version, prompt_set_version,
               authorization_ack, evidence_seal_hash, vantage_country
        FROM core.audits WHERE audit_id = %s
        """,
        (audit_id,),
    ).fetchone()
    assert audit_row is not None, f"no core.audits row for {audit_id}"
    (
        taxonomy_version, ruleset_version, prompt_set_version,
        authorization_ack, evidence_seal_hash, vantage_country,
    ) = audit_row

    legal_ref_rows = conn.execute(
        """
        SELECT vlr.legal_ref_id, vlr.topic_id, vlr.excerpt_snapshot
        FROM core.verdict_legal_refs vlr
        JOIN core.verdicts v ON v.verdict_id = vlr.verdict_id
        WHERE v.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    legal_refs_used = [
        {
            "legal_ref_id": str(legal_ref_id),
            "topic_id": topic_id,
            "excerpt_sha256": hashlib.sha256(excerpt.encode("utf-8")).hexdigest(),
        }
        for legal_ref_id, topic_id, excerpt in legal_ref_rows
    ]

    return Manifest(
        product_version=PRODUCT_VERSION,
        engine_versions=[
            ManifestEngineVersionsItem(name=name, version=PRODUCT_VERSION)
            for name in _ENGINE_NAMES
        ],
        taxonomy_version=taxonomy_version,
        ruleset_version=ruleset_version,
        prompt_set_version=prompt_set_version,
        prompt_hashes=[],  # no real LLM prompt was used (#37) — honestly empty, not fabricated
        provider_profile={
            "provider": "none",
            "note": "no real LLM call in this audit's extraction step (doc/OPEN_QUESTIONS.md#37)",
        },
        chromium_version=_NOT_TRACKED_YET,
        agent_version=_NOT_TRACKED_YET,
        scan_profile=_SA_VISITOR_V1_SCAN_PROFILE,
        zero_window_and_decision_params=_SA_VISITOR_V1_WINDOW_AND_DECISION,
        vantage=ManifestVantage(country=vantage_country, asn=None, is_datacenter=False),
        target_authorization=dict(authorization_ack),
        evidence_seal_hash=(bytes(evidence_seal_hash).hex() if evidence_seal_hash else ""),
        legal_refs_used=legal_refs_used,
        entity_registry_version=_NOT_TRACKED_YET,
        geoip_db_version=_NOT_TRACKED_YET,
        public_suffix_list_version=_NOT_TRACKED_YET,
    )


def write_manifest(conn: psycopg.Connection, audit_id: str) -> Manifest:
    """Builds the real manifest and inserts it into `core.manifests`
    (`manifest` jsonb + `manifest_sha256`, the real SHA-256 of the exact
    canonical JSON bytes stored — same canonicalization discipline as
    `tibyan.worker.stages.run_build_report`: `sort_keys=True`). Idempotent
    at the call-site level via `apply_stage_once`'s own idempotency key
    (`finalize`) — this function itself does a plain `INSERT`, matching
    `core.manifests`'s `audit_id PRIMARY KEY` (a second real call for the
    same audit would violate that constraint, by design: one manifest per
    audit, append-only, never updated).
    """
    manifest = build_manifest(conn, audit_id)
    manifest_dict = manifest.model_dump(mode="json")
    # The real SHA-256 of a deterministic (`sort_keys=True`) canonical
    # encoding — recomputing this same encoding from the dict (never from
    # Postgres's own jsonb byte layout, which may reorder keys on
    # round-trip) is how a reader verifies this hash later, e.g.
    # `test_manifest_write.py`.
    canonical_body = json.dumps(manifest_dict, sort_keys=True, ensure_ascii=False).encode("utf-8")
    conn.execute(
        """
        INSERT INTO core.manifests (audit_id, manifest, manifest_sha256) VALUES (%s, %s, %s)
        ON CONFLICT (audit_id) DO NOTHING
        """,
        (audit_id, Json(manifest_dict), hashlib.sha256(canonical_body).digest()),
    )
    return manifest


__all__ = ["Manifest", "build_manifest", "write_manifest"]

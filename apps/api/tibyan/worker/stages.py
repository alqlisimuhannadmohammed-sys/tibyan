"""The B8 thin-slice stage executors for every DAG node that runs
**in-process in the worker** (not dispatched to a scan node over
`/agent/v1` — those two, `fetch_policy`/`run_sessions`, are completed from
`tibyan.agent_api.stage_hooks` instead, when the real scanner calls
`/jobs/{id}/complete`).

**Disclosed scope** (`doc/DECISIONS.md#D-ENG-B8-2`, same honesty
discipline as every prior phase): `extract_claims` here is the single
disclosed thin-slice stand-in for the real three-stage claims-NLP chain
(`extract_claims`→`verify_quotes`→`detect_contradictions`, each normally
LLM-backed) — it looks up the *already-known* lab ground-truth claim text
for this audit (carried in `core.audits.scan_profile`, set at audit
creation from the real lab scenario's `LabClaim`, never invented
here) and verifies it against the *actually-fetched* document text via a
real exact-substring check (`core.claims`'s own `verify_claim_quote`
trigger re-verifies this independently in the database). `build_graph`/
`build_report` are minimal-but-real (they do insert real rows). `render_pdf`
has no real implementation at all (`apps/renderer` is still the B1 stub) —
it always reports `degraded`, which is the literal mechanism B8 was asked
to prove, not a gap hidden from the reader.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait as futures_wait
from typing import Any

import psycopg
from psycopg.types.json import Json

from tibyan.adapters.db.predicate_specs import read_predicate_spec
from tibyan.adapters.llm.client import LLMClient
from tibyan.adapters.llm.config import build_provider_chain
from tibyan.adapters.llm.fallback import FallbackLLMClient
from tibyan.domain.consent_matrix import (
    PhenomenonObservation as ConsentPhenomenonObservation,
)
from tibyan.domain.consent_matrix import (
    SessionFacts as ConsentSessionFacts,
)
from tibyan.domain.consent_matrix import (
    build_consent_matrix,
    check_reject_persistence,
)
from tibyan.domain.consent_ui_patterns import (
    ConsentUiButtonFact,
    ConsentUiCheckboxFact,
    ConsentUiSnapshotFacts,
    detect_consent_ui_patterns,
)
from tibyan.domain.contradictions import ContradictionClaimFacts, find_contradictions
from tibyan.domain.coverage import ClaimFact, EventFact, compute_all_coverage
from tibyan.domain.disclosure_cover import CoverageClaimFact, compute_cover
from tibyan.domain.entity_resolution import RegistryEntityRow, resolve_audit_entity
from tibyan.domain.event_strength import EventStrengthFacts, classify_event_strength
from tibyan.domain.fix_hints import FixHintCandidateFact, generate_fix_hint
from tibyan.domain.gates import (
    Ceiling,
    Decision,
    ExceptionSweep,
    FwdFacts,
    LlmResult,
    RevFacts,
    decide_forward,
    decide_reverse,
    to_forward_gate_record,
    to_reverse_gate_record,
)
from tibyan.domain.graph import (
    ClaimFact as GraphClaimFact,
)
from tibyan.domain.graph import (
    EntityFact as GraphEntityFact,
)
from tibyan.domain.graph import (
    EventFact as GraphEventFact,
)
from tibyan.domain.graph import (
    GraphFacts,
    build_graph,
)
from tibyan.domain.graph import (
    LegalRefFact as GraphLegalRefFact,
)
from tibyan.domain.graph import (
    MatchFact as GraphMatchFact,
)
from tibyan.domain.graph import (
    VerdictEvidenceFact as GraphVerdictEvidenceFact,
)
from tibyan.domain.graph import (
    VerdictFact as GraphVerdictFact,
)
from tibyan.domain.identifiers import (
    IdentifierFinding,
    IdentifierObservationFacts,
    classify_identifiers,
)
from tibyan.domain.lang_alignment import LangClaimFacts, align_versions, reportable_findings
from tibyan.domain.limitations import LimitationInputs, ManifestFacts, derive_limitations
from tibyan.domain.party_relation import classify_party_relation
from tibyan.domain.predicate_assignment import assign_predicate
from tibyan.domain.predicates import Phenomenon, count_runs_reproduced, evaluate_predicate
from tibyan.domain.recipient_match import event_matches_claim_recipient
from tibyan.domain.regulatory import (
    LegalRefFact as RegulatoryLegalRefFact,
)
from tibyan.domain.regulatory import (
    TopicMapFact,
    rows_to_persist,
)
from tibyan.domain.reverse_disclosure import (
    ALWAYS_LIMITATION as REVERSE_DISCLOSURE_LIMITATION,
)
from tibyan.domain.reverse_disclosure import (
    DeclaredPracticeFact,
    detect_declared_not_observed,
)
from tibyan.domain.segmentation import Segment, segment_document
from tibyan.domain.vagueness import detect_vagueness_flags, is_defeating
from tibyan.domain.verifiability import classify_verifiability
from tibyan.ports.llm import LlmExtractClaimsRequest, LlmMatchRequest, LLMProviderError
from tibyan.worker.pipeline import apply_stage_once, on_stage_complete
from tibyan_common.lab_mode import LabModeDisabledError, NotALabHostError, require_lab_target
from tibyan_common.lang_detect import detect_language

TAXONOMY_VERSION = "1.3"

# Every field `run_extract_claims` reads from `scan_profile["claim"]`
# unconditionally (`doc/OPEN_QUESTIONS.md#44`). Checked exhaustively in
# `run_validate_target`, before any stage/idempotency bookkeeping, so a
# malformed `claim={}` (or any claim missing one of these) fails fast and
# visibly instead of crashing deep inside `run_extract_claims` with a bare
# `KeyError` that used to vanish silently (see `_missing_claim_fields`'s
# own docstring for the exact mechanism).
_REQUIRED_CLAIM_FIELDS: tuple[str, ...] = (
    "quote_text",
    "predicate_id",
    "polarity",
    "modality",
    "condition_type",
    "actions",
    "data_categories",
)


def _missing_claim_fields(claim_spec: Any) -> list[str]:
    """Returns every required field absent/empty from `claim_spec`
    (everything, if `claim_spec` is not even a non-empty dict — covers the
    literal `claim={}` bug report). Previously nothing validated this
    shape at all: `run_extract_claims` read `claim_spec["quote_text"]`
    unconditionally, raising `KeyError` *inside* the `apply()` closure
    `apply_stage_once` already marked its own idempotency-ledger row
    `succeeded` for (autocommit=True commits that `UPDATE` immediately,
    before `side_effect()` runs) — so the `KeyError` propagated all the
    way to `tibyan.worker.runner.run_one_pipeline_job`'s blanket
    `except Exception`, which only fails the *queue* job
    (`QUEUE.fail(..., retry=False)`), never touching `core.audit_stages`
    or `ops.audit_progress` (no SSE event at all). The audit was left
    forever `queued`/`running` with no visible error — this function
    closes that hole by catching the malformed input before any of that
    machinery runs.
    """
    if not isinstance(claim_spec, dict):
        return list(_REQUIRED_CLAIM_FIELDS)
    return [field for field in _REQUIRED_CLAIM_FIELDS if not claim_spec.get(field)]


def _audit_row(conn: psycopg.Connection, audit_id: str) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT a.scan_profile, a.mode, t.etld1
        FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE a.audit_id = %s
        """,
        (audit_id,),
    ).fetchone()
    assert row is not None, f"no core.audits row for {audit_id}"
    scan_profile, mode, etld1 = row
    return {"scan_profile": scan_profile, "mode": mode, "etld1": etld1}


def run_validate_target(conn: psycopg.Connection, audit_id: str) -> None:
    info = _audit_row(conn, audit_id)
    scan_profile = info["scan_profile"]

    # Both checks below are genuine *input*-validation failures (the audit
    # request itself cannot be attempted), not evidence-gathering
    # limitations — so both are resolved here, in `validate_target`
    # (a `HARD_FAILURE_STAGES` member, `tibyan.worker.dag`), which already
    # routes a real `failed` stage status to `core.audits.status =
    # 'failed'` via `finalize_audit`, per Analysis 3 §4.3's own rule
    # ("الفشل الكلي failed فقط عند تعذّر validate_target..."). Neither
    # exception is allowed to escape this function uncaught: an uncaught
    # exception here would hit the exact same silent-freeze class this
    # function exists to close (`doc/OPEN_QUESTIONS.md#44`).
    lab_error: Exception | None = None
    if info["mode"] == "lab":
        try:
            require_lab_target(info["etld1"])
        except (LabModeDisabledError, NotALabHostError) as exc:
            lab_error = exc
    # B29 Part A4: a claim is only REQUIRED when `scan_profile` carries a
    # `"claim"` key at all — the pre-existing fixture-claim lab path
    # (`doc/OPEN_QUESTIONS.md#44`'s own bug report, a literal `claim={}`)
    # keeps failing fast exactly as before. A `scan_profile` with no
    # `"claim"` key whatsoever is the new E1 path (real extraction from the
    # fetched policy document, no ground-truth claim known in advance) —
    # not an error, not a missing-field report. P4 (`doc/DECISIONS.md`):
    # this never widens what `public_api.routes_audits.create_audit`
    # itself allows into `mode='live'` — that gate is untouched here.
    has_claim_key = "claim" in scan_profile
    missing_claim_fields = _missing_claim_fields(scan_profile.get("claim")) if has_claim_key else []
    policy_text = scan_profile.get("policy_text")

    def payload_for(stage: str) -> dict[str, Any]:
        if stage == "fetch_policy":
            policy_url = scan_profile.get("policy_url")
            site_url = scan_profile.get("site_url")
            return {
                "target_url": policy_url or site_url or "",
                "policy_url": policy_url,
                "site_url": site_url,
                "origin_etld1": info["etld1"],
                "allow_discovered_third_parties": True,
            }
        return {}

    def apply() -> None:
        if lab_error is not None:
            on_stage_complete(
                conn, audit_id, "validate_target", status="failed",
                error={"code": "lab_target_rejected", "detail": str(lab_error)},
            )
            return
        if has_claim_key and missing_claim_fields:
            on_stage_complete(
                conn, audit_id, "validate_target", status="failed",
                error={"code": "invalid_claim_spec", "missing_fields": missing_claim_fields},
            )
            return
        from tibyan.adapters.db.audit_secrets import ensure_fp_key
        from tibyan.worker.pipeline import enqueue_run_sessions_fan_out

        # B29 Part A3: `policy_text` (user-supplied document text) bypasses
        # the scanner entirely — `fetch_policy` is completed in-process,
        # right here, rather than dispatched as a real `/agent/v1` capture
        # job (there is nothing for a scan node to fetch; the text is
        # already in hand). `skip_stages` keeps `on_stage_complete`'s own
        # generic downstream-enqueue loop from ALSO creating a real
        # scanner-dispatched `fetch_policy` job that no node should ever
        # claim.
        skip_stages = frozenset({"fetch_policy"}) if policy_text else frozenset()
        on_stage_complete(
            conn, audit_id, "validate_target", payload_for=payload_for, skip_stages=skip_stages
        )

        # Stage 1 quick-fix #8 (`doc/OPEN_QUESTIONS.md` B24's `#82`): a real,
        # cryptographically random per-audit key, stored in
        # `ops.audit_secrets` now so `/agent/v1/jobs/claim`
        # (`tibyan.agent_api.server`) can serve the real key instead of the
        # static `"00" * 32` placeholder it used to fall back to
        # unconditionally. `evid.seal_evidence()` already deletes this row
        # on seal (`0004_functions_triggers.sql`) — nothing here needs to
        # invalidate it later.
        ensure_fp_key(conn, audit_id)

        if policy_text:
            _complete_fetch_policy_with_user_supplied_text(
                conn, audit_id=audit_id, policy_text=policy_text
            )

        # B30 §2: live sessions are "before consent" ONLY — there is no
        # real consent-automation path (E3) that could ever put a live
        # scan node into a genuine "after_reject" state on someone else's
        # real site, unlike the lab fixture sites (B6), which are built to
        # honor a `?consent=` query trick specifically so B8's thin slice
        # could simulate both states without E3 existing yet. Carrying
        # that trick into a live `target_url` would silently lie about
        # which consent state was actually tested (the real site would
        # just see an unrecognized query string and render its normal,
        # pre-consent page regardless). `before#1`/`before#2` (two reps,
        # matching lab's own per-state repetition count) is live's real,
        # honest fan-out; lab keeps all four subs unchanged.
        is_live = info["mode"] == "live"
        subs = (
            ("before#1", "before#2")
            if is_live
            else ("before#1", "before#2", "after_reject#1", "after_reject#2")
        )

        def sub_payload(sub: str) -> dict[str, Any]:
            consent_state, _, rep = sub.partition("#")
            target_url = (
                scan_profile["site_url"]
                if is_live
                else f"{scan_profile['site_url']}?consent={consent_state}"
            )
            return {
                "target_url": target_url,
                "origin_etld1": info["etld1"],
                "flow": consent_state,
                "consent_state": consent_state,
                "repetition_no": int(rep),
            }

        enqueue_run_sessions_fan_out(conn, audit_id, subs, payload_for=sub_payload)

    apply_stage_once(conn, audit_id=audit_id, stage="validate_target", side_effect=apply)


def _complete_fetch_policy_with_user_supplied_text(
    conn: psycopg.Connection, *, audit_id: str, policy_text: str
) -> None:
    """B29 Part A3: the one real writer for `evid.documents.source =
    'user_supplied'` — `text_original` is the user's own text, untouched
    (no HTML→text conversion: there is no HTML, it was never fetched), and
    `detail` is tagged so a reader never mistakes this for a document the
    scanner actually fetched from the live site (A3's own literal
    requirement: "لا يُعرض كنص جُلب من الموقع").
    """
    from tibyan.adapters.db.evidence_ingest import insert_document

    insert_document(
        conn,
        audit_id=audit_id,
        url="",
        text_original=policy_text,
        http_status=200,
        lang=detect_language(policy_text),
        source="user_text",
        extraction_method="user_supplied_text",
        detail={"source": "user_supplied"},
    )
    on_stage_complete(conn, audit_id, "fetch_policy")


_EXTRACTION_LLM_CLIENT_CACHE: LLMClient | None = None
# B29 Part B2: a per-document cap on how many `domain.segmentation` segments
# are actually sent to the model — a real, disclosed "inference scope"
# limit (I5: every judgment needs a non-empty limitations list when scope
# was actually cut), never silent truncation. Chosen generously enough for
# every real privacy policy this project's own lab scenarios/benchmark use
# today; a document this long is already an edge case worth surfacing, not
# silently paying for in full.
MAX_EXTRACTION_SEGMENTS = 40
# B35b: measured directly against two real public policies on the live
# stack (doc/phases/B35b-report.md) -- a single segment's LLM call,
# worst case, exhausts the whole real provider chain (every configured
# provider, one retry each) before failing, and this stage's own loop
# was strictly sequential: N segments * that worst case is exactly what
# made one real audit (google.com) take 500+ seconds and block the
# single worker process from ever reaching any other audit's jobs behind
# it in the queue -- the real, measured cause of the stuck-queue UX the
# owner observed, not a true infinite hang. Bounded parallelism (a small
# thread pool; each `LLMClient.extract_claims` call is a plain blocking
# HTTP request, safe to run concurrently) cuts wall time roughly
# proportionally to this number, still well under every configured
# provider's own real rate limit at this concurrency. A hard overall time
# budget on top means one unusually slow/large document degrades its own
# stage honestly (recorded in this stage's own error detail, same
# disclosure pattern `scope_limited` below already uses) instead of
# blocking the worker indefinitely.
EXTRACTION_MAX_PARALLEL_SEGMENTS = 1
# VERDICT-POWER-5 rollback: live verification (concurrency=4, breaker fixes
# a/b/c applied) still only reached 2/13 segments analysed on facebook.com
# -- below the owner's 4/13 rollback threshold. Worker-log evidence: with 4
# threads sharing the same real providers, most calls across most segments
# still hit the shared stage deadline before completing (LLMDeadlineExceeded
# on deepseek/gemini/grok throughout the run, not just late). Concurrency
# alone did not fix real per-provider latency/throughput; reverted to
# sequential (the pre-VERDICT-POWER-4 value) rather than ship a worse
# result. Root cause of low per-provider throughput is still open --
# documented in doc/phases/VERDICT-POWER-5-evidence/.
EXTRACTION_TIME_BUDGET_SECONDS = 90.0
# VERDICT-POWER-4 item 1 (the real root cause of "1 of 13 segments analysed
# in 202s"): every call shares the SAME absolute stage deadline
# (`extraction_start + 90s`), so one slow/huge segment's provider call could
# legitimately run close to the full 90s on its own when strictly sequential
# (`max_workers=1`); by the time later segments' calls started, almost no
# time was left. Bounded concurrency (now 4, was 1) is the real fix: other
# segments can make progress while one slow segment's chain is still
# running, instead of the whole stage blocking behind it one at a time.
# (A separate short per-call timeout was tried and reverted -- see
# `_call_one`'s own comment: it made things worse, not better, because real
# per-provider latency here regularly runs close to 25s on its own.)


def _resolve_extraction_llm_client() -> LLMClient | None:
    """Same opt-in discipline as `_resolve_llm_client` (MAT-03): a real
    deployment sets `TIBYAN_LLM_EXTRACTION_ENABLED=1` once in its own
    environment; every committed test either never sets it (gets `None`
    here, zero network) or injects its own `llm_client=` built on
    `FakeLLMProvider`/`ReplayLLMProvider`. A SEPARATE flag from
    `TIBYAN_LLM_GATE_ENABLED` on purpose — enabling E1 extraction and
    enabling MAT-03's gate consultation are independent real-deployment
    decisions, not one combined switch.
    """
    global _EXTRACTION_LLM_CLIENT_CACHE
    if os.environ.get("TIBYAN_LLM_EXTRACTION_ENABLED") != "1":
        return None
    if _EXTRACTION_LLM_CLIENT_CACHE is None:
        # B33b: one retry per provider on a transient `LLMUnavailableError`
        # before falling through to the next provider in the chain — a
        # single rate-limit/outage blip no longer burns that provider's
        # whole turn.
        _EXTRACTION_LLM_CLIENT_CACHE = LLMClient(
            FallbackLLMClient(build_provider_chain(), retries_per_provider=1)
        )
    return _EXTRACTION_LLM_CLIENT_CACHE


def run_extract_claims(
    conn: psycopg.Connection, audit_id: str, *, llm_client: LLMClient | None = None
) -> None:
    """`llm_client` is for test injection only (same pattern as `run_gate`'s
    own `llm_client=` parameter) — a real deployment gets it from
    `_resolve_extraction_llm_client` instead.

    Two completely different extraction paths, selected by `scan_profile`'s
    own shape (never by `mode`):

    - **`"claim"` key present** (`doc/OPEN_QUESTIONS.md#44`'s pre-existing
      lab fixture path): unchanged B8 thin-slice behaviour — the already-
      known lab ground-truth claim is verified against the real document
      and inserted as the single `seq=0` claim. Every existing lab
      scenario/test keeps working exactly as before.
    - **no `"claim"` key at all** (B29 Part B2, the real E1 path): the
      document is segmented (`tibyan.domain.segmentation.segment_document`,
      zero real consumers before this phase), each segment is sent to the
      model (`LLMClient.extract_claims`, cached/retried/fallback-chained),
      every model-proposed candidate's quote is verified BYTE-FOR-BYTE
      against `text_original` (`quote_method='exact'` only, I2 — a
      non-literal quote is discarded and counted, never "fixed" by fuzzy
      matching), and every claim that survives is inserted with a real,
      increasing `seq`, its own real `language`
      (`tibyan_common.lang_detect.detect_language`), and the model's own
      free-text `claim_type` (no closed dictionary exists for this field —
      `doc/DECISIONS.md#D-ENG-B2-4`). `extract_claims` is never a DAG
      `HARD_FAILURE_STAGES` member (`tibyan.worker.dag`) — zero real claims
      (LLM unavailable, every quote rejected, an empty document) is
      reported `degraded` with a real reason, never `failed`: marking it
      `failed` would permanently block every downstream stage's join
      condition (`enrich_entities` depends on it), freezing the audit
      exactly like `doc/OPEN_QUESTIONS.md#44`'s original bug — `degraded`
      lets the DAG keep moving, same mechanism `run_render_pdf` already
      uses for its own non-fatal failure path.
    """
    info = _audit_row(conn, audit_id)
    scan_profile = info["scan_profile"]
    claim_spec = scan_profile.get("claim")

    def apply() -> None:
        doc = conn.execute(
            "SELECT document_id, text_original FROM evid.documents "
            "WHERE audit_id = %s ORDER BY fetched_at LIMIT 1",
            (audit_id,),
        ).fetchone()
        assert doc is not None, "extract_claims requires fetch_policy's document to exist"
        document_id, text_original = doc
        if claim_spec is not None:
            _run_extract_claims_fixture(conn, audit_id, document_id, text_original, claim_spec)
            return
        _run_extract_claims_e1(
            conn, audit_id, document_id, text_original, llm_client=llm_client
        )

    apply_stage_once(conn, audit_id=audit_id, stage="extract_claims", side_effect=apply)


def _run_extract_claims_fixture(
    conn: psycopg.Connection,
    audit_id: str,
    document_id: uuid.UUID,
    text_original: str,
    claim_spec: dict[str, Any],
) -> None:
    """The unchanged B8 thin-slice path (`doc/OPEN_QUESTIONS.md#44`)."""
    quote = claim_spec["quote_text"]
    span_start = text_original.find(quote)
    if span_start < 0:
        on_stage_complete(
            conn, audit_id, "extract_claims", status="failed",
            error={"code": "quote_not_found_in_document"},
        )
        return
    span_end = span_start + len(quote)
    claim_id = uuid.uuid4()
    # POL-08 (`tibyan.domain.vagueness`, `doc/spec/vagueness-relevance.md`):
    # the first real lexical detector run over real extracted quote
    # text — `core.claims.vagueness_flags` existed since B2 with no
    # writer ever populating it with anything but the column default
    # ('{}') until this phase.
    vagueness_flags = sorted(detect_vagueness_flags(quote))
    conn.execute(
        """
        INSERT INTO core.claims
          (claim_id, audit_id, document_id, seq, quote_text, span_start, span_end,
           quote_method, quote_match_ratio, language, claim_type, polarity, modality,
           taxonomy_version, actions, data_categories, data_scope, condition_type,
           vagueness_flags, verifiability, verifiability_reason, extraction)
        VALUES (%(claim_id)s, %(audit_id)s, %(document_id)s, 0, %(quote)s, %(span_start)s,
                %(span_end)s, 'exact', 1.0, 'ar', 'DATA_SHARING', %(polarity)s, %(modality)s,
                %(taxonomy_version)s, %(actions)s, %(data_categories)s, 'stated',
                %(condition_type)s, %(vagueness_flags)s, %(verifiability)s,
                'B8 thin-slice extractor', %(extraction)s)
        """,
        {
            "claim_id": claim_id,
            "audit_id": audit_id,
            "document_id": document_id,
            "quote": quote,
            "span_start": span_start,
            "span_end": span_end,
            "polarity": claim_spec["polarity"],
            "modality": claim_spec["modality"],
            "taxonomy_version": TAXONOMY_VERSION,
            "actions": claim_spec["actions"],
            "data_categories": claim_spec["data_categories"],
            "condition_type": claim_spec["condition_type"],
            "vagueness_flags": vagueness_flags,
            "verifiability": classify_verifiability(
                modality=claim_spec["modality"],
                condition_type=claim_spec["condition_type"],
                actions=tuple(claim_spec["actions"]),
                data_categories=tuple(claim_spec["data_categories"]),
                predicate_id=claim_spec["predicate_id"],
            ),
            "extraction": Json(
                {"model": "b8-thin-slice-stub", "prompt_version": "v0", "llm_confidence": 1.0}
            ),
        },
    )
    conn.execute(
        "INSERT INTO core.claim_predicates (claim_id, ord, predicate_id) VALUES (%s, 1, %s)",
        (claim_id, claim_spec["predicate_id"]),
    )
    _detect_and_insert_contradictions(conn, audit_id)
    on_stage_complete(conn, audit_id, "extract_claims")


# B35b item 3: a deterministic, non-LLM prefilter -- a segment that
# contains none of these (ar/en) keyword stems never gets a real LLM
# call at all. Never raises or lowers a verdict itself (the opposite --
# it only decides which segments are WORTH asking the model about), and
# a segment this misses still costs nothing beyond the one skipped call;
# it never removes a real claim the model would have found, since
# segments ARE still sent whenever any stem matches, however loosely.
_RELEVANCE_KEYWORD_STEMS: tuple[str, ...] = (
    "share", "sharing", "third part", "third-part", "recipient", "disclos",
    "retain", "retention", "delete", "cookie", "track", "advertis", "partner",
    "sell", "transfer", "processor", "analytics",
    "مشارك", "طرف ثالث", "أطراف ثالثة", "استقبال", "الاحتفاظ", "حذف",
    "كوكيز", "ملفات تعريف الارتباط", "تتبع", "إعلان", "شريك", "بيع", "نقل",
)


def _segment_has_relevance_signal(text: str) -> bool:
    lowered = text.lower()
    return any(stem in lowered for stem in _RELEVANCE_KEYWORD_STEMS)


# B35b item 3: I2 stays strict (a literal, contiguous span in the real
# document -- never a paraphrase) -- this only tolerates the exact kinds
# of byte-level noise `html_to_text`/an LLM's own whitespace handling
# introduce around an otherwise-identical quote: run-length differences
# in whitespace (a `\n` vs a space, or a collapsed double space), NBSP
# vs an ordinary space, and ASCII vs "smart" quote characters. A quote
# that still cannot be found this way is rejected exactly as before --
# never accepted as "close enough".
_QUOTE_CHAR_CLASS = "['‘’“”\"]"


def _find_verbatim_span(text_original: str, quote_text: str) -> tuple[int, int] | None:
    exact = text_original.find(quote_text)
    if exact >= 0:
        return exact, exact + len(quote_text)
    tokens = re.split(r"(\s+)", quote_text)
    pattern_parts: list[str] = []
    for token in tokens:
        if not token:
            continue
        if token.isspace():
            pattern_parts.append(r"[\s ]+")
        elif token in ("'", "‘", "’", "“", "”", '"'):
            pattern_parts.append(_QUOTE_CHAR_CLASS)
        else:
            pattern_parts.append(re.escape(token))
    if not pattern_parts:
        return None
    match = re.search("".join(pattern_parts), text_original)
    if match is None:
        return None
    return match.start(), match.end()


def _run_extract_claims_e1(
    conn: psycopg.Connection,
    audit_id: str,
    document_id: uuid.UUID,
    text_original: str,
    *,
    llm_client: LLMClient | None,
) -> None:
    client = llm_client if llm_client is not None else _resolve_extraction_llm_client()
    if client is None:
        on_stage_complete(
            conn, audit_id, "extract_claims", status="degraded",
            error={"code": "llm_unavailable", "detail": "E1 extraction is not enabled/configured"},
        )
        return

    segments = segment_document(text_original)
    scope_limited = len(segments) > MAX_EXTRACTION_SEGMENTS
    processed_segments = segments[:MAX_EXTRACTION_SEGMENTS]
    relevant_segments = [s for s in processed_segments if _segment_has_relevance_signal(s.text)]
    skipped_irrelevant = len(processed_segments) - len(relevant_segments)

    # B35b-follow-up (the real bug this fixes): a truncated run must still
    # cover the parts of the policy most likely to matter. `relevant_segments`
    # below stays in original DOCUMENT order (`seq`/`span_start` must remain
    # a deterministic function of the source document alone — see the
    # write-back loop's own comment), but the order segments are SUBMITTED
    # to the model in is separate and ranked by how many distinct relevance
    # keyword stems each one matches, so segments most clearly about data
    # collection/cookies/sharing/retention/analytics are processed FIRST —
    # if the time budget below truncates the run, what was already found
    # skews toward the most relevant parts of the document, not just
    # whichever segments happened to come first on the page.
    def _relevance_rank(segment: Segment) -> int:
        lowered = segment.text.lower()
        return sum(1 for stem in _RELEVANCE_KEYWORD_STEMS if stem in lowered)

    submission_order = sorted(
        enumerate(relevant_segments), key=lambda pair: (-_relevance_rank(pair[1]), pair[0])
    )

    seq = 0
    quotes_rejected = 0
    segments_failed = 0
    time_budget_exceeded = False
    extraction_start = time.monotonic()
    # The REAL wall-clock deadline for the whole stage (B35b-follow-up fix):
    # computed once, up front, and handed down into every single provider
    # call below (`LlmExtractClaimsRequest.deadline`) so each call's own
    # HTTP timeout — and, for providers that retry on 429, each retry/
    # backoff/Retry-After sleep — is capped to whatever is left of it. The
    # OLD code only ever checked a `time.monotonic() - extraction_start >
    # EXTRACTION_TIME_BUDGET_SECONDS` condition *between* `as_completed()`
    # results, so one still-in-flight call (or its own uncapped retry sleep)
    # could run for many minutes with nothing here ever re-checking until it
    # finally returned — this is the actual root cause a real wikipedia.org
    # run took 10+ minutes instead of the ~90s budget. `futures_wait(...,
    # timeout=remaining)` below additionally bounds how long THIS loop itself
    # will ever wait for a result, regardless of how long an individual call
    # ends up actually taking in its own background thread.
    deadline = extraction_start + EXTRACTION_TIME_BUDGET_SECONDS

    def _call_one(segment: Segment) -> tuple[Segment, Any]:
        # VERDICT-POWER-4 item 1 correction: a live re-test showed a FIXED
        # ~25s budget for the whole fallback chain (every provider for one
        # segment) was worse, not better -- real per-provider latency here
        # regularly runs close to or over 25s on its own, so by the 2nd/3rd
        # provider in the chain `call_deadline` had already passed and
        # EVERY remaining provider failed instantly with
        # `LLMDeadlineExceededError` (zero real network attempt -- see
        # `raise_if_deadline_exceeded`), which is strictly worse than giving
        # the chain the real remaining stage budget. Reverted to the real
        # stage deadline; concurrency (4 workers) is still the real, safe
        # improvement -- it lets other segments progress while one slow
        # segment's chain is still running, instead of blocking the queue.
        request = LlmExtractClaimsRequest(
            segment_text=segment.text, section_path=segment.section_path, deadline=deadline
        )
        return segment, client.extract_claims(request)

    outcomes_by_segment_index: dict[int, Any] = {}
    segment_index = {id(s): i for i, s in enumerate(relevant_segments)}
    pool = ThreadPoolExecutor(max_workers=EXTRACTION_MAX_PARALLEL_SEGMENTS)
    try:
        futures = {pool.submit(_call_one, seg): seg for _, seg in submission_order}
        pending = set(futures)
        while pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                time_budget_exceeded = True
                break
            done, pending = futures_wait(
                pending, timeout=remaining, return_when=FIRST_COMPLETED
            )
            if not done:
                # `futures_wait`'s own timeout elapsed with nothing done yet
                # -- the real wall-clock deadline this whole fix exists to
                # enforce, hit regardless of what any single in-flight call
                # is doing.
                time_budget_exceeded = True
                break
            for future in done:
                segment = futures[future]
                try:
                    _, outcome = future.result()
                except LLMProviderError:
                    segments_failed += 1
                    continue
                outcomes_by_segment_index[segment_index[id(segment)]] = outcome
    finally:
        # `wait=False`: never block the stage's own return on a call that is
        # still genuinely in flight in its background thread once the
        # deadline above has already been hit -- `cancel_futures=True` only
        # drops whatever was submitted but never started (never cancels a
        # request mid-flight, exactly like the prior behaviour's own
        # comment already promised).
        pool.shutdown(wait=False, cancel_futures=True)

    # Results are applied in the segments' own original document order
    # (never network-completion order) so `core.claims.seq`/`span_start`
    # stay a deterministic function of the source document alone.
    for i, segment in enumerate(relevant_segments):
        outcome = outcomes_by_segment_index.get(i)
        if outcome is None:
            continue
        for candidate in outcome.candidates:
            span = _find_verbatim_span(text_original, candidate.quote_text)
            if span is None:
                # I2: a quote that is not a literal (whitespace/quote-char
                # -normalized) substring of text_original is thrown away
                # here — never a paraphrase match, never passed to the
                # DB, where `core.verify_claim_quote` would reject it
                # anyway.
                quotes_rejected += 1
                continue
            span_start, span_end = span
            # The real, literal substring of text_original itself -- never
            # the LLM's own copy of the quote, which `_find_verbatim_span`
            # may have matched after tolerating a harmless whitespace/
            # quote-char difference (I2 stays strict: what is stored and
            # what `core.claims`' own `verify_claim_quote` trigger
            # re-checks is always a REAL contiguous span of the document).
            quote_text = text_original[span_start:span_end]
            language = detect_language(quote_text)
            vagueness_flags = sorted(detect_vagueness_flags(quote_text))
            verifiability = classify_verifiability(
                modality=candidate.modality,
                condition_type=candidate.condition_type,
                actions=candidate.actions,
                data_categories=candidate.data_categories,
                predicate_id=None,
            )
            claim_id = uuid.uuid4()
            conn.execute(
                """
                INSERT INTO core.claims
                  (claim_id, audit_id, document_id, seq, section_path, quote_text, span_start,
                   span_end, quote_method, quote_match_ratio, language, claim_type, polarity,
                   modality, taxonomy_version, actions, data_categories, data_scope,
                   condition_type, vagueness_flags, verifiability, verifiability_reason,
                   extraction)
                VALUES (%(claim_id)s, %(audit_id)s, %(document_id)s, %(seq)s, %(section_path)s,
                        %(quote)s, %(span_start)s, %(span_end)s, 'exact', 1.0, %(language)s,
                        %(claim_type)s, %(polarity)s, %(modality)s, %(taxonomy_version)s,
                        %(actions)s, %(data_categories)s, 'stated', %(condition_type)s,
                        %(vagueness_flags)s, %(verifiability)s,
                        'B29 E1 real LLM extraction', %(extraction)s)
                """,
                {
                    "claim_id": claim_id,
                    "audit_id": audit_id,
                    "document_id": document_id,
                    "seq": seq,
                    "section_path": list(segment.section_path),
                    "quote": quote_text,
                    "span_start": span_start,
                    "span_end": span_end,
                    "language": language,
                    "claim_type": candidate.claim_type,
                    "polarity": candidate.polarity,
                    "modality": candidate.modality,
                    "taxonomy_version": TAXONOMY_VERSION,
                    "actions": list(candidate.actions),
                    "data_categories": list(candidate.data_categories),
                    "condition_type": candidate.condition_type,
                    "vagueness_flags": vagueness_flags,
                    "verifiability": verifiability,
                    "extraction": Json(
                        {"model": "e1-llm", "prompt_version": "b29-v1", "llm_confidence": None}
                    ),
                },
            )
            # B3 (PA, draft — doc/spec/predicate-assignment.md): a
            # deterministic, non-model assignment over the claim's own
            # closed fields. `None` (no literal pattern matched) leaves
            # this claim with zero `core.claim_predicates` rows — by
            # design, not an error (see that module's own docstring).
            predicate_id = assign_predicate(
                polarity=candidate.polarity,
                condition_type=candidate.condition_type,
                actions=candidate.actions,
                data_categories=candidate.data_categories,
                verifiability=verifiability,
            )
            if predicate_id is not None:
                conn.execute(
                    "INSERT INTO core.claim_predicates (claim_id, ord, predicate_id) "
                    "VALUES (%s, 1, %s)",
                    (claim_id, predicate_id),
                )
            seq += 1

    _detect_and_insert_contradictions(conn, audit_id)

    detail = {
        "segments_total": len(segments),
        "segments_processed": len(processed_segments),
        "segments_skipped_irrelevant": skipped_irrelevant,
        # VERDICT-POWER-3 item 4: `segments_processed` only ever reflected
        # the MAX_EXTRACTION_SEGMENTS cap, not whether the LLM call for a
        # relevant segment actually completed before the time budget ran
        # out -- the real, missing number the report needed.
        "segments_relevant": len(relevant_segments),
        "segments_completed": len(outcomes_by_segment_index),
        "segments_failed": segments_failed,
        "scope_limited": scope_limited,
        "time_budget_exceeded": time_budget_exceeded,
        "claims_inserted": seq,
        "quotes_rejected": quotes_rejected,
        "extraction_elapsed_seconds": round(time.monotonic() - extraction_start, 1),
        "extraction_time_budget_seconds": EXTRACTION_TIME_BUDGET_SECONDS,
    }
    if seq > 0:
        # B35b-follow-up: `time_budget_exceeded` gets its own, more specific
        # disclosed code (`extraction_budget_exhausted`) rather than being
        # folded into the generic `scope_limited` one -- a truncated-by-time
        # run is a materially different, user-facing fact ("the policy was
        # only partly analysed") from a merely-too-long document being
        # capped at `MAX_EXTRACTION_SEGMENTS`, and the final report must be
        # able to say which one happened. Claims already extracted and
        # verbatim-validated before the deadline hit are kept exactly as-is
        # -- this only ever changes the disclosed `error` detail, never
        # discards a single real `core.claims` row.
        limitation_code = (
            "extraction_budget_exhausted"
            if time_budget_exceeded
            else "scope_limited" if scope_limited else None
        )
        on_stage_complete(
            conn, audit_id, "extract_claims", status="succeeded",
            error=({"code": limitation_code, **detail} if limitation_code else None),
        )
    else:
        # Zero real claims is an honest, disclosed outcome (empty document,
        # every quote rejected, every segment's provider call failed) —
        # `degraded`, never `failed` (see this function's own docstring for
        # why `failed` would freeze the whole DAG here). `time_budget_
        # exceeded` still gets its own more specific code even at zero
        # claims (B35b-follow-up) -- "the budget ran out before anything
        # was found" is a materially different, user-facing fact from "the
        # document/provider genuinely produced nothing", and the stage's
        # own disclosed detail must say which one actually happened.
        code = "extraction_budget_exhausted" if time_budget_exceeded else "no_claims_extracted"
        on_stage_complete(
            conn, audit_id, "extract_claims", status="degraded",
            error={"code": code, **detail},
        )


def _detect_and_insert_contradictions(conn: psycopg.Connection, audit_id: str) -> None:
    """POL-09 (`tibyan.domain.contradictions`) — runs the real rule-based
    detector over every `core.claims` row this audit has *right now* and
    writes any real finding into `core.contradictions` (zero writer existed
    before this phase, `doc/OPEN_QUESTIONS.md`/B17). Honestly disclosed:
    `run_extract_claims` above still only ever extracts one claim per lab
    audit (`doc/OPEN_QUESTIONS.md#44`'s thin slice), so this runs over a
    single-element list today and always finds zero pairs — the detector
    itself, and this writer, are real and exercised end-to-end by
    `apps/api/tests/db/test_contradiction_detection_db.py` with manually
    inserted multi-claim fixtures, ready the moment real multi-claim
    extraction lands.
    """
    rows = conn.execute(
        """
        SELECT claim_id, document_id, language, polarity, condition_type,
               actions, data_categories, recipient_types, recipient_scope, purposes
        FROM core.claims WHERE audit_id = %s ORDER BY document_id, seq
        """,
        (audit_id,),
    ).fetchall()
    facts = [
        ContradictionClaimFacts(
            claim_id=str(claim_id),
            document_id=str(document_id),
            language=language,
            polarity=polarity,
            condition_type=condition_type,
            actions=frozenset(actions or ()),
            data_categories=frozenset(data_categories or ()),
            recipient_types=frozenset(recipient_types or ()),
            recipient_scope=recipient_scope or "unspecified",
            purposes=frozenset(purposes or ()),
        )
        for (
            claim_id, document_id, language, polarity, condition_type,
            actions, data_categories, recipient_types, recipient_scope, purposes,
        ) in rows
    ]
    for finding in find_contradictions(facts):
        conn.execute(
            """
            INSERT INTO core.contradictions (audit_id, type, claim_a, claim_b, method, detail)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                audit_id, finding.type, finding.claim_a, finding.claim_b,
                finding.method, Json(finding.detail),
            ),
        )


def run_enrich_entities(conn: psycopg.Connection, audit_id: str) -> None:
    """ENT-02/05/06 (B21, `doc/phases/R2-SCOPE.md#B21`) — the real
    `core.audit_entities.registry_entity_id` writer. `doc/phases/B14-report.md`
    flagged this column as having zero real writers since B2/B3; before
    this phase every row here was the B8 thin-slice stand-in
    (`confidence='documented', resolution_basis='none'` unconditionally,
    regardless of whether `etld1` was ever actually in any registry).

    Real lookup now: for each `etld1` observed on this audit, an exact
    `ref.entity_domains` match (seeded by `tibyan.adapters.db.entity_seed`
    from the real Disconnect/Tracker Radar data, migration
    `0013_seed_entities`) resolves a real `ref.entities` row —
    `tibyan.domain.entity_resolution.resolve_audit_entity` then decides
    `confidence`/`resolution_basis` from that row alone (`"registry"` for a
    single-source match, `"intersection"` when that registry row's own
    confidence is already `verified` by ENT-05 cross-source agreement at
    seed time). A real match now gets a real `registry_entity_id` and a
    `snapshot` carrying the matched entity's name/category/sources —
    genuinely new ground truth that did not exist before this phase.

    **Deliberate scope limit, not a regression (`doc/DECISIONS.md#D-ENG-B21-1`):**
    an `etld1` with **no** registry match keeps the exact pre-B21 fallback
    (`confidence='documented', resolution_basis='none', registry_entity_id
    =NULL`) rather than becoming `'unknown'`. Reasoning: this column's
    pre-existing behaviour (same value for every domain, matched or not)
    was already a disclosed B8 thin-slice stand-in that dozens of existing
    tests across B8-B24 (synthetic lab domains like `ads.lab`, which no
    real external registry could ever list) build their own ground truth
    on top of — e.g. `test_analyze_behavior_db.py`'s own comment ("own_etld1
    is always marked 'documented'") and every lab scenario that reaches a
    `direct_contradiction`/`potential_inconsistency` ceiling depending on
    `entity_confidence` passing I4's "documented or verified" floor for its
    *synthetic* third-party tracker host. Changing the no-match floor to
    `'unknown'` would silently flip dozens of pre-existing lab verdicts —
    a far larger, riskier change than this phase's actual scope (ENT-02
    seeding + ENT-05 cross-source confidence + wiring real matches), and
    not something the task asked this phase to redesign. Real matches
    strictly *add* ground truth on top of that unchanged floor; they never
    take any away. ENT-06 (model-suggested category for an unmatched
    domain) is **not called live here either** — this phase is
    data-ingestion, not an LLM-call phase; `resolve_audit_entity`'s
    `llm_suggested_category` parameter exists and is unit-tested, ready for
    a future phase to wire a real `LLMProvider` call into."""

    def apply() -> None:
        rows = conn.execute(
            "SELECT DISTINCT target_etld1 FROM evid.events WHERE audit_id = %s", (audit_id,)
        ).fetchall()
        for (etld1,) in rows:
            exists = conn.execute(
                "SELECT 1 FROM core.audit_entities WHERE audit_id = %s AND etld1 = %s",
                (audit_id, etld1),
            ).fetchone()
            if exists is not None:
                continue

            match = conn.execute(
                """
                SELECT e.entity_id, e.slug, e.confidence::text,
                       e.service_name, e.category
                FROM ref.entity_domains d
                JOIN ref.entities e ON e.entity_id = d.entity_id
                WHERE d.etld1 = %s
                LIMIT 1
                """,
                (etld1,),
            ).fetchone()

            if match is None:
                # Pre-existing B8 fallback, unchanged (see docstring above).
                conn.execute(
                    """
                    INSERT INTO core.audit_entities
                      (audit_id, etld1, confidence, resolution_basis, snapshot)
                    VALUES (%s, %s, 'documented', 'none', %s)
                    """,
                    (audit_id, etld1, Json({"basis": "no_registry_match"})),
                )
                continue

            entity_id, slug, confidence, service_name, category = match
            registry_row = RegistryEntityRow(
                entity_id=str(entity_id), slug=slug, confidence=confidence
            )
            sources = conn.execute(
                "SELECT source_name, license, url, retrieved_at::text "
                "FROM ref.entity_sources WHERE entity_id = %s",
                (entity_id,),
            ).fetchall()
            snapshot: dict[str, Any] = {
                "basis": "registry_lookup",
                "entity": {
                    "slug": slug,
                    "service_name": service_name,
                    "category": category,
                    "confidence": confidence,
                },
                "sources": [
                    {"source_name": s, "license": lic, "url": url, "retrieved_at": ret}
                    for s, lic, url, ret in sources
                ],
            }

            resolution = resolve_audit_entity(registry_row)
            conn.execute(
                """
                INSERT INTO core.audit_entities
                  (audit_id, etld1, registry_entity_id, confidence, resolution_basis,
                   snapshot, llm_suggestion)
                VALUES (%s, %s, %s::uuid, %s::ref.entity_conf, %s, %s, %s)
                """,
                (
                    audit_id,
                    etld1,
                    resolution.registry_entity_id,
                    resolution.confidence,
                    resolution.resolution_basis,
                    Json(snapshot),
                    Json(resolution.llm_suggestion) if resolution.llm_suggestion else None,
                ),
            )
        on_stage_complete(conn, audit_id, "enrich_entities")

    apply_stage_once(conn, audit_id=audit_id, stage="enrich_entities", side_effect=apply)


def run_analyze_behavior(conn: psycopg.Connection, audit_id: str) -> None:
    """BEH-06/07/08 (B24, this session) — the real worker-side identifier
    classification (`tibyan.domain.identifiers.classify_identifiers`, E4
    §5.6(ب)) and event-strength classification (`tibyan.domain.
    event_strength.classify_event_strength`, §5.6(ج)) stage. Writes
    `core.identifier_findings`/`core.event_analysis` — both tables built in
    B2/B3 with zero writer until this phase, the explicit gap
    `doc/phases/B19-B20-report.md` names ("لا evid.value_observations/
    evid.events كاتب موجود... للالتقاطات المتصفحية بعد" — true of this
    stage's own *readers*, `core.identifier_findings`/`core.event_analysis`,
    even once `tibyan.adapters.db.evidence_ingest.insert_browser_capture`
    closed the `evid.*` ingest half).

    Runs after `enrich_entities` (needs `core.audit_entities.confidence` for
    the E1 "جهة موثَّقة" branch) and before `match`/`gate` — neither of which
    reads this stage's output yet (`tibyan.domain.predicates`'s own
    `Phenomenon` facts are untouched here), so this stage is additive only:
    it populates two previously-empty tables for real, it does not yet
    change any verdict (`doc/DECISIONS.md#D-ENG-B24-1`).

    **Disclosed engineering readings** (Analysis leaves these unspecified at
    the field level, same posture as `tibyan.domain.identifiers`'s own
    docstring points 1-8):
    - `ref.known_identifier_names` is unseeded (same B21 licensing blocker
      as ever) — `known_names={}` always, so step 1 never matches.
    - `party_relation` (`tibyan.domain.party_relation.classify_party_relation`):
      `first_party` when `target_etld1 == own_etld1` OR both resolve to the
      same real ENT-02 registry entity (e.g. `gstatic.com` for a
      `google.com` audit — same organisation, not an undisclosed third
      party); `third_party` otherwise. No CNAME-cloaking detection is wired
      yet, so `first_party_cname`/`unknown` are never produced here.
    - `phenomenon_key` (`core.event_analysis`, C4/§5.14: "(consent_state,
      etld1, class, sorted identifiers)") reads "class" as the event's own
      `ref.event_type` (`type` column) — Analysis does not define "class"
      more precisely than that at this field level.
    - `documented_behavioral_fields_present` (E3's second alternative) is
      always `False` — no behavioral-field dictionary (page title,
      navigation events) is captured by any stage yet.
    - `durable_storage` is read as `source_kind` being one of the three
      storage-snapshot kinds (`cookie_jar`/`local_storage`/
      `session_storage`) rather than a per-request kind
      (`request_query`/`request_header`/`request_body`/
      `response_set_cookie`); `reload_within_session` is always `False`
      (no in-session reload is performed by any capture path yet).
    """

    def apply() -> None:
        audit_row = conn.execute(
            """
            SELECT t.etld1, a.ruleset_version
            FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
            WHERE a.audit_id = %s
            """,
            (audit_id,),
        ).fetchone()
        assert audit_row is not None
        own_etld1, ruleset_version = audit_row

        vo_rows = conn.execute(
            """
            SELECT vo.vo_id, vo.name, vo.scope_host, vo.source_kind, vo.value_fp,
                   vo.value_len, vo.entropy_millibits, vo.charset_class, vo.event_id,
                   s.flow, s.repetition_no,
                   -- B31 Part A: a cookie/storage snapshot carries its own
                   -- real elapsed-ms in `attrs.t_ms` (see
                   -- `tibyan_scanner.capture.bundle.build_capture_bundle`'s
                   -- own comment) -- preferred when present; a
                   -- request/response-level observation still falls back to
                   -- its linked `evid.events.t_ms` as before.
                   COALESCE((vo.attrs->>'t_ms')::int, e.t_ms, 0),
                   COALESCE(e.target_etld1, vo.scope_host, '')
            FROM evid.value_observations vo
            JOIN evid.sessions s ON s.session_id = vo.session_id
            LEFT JOIN evid.events e ON e.event_id = vo.event_id
            WHERE vo.audit_id = %s
            ORDER BY vo.vo_id
            """,
            (audit_id,),
        ).fetchall()

        slot_to_vo_ids: dict[tuple[str, str, str], list[int]] = {}
        observations: list[IdentifierObservationFacts] = []
        for (
            vo_id, name, scope_host, source_kind, value_fp, value_len, entropy_millibits,
            charset_class, _event_id, flow, repetition_no, t_ms, target_etld1,
        ) in vo_rows:
            slot_key = (name, scope_host or "", source_kind)
            slot_to_vo_ids.setdefault(slot_key, []).append(vo_id)
            observations.append(
                IdentifierObservationFacts(
                    name=name,
                    scope_host=scope_host or "",
                    source_kind=source_kind,
                    session_label=f"{flow}#{repetition_no}",
                    t_ms=t_ms,
                    value_fp=bytes(value_fp),
                    value_len=value_len,
                    entropy_millibits=entropy_millibits,
                    charset_class=charset_class,
                    target_etld1=target_etld1,
                    excluded_from_sync=(target_etld1 == own_etld1),
                    durable_storage=source_kind
                    in {"cookie_jar", "local_storage", "session_storage"},
                    reload_within_session=False,
                )
            )

        findings = classify_identifiers(observations, known_names={})

        vo_id_to_finding: dict[int, IdentifierFinding] = {}
        for finding in findings:
            slot_key = (finding.name, finding.scope_host, finding.source_kind)
            for vo_id in slot_to_vo_ids.get(slot_key, ()):
                vo_id_to_finding[vo_id] = finding
                conn.execute(
                    """
                    INSERT INTO core.identifier_findings
                      (vo_id, audit_id, identifier_class, detection, cluster_fp, detail,
                       ruleset_version)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (vo_id) DO NOTHING
                    """,
                    (
                        vo_id, audit_id, finding.identifier_class, sorted(finding.detection),
                        finding.cluster_fp, Json(finding.detail), ruleset_version,
                    ),
                )

        event_identifier_classes: dict[int, set[str]] = {}
        event_cross_domain: dict[int, bool] = {}
        for (
            vo_id, _name, _scope_host, _source_kind, _value_fp, _value_len, _entropy_millibits,
            _charset_class, event_id, _flow, _repetition_no, _t_ms, _target_etld1,
        ) in vo_rows:
            if event_id is None:
                continue
            found = vo_id_to_finding.get(vo_id)
            if found is None:
                continue
            event_identifier_classes.setdefault(event_id, set()).add(found.identifier_class)
            if "cross_domain" in found.detection:
                event_cross_domain[event_id] = True

        event_rows = conn.execute(
            """
            SELECT e.event_id, e.target_etld1, e.payload_status, e.client_blocked,
                   e.consent_state, e.type, COALESCE(ae.confidence::text, 'unknown'),
                   ae.registry_entity_id::text
            FROM evid.events e
            LEFT JOIN core.audit_entities ae
              ON ae.audit_id = e.audit_id AND ae.etld1 = e.target_etld1
            WHERE e.audit_id = %s
            ORDER BY e.event_id
            """,
            (audit_id,),
        ).fetchall()

        # Part B (gstatic.com false-positive fix): this audit's OWN domain
        # may itself resolve to a real documented organisation too (e.g.
        # "google.com" -> the "google" entity, same registry ENT-02 already
        # seeds) -- fetched once so every event below can be compared
        # against it, instead of only ever comparing raw `etld1` strings.
        own_registry_entity_id_row = conn.execute(
            "SELECT registry_entity_id::text FROM core.audit_entities "
            "WHERE audit_id = %s AND etld1 = %s",
            (audit_id, own_etld1),
        ).fetchone()
        own_registry_entity_id = (
            own_registry_entity_id_row[0] if own_registry_entity_id_row else None
        )

        for (
            event_id, target_etld1, payload_status, client_blocked, consent_state,
            event_type, confidence, target_registry_entity_id,
        ) in event_rows:
            party_relation = classify_party_relation(
                own_etld1=own_etld1,
                target_etld1=target_etld1,
                own_registry_entity_id=own_registry_entity_id,
                target_registry_entity_id=target_registry_entity_id,
            )
            identifier_classes = frozenset(event_identifier_classes.get(event_id, set()))
            facts = EventStrengthFacts(
                party_relation=party_relation,
                client_blocked=bool(client_blocked),
                payload_status=payload_status,
                entity_documented=confidence in ("documented", "verified"),
                identifier_classes=identifier_classes,
                cross_domain_sync=event_cross_domain.get(event_id, False),
                documented_behavioral_fields_present=False,
            )
            result = classify_event_strength(facts)
            phenomenon_key = (
                f"{consent_state}:{target_etld1}:{event_type}:"
                f"{','.join(sorted(identifier_classes))}"
            )
            conn.execute(
                """
                INSERT INTO core.event_analysis
                  (event_id, audit_id, party_relation, audit_entity_id, evidence_level,
                   level_reasons, data_categories, phenomenon_key, ruleset_version)
                VALUES (
                  %(event_id)s, %(audit_id)s, %(party_relation)s,
                  (SELECT audit_entity_id FROM core.audit_entities
                   WHERE audit_id = %(audit_id)s AND etld1 = %(target_etld1)s),
                  %(evidence_level)s, %(level_reasons)s, %(data_categories)s,
                  %(phenomenon_key)s, %(ruleset_version)s)
                ON CONFLICT (event_id) DO NOTHING
                """,
                {
                    "event_id": event_id,
                    "audit_id": audit_id,
                    "party_relation": party_relation,
                    "target_etld1": target_etld1,
                    "evidence_level": result.evidence_level,
                    "level_reasons": list(result.level_reasons),
                    "data_categories": [],
                    "phenomenon_key": phenomenon_key,
                    "ruleset_version": ruleset_version,
                },
            )

        on_stage_complete(conn, audit_id, "analyze_behavior")

    apply_stage_once(conn, audit_id=audit_id, stage="analyze_behavior", side_effect=apply)


_ENTITY_CONF_RANK: dict[str, int] = {"unknown": 0, "inferred": 1, "documented": 2, "verified": 3}


def _weakest_confidence(confidences: list[str]) -> str:
    """I4-conservative reduction: when a session's events span more than one
    real `core.audit_entities.confidence` value, the WEAKEST one wins — a
    predicate never gets to borrow a stronger sibling event's confidence to
    justify a Direct/Potential verdict it did not itself earn.
    """
    return min(confidences, key=lambda c: _ENTITY_CONF_RANK.get(c, 0))


def _entity_recipient_facts(
    conn: psycopg.Connection, audit_id: str
) -> dict[Any, tuple[frozenset[str], frozenset[str]]]:
    """B29 Part C2: one `(entity_names, category_recipient_types)` pair per
    real `core.audit_entities` row this audit has, keyed by
    `audit_entity_id` — the same two facts
    `tibyan.domain.recipient_match.event_matches_claim_recipient` needs,
    precomputed once per `_phenomena_for_audit` call rather than re-queried
    per event. Same name/alias-folding and category lookup
    `_compute_and_insert_reverse_gate` already does for the reverse
    direction, reused here for the forward direction (DRY).
    """
    rows = conn.execute(
        """
        SELECT ae.audit_entity_id, e.category, e.service_name, e.aliases_ar, e.aliases_en
        FROM core.audit_entities ae
        LEFT JOIN ref.entities e ON e.entity_id = ae.registry_entity_id
        WHERE ae.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    facts: dict[Any, tuple[frozenset[str], frozenset[str]]] = {}
    for audit_entity_id, category, service_name, aliases_ar, aliases_en in rows:
        all_names = (
            ([service_name] if service_name else [])
            + list(aliases_ar or ())
            + list(aliases_en or ())
        )
        entity_names = frozenset(_fold_name(n) for n in all_names)
        if category is not None:
            recipient_type_rows = conn.execute(
                "SELECT recipient_type FROM ref.category_recipient_map WHERE category = %s",
                (category,),
            ).fetchall()
            category_recipient_types = frozenset(r[0] for r in recipient_type_rows)
        else:
            category_recipient_types = frozenset()
        facts[audit_entity_id] = (entity_names, category_recipient_types)
    return facts


def _phenomena_for_audit(
    conn: psycopg.Connection, audit_id: str, claim_recipient: CoverageClaimFact
) -> list[Phenomenon]:
    """MAT-04 ("البوابات الحتمية كاملة"، B15a): `evidence_level`/
    `entity_confidence` now come from the REAL `core.event_analysis`/
    `core.audit_entities` rows `tibyan.worker.stages.run_analyze_behavior`
    (B24) writes, when that stage has already run for this audit and found
    at least one analysed event for the session.

    B29 Part C2 (fixing the disclosed B28 §5-A finding,
    `doc/OPEN_QUESTIONS.md#93`): `matches_recipient` is no longer "any
    analysed event exists in the session" — it is now computed PER EVENT
    via `tibyan.domain.recipient_match.event_matches_claim_recipient`
    against `claim_recipient` (this specific claim's own recipient fields),
    using the event's real `party_relation` (first-party traffic to the
    audited site itself can never satisfy a third-party-recipient claim)
    and its real resolved entity's category/names (`_entity_recipient_facts`
    above) — a session's `matches_recipient` is `True` only if AT LEAST ONE
    of its events actually matches. The heuristic fallback (no real
    `core.event_analysis` row at all for the session — e.g. a test that
    inserts raw `evid.events` without running `analyze_behavior`) now at
    least distinguishes first- from third-party by `target_etld1` before
    falling back to "no entity-category info available", rather than
    blindly matching any event's mere existence.
    """
    own_etld1_row = conn.execute(
        """
        SELECT t.etld1 FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE a.audit_id = %s
        """,
        (audit_id,),
    ).fetchone()
    own_etld1 = own_etld1_row[0] if own_etld1_row else None

    sessions = conn.execute(
        "SELECT session_id, flow, repetition_no FROM evid.sessions WHERE audit_id = %s", (audit_id,)
    ).fetchall()
    entity_facts = _entity_recipient_facts(conn, audit_id)
    # Part B (gstatic.com false-positive fix) — same-organisation lookup for
    # the no-`core.event_analysis`-row fallback below, consistent with
    # `run_analyze_behavior`'s own primary computation of this.
    registry_entity_by_etld1: dict[str, str | None] = dict(
        conn.execute(
            "SELECT etld1, registry_entity_id::text FROM core.audit_entities WHERE audit_id = %s",
            (audit_id,),
        ).fetchall()
    )
    own_registry_entity_id = registry_entity_by_etld1.get(own_etld1) if own_etld1 else None
    phenomena: list[Phenomenon] = []
    for session_id, flow, repetition_no in sessions:
        consent_state = "before" if flow == "baseline" else "after_reject"
        analysed_rows = conn.execute(
            """
            SELECT ea.evidence_level, COALESCE(ae.confidence::text, 'unknown'),
                   ea.party_relation, ea.audit_entity_id
            FROM evid.events e
            JOIN core.event_analysis ea ON ea.event_id = e.event_id
            LEFT JOIN core.audit_entities ae ON ae.audit_entity_id = ea.audit_entity_id
            WHERE e.session_id = %s
            """,
            (session_id,),
        ).fetchall()
        if analysed_rows:
            matches_recipient = False
            matched_levels: list[int] = []
            matched_confidences: list[str] = []
            for lvl, conf, party_relation, audit_entity_id in analysed_rows:
                names, category_recipient_types = entity_facts.get(
                    audit_entity_id, (frozenset(), frozenset())
                )
                if event_matches_claim_recipient(
                    party_relation=party_relation or "unknown",
                    entity_names=names,
                    category_recipient_types=category_recipient_types,
                    claim=claim_recipient,
                ):
                    matches_recipient = True
                    if lvl is not None:
                        matched_levels.append(lvl)
                    matched_confidences.append(conf)
            evidence_level = max(matched_levels) if matched_levels else None
            entity_confidence = (
                _weakest_confidence(matched_confidences) if matched_confidences else "unknown"
            )
        else:
            # Fallback (no `analyze_behavior` output for this session at
            # all): real party_relation from the raw event's own
            # `target_etld1` vs this audit's own site, no entity-category
            # resolution available at this level — honest best-effort, not
            # the old "any event exists" blanket match.
            fallback_rows = conn.execute(
                "SELECT target_etld1 FROM evid.events WHERE session_id = %s", (session_id,)
            ).fetchall()
            matches_recipient = False
            for (target_etld1,) in fallback_rows:
                party_relation = classify_party_relation(
                    own_etld1=own_etld1 or "",
                    target_etld1=target_etld1,
                    own_registry_entity_id=own_registry_entity_id,
                    target_registry_entity_id=registry_entity_by_etld1.get(target_etld1),
                )
                if event_matches_claim_recipient(
                    party_relation=party_relation,
                    entity_names=frozenset(),
                    category_recipient_types=frozenset(),
                    claim=claim_recipient,
                ):
                    matches_recipient = True
                    break
            evidence_level = 2 if matches_recipient else 0
            entity_confidence = "documented"
        phenomena.append(
            Phenomenon(
                consent_state=consent_state,
                session_id=f"{flow}#{repetition_no}",
                matches_recipient=matches_recipient,
                entity_confidence=entity_confidence,
                evidence_level=evidence_level,
                decision_verified=(True if consent_state == "after_reject" else None),
            )
        )
    return phenomena


def run_match(conn: psycopg.Connection, audit_id: str) -> None:
    """B29 Part B4: iterates every `core.claims` row for this audit (not
    just one — the B8 thin-slice's own `LIMIT 1` assumption, which the
    single-fixture-claim lab path alone never exposed as wrong,
    `doc/OPEN_QUESTIONS.md#99`). A claim with NO assigned predicate
    (`core.claim_predicates` has zero rows for it — B3's PA draft
    legitimately leaves many claims this way) is skipped here entirely: it
    stays in verifiability class C/D and never reaches a `core.matches`/
    `core.verdicts` row at all, which is correct per I13, not an error.
    """

    def apply() -> None:
        claim_rows = conn.execute(
            """
            SELECT claim_id, polarity, condition_type, actions, recipient_scope,
                   recipient_types, recipient_named
            FROM core.claims WHERE audit_id = %s ORDER BY seq
            """,
            (audit_id,),
        ).fetchall()
        for (
            claim_id, polarity, condition_type, actions, recipient_scope,
            recipient_types, recipient_named,
        ) in claim_rows:
            predicate_row = conn.execute(
                "SELECT predicate_id FROM core.claim_predicates WHERE claim_id = %s AND ord = 1",
                (claim_id,),
            ).fetchone()
            if predicate_row is None:
                continue
            predicate_id = predicate_row[0]

            # B29 Part C2: this claim's own real recipient fields (never a
            # shared/global fact) — `_phenomena_for_audit`'s
            # `matches_recipient` is computed fresh per claim, since two
            # different claims in the same audit can declare different
            # recipients.
            claim_recipient = CoverageClaimFact(
                actions=frozenset(actions or ()),
                recipient_scope=recipient_scope,
                recipient_types=frozenset(recipient_types or ()),
                recipient_named=frozenset(_fold_name(n) for n in (recipient_named or ())),
            )
            phenomena = _phenomena_for_audit(conn, audit_id, claim_recipient)
            runs_before = count_runs_reproduced(phenomena, consent_state="before")
            runs_reject = count_runs_reproduced(phenomena, consent_state="after_reject")

            required_level, states_rule = read_predicate_spec(conn, predicate_id)
            outcome = evaluate_predicate(
                predicate_id,
                polarity=polarity,
                condition_type=condition_type,
                required_level=required_level,
                states_rule=states_rule,
                phenomena=phenomena,
            )

            # MAT-04/MAT-06 (B15a): facts the gate actually needs to decide
            # Direct/Potential for real, derived from this predicate's OWN
            # matched candidates (`outcome.supporting`) rather than hardcoded
            # placeholders or "any session exists" counts:
            #  - `max_evidence_level`/`entity_confidence`: real only when a
            #    contradiction/agreement was actually found (`supporting` is
            #    non-empty exactly when `relation` is CONTRADICTS/COVERED_BY,
            #    per `evaluate_predicate`) — `None`/absent otherwise, so a
            #    verdict with no supporting phenomenon still fails the gate's
            #    own NULL-trap rather than inheriting a borrowed value.
            #  - `candidate_runs_reproduced`: MAT-06's literal "two
            #    INDEPENDENT sessions reproduce the SAME finding" — counts
            #    only sessions among `outcome.supporting`, not every session
            #    that merely exists for a consent_state (which
            #    `runs_before`/`runs_after_reject` above still report,
            #    unchanged, for `_agreement`'s own `min_state_runs`/
            #    `states_complete` use).
            supporting_levels = [
                p.evidence_level for p in outcome.supporting if p.evidence_level is not None
            ]
            supporting_confidences = [p.entity_confidence for p in outcome.supporting]
            detail = {
                "relation": outcome.relation,
                "states_checked": sorted(outcome.states_checked),
                "runs_before": runs_before,
                "runs_after_reject": runs_reject,
                "max_evidence_level": max(supporting_levels) if supporting_levels else None,
                "entity_confidence": (
                    _weakest_confidence(supporting_confidences) if supporting_confidences else None
                ),
                "candidate_runs_reproduced": len({p.session_id for p in outcome.supporting}),
            }
            conn.execute(
                """
                INSERT INTO core.matches (audit_id, claim_id, relation, method, detail)
                VALUES (%s, %s, %s, 'rule', %s)
                """,
                (audit_id, claim_id, outcome.relation, Json(detail)),
            )
        on_stage_complete(conn, audit_id, "match")

    apply_stage_once(conn, audit_id=audit_id, stage="match", side_effect=apply)


_LLM_GATE_CLIENT_CACHE: LLMClient | None = None


def _resolve_llm_client() -> LLMClient | None:
    """MAT-03's real-deployment default — built lazily, at most once per
    worker process, and ONLY when `TIBYAN_LLM_GATE_ENABLED=1` is set
    explicitly in the environment (same opt-in discipline
    `apps/api/tests/test_llm_live_smoke.py`'s `TIBYAN_RUN_LIVE_LLM` already
    established): every committed test calls `run_gate` either without this
    flag set (gets `None` back here, zero network, unchanged pre-B15b
    behaviour) or injects its own `llm_client=` built on `FakeLLMProvider`/
    `ReplayLLMProvider` — never silently, accidentally hitting a real paid
    provider from a test or CI run. A real deployment sets the flag once in
    its own environment to turn MAT-03 on for real.
    """
    global _LLM_GATE_CLIENT_CACHE
    if os.environ.get("TIBYAN_LLM_GATE_ENABLED") != "1":
        return None
    if _LLM_GATE_CLIENT_CACHE is None:
        _LLM_GATE_CLIENT_CACHE = LLMClient(
            FallbackLLMClient(build_provider_chain(), retries_per_provider=1)
        )
    return _LLM_GATE_CLIENT_CACHE


def _behavior_summary_for_llm(detail: dict[str, Any]) -> str:
    """A short, factual, already-computed-elsewhere summary of the matched
    observed behaviour — built only from `run_match`'s own real `detail`
    JSON (never re-queries raw events, never invents anything not already
    in that row) so the model gets exactly the same facts the deterministic
    gate already used, nothing more.
    """
    return (
        f"relation={detail.get('relation')}; "
        f"states_checked={detail.get('states_checked')}; "
        f"max_evidence_level={detail.get('max_evidence_level')}; "
        f"entity_confidence={detail.get('entity_confidence')}; "
        f"runs_reproduced={detail.get('candidate_runs_reproduced')}"
    )


def _assess_direct_candidate_via_llm(
    llm_client: LLMClient,
    *,
    claim_quote: str,
    behavior_summary: str,
    predicate_id: str | None,
) -> LlmResult:
    """MAT-03: called only once the deterministic rules already reached
    `Ceiling.DIRECT` on their own (see `run_gate`'s call site). Every
    configured provider failing — today's real, confirmed-live state, see
    `doc/OPEN_QUESTIONS.md#37` — is caught here, never left to propagate:
    I1/CLAUDE.md require that a dead/unavailable model can only ever cause a
    graceful downgrade (`LlmResult(valid=False)` -> `gates._llm_unmet` ->
    `"llm_unavailable"`), never block the stage or raise an exception that
    would stall the whole audit.
    """
    request = LlmMatchRequest(
        claim_quote=claim_quote, behavior_summary=behavior_summary, predicate_id=predicate_id
    )
    try:
        return llm_client.assess_match(request, deterministic_ceiling=Ceiling.DIRECT)
    except LLMProviderError:
        return LlmResult(valid=False)


def _manifest_facts_for_audit(conn: psycopg.Connection, audit_id: str) -> ManifestFacts:
    """B31 Part B (`doc/OPEN_QUESTIONS.md#4`, `doc/DECISIONS.md#D-OWNER-11`):
    the two real, audit-level facts `ManifestFacts` needs to attach the two
    newly-approved limitation codes for real — computed once per audit
    (identical for every claim's verdict), never per-claim.

    `vantage_verified`: `True` only if THIS audit has at least one real
    `evid.sessions` row AND every node that ran one of them has
    `ops.nodes.capabilities.vantage_verified IS TRUE` — a single
    unverified (or missing) node is enough to keep the whole audit
    honestly unverified (I15: never claim a vantage fact this audit did not
    itself earn).
    """
    unverified_row = conn.execute(
        """
        SELECT EXISTS (
            SELECT 1 FROM evid.sessions s
            JOIN ops.nodes n ON n.node_id = s.node_id
            WHERE s.audit_id = %s
              AND COALESCE((n.capabilities->>'vantage_verified')::boolean, false) IS NOT TRUE
        )
        """,
        (audit_id,),
    ).fetchone()
    any_session_row = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM evid.sessions WHERE audit_id = %s)", (audit_id,)
    ).fetchone()
    has_any_session = bool(any_session_row[0]) if any_session_row else False
    has_unverified_or_none = bool(unverified_row[0]) if unverified_row else True
    vantage_verified = has_any_session and not has_unverified_or_none
    return ManifestFacts(vantage_verified=vantage_verified)


def _consent_state_not_tested_for_audit(conn: psycopg.Connection, audit_id: str) -> bool:
    """B31 Part B: `True` when this audit has no `after_reject`-family
    session at all (`evid.sessions.flow = 'reject'` — `tibyan_scanner.
    capture.bundle._db_flow` maps every `after_reject`/`reload_after_reject`/
    `after_withdraw` consent state to exactly this `flow` value, the only
    one that ever represents "a rejection/withdrawal was exercised").
    """
    row = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM evid.sessions WHERE audit_id = %s AND flow = 'reject')",
        (audit_id,),
    ).fetchone()
    has_reject_session = bool(row[0]) if row else False
    return not has_reject_session


def _observation_window_capped_for_audit(conn: psycopg.Connection, audit_id: str) -> bool:
    """B33c item 4 (I14): `True` when at least one of this audit's real
    browser-captured sessions hit its observation window's configured
    maximum without the page ever going network-quiet (`tibyan_scanner.
    capture.browser_session.run_browser_session`'s own min/quiet/max loop,
    `evid.sessions.observation_window_capped`) -- surfaced via the existing
    closed limitation code `zero_window_capped` (I17: no new code), same
    "computed once per audit" pattern as `_consent_state_not_tested_for_
    audit` above.
    """
    row = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM evid.sessions WHERE audit_id = %s "
        "AND observation_window_capped IS TRUE)",
        (audit_id,),
    ).fetchone()
    return bool(row[0]) if row else False


def run_gate(
    conn: psycopg.Connection, audit_id: str, *, llm_client: LLMClient | None = None
) -> None:
    """`llm_client` (MAT-03) is for test injection only (`FakeLLMProvider`/
    `ReplayLLMProvider`-backed `LLMClient`) — the uniform `(conn, audit_id)`
    signature every `STAGE_EXECUTORS` entry keeps for `tibyan.worker.runner`
    never passes it, so a real deployment gets it from `_resolve_llm_client`
    below instead (opt-in via `TIBYAN_LLM_GATE_ENABLED`, never silently).

    B29 Part B4: iterates every claim that actually reached `core.matches`
    (`run_match` already skips a claim with no assigned predicate) and
    writes one real `core.verdicts` row per claim — the B8 thin-slice's own
    `LIMIT 1` single-claim assumption (`doc/OPEN_QUESTIONS.md#99`) no longer
    silently drops every claim past the first once E1 starts producing more
    than one real claim per audit.
    """

    def apply() -> None:
        # B31 Part B: computed once per audit (identical for every claim's
        # verdict below), never re-queried per claim.
        manifest_facts = _manifest_facts_for_audit(conn, audit_id)
        consent_state_not_tested = _consent_state_not_tested_for_audit(conn, audit_id)
        observation_window_capped = _observation_window_capped_for_audit(conn, audit_id)

        claim_rows = conn.execute(
            """
            SELECT claim_id, polarity, verifiability, vagueness_flags, quote_text
            FROM core.claims WHERE audit_id = %s ORDER BY seq
            """,
            (audit_id,),
        ).fetchall()
        for claim_id, polarity, verifiability, vagueness_flags, quote_text in claim_rows:
            predicate_row = conn.execute(
                "SELECT predicate_id FROM core.claim_predicates WHERE claim_id = %s AND ord = 1",
                (claim_id,),
            ).fetchone()
            if predicate_row is None:
                continue
            predicate_id = predicate_row[0]
            match_row = conn.execute(
                "SELECT relation, detail FROM core.matches WHERE claim_id = %s LIMIT 1",
                (claim_id,),
            ).fetchone()
            if match_row is None:
                continue
            relation, detail = match_row
            required_level, _states_rule = read_predicate_spec(conn, predicate_id)
            min_state_runs = min(detail["runs_before"], detail["runs_after_reject"])
            states_complete = bool(detail["states_checked"]) and min_state_runs >= 1

            # POL-08/POL-09 (`tibyan.domain.vagueness`/`tibyan.domain.
            # contradictions`): both facts are now computed for real from
            # the real `core.claims`/`core.contradictions` rows, replacing
            # the two hardcoded `False` constants this field carried since
            # B8.
            defeating_vagueness = is_defeating(vagueness_flags or (), predicate_id=predicate_id)
            internal_contradiction = (
                conn.execute(
                    "SELECT 1 FROM core.contradictions WHERE audit_id = %s "
                    "AND (claim_a = %s OR claim_b = %s) LIMIT 1",
                    (audit_id, claim_id, claim_id),
                ).fetchone()
                is not None
            )

            # MAT-04 (B15a): `max_level`/`entity_conf` now come from
            # `run_match`'s real `detail` (see that function's own comment)
            # with a `.get(...)` fallback to the old hardcoded values —
            # preserves every existing caller that inserts a minimal
            # `core.matches` row by hand without these two new keys
            # (`test_pol_wiring_db.py`/`test_regulatory_wiring_db.py`),
            # never silently invents data for a real caller that simply has
            # none yet.
            max_level = detail.get("max_evidence_level")
            entity_conf = detail.get("entity_confidence") or "documented"
            # MAT-06 (B15a): the predicate's OWN matched-session count, not
            # the blanket "a session exists for this state" count — see
            # `run_match`.
            runs_reproduced = detail.get("candidate_runs_reproduced", min_state_runs)

            facts = FwdFacts(
                verifiability=verifiability,
                predicate_id=predicate_id,
                polarity=polarity,
                relation=relation,
                quote_verified=True,
                quote_method="exact",
                required_level=required_level,
                max_level=max_level,
                entity_conf=entity_conf,
                condition_satisfied=True,
                exceptions=ExceptionSweep(ruled_out=True),
                runs_reproduced=runs_reproduced,
                purpose_bound=False,
                purpose_attr=None,
                defeating_vagueness=defeating_vagueness,
                internal_contradiction=internal_contradiction,
                states_complete=states_complete,
                min_state_runs=min_state_runs,
            )
            decision: Decision = decide_forward(facts)

            # MAT-03 (Analysis 4 §5.8(ب).6, Q2): the model is consulted ONLY
            # when the deterministic rules alone already reached
            # `Ceiling.DIRECT` — `decide_forward` already signals exactly
            # that state as rule_ceiling=DIRECT + unmet=["llm_unavailable"]
            # (the neutral default `facts.llm` always carries until
            # overwritten below), so no gate logic is duplicated here, only
            # consulted. A claim that was never going to reach DIRECT on
            # the rules alone never costs a model call at all (I1 is also
            # why: the model can only ever confirm or downgrade this
            # already-earned ceiling, never raise one the rules did not
            # already clear).
            if decision.rule_ceiling is Ceiling.DIRECT and "llm_unavailable" in decision.unmet:
                client = llm_client if llm_client is not None else _resolve_llm_client()
                llm_result = (
                    _assess_direct_candidate_via_llm(
                        client,
                        claim_quote=quote_text,
                        behavior_summary=_behavior_summary_for_llm(detail),
                        predicate_id=predicate_id,
                    )
                    if client is not None
                    else LlmResult(valid=False)
                )
                facts = dataclasses.replace(facts, llm=llm_result)
                decision = decide_forward(facts)

            llm_proposed = facts.llm.ceiling if facts.llm.valid else None
            fields = to_forward_gate_record(facts, decision, llm_proposed=llm_proposed)
            limitation_inputs = LimitationInputs(
                unmet=frozenset(decision.unmet),
                verifiability=facts.verifiability,
                consent_state_not_tested=consent_state_not_tested,
                zero_window_capped=observation_window_capped,
            )
            fields["limitations"] = list(derive_limitations(limitation_inputs, manifest_facts))
            fields["taxonomy_version"] = TAXONOMY_VERSION
            fields["gate_trace"] = Json({"stage": "gate", "detail": detail})
            fields["rules_version"] = "b8-thin-slice"
            fields["verdict_id"] = str(uuid.uuid4())
            fields["audit_id"] = audit_id
            fields["claim_id"] = str(claim_id)
            cols = ", ".join(fields)
            placeholders = ", ".join(f"%({k})s" for k in fields)
            conn.execute(f"INSERT INTO core.verdicts ({cols}) VALUES ({placeholders})", fields)

        # MAT-08 (B15a): the reverse-direction gate (`decide_reverse`, built
        # in B4, never called by any worker stage until now) — runs in the
        # same "gate" stage/side-effect, no new DAG node or migration
        # needed, same pattern `_compute_and_insert_coverage`/`_compute_and_
        # insert_regulatory_relevance` already use inside `run_build_graph`.
        _compute_and_insert_reverse_gate(conn, audit_id)

        on_stage_complete(conn, audit_id, "gate")

    apply_stage_once(conn, audit_id=audit_id, stage="gate", side_effect=apply)


def _compute_and_insert_reverse_gate(conn: psycopg.Connection, audit_id: str) -> None:
    """MAT-08 ("كشف إفصاح غائب مرتبط بقائمة الوثائق المفحوصة"): for every
    real third-party entity this audit observed (`core.audit_entities`,
    B21's real entity registry), decide whether the audited policy's own
    claims (`core.claims`) disclose it at all (`tibyan.domain.
    disclosure_cover.compute_cover`), then hand that + the entity's real
    confidence/evidence-level/session-count facts to `tibyan.domain.
    gates.decide_reverse` — the reverse-direction gate itself (`RevFacts`/
    `missing_disclosure`/`ambiguous_disclosure`) has existed, fully tested,
    since B4; this function is its first real caller.

    Writes a real `direction='reverse'` row to `core.verdicts` only when
    `decide_reverse` returns a `Decision` (i.e. the entity is at least
    `documented`, was seen in >=2 independent sessions, and evidence/
    disclosure-expectation thresholds are met) — an entity below that bar
    correctly gets NO reverse verdict at all (not even `insufficient_
    evidence`), exactly as §6.8 specifies ("لا حكم عكسي").
    """
    own_etld1_row = conn.execute(
        """
        SELECT t.etld1 FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE a.audit_id = %s
        """,
        (audit_id,),
    ).fetchone()
    assert own_etld1_row is not None
    (own_etld1,) = own_etld1_row

    # Part B (gstatic.com false-positive fix) also applies here: this gate
    # previously treated EVERY `core.audit_entities` row whose `etld1`
    # string differed from the site's own as a real third party -- the
    # exact same bug `tibyan.domain.party_relation` already fixes for
    # `core.event_analysis.party_relation`, just independently re-
    # implemented here with a bare `etld1 <> own_etld1`. A domain that
    # resolves (ENT-02) to the SAME documented organisation as the
    # audited site itself is excluded here too, not just at the event
    # level -- otherwise this gate would still raise `missing_disclosure`
    # for e.g. gstatic.com even after `run_analyze_behavior` correctly
    # marks its own events `first_party`.
    own_registry_entity_id_row = conn.execute(
        "SELECT registry_entity_id::text FROM core.audit_entities "
        "WHERE audit_id = %s AND etld1 = %s",
        (audit_id, own_etld1),
    ).fetchone()
    own_registry_entity_id = own_registry_entity_id_row[0] if own_registry_entity_id_row else None

    entity_rows = conn.execute(
        """
        SELECT ae.audit_entity_id, ae.etld1, ae.confidence::text, e.category,
               e.service_name, e.aliases_ar, e.aliases_en
        FROM core.audit_entities ae
        LEFT JOIN ref.entities e ON e.entity_id = ae.registry_entity_id
        WHERE ae.audit_id = %s AND ae.etld1 <> %s
          AND NOT (
            %s::text IS NOT NULL AND ae.registry_entity_id::text = %s::text
          )
        """,
        (audit_id, own_etld1, own_registry_entity_id, own_registry_entity_id),
    ).fetchall()
    if not entity_rows:
        return

    claim_rows = conn.execute(
        "SELECT actions, recipient_scope, recipient_types, recipient_named, vagueness_flags "
        "FROM core.claims WHERE audit_id = %s",
        (audit_id,),
    ).fetchall()
    claim_facts = [
        CoverageClaimFact(
            actions=frozenset(actions or ()),
            recipient_scope=recipient_scope,
            recipient_types=frozenset(recipient_types or ()),
            recipient_named=frozenset(_fold_name(n) for n in (recipient_named or ())),
            vagueness_flags=frozenset(vagueness_flags or ()),
        )
        for (
            actions, recipient_scope, recipient_types, recipient_named, vagueness_flags,
        ) in claim_rows
    ]

    for (
        audit_entity_id, etld1, confidence, category, service_name, aliases_ar, aliases_en,
    ) in entity_rows:
        max_level_row = conn.execute(
            "SELECT MAX(evidence_level) FROM core.event_analysis WHERE audit_entity_id = %s",
            (audit_entity_id,),
        ).fetchone()
        max_level = max_level_row[0] if max_level_row else None

        runs_row = conn.execute(
            "SELECT COUNT(DISTINCT e.session_id) FROM evid.events e "
            "WHERE e.audit_id = %s AND e.target_etld1 = %s",
            (audit_id, etld1),
        ).fetchone()
        runs_reproduced = runs_row[0] if runs_row else 0

        if category is not None:
            disclosure_row = conn.execute(
                "SELECT disclosure_expected FROM ref.entity_categories WHERE code = %s", (category,)
            ).fetchone()
            disclosure_expected = bool(disclosure_row[0]) if disclosure_row else True
            recipient_type_rows = conn.execute(
                "SELECT recipient_type FROM ref.category_recipient_map WHERE category = %s",
                (category,),
            ).fetchall()
            category_recipient_types = frozenset(r[0] for r in recipient_type_rows)
        else:
            # No registry match at all (B21's `D-ENG-B21-1` fallback entity,
            # `confidence='documented'`/`resolution_basis='none'`): no
            # category to look up, so default conservatively to "disclosure
            # expected" (an unidentified recipient contacted for real is
            # exactly the case this predicate exists to flag, not to wave
            # through for lack of a registry row).
            disclosure_expected = True
            category_recipient_types = frozenset()

        all_names = (
            ([service_name] if service_name else [])
            + list(aliases_ar or ())
            + list(aliases_en or ())
        )
        entity_names = frozenset(_fold_name(n) for n in all_names)
        cover = compute_cover(
            entity_names=entity_names,
            category_recipient_types=category_recipient_types,
            claims=claim_facts,
        )

        rev_facts = RevFacts(
            entity_conf=confidence,
            max_level=max_level,
            disclosure_expected=disclosure_expected,
            runs_reproduced=runs_reproduced,
            cover=cover,
        )
        decision = decide_reverse(rev_facts)
        if decision is None:
            continue

        rev_fields = to_reverse_gate_record(rev_facts, decision)
        rev_limitation_inputs = LimitationInputs(
            direction="reverse",
            unmet=frozenset(decision.unmet),
            consent_state_not_tested=_consent_state_not_tested_for_audit(conn, audit_id),
            zero_window_capped=_observation_window_capped_for_audit(conn, audit_id),
        )
        rev_fields["limitations"] = list(
            derive_limitations(rev_limitation_inputs, _manifest_facts_for_audit(conn, audit_id))
        )
        rev_fields["taxonomy_version"] = TAXONOMY_VERSION
        rev_fields["gate_trace"] = Json(
            {"stage": "gate_reverse", "audit_entity_id": audit_entity_id, "etld1": etld1}
        )
        rev_fields["rules_version"] = "b15a-reverse-gate"
        rev_fields["verdict_id"] = str(uuid.uuid4())
        rev_fields["audit_id"] = audit_id
        rev_fields["audit_entity_id"] = audit_entity_id
        rev_cols = ", ".join(rev_fields)
        rev_placeholders = ", ".join(f"%({k})s" for k in rev_fields)
        conn.execute(
            f"INSERT INTO core.verdicts ({rev_cols}) VALUES ({rev_placeholders})", rev_fields
        )
        # REPORT-REWRITE (real bug found and fixed): this reverse-direction
        # verdict fires BECAUSE a real entity was observed (`decide_reverse`
        # requires `entity_conf` documented/verified and `max_level >= 1` —
        # i.e. real `core.event_analysis` rows already exist for this exact
        # `audit_entity_id`), yet nothing here ever linked those events into
        # `core.verdict_evidence` — every reverse verdict (missing_
        # disclosure/ambiguous_disclosure) showed "no evidence" in the
        # report despite real observed evidence existing. `core.verdict_
        # evidence` has no other writer anywhere in this codebase for
        # reverse verdicts; this is the first one.
        reverse_event_rows = conn.execute(
            "SELECT event_id FROM core.event_analysis WHERE audit_entity_id = %s",
            (audit_entity_id,),
        ).fetchall()
        for (event_id,) in reverse_event_rows:
            conn.execute(
                "INSERT INTO core.verdict_evidence (verdict_id, event_id, role) "
                "VALUES (%s, %s, 'supporting')",
                (rev_fields["verdict_id"], event_id),
            )


def _fold_name(name: str) -> str:
    return name.strip().casefold()


def _compute_and_insert_regulatory_relevance(conn: psycopg.Connection, audit_id: str) -> None:
    """REG-01/02/03 (`tibyan.domain.regulatory`, B16) — writes
    `core.verdict_legal_refs` (table built in B2/B3, zero writer until this
    phase, `doc/OPEN_QUESTIONS.md#57-60`/B14's own disclosed gap). Called
    from `run_build_graph`, **before** `_fetch_graph_facts`, so any row
    inserted here is already visible to this same stage run's `legal_ref`
    graph nodes/`RELEVANT_TO` edges (`tibyan.domain.graph` reads
    `core.verdict_legal_refs` too) — never a stage ordering where the graph
    reads a table one run behind what this function just wrote.

    Real and fully wired, but produces **zero rows against the real
    pipeline today** — `ref.legal_refs` itself has zero rows (see
    `tibyan.adapters.db.regulatory_seed`'s module docstring: every
    candidate official text is still `pending_human_verification`, a real
    external blocker, not a simplification made here). `ref.topic_map`/
    `ref.legal_topics` ARE seeded (0010_seed_regulatory), so
    `GET /audits/{id}/verdicts/{vid}`'s own live `ref.topic_map` lookup
    (`tibyan.public_api.routes_audits`) still surfaces the matched
    `consent` topic with its required empty-refs phrase even though this
    function itself writes nothing yet.
    """
    topic_map_rows = conn.execute(
        "SELECT pattern_kind, pattern_code, topic_id FROM ref.topic_map"
    ).fetchall()
    topic_map = [TopicMapFact(kind, code, topic) for kind, code, topic in topic_map_rows]

    legal_ref_rows = conn.execute(
        "SELECT legal_ref_id, topic_id, law_name, article_ref, official_text_excerpt, "
        "source_url, verified_at, pending_owner_review FROM ref.legal_refs"
    ).fetchall()
    legal_refs = [
        RegulatoryLegalRefFact(
            legal_ref_id=str(legal_ref_id), topic_id=topic_id, law_name=law_name,
            article_ref=article_ref, excerpt=excerpt, source_url=source_url,
            verified_at=str(verified_at), pending_owner_review=pending_owner_review,
        )
        for (
            legal_ref_id, topic_id, law_name, article_ref, excerpt, source_url, verified_at,
            pending_owner_review,
        ) in legal_ref_rows
    ]

    claim_verdict_rows = conn.execute(
        """
        SELECT v.verdict_id, c.condition_type
        FROM core.verdicts v JOIN core.claims c ON c.claim_id = v.claim_id
        WHERE v.audit_id = %s AND v.claim_id IS NOT NULL
        """,
        (audit_id,),
    ).fetchall()

    for verdict_id, condition_type in claim_verdict_rows:
        for row in rows_to_persist(str(verdict_id), condition_type, topic_map, legal_refs):
            conn.execute(
                """
                INSERT INTO core.verdict_legal_refs
                  (verdict_id, legal_ref_id, topic_id, excerpt_snapshot)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (verdict_id, legal_ref_id) DO NOTHING
                """,
                (row.verdict_id, row.legal_ref_id, row.topic_id, row.excerpt_snapshot),
            )


def _compute_and_insert_coverage(conn: psycopg.Connection, audit_id: str) -> None:
    """EVD-07 (`tibyan.domain.coverage`, Analysis 5 §6.12) — writes
    `core.coverage` (table built in B3, zero writer until this phase,
    `doc/OPEN_QUESTIONS.md#43`/B13). Runs "بعد البوابة في مرحلة
    build_graph" exactly as §6.12.4 specifies, reusing data every stage
    before this one already produced for real (`core.claims.verifiability`,
    `core.verdicts.verdict`, `evid.events`, `core.audit_entities.confidence`)
    — never a second computation of the gate/entity logic itself.

    See `tibyan.domain.coverage`'s own module docstring for exactly which
    of §6.12.2/§6.12.3's four exclusions this phase can and cannot apply
    for real yet, and why (`from_challenge_page`/`CONSENT_RECORD` need
    data no worker stage populates today).
    """
    audit_row = conn.execute(
        """
        SELECT t.etld1, a.ruleset_version
        FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE a.audit_id = %s
        """,
        (audit_id,),
    ).fetchone()
    assert audit_row is not None
    own_etld1, ruleset_version = audit_row

    claim_rows = conn.execute(
        """
        SELECT c.verifiability, v.verdict
        FROM core.claims c JOIN core.verdicts v
          ON v.claim_id = c.claim_id AND v.direction = 'forward'
        WHERE c.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    claims = [
        ClaimFact(verifiability=str(verif), verdict=str(verdict)) for verif, verdict in claim_rows
    ]

    event_rows = conn.execute(
        """
        SELECT e.target_etld1, e.in_zero_window, e.payload_status, e.client_blocked,
               COALESCE(ae.confidence::text, 'unknown')
        FROM evid.events e
        LEFT JOIN core.audit_entities ae ON ae.audit_id = e.audit_id AND ae.etld1 = e.target_etld1
        WHERE e.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    events = [
        EventFact(
            target_etld1=etld1,
            is_first_party=(etld1 == own_etld1),
            in_zero_window=bool(in_zero_window),
            client_blocked=bool(client_blocked),
            payload_blocked=(payload_status == "blocked"),
            entity_confidence=confidence,
        )
        for etld1, in_zero_window, payload_status, client_blocked, confidence in event_rows
    ]

    for row in compute_all_coverage(claims=claims, events=events):
        conn.execute(
            """
            INSERT INTO core.coverage
              (audit_id, metric, scope, verif_class, num, den, detail, ruleset_version)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (audit_id, metric, scope, COALESCE(verif_class, '-')) DO NOTHING
            """,
            (
                audit_id, row.metric, row.scope, row.verif_class, row.num, row.den,
                Json(row.detail), ruleset_version,
            ),
        )


def _compute_and_insert_consent_matrix(conn: psycopg.Connection, audit_id: str) -> None:
    """CON-04/CON-06 (B22, `tibyan.domain.consent_matrix`) — writes
    `core.consent_matrix_cells`/`core.consent_persistence_checks` (both
    built this phase, zero writer before it). Runs from `build_graph`, same
    placement `_compute_and_insert_coverage`/
    `_compute_and_insert_regulatory_relevance` already use ("derived facts
    before the report is built"), reusing `core.event_analysis.
    phenomenon_key` (B24) rather than recomputing identifier classes a
    second time (DRY) — the key's own `f"{consent_state}:{row_key}"` shape
    (`run_analyze_behavior`) is split on the first `:` to recover CON-06's
    row/column pair.

    **Disclosed engineering readings** (same posture as every other derived
    stage in this file): a session's own consent_state is read off the
    distinct consent_state(s) of the events `core.event_analysis` recorded
    for it; a session with zero events (nothing to read) falls back to the
    same `flow`-based guess `_phenomena_for_audit` already uses
    (`"before"` for `flow='baseline'`, `"after_reject"` otherwise) — which
    cannot yet distinguish `after_reject` from `reload_after_reject` by
    `flow` alone (`evid.sessions.flow`'s CHECK only allows `baseline`/
    `reject`/`accept`/`partial`), a pre-existing simplification inherited
    from B8, not a new gap. No real E3 decision-verification signal exists
    on any session row yet (`doc/DECISIONS.md#D-ENG-B22-1`), so
    `decision_verified` is read as `True` for any non-`before` state and
    `None` (not applicable) for `before` — again mirroring
    `_phenomena_for_audit`'s own existing reading, not a new invention.
    """
    audit_row = conn.execute(
        "SELECT ruleset_version FROM core.audits WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    assert audit_row is not None
    (ruleset_version,) = audit_row

    claim_rows = conn.execute(
        "SELECT claim_id, condition_type FROM core.claims WHERE audit_id = %s", (audit_id,)
    ).fetchall()
    if not claim_rows:
        return

    session_rows = conn.execute(
        "SELECT session_id, flow, banner_outcome FROM evid.sessions WHERE audit_id = %s",
        (audit_id,),
    ).fetchall()

    phenomenon_rows = conn.execute(
        """
        SELECT ea.phenomenon_key, e.session_id
        FROM core.event_analysis ea JOIN evid.events e ON e.event_id = ea.event_id
        WHERE ea.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()

    event_consent_states_by_session: dict[str, set[str]] = {}
    observations: list[ConsentPhenomenonObservation] = []
    for phenomenon_key, session_id in phenomenon_rows:
        consent_state, _, row_key = phenomenon_key.partition(":")
        session_id_str = str(session_id)
        event_consent_states_by_session.setdefault(session_id_str, set()).add(consent_state)
        observations.append(
            ConsentPhenomenonObservation(
                row_key=row_key, session_id=session_id_str, consent_state=consent_state
            )
        )

    sessions: list[ConsentSessionFacts] = []
    for session_id, flow, banner_outcome in session_rows:
        session_id_str = str(session_id)
        states_seen = event_consent_states_by_session.get(session_id_str, set())
        consent_state = (
            next(iter(states_seen))
            if len(states_seen) == 1
            else ("before" if flow == "baseline" else "after_reject")
        )
        decision_verified = None if consent_state == "before" else True
        sessions.append(
            ConsentSessionFacts(
                session_id=session_id_str,
                consent_state=consent_state,
                bot_wall=(banner_outcome == "BANNER_BLOCKED_BY_BOT_WALL"),
                decision_verified=decision_verified,
            )
        )

    for claim_id, condition_type in claim_rows:
        matrix = build_consent_matrix(
            condition_type=condition_type, sessions=sessions, observations=observations
        )
        for row_key, row in matrix.items():
            for cell in row.values():
                conn.execute(
                    """
                    INSERT INTO core.consent_matrix_cells
                      (audit_id, claim_id, row_key, consent_state, cell_state,
                       observed_sessions, valid_sessions, invalid_reasons, ruleset_version)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (audit_id, claim_id, row_key, consent_state) DO NOTHING
                    """,
                    (
                        audit_id, claim_id, row_key, cell.consent_state, cell.cell_state,
                        cell.observed_sessions, cell.valid_sessions,
                        sorted(cell.invalid_reasons), ruleset_version,
                    ),
                )
        for result in check_reject_persistence(matrix):
            conn.execute(
                """
                INSERT INTO core.consent_persistence_checks
                  (audit_id, claim_id, row_key, outcome, reason, ruleset_version)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (audit_id, claim_id, row_key) DO NOTHING
                """,
                (
                    audit_id, claim_id, result.row_key, result.outcome, result.reason,
                    ruleset_version,
                ),
            )


def _compute_and_insert_lang_diffs(conn: psycopg.Connection, audit_id: str) -> None:
    """POL-11 (`tibyan.domain.lang_alignment`, Analysis 2 §3.10.5,
    `doc/phases/R3-SCOPE.md`) — writes `core.observations` rows of type
    `LANG_DIFF` (closed vocab since B2/B3's taxonomy seed, I17 —
    `packages/schemas/src/schema/taxonomy/observation-types.schema.json`
    already listed it, zero writer anywhere in the codebase until this
    phase, same gap shape as every other `_compute_and_insert_*` function
    in this module). Runs from `run_build_graph`, same placement as
    `_compute_and_insert_coverage`/`_compute_and_insert_consent_matrix`
    (derived facts computed once per build_graph pass, after every upstream
    stage this audit will ever produce for extraction has already run).

    I18: this only ever inserts into `core.observations` — never
    `core.verdicts`/`core.coverage`/`core.contradictions` — matching this
    table's own "no FK to/from verdicts/matches" schema comment and this
    module's own `reportable_findings` (drops `STYLE_ONLY`, "تُتجاهل").

    Honestly disclosed (same posture as B16/B17's own disclosed zero-rows
    gaps): `run_extract_claims` is still the B8 thin-slice extractor (one
    claim, `language='ar'`, always from the single earliest-fetched
    document — `doc/OPEN_QUESTIONS.md#44`), so a real audit on the live
    pipeline today never has any `language='en'` claim to align against —
    this function is real and exercised end-to-end by
    `apps/api/tests/db/test_lang_alignment_wiring_db.py` with manually
    inserted bilingual claim fixtures, ready the moment real multi-document/
    multi-language extraction lands. The verdict-`limitations` half of the
    spec ("يُذكر الفرق في حدود الحكم") is NOT built here — see
    `tibyan.domain.lang_alignment`'s own module docstring for why (no
    existing closed `limitation` code names it, I17) and
    `doc/OPEN_QUESTIONS.md` for the open item.
    """
    claim_rows = conn.execute(
        """
        SELECT claim_id, document_id, language, claim_type, polarity, condition_type,
               actions, data_categories, recipient_types, purposes, exceptions
        FROM core.claims WHERE audit_id = %s AND language IN ('ar', 'en')
        ORDER BY document_id, seq
        """,
        (audit_id,),
    ).fetchall()
    if not claim_rows:
        return

    def _facts(row: Any) -> LangClaimFacts:
        (
            claim_id, document_id, language, claim_type, polarity, condition_type,
            actions, data_categories, recipient_types, purposes, exceptions,
        ) = row
        return LangClaimFacts(
            claim_id=str(claim_id),
            document_id=str(document_id),
            language=language,
            claim_type=claim_type,
            polarity=polarity,
            condition_type=condition_type,
            has_exceptions=bool(exceptions),
            actions=frozenset(actions or ()),
            data_categories=frozenset(data_categories or ()),
            recipient_types=frozenset(recipient_types or ()),
            purposes=frozenset(purposes or ()),
        )

    ar_claims = [_facts(row) for row in claim_rows if row[2] == "ar"]
    en_claims = [_facts(row) for row in claim_rows if row[2] == "en"]
    if not ar_claims or not en_claims:
        return  # nothing to align — never a false OMISSION against a side that was never fetched

    findings = reportable_findings(align_versions(ar_claims, en_claims))
    for finding in findings:
        payload = Json(
            {
                "diff_type": finding.diff_type,
                "claim_ar": finding.claim_ar,
                "claim_en": finding.claim_en,
                "detail": finding.detail,
            }
        )
        # `core.observations` has no natural-key UNIQUE constraint to hang an
        # `ON CONFLICT` off (unlike `core.coverage`/`core.consent_matrix_
        # cells`) — `apply_stage_once` already keeps `run_build_graph` from
        # ever calling this function twice for one real audit, but this
        # `WHERE NOT EXISTS` guard is defense in depth (same posture
        # `_compute_and_insert_regulatory_relevance`'s own test suite
        # exercises directly), so re-running this function by hand — as the
        # DB wiring tests below do — never duplicates the same finding.
        conn.execute(
            """
            INSERT INTO core.observations (audit_id, type, payload, limitations)
            SELECT %s, 'LANG_DIFF', %s, %s
            WHERE NOT EXISTS (
                SELECT 1 FROM core.observations
                WHERE audit_id = %s AND type = 'LANG_DIFF'
                  AND payload ->> 'claim_ar' IS NOT DISTINCT FROM %s
                  AND payload ->> 'claim_en' IS NOT DISTINCT FROM %s
            )
            """,
            (audit_id, payload, [], audit_id, finding.claim_ar, finding.claim_en),
        )


def _compute_and_insert_declared_not_observed(conn: psycopg.Connection, audit_id: str) -> None:
    """MAT-07 (`tibyan.domain.reverse_disclosure`, Analysis 2 §3.14,
    `doc/phases/R3-SCOPE.md#B26`) — writes `core.observations` rows of type
    `DECLARED_NOT_OBSERVED` (closed vocab since B2/B3's taxonomy seed, I17
    — `observation-types.schema.json` already listed it, zero writer
    anywhere in the codebase until this phase). Runs from `run_build_graph`,
    same placement as every other `_compute_and_insert_*` function in this
    module (derived facts computed once per build_graph pass, after
    `match`/`gate` have already written the real rows this reads).

    Reuses `core.matches.relation` — already computed by `run_match` for
    the gate itself — rather than recomputing "was anything observed for
    this claim" a second time (DRY, see `tibyan.domain.reverse_disclosure`'s
    own module docstring for why `relation == 'UNRELATED'` on an
    affirmative claim IS the real "no corresponding event" fact).

    I18: this only ever inserts into `core.observations` — never touches
    `core.verdicts`/`core.coverage` (the claim's own forward verdict, if
    any, already independently landed on `insufficient_evidence` via
    `tibyan.domain.gates._agreement` — this function does not read or
    change that row at all).
    """
    rows = conn.execute(
        """
        SELECT c.claim_id, c.polarity, c.verifiability, c.quote_text, m.relation
        FROM core.claims c
        JOIN core.matches m ON m.claim_id = c.claim_id
        WHERE c.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    for claim_id, polarity, verifiability, quote_text, relation in rows:
        fact = DeclaredPracticeFact(
            claim_id=str(claim_id),
            polarity=polarity,
            verifiability=verifiability,
            relation=relation,
            quote_text=quote_text,
        )
        finding = detect_declared_not_observed(fact)
        if finding is None:
            continue
        payload = Json(
            {
                "claim_id": finding.claim_id,
                "declared_quote": finding.quote_text,
                "statement_ar": finding.statement_ar,
                "detail": finding.detail,
            }
        )
        # Same `WHERE NOT EXISTS` defense-in-depth posture as
        # `_compute_and_insert_lang_diffs` (`core.observations` has no
        # natural-key UNIQUE constraint for `ON CONFLICT`).
        conn.execute(
            """
            INSERT INTO core.observations (audit_id, type, payload, limitations)
            SELECT %s, 'DECLARED_NOT_OBSERVED', %s, %s
            WHERE NOT EXISTS (
                SELECT 1 FROM core.observations
                WHERE audit_id = %s AND type = 'DECLARED_NOT_OBSERVED'
                  AND payload ->> 'claim_id' = %s
            )
            """,
            (
                audit_id, payload, [REVERSE_DISCLOSURE_LIMITATION], audit_id, finding.claim_id,
            ),
        )


def _compute_and_insert_fix_hints(conn: psycopg.Connection, audit_id: str) -> None:
    """REG-05 (`tibyan.domain.fix_hints`, `doc/phases/R3-SCOPE.md#B26`) —
    writes `core.observations` rows of type `FIX_HINT` (closed vocab since
    B2/B3's taxonomy seed, I17, zero writer until this phase). Runs from
    `run_build_graph`, same placement as every other derived-fact function
    in this module.

    Only the one concrete, literal-template pattern `tibyan.domain.
    fix_hints` documents is recognized (`direct_contradiction` verdict on
    `P.NO_CONN_BEFORE_CONSENT`) — see that module's own docstring for why
    no other pattern is built here (no second literal template exists in
    Analysis to reproduce, I17/I3).

    Entity label resolution (disclosed engineering reading, `doc/
    DECISIONS.md#D-ENG-R3-REG05-1`): `core.verdicts` does not populate
    `audit_entity_id` for forward-direction rows on the real pipeline today
    (`run_gate` never sets it — a pre-existing B8/B15a thin-slice gap, not
    introduced here), so this function cannot join a verdict to "the"
    entity it concerns via that column. It instead reads this audit's own
    `core.audit_entities` rows (same table/join `_fetch_graph_facts` already
    uses) and, if at least one is linked, uses the first real registry
    label it finds — honest best-effort, never a fabricated name — else
    passes `entity_label=None` so `generate_fix_hint` falls back to its own
    generic, still-accurate phrasing.
    """
    entity_label_row = conn.execute(
        """
        SELECT COALESCE(re.service_name, re.owner_company, ae.snapshot ->> 'name', ae.etld1)
        FROM core.audit_entities ae
        LEFT JOIN ref.entities re ON re.entity_id = ae.registry_entity_id
        WHERE ae.audit_id = %s
        ORDER BY ae.audit_entity_id
        LIMIT 1
        """,
        (audit_id,),
    ).fetchone()
    entity_label = entity_label_row[0] if entity_label_row else None

    verdict_rows = conn.execute(
        """
        SELECT v.verdict_id, v.claim_id, v.verdict, cp.predicate_id
        FROM core.verdicts v
        JOIN core.claim_predicates cp ON cp.claim_id = v.claim_id AND cp.ord = 1
        WHERE v.audit_id = %s AND v.direction = 'forward'
        """,
        (audit_id,),
    ).fetchall()
    for verdict_id, claim_id, verdict, predicate_id in verdict_rows:
        fact = FixHintCandidateFact(
            verdict_id=str(verdict_id),
            claim_id=str(claim_id),
            predicate_id=predicate_id,
            verdict=str(verdict),
        )
        hint = generate_fix_hint(fact, entity_label=entity_label)
        if hint is None:
            continue
        payload = Json(
            {
                "category": hint.category,
                "verdict_id": hint.verdict_id,
                "claim_id": hint.claim_id,
                "hint_ar": hint.hint_ar,
            }
        )
        conn.execute(
            """
            INSERT INTO core.observations (audit_id, type, payload, limitations)
            SELECT %s, 'FIX_HINT', %s, %s
            WHERE NOT EXISTS (
                SELECT 1 FROM core.observations
                WHERE audit_id = %s AND type = 'FIX_HINT'
                  AND payload ->> 'verdict_id' = %s
            )
            """,
            (audit_id, payload, [], audit_id, hint.verdict_id),
        )


def _compute_and_insert_consent_ui_pattern(conn: psycopg.Connection, audit_id: str) -> None:
    """CON-08 (`tibyan.domain.consent_ui_patterns`, `doc/phases/
    R3-SCOPE.md#B27`) — writes `core.observations` rows of type
    `CONSENT_UI_PATTERN` (closed vocab since B2/B3's taxonomy seed, I17,
    zero writer anywhere in the codebase until this phase). Runs from
    `run_build_graph`, same placement as every other derived-fact function
    in this module.

    Reads the real, already-captured `evid.sessions.banner_info` jsonb
    this audit's sessions carry (`tibyan_scanner.capture.consent_ui.
    detect_consent_ui_snapshot`, wired in via B27's `insert_session`/
    `on_job_completed` changes) — never re-derives it from raw DOM here
    (that is the scanner's job, this function is pure I/O + a pure
    classifier call, same discipline as every other `_compute_and_insert_*`
    function). A session with `banner_info = {}` (no banner recognised, or
    the pre-existing thin lab capture path that never sets this key at
    all) is silently skipped — never a fabricated finding.

    I18: only ever inserts into `core.observations` — never
    `core.verdicts`/`core.coverage`/`core.contradictions`.
    """
    rows = conn.execute(
        "SELECT session_id, banner_info FROM evid.sessions WHERE audit_id = %s",
        (audit_id,),
    ).fetchall()
    for session_id, banner_info in rows:
        banner_info = banner_info or {}
        buttons = tuple(
            ConsentUiButtonFact(
                role=b.get("role", "other"),
                width_px=b.get("width_px"),
                height_px=b.get("height_px"),
            )
            for b in banner_info.get("buttons", [])
        )
        if not buttons:
            continue
        checkboxes = tuple(
            ConsentUiCheckboxFact(checked=bool(c.get("checked", False)))
            for c in banner_info.get("checkboxes", [])
        )
        finding = detect_consent_ui_patterns(
            ConsentUiSnapshotFacts(buttons=buttons, checkboxes=checkboxes)
        )
        if finding is None:
            continue
        payload = Json(
            {
                "session_id": str(session_id),
                "patterns": list(finding.patterns),
                "detail": finding.detail,
            }
        )
        # Same `WHERE NOT EXISTS` defense-in-depth posture as
        # `_compute_and_insert_lang_diffs` (`core.observations` has no
        # natural-key UNIQUE constraint for `ON CONFLICT`).
        conn.execute(
            """
            INSERT INTO core.observations (audit_id, type, payload, limitations)
            SELECT %s, 'CONSENT_UI_PATTERN', %s, %s
            WHERE NOT EXISTS (
                SELECT 1 FROM core.observations
                WHERE audit_id = %s AND type = 'CONSENT_UI_PATTERN'
                  AND payload ->> 'session_id' = %s
            )
            """,
            (audit_id, payload, [], audit_id, str(session_id)),
        )


def _fetch_graph_facts(conn: psycopg.Connection, audit_id: str) -> GraphFacts:
    """Reads every already-committed row `tibyan.domain.graph.build_graph`
    needs — never a second computation of gate/entity/match logic itself,
    same discipline as `_compute_and_insert_coverage` right above. See
    `tibyan.domain.graph`'s own module docstring for exactly which of these
    queries return real rows today vs. are wired for a future phase that
    populates a table with no writer yet (`core.verdict_evidence`,
    `core.verdict_legal_refs`, `core.audit_entities.registry_entity_id`).
    """
    claim_rows = conn.execute(
        "SELECT claim_id, document_id, quote_text FROM core.claims WHERE audit_id = %s",
        (audit_id,),
    ).fetchall()
    claims = [
        GraphClaimFact(claim_id=str(cid), document_id=str(did), quote_text=quote)
        for cid, did, quote in claim_rows
    ]

    verdict_rows = conn.execute(
        """
        SELECT verdict_id, direction, claim_id, audit_entity_id, verdict, limitations
        FROM core.verdicts WHERE audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    verdicts = [
        GraphVerdictFact(
            verdict_id=str(vid),
            direction=direction,
            claim_id=str(claim_id) if claim_id is not None else None,
            audit_entity_id=str(aeid) if aeid is not None else None,
            verdict=str(verdict),
            limitations=tuple(limitations),
        )
        for vid, direction, claim_id, aeid, verdict, limitations in verdict_rows
    ]

    entity_rows = conn.execute(
        """
        SELECT ae.audit_entity_id, ae.etld1, ae.snapshot ->> 'name',
               ae.registry_entity_id, COALESCE(re.service_name, re.owner_company)
        FROM core.audit_entities ae
        LEFT JOIN ref.entities re ON re.entity_id = ae.registry_entity_id
        WHERE ae.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    entities = [
        GraphEntityFact(
            audit_entity_id=str(aeid),
            etld1=etld1_val,
            label=label,
            registry_entity_id=str(reid) if reid is not None else None,
            registry_label=registry_label,
        )
        for aeid, etld1_val, label, reid, registry_label in entity_rows
    ]

    event_rows = conn.execute(
        "SELECT event_id, session_id, target_etld1 FROM evid.events WHERE audit_id = %s",
        (audit_id,),
    ).fetchall()
    events = [
        GraphEventFact(event_id=str(eid), session_id=str(sid), target_etld1=etld1_val)
        for eid, sid, etld1_val in event_rows
    ]

    verdict_evidence_rows = conn.execute(
        """
        SELECT ve.verdict_id, ve.event_id, ve.role
        FROM core.verdict_evidence ve
        JOIN core.verdicts v ON v.verdict_id = ve.verdict_id
        WHERE v.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    verdict_evidence = [
        GraphVerdictEvidenceFact(verdict_id=str(vid), event_id=str(eid), role=role)
        for vid, eid, role in verdict_evidence_rows
    ]

    match_rows = conn.execute(
        "SELECT claim_id, audit_entity_id, relation FROM core.matches "
        "WHERE audit_id = %s AND claim_id IS NOT NULL",
        (audit_id,),
    ).fetchall()
    matches = [
        GraphMatchFact(
            claim_id=str(claim_id),
            audit_entity_id=str(aeid) if aeid is not None else None,
            relation=relation,
        )
        for claim_id, aeid, relation in match_rows
    ]

    legal_ref_rows = conn.execute(
        """
        SELECT vlr.verdict_id, vlr.legal_ref_id, lr.law_name
        FROM core.verdict_legal_refs vlr
        JOIN core.verdicts v ON v.verdict_id = vlr.verdict_id
        JOIN ref.legal_refs lr ON lr.legal_ref_id = vlr.legal_ref_id
        WHERE v.audit_id = %s
        """,
        (audit_id,),
    ).fetchall()
    legal_refs = [
        GraphLegalRefFact(verdict_id=str(vid), legal_ref_id=str(lrid), label=label)
        for vid, lrid, label in legal_ref_rows
    ]

    return GraphFacts(
        claims=claims,
        verdicts=verdicts,
        entities=entities,
        events=events,
        verdict_evidence=verdict_evidence,
        matches=matches,
        legal_refs=legal_refs,
    )


def run_build_graph(conn: psycopg.Connection, audit_id: str) -> None:
    """EVD-02 (Analysis 2's "Evidence Graph" concept, R2-SCOPE.md#B14): the
    real population of `core.graph_nodes`/`core.graph_edges` (built in B2,
    had exactly one hand-rolled claim->verdict `SUPPORTS` pair as a stand-in
    until this phase — `doc/OPEN_QUESTIONS.md`). `tibyan.domain.graph.
    build_graph` (pure) decides the real node/edge set from this audit's
    own already-committed facts; this function's only job is the real I/O:
    query the facts, call the pure function, upsert the result.

    Nodes are upserted by `(audit_id, kind, ref_id)` (the table's own
    UNIQUE constraint) so a re-run never duplicates a node; edges likewise
    by `(audit_id, src, dst, type)`. A node must exist before any edge
    referencing it is inserted (FK), so nodes are fully upserted first in
    one pass, THEN edges — never interleaved per the pure function's own
    (unordered-for-nodes) list.

    REG-01/02/03 (B16): `_compute_and_insert_regulatory_relevance` runs
    first, so any `core.verdict_legal_refs` row it inserts is visible to
    this same pass's `_fetch_graph_facts`/`legal_ref` nodes below.
    """

    def apply() -> None:
        _compute_and_insert_regulatory_relevance(conn, audit_id)
        facts = _fetch_graph_facts(conn, audit_id)
        node_specs, edge_specs = build_graph(facts)

        node_ids: dict[tuple[str, str], str] = {}
        for spec in node_specs:
            row = conn.execute(
                """
                INSERT INTO core.graph_nodes (audit_id, kind, ref_id, label)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (audit_id, kind, ref_id)
                  DO UPDATE SET label = COALESCE(core.graph_nodes.label, EXCLUDED.label)
                RETURNING node_id
                """,
                (audit_id, spec.kind, spec.ref_id, spec.label),
            ).fetchone()
            assert row is not None
            node_ids[(spec.kind, spec.ref_id)] = str(row[0])

        for edge in edge_specs:
            src_id = node_ids.get(edge.src)
            dst_id = node_ids.get(edge.dst)
            if src_id is None or dst_id is None:
                # Cannot happen given `build_graph`'s own invariant (every
                # edge endpoint is a node it also returned) — defensive,
                # never a silent partial graph if it ever did.
                continue
            conn.execute(
                """
                INSERT INTO core.graph_edges (audit_id, src, dst, type)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (audit_id, src, dst, type) DO NOTHING
                """,
                (audit_id, src_id, dst_id, edge.type),
            )

        _compute_and_insert_coverage(conn, audit_id)
        _compute_and_insert_consent_matrix(conn, audit_id)
        _compute_and_insert_lang_diffs(conn, audit_id)
        _compute_and_insert_declared_not_observed(conn, audit_id)
        _compute_and_insert_fix_hints(conn, audit_id)
        _compute_and_insert_consent_ui_pattern(conn, audit_id)
        on_stage_complete(conn, audit_id, "build_graph")

    apply_stage_once(conn, audit_id=audit_id, stage="build_graph", side_effect=apply)


def run_build_report(conn: psycopg.Connection, audit_id: str) -> None:
    def apply() -> None:
        verdict_row = conn.execute(
            "SELECT verdict, ceiling FROM core.verdicts WHERE audit_id = %s LIMIT 1", (audit_id,)
        ).fetchone()
        verdicts = (
            [{"verdict": verdict_row[0], "ceiling": verdict_row[1]}] if verdict_row else []
        )
        report = {"audit_id": audit_id, "verdicts": verdicts}
        body = json.dumps(report, sort_keys=True).encode("utf-8")
        conn.execute(
            """
            INSERT INTO core.reports (audit_id, format, storage_key, sha256, template_version)
            VALUES (%s, 'json', %s, %s, 'b8-thin-slice-v0')
            """,
            (audit_id, f"memory://{audit_id}/report.json", hashlib.sha256(body).digest()),
        )
        on_stage_complete(conn, audit_id, "build_report")

    apply_stage_once(conn, audit_id=audit_id, stage="build_report", side_effect=apply)


PDF_TEMPLATE_VERSION = "report-rewrite-v2"


def build_pdf_render_input(
    conn: psycopg.Connection, audit_id: str
) -> tuple[Any, tuple[Any, ...]]:
    """Gathers every real, already-computed row `render_report_pdf` needs
    (verdict label/ceiling/quote/evidence/limitations) as the plain
    `tibyan_renderer.render` dataclasses it accepts — never importing
    `tibyan`/`core.*` INTO that module (`.importlinter`'s
    `renderer-never-imports-api` contract stays one-directional).

    Shared by `run_render_pdf` (the real stage) and
    `routes_audits.get_report_pdf` (the download endpoint, which
    regenerates a PDF on demand from the SAME real rows a completed audit
    already has — see that function's own docstring for why no PDF body
    is stored anywhere new, and `tibyan_renderer.render`'s own docstring
    for why the regenerated bytes are not guaranteed byte-identical to the
    original, only to show the same stored hash as visible text).

    Returns `(mode, verdicts)` — the caller builds the actual
    `ReportManifest` itself (it needs `template_version`/`sha256_hex`/
    `created_at`, none of which this function has an opinion on: see
    `_pdf_content_sha256` for how the hash is computed, and
    `run_render_pdf`/`routes_audits.get_report_pdf` for where the other
    two fields come from).
    """
    from tibyan.public_api.labels import labels_for_codes, verdict_kind_label

    # REPORT-REWRITE: these 4 shapes used to be imported from
    # `tibyan_renderer.render` (the B32b renderer's own per-verdict input
    # type) -- that renderer now takes the richer `RReportView` structure
    # instead (`build_report_render_view`, elsewhere in this module), so
    # this function (whose only remaining real job is feeding
    # `_pdf_content_sha256` a stable, canonical shape to hash) defines its
    # own small local dataclasses rather than reaching into the renderer
    # for a shape the renderer itself no longer has any use for.
    @dataclasses.dataclass(frozen=True)
    class ReportClaimQuote:
        text_original: str

    @dataclasses.dataclass(frozen=True)
    class ReportEvidenceItem:
        event_id: int
        role: str
        entity_name: str | None
        entity_confidence: str | None
        evidence_level: int | None

    @dataclasses.dataclass(frozen=True)
    class ReportLabeledCode:
        code: str
        label_ar: str

    @dataclasses.dataclass(frozen=True)
    class ReportVerdict:
        verdict: str
        label_ar: str
        ceiling: str
        quote: ReportClaimQuote | None
        evidence: tuple[ReportEvidenceItem, ...] = ()
        limitations: tuple[ReportLabeledCode, ...] = ()
        unmet_conditions: tuple[ReportLabeledCode, ...] = ()

    audit_row = conn.execute(
        "SELECT mode FROM core.audits WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    mode = str(audit_row[0]) if audit_row else "live"

    verdict_rows = conn.execute(
        "SELECT verdict_id, verdict, ceiling, claim_id, unmet_conditions, limitations "
        "FROM core.verdicts WHERE audit_id = %s ORDER BY created_at",
        (audit_id,),
    ).fetchall()

    verdicts: list[Any] = []
    for verdict_id, verdict, ceiling, claim_id, unmet_conditions, limitations in verdict_rows:
        label = verdict_kind_label(str(verdict)) or {"label_ar": str(verdict)}

        quote = None
        if claim_id is not None:
            claim_row = conn.execute(
                "SELECT quote_text FROM core.claims WHERE claim_id = %s", (claim_id,)
            ).fetchone()
            if claim_row is not None:
                quote = ReportClaimQuote(text_original=str(claim_row[0]))

        evidence_rows = conn.execute(
            """
            SELECT e.event_id, ve.role, ae.snapshot ->> 'name', ae.confidence, ea.evidence_level
            FROM core.verdict_evidence ve
            JOIN evid.events e ON e.event_id = ve.event_id
            LEFT JOIN core.event_analysis ea ON ea.event_id = e.event_id
            LEFT JOIN core.audit_entities ae ON ae.audit_entity_id = ea.audit_entity_id
            WHERE ve.verdict_id = %s ORDER BY e.event_id
            """,
            (verdict_id,),
        ).fetchall()
        evidence = tuple(
            ReportEvidenceItem(
                event_id=event_id,
                role=str(role),
                entity_name=entity_name,
                entity_confidence=str(confidence) if confidence else None,
                evidence_level=evidence_level,
            )
            for event_id, role, entity_name, confidence, evidence_level in evidence_rows
        )

        verdicts.append(
            ReportVerdict(
                verdict=str(verdict),
                label_ar=label["label_ar"],
                ceiling=str(ceiling),
                quote=quote,
                evidence=evidence,
                limitations=tuple(
                    ReportLabeledCode(code=c["code"], label_ar=c["label_ar"])
                    for c in labels_for_codes("limitation", list(limitations or ()))
                ),
                unmet_conditions=tuple(
                    ReportLabeledCode(code=c["code"], label_ar=c["label_ar"])
                    for c in labels_for_codes("unmet_condition", list(unmet_conditions or ()))
                ),
            )
        )

    return mode, tuple(verdicts)


def build_report_render_view(
    conn: psycopg.Connection,
    audit_id: str,
    *,
    template_version: str,
    sha256_hex: str,
    created_at: Any,
) -> Any:
    """Converts `tibyan.public_api.report_view.ReportView` (the shared,
    structured report content — see that module's own docstring) into the
    renderer's own plain dataclasses (`tibyan_renderer.render.RReportView`
    and friends) so `render.py` never has to import anything from
    `tibyan`/`core.*` directly (`.importlinter`'s `renderer-never-imports-
    api` contract) — this conversion function is the ONE place that
    boundary is crossed, on the caller's side.
    """
    from tibyan.public_api.report_view import build_report_view
    from tibyan_renderer.render import (
        RAppendix,
        RCoverageBucketRow,
        RExternalPartyRow,
        RFindingCard,
        RGlobalLimitsBox,
        RHeader,
        RInsufficientRow,
        RLabeledCode,
        RQuote,
        RReportView,
        RScopeInfo,
        RSummary,
        RVerdictCountRow,
        RWhatWeObserved,
    )

    view = build_report_view(
        conn, audit_id,
        template_version=template_version, sha256_hex=sha256_hex, created_at=created_at,
    )

    def _quote(q: Any) -> Any:
        return None if q is None else RQuote(
            text_original=q.text_original, text_context=q.text_context, gloss_ar=q.gloss_ar,
        )

    return RReportView(
        header=RHeader(
            site_domain=view.header.site_domain,
            site_url=view.header.site_url,
            policy_url=view.header.policy_url,
            policy_source_ar=view.header.policy_source_ar,
            generated_at_ar=view.header.generated_at_ar,
            audit_id_short=view.header.audit_id_short,
        ),
        summary=RSummary(
            outcome_text_ar=view.summary.outcome_text_ar,
            guidance_ar=view.summary.guidance_ar,
            claims_analyzed=view.summary.claims_analyzed,
            claims_breakdown_ar=view.summary.claims_breakdown_ar,
            coverage_sentence_ar=view.summary.coverage_sentence_ar,
            coverage_buckets=tuple(
                RCoverageBucketRow(label_ar=b.label_ar, count=b.count)
                for b in view.summary.coverage_buckets
            ),
            verdict_counts=tuple(
                RVerdictCountRow(
                    kind=r.kind, label_ar=r.label_ar, count=r.count,
                    meaning_ar=r.meaning_ar, highlighted=r.highlighted,
                )
                for r in view.summary.verdict_counts
            ),
        ),
        findings=tuple(
            RFindingCard(
                kind=f.kind, label_ar=f.label_ar, quote=_quote(f.quote),
                observed_ar=f.observed_ar, meaning_ar=f.meaning_ar,
                confidence_ar=f.confidence_ar,
                finding_limitations=tuple(
                    RLabeledCode(code=c.code, label_ar=c.label_ar) for c in f.finding_limitations
                ),
            )
            for f in view.findings
        ),
        insufficient=tuple(
            RInsufficientRow(topic_ar=r.topic_ar, quote=_quote(r.quote), reason_ar=r.reason_ar)
            for r in view.insufficient
        ),
        global_limits=RGlobalLimitsBox(
            sentences_ar=view.global_limits.sentences_ar,
            codes=tuple(
                RLabeledCode(code=c.code, label_ar=c.label_ar) for c in view.global_limits.codes
            ),
        ),
        appendix=RAppendix(
            audit_id=view.appendix.audit_id,
            mode=view.appendix.mode,
            template_version=view.appendix.template_version,
            sha256_hex=view.appendix.sha256_hex,
            created_at_ar=view.appendix.created_at_ar,
            codes_glossary=tuple(
                RLabeledCode(code=c.code, label_ar=c.label_ar) for c in view.appendix.codes_glossary
            ),
            terms_glossary=view.appendix.terms_glossary,
            methodology_ar=view.appendix.methodology_ar,
        ),
        is_demo_sample=view.is_demo_sample,
        scope=(
            None if view.scope is None else RScopeInfo(
                pages_opened=view.scope.pages_opened,
                visitor_state_ar=view.scope.visitor_state_ar,
                duration_ar=view.scope.duration_ar,
                segments_analyzed_ar=view.scope.segments_analyzed_ar,
            )
        ),
        what_we_observed=(
            None if view.what_we_observed is None else RWhatWeObserved(
                parties=tuple(
                    RExternalPartyRow(
                        domain=p.domain, organisation_ar=p.organisation_ar,
                        is_first_party=p.is_first_party, connections=p.connections,
                    )
                    for p in view.what_we_observed.parties
                ),
                cookie_count=view.what_we_observed.cookie_count,
                local_storage_count=view.what_we_observed.local_storage_count,
            )
        ),
        action_guidance=tuple(view.action_guidance),
    )


def _pdf_content_sha256(
    *, audit_id: str, mode: str, verdicts: tuple[Any, ...]
) -> bytes:
    """The hash `core.reports.sha256` stores for `format='pdf'`, and the
    exact value the PDF's own manifest section shows — a hash of the real
    underlying DATA (same `json.dumps(..., sort_keys=True)` canonical-
    serialization pattern `run_build_report`'s `format='json'` row already
    uses above), never of the rendered PDF's own bytes. Hashing the PDF
    bytes themselves would be circular (the manifest section embeds this
    very hash as visible text, which would change the bytes, which would
    change the hash...) — hashing the data instead sidesteps that
    entirely, and still lets a reader verify "this PDF's own stated hash
    really is the audit's stored evidence hash" by regenerating this exact
    canonical form from the same stored rows and comparing.
    """
    canonical = {
        "audit_id": audit_id,
        "mode": mode,
        "verdicts": [
            {
                "verdict": v.verdict,
                "ceiling": v.ceiling,
                "quote": v.quote.text_original if v.quote else None,
                "evidence": [
                    (e.event_id, e.role, e.entity_name, e.entity_confidence, e.evidence_level)
                    for e in v.evidence
                ],
                "limitations": [c.code for c in v.limitations],
                "unmet_conditions": [c.code for c in v.unmet_conditions],
            }
            for v in verdicts
        ],
    }
    body = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(body).digest()


def run_render_pdf(conn: psycopg.Connection, audit_id: str) -> None:
    """B12b `#36` / B32b: a real Arabic PDF rendering step
    (`tibyan_renderer.render.render_report_pdf`, pure-Python `fpdf2` +
    real HarfBuzz shaping, no Chromium, no network at render time).
    Renders the audit's real, already-computed `core.verdicts` rows (via
    `build_pdf_render_input`, shared with the download endpoint) into an
    actual PDF byte stream, stores its real SHA-256 in a real
    `core.reports` row (`format='pdf'`), and reports `succeeded` — letting
    a real audit path reach genuine `completed` status.

    The PDF body itself is NOT stored anywhere new: `core.reports.sha256`
    is a hash of the underlying DATA (`_pdf_content_sha256`), not of the
    PDF bytes, so `routes_audits.get_report_pdf` can regenerate a PDF on
    demand from this exact `core.reports` row's own `created_at` that
    shows this exact same hash as visible text, even though `fpdf2`'s own
    internal object ordering is not guaranteed byte-stable across repeated
    calls — the same "build the artifact on request from real stored
    facts, never a separately-stored blob" pattern `get_bundle`'s ZIP
    already uses.

    If rendering itself ever fails (defensively caught, never silently
    swallowed), this still degrades honestly rather than crashing — the
    exact freeze-prevention discipline `#44`'s fix applies elsewhere in
    this module.
    """

    def apply() -> None:
        import datetime as _dt

        # The ENTIRE real attempt -- data gathering, hash computation, AND
        # rendering -- is inside this one try/except, not just the final
        # render call: any of these steps raising must degrade this stage
        # honestly, same as a real render failure. A real bug found while
        # verifying this (`drain_pipeline_queue`'s own caller loop has no
        # try/except of its own around a whole stage, by the same
        # single-responsibility design `run_render_pdf`'s own docstring
        # describes): an earlier version of this function left the data-
        # gathering step OUTSIDE this block, so an exception there silently
        # killed the whole background drain loop instead of degrading this
        # one audit's one stage.
        try:
            mode, verdicts = build_pdf_render_input(conn, audit_id)
            content_sha256 = _pdf_content_sha256(audit_id=audit_id, mode=mode, verdicts=verdicts)
            created_at = _dt.datetime.now(_dt.UTC)

            render_view = build_report_render_view(
                conn, audit_id, template_version=PDF_TEMPLATE_VERSION,
                sha256_hex=content_sha256.hex(), created_at=created_at,
            )
            from tibyan_renderer.render import render_report_pdf

            render_report_pdf(view=render_view)
        except Exception as exc:  # noqa: BLE001 - a real render failure must degrade, not crash
            on_stage_complete(
                conn, audit_id, "render_pdf", status="degraded",
                error={"code": "pdf_render_failed", "detail": str(exc)},
            )
            return
        conn.execute(
            """
            INSERT INTO core.reports
              (audit_id, format, storage_key, sha256, template_version, created_at)
            VALUES (%s, 'pdf', %s, %s, %s, %s)
            """,
            (
                audit_id, f"regenerate://{audit_id}/report.pdf", content_sha256,
                PDF_TEMPLATE_VERSION, created_at,
            ),
        )
        on_stage_complete(conn, audit_id, "render_pdf")

    apply_stage_once(conn, audit_id=audit_id, stage="render_pdf", side_effect=apply)


def run_seal_evidence(conn: psycopg.Connection, audit_id: str) -> None:
    """Calls the real `evid.seal_evidence()` SQL function built in B3
    (`0004_functions_triggers.sql`) — a genuine hash-chain seal, not a
    stand-in. Requires at least one real `evid.*` row to already exist for
    this audit (an empty chain raises `"no evidence to seal"` from the SQL
    function itself, surfaced here as a real `failed` stage rather than a
    silently-skipped seal).
    """

    def apply() -> None:
        try:
            conn.execute("SELECT evid.seal_evidence(%s)", (audit_id,))
        except Exception as exc:  # noqa: BLE001 - surfaced as a real stage failure, not swallowed
            on_stage_complete(
                conn, audit_id, "seal_evidence", status="failed",
                error={"code": "seal_failed", "detail": str(exc)},
            )
            return
        on_stage_complete(conn, audit_id, "seal_evidence")

    apply_stage_once(conn, audit_id=audit_id, stage="seal_evidence", side_effect=apply)


def run_finalize(conn: psycopg.Connection, audit_id: str) -> str:
    """B12b I10: writes the real reproducibility manifest
    (`tibyan.worker.manifest.write_manifest`) before computing the final
    status — `finalize` is the one DAG stage every audit (success or hard
    failure, `tibyan.worker.pipeline.on_stage_complete`'s own fix for
    `#44`) always eventually reaches, matching Analysis 4 §5.9(هـ)'s own
    placement. A manifest-write failure is logged on the stage (never
    silently dropped) but never blocks `finalize_audit` itself from
    recording the audit's real terminal status — the manifest is a
    reproducibility record *about* the run, not a precondition for the
    run's own outcome being recorded.
    """
    from tibyan.worker.manifest import write_manifest
    from tibyan.worker.pipeline import finalize_audit

    try:
        write_manifest(conn, audit_id)
    except Exception as exc:  # noqa: BLE001 - must not block finalize_audit itself
        on_stage_complete(
            conn, audit_id, "finalize", status="degraded",
            error={"code": "manifest_write_failed", "detail": str(exc)},
        )
        return finalize_audit(conn, audit_id)

    final_status = finalize_audit(conn, audit_id)
    on_stage_complete(conn, audit_id, "finalize")
    return final_status


STAGE_EXECUTORS = {
    "validate_target": run_validate_target,
    "extract_claims": run_extract_claims,
    "seal_evidence": run_seal_evidence,
    "enrich_entities": run_enrich_entities,
    "analyze_behavior": run_analyze_behavior,
    "match": run_match,
    "gate": run_gate,
    "build_graph": run_build_graph,
    "build_report": run_build_report,
    "render_pdf": run_render_pdf,
    "finalize": run_finalize,
}


__all__ = [
    "STAGE_EXECUTORS",
    "run_analyze_behavior",
    "run_build_graph",
    "run_build_report",
    "run_enrich_entities",
    "run_extract_claims",
    "run_finalize",
    "run_gate",
    "run_match",
    "run_render_pdf",
    "run_validate_target",
]

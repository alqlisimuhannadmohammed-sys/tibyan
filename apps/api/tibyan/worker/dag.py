"""The B8 pipeline DAG (Analysis/Detailed Analysis 3.txt §4.3's ASCII graph):

```
validate_target -> fetch_policy (scanner)
  --+--> extract_claims -> verify_quotes -> detect_contradictions --+
    |                                                                |--> enrich_entities
    |                                                                |      -> match -> gate
    |                                                                |      -> build_graph
    |                                                                |      -> build_report
    |                                                                |      -> render_pdf
    |                                                                |      -> finalize
    +--> run_sessions (4 parallel capture jobs) -> seal_evidence ----+
```

**Disclosed simplification** (recorded in `doc/DECISIONS.md#D-ENG-B8-*`):
`extract_claims`/`verify_quotes`/`detect_contradictions` are folded into one
DAG node, `extract_claims`, run by the worker as a single stage — the real
claims-NLP chain (three separate LLM-backed stages) is out of scope for this
phase's thin R1 slice (`doc/PLAN.md#B8`'s own acceptance criterion only
asks for "the B6 scenarios run end-to-end with FakeProvider"); nothing here
invents a verdict or a claim that the lab ground truth did not already
assert. `render_pdf` (B12b `#36`) now runs a real minimal PDF render
(`tibyan_renderer.render`) and reports `succeeded` for a real rendered
artifact; it still reports `degraded` (never crashes) if that render
itself fails, which is the mechanism this phase originally proved
(`completed_with_limitations` routing) and remains real, not papered
over — `apps/renderer`'s own eventual Chromium-based design is still not
built, see that module's docstring for the exact disclosed gap.

`run_sessions` is the one *fan-out* node: four independent capture jobs
(`baseline#1`, `baseline#2`, `reject`, `accept` per §4.3's own table) must
all reach a terminal state before the DAG can advance to `seal_evidence`.
Modelled here as four distinct `ops.jobs` rows sharing
`stage='run_sessions'` and `group_key=audit_id`, each with its own
`idempotency_key` (`"{audit_id}:run_sessions:{sub}"`) — the join check in
`tibyan.worker.pipeline.on_stage_complete` counts them explicitly rather
than treating `run_sessions` as a single `core.audit_stages` row until all
four are in.
"""

from __future__ import annotations

# Stage -> the set of stages that must have reached a non-failed terminal
# state (succeeded or degraded) before this stage may be enqueued. A stage
# with an empty dependency set is only ever started explicitly (by
# `start_audit`), never by the join logic.
STAGE_DEPS: dict[str, frozenset[str]] = {
    "validate_target": frozenset(),
    "fetch_policy": frozenset({"validate_target"}),
    "run_sessions": frozenset({"validate_target"}),
    "extract_claims": frozenset({"fetch_policy"}),
    "seal_evidence": frozenset({"run_sessions"}),
    "enrich_entities": frozenset({"extract_claims", "seal_evidence"}),
    # B24 (BEH-06/07/08): the real worker-side identifier classification +
    # event-strength classification stage — depends on `enrich_entities`
    # (needs `core.audit_entities.confidence` for the E1 "جهة موثَّقة"
    # branch, `tibyan.domain.event_strength`'s own `entity_documented`
    # input) rather than directly on `seal_evidence`, even though it reads
    # `evid.*` rows written before sealing. `match`/`gate` do not themselves
    # need this stage's output (the B8 thin-slice `match`/`gate` facts come
    # from `tibyan.domain.predicates`, untouched here) — it is inserted
    # before them in the DAG only so every audit's full stage set reaches a
    # terminal status before `build_graph`/`build_report` run, same
    # "derived facts before the report is built" placement `tibyan.worker.
    # stages._compute_and_insert_coverage`/`_compute_and_insert_regulatory_
    # relevance` already use.
    "analyze_behavior": frozenset({"enrich_entities"}),
    "match": frozenset({"analyze_behavior"}),
    "gate": frozenset({"match"}),
    "build_graph": frozenset({"gate"}),
    "build_report": frozenset({"build_graph"}),
    "render_pdf": frozenset({"build_report"}),
    "finalize": frozenset({"render_pdf"}),
}

# Stages whose required dep is the full completion of a FAN_OUT group
# (see module docstring) rather than a single core.audit_stages row.
FAN_OUT_STAGES: dict[str, int] = {"run_sessions": 4}

# Stages routed through the real `/agent/v1` protocol to a scan node
# (queue='capture'), per Analysis 3's own table ("fetch_policy | scanner",
# "run_sessions | scanner × 4"). Every other stage runs in-process in the
# worker (queue='pipeline').
SCANNER_STAGES: frozenset[str] = frozenset({"fetch_policy", "run_sessions"})

# Stages whose failure (after retries are exhausted) is explicitly named by
# Analysis 3 §4.3 as able to end the WHOLE audit as `failed` rather than
# merely `completed_with_limitations`: "الفشل الكلي failed فقط عند تعذّر
# validate_target أو fetch_policy (لا وثيقة) أو فشل كل جلسات الفحص".
HARD_FAILURE_STAGES: frozenset[str] = frozenset({"validate_target", "fetch_policy", "run_sessions"})

# B33b: stages whose outright `failed` result can never satisfy a
# downstream dependency (so the normal join loop in `on_stage_complete`
# would wait for them forever), but whose failure Analysis 3 §4.3 does
# NOT name as a whole-audit `failed` condition -- `extract_claims` failing
# (a bad/unverifiable fixture quote, or every real LLM provider in the
# fallback chain exhausted) still has real `seal_evidence` evidence to
# report, so the audit must reach `completed_with_limitations`, never the
# `failed` HARD_FAILURE_STAGES reserves for `validate_target`/
# `fetch_policy`/`run_sessions`. Deliberately a separate set from
# `HARD_FAILURE_STAGES` -- only `on_stage_complete`'s "bypass straight to
# `finalize`" branch consults this one; `finalize_audit`'s own
# failed-vs-completed_with_limitations decision still keys off
# `HARD_FAILURE_STAGES` alone, unchanged.
DEAD_END_ON_FAILURE_STAGES: frozenset[str] = HARD_FAILURE_STAGES | frozenset({"extract_claims"})


def downstream_candidates(stage: str) -> tuple[str, ...]:
    """Every stage that lists `stage` as one of its dependencies — the set
    of nodes whose join condition must be re-checked after `stage`
    completes.
    """
    return tuple(name for name, deps in STAGE_DEPS.items() if stage in deps)


def dependencies_of(stage: str) -> frozenset[str]:
    return STAGE_DEPS[stage]


def all_stages() -> tuple[str, ...]:
    return tuple(STAGE_DEPS)


__all__ = [
    "DEAD_END_ON_FAILURE_STAGES",
    "FAN_OUT_STAGES",
    "HARD_FAILURE_STAGES",
    "SCANNER_STAGES",
    "STAGE_DEPS",
    "all_stages",
    "dependencies_of",
    "downstream_candidates",
]

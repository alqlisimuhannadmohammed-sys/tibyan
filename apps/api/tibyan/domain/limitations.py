"""`derive_limitations` — the mandatory, non-invented derivation of I5's
non-empty `limitations` list, per Analysis/Detailed Analysis 5.txt §6.10:

    "الحدود تُشتق ولا تُدخل يدوياً. دالة نقية derive_limitations(facts,
    manifest) -> list[code] بلا تكرار."

Pure, dependency-free. `scope_pages_limited` and `no_authenticated_state`
are unconditional on every call (§6.10's own "الحدود الأساسية (على كل حكم
دائماً)"), which is what makes I5 structurally guaranteed here rather than a
convention a caller could forget: `derive_limitations(...)` cannot return an
empty list, by construction — there is no code path that skips appending
the two always-on codes.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ManifestFacts:
    """The subset of the manifest (I10) §6.10's limitation table actually
    reads. `mode` mirrors `core.audits.mode` ('live' | 'lab').

    `vantage_verified` (B31 Part B, `doc/OPEN_QUESTIONS.md#4`,
    `doc/DECISIONS.md#D-OWNER-11`): the real `ops.nodes.capabilities.
    vantage_verified` value for the node(s) that ran this audit's sessions
    — `False` (the honest default, since B28's `tools/register_scan_node.py`
    always registers `vantage_verified: false` today; nothing in this
    project verifies a node's claimed vantage point for real yet) unless the
    caller affirmatively looked it up and found every session's node already
    verified. Never inferred as `True` by omission.
    """

    mode: str = "live"
    vantage_is_datacenter: bool = False
    vantage_dependent: bool = False
    vantage_verified: bool = False


@dataclass(frozen=True)
class LimitationInputs:
    """Everything else §6.10's table conditions a limitation on, gathered
    from the FactSheet/decision/session facts the caller already has at
    hand. Every field defaults to the "nothing extra to report" value so a
    caller can pass only the facts relevant to its scenario.
    """

    direction: str = "forward"  # forward | reverse
    unmet: frozenset[str] = field(default_factory=frozenset)
    verifiability: str | None = None  # A | B | C | D
    payload_unreadable: bool = False
    # banner_not_found | reject_unavailable | automation_uncertain | bot_wall
    banner_limitation_code: str | None = None
    zero_window_capped: bool = False
    capture_truncated: bool = False
    taxonomy_other: bool = False
    document_scope_limited: bool = False  # extra documents beyond the fixed always-on scope note
    # B31 Part B (`doc/OPEN_QUESTIONS.md#4`, `doc/DECISIONS.md#D-OWNER-11`):
    # True when this (live) audit has no `after_reject`/`reload_after_reject`/
    # `after_withdraw`-family session at all (B30 §2: today's live path is
    # `before#1`/`before#2` only) — "never attempted", not "attempted and
    # failed" (that case is already `reject_unavailable`/`banner_not_found`/
    # `automation_uncertain` via `banner_limitation_code`).
    consent_state_not_tested: bool = False


_UNMET_TO_LIMITATION: dict[str, str] = {
    "single_run": "single_run",
    "purpose_not_provable": "purpose_not_provable",
    "exception_unverifiable": "exception_unverifiable",
    "entity_below_documented": "entity_unverified",
}


def derive_limitations(inputs: LimitationInputs, manifest: ManifestFacts) -> tuple[str, ...]:
    codes: list[str] = []

    def add(code: str) -> None:
        if code not in codes:
            codes.append(code)

    # Always-on (§6.10's "الحدود الأساسية... دائماً"): structurally
    # guarantees I5's non-empty list regardless of any other input.
    add("scope_pages_limited")
    add("no_authenticated_state")

    if manifest.vantage_is_datacenter:
        add("vantage_datacenter")
    if manifest.vantage_dependent:
        add("vantage_dependent")
    if not manifest.vantage_verified:
        add("vantage_unverified")
    if manifest.mode == "lab":
        add("synthetic_site")
    if inputs.consent_state_not_tested:
        add("consent_state_not_tested")
    if inputs.direction == "reverse" or inputs.document_scope_limited:
        add("scope_documents_limited")

    for unmet_code, limitation_code in _UNMET_TO_LIMITATION.items():
        if unmet_code in inputs.unmet:
            add(limitation_code)

    if inputs.payload_unreadable:
        add("payload_unreadable")
    if "verifiability_class_c_d" in inputs.unmet and inputs.verifiability == "C":
        add("server_side_unobservable")
    if inputs.banner_limitation_code is not None:
        add(inputs.banner_limitation_code)
    if inputs.zero_window_capped:
        add("zero_window_capped")
    if inputs.capture_truncated:
        add("capture_truncated")
    if inputs.taxonomy_other:
        add("taxonomy_other")

    return tuple(codes)

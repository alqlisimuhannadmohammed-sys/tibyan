"""Follow-up (MY-AUDITS final-polish, Part B — false-positive fix): a real
bug found verifying a live google.com audit — its only "missing_disclosure"
verdict concerned `gstatic.com`, Google's own static-content domain, which
`tibyan.worker.stages` was classifying as a third party purely because
`target_etld1 == own_etld1` string equality failed (`gstatic.com !=
google.com`). `ref.entities`/`ref.entity_domains` (ENT-02, B21) already map
BOTH domains to the same real entity row (`slug='google'`, confirmed live
against this project's own seeded registry) — the bug was that this
existing data was never consulted when deciding first- vs third-party, only
the raw domain string.

**The general rule** (not Google-specific): a domain owned by the SAME
documented organisation as the audited site is first-party for that site,
even when its own `etld1` differs from the site's. This module is the one,
pure, unit-testable place that rule lives — `tibyan.worker.stages` calls it
at both of its own `party_relation` computation sites (the primary
`run_analyze_behavior` path and the `_phenomena_for_audit` no-`analyze_
behavior`-row fallback) rather than duplicating the comparison twice.
"""

from __future__ import annotations


def classify_party_relation(
    *,
    own_etld1: str,
    target_etld1: str,
    own_registry_entity_id: str | None,
    target_registry_entity_id: str | None,
) -> str:
    """`ref.party_relation`: `"first_party"` when `target_etld1` is the
    audited site's own domain, OR when both the site's own domain and this
    event's destination resolve (ENT-02 registry lookup,
    `core.audit_entities.registry_entity_id`) to the same real, documented
    organisation — never an undisclosed third party in that case.
    `"third_party"` otherwise. Never returns `"first_party_cname"`/
    `"unknown"` — those require CNAME-cloaking detection/no-match handling
    this project does not implement yet (disclosed pre-existing gap,
    unchanged by this fix).
    """
    if target_etld1 == own_etld1:
        return "first_party"
    if (
        own_registry_entity_id is not None
        and target_registry_entity_id is not None
        and own_registry_entity_id == target_registry_entity_id
    ):
        return "first_party"
    return "third_party"


__all__ = ["classify_party_relation"]

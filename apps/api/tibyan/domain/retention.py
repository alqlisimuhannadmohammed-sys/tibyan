"""SEC-05 (Analysis/Detailed Analysis 1.txt §2.4's catalog row: "سياسة حذف
HAR الخام") — the pure decision of which already-redacted `evid.artifacts`
rows are due for body deletion under a given `ops.retention_policies` row.

**What SEC-05 actually is, per Analysis 3 §4.4.2's own words** (the only
place the analysis defines it): "ملف HAR المخزَّن هو نسخة منقّحة يبنيها
الوكيل. لا يُرفع HAR خام أبداً، وتبقى الخامات في tmpfs وتُمحى بانتهاء
المهمة. بذلك تتبسط سياسة SEC-05 لأن ما يُحذف بعد المدة هو النسخة المنقّحة
فقط." — the *raw* HAR never exists as a stored artifact at all (it lives
only in the scanning node's `tmpfs` and is erased when the capture job
ends); what SEC-05 actually governs is the **retention/expiry of the
already-redacted copy** (`evid.artifacts.kind = 'har_redacted'`, and by the
same mechanism the other four artifact kinds: `screenshot`/`dom_snapshot`/
`policy_html`/`consent_ui_snapshot`), per Analysis 3's evidence-lifecycle
table (§4.5's own row: "`ops.retention_policies` ومهمة `maintenance` تحذف
الأجسام وتكتب `artifact_lifecycle(body_deleted)`. صف `artifacts` وبصمته
يبقيان في السلسلة.") — the artifact row and its hash stay in the evidence
chain forever (I9 append-only); only the stored *body* (the actual bytes in
`storage_backend`/`storage_key`) is deleted, logged as a `body_deleted`
lifecycle event, never a row DELETE.

**Deliberately policy-value-agnostic (no invented TTLs):** Analysis 3's own
schema comment on `ops.retention_policies` says its real values are decided
later ("`ops.retention_policies` ... القيم الفعلية (المدد) تحسم في المرحلة
9" — Analysis's own phase numbering, not yet reached by this project's B-
phase plan). CLAUDE.md's governing rule ("ما لا يذكره التحليل لا يُخترع")
means this module never hardcodes a day count or invents a policy row —
it is handed whatever `RetentionPolicy` rows the caller read from
`ops.retention_policies` (today: zero, since nothing seeds that table yet,
`doc/OPEN_QUESTIONS.md`) and decides purely from `ttl_days`/`now`/the
artifact's own recorded `created_at` (its earliest `evid.artifact_lifecycle
(action='created')` timestamp, since `evid.artifacts` itself carries no
timestamp column by design — "state changes here, never on artifacts
itself"). Zero policy rows today means this always decides zero purges
today — the same honest "wired, zero rows on the real pipeline right now"
shape as B16/B17's regulatory-relevance/contradiction writers, not a bug
here.

Pure domain code: no I/O, no clock, no randomness, no framework import (G6
"الحكم دالة نقية") — enforced by the `domain-is-pure` import-linter
contract, same as every other module in this package. `now` is always
passed in by the caller (never `datetime.now()` called here), exactly like
every other pure decision function in this package takes its clock as an
argument.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

# evid.artifacts.kind CHECK (0003_evid.sql) — the closed set this module
# accepts for `ArtifactRecord.kind`/`RetentionPolicy.kind` (I17: closed
# dictionaries only, no invented codes).
ARTIFACT_KINDS: tuple[str, ...] = (
    "har_redacted",
    "screenshot",
    "dom_snapshot",
    "policy_html",
    "consent_ui_snapshot",
)

# evid.artifact_lifecycle.action CHECK (0003_evid.sql) — the only action
# this module ever proposes is "body_deleted" (the other three —
# created/verified/legal_takedown — are written by other, unrelated code
# paths, never by this retention mechanism).
PURGE_ACTION = "body_deleted"


@dataclass(frozen=True)
class RetentionPolicy:
    """One `ops.retention_policies` row (`kind text PRIMARY KEY, ttl_days
    int NOT NULL, action text NOT NULL`). `action` is carried through
    unmodified rather than hardcoded to `PURGE_ACTION` here, so a future,
    still-unspecified second action never needs this module changed — but
    today only `PURGE_ACTION` is a valid `evid.artifact_lifecycle.action`
    value, so the caller is expected to reject/ignore any other `action`
    before it ever reaches this function (defence in depth: this module
    still only ever proposes rows for policies whose `action` is a value
    the caller itself validated).
    """

    kind: str
    ttl_days: int

    def __post_init__(self) -> None:
        if self.kind not in ARTIFACT_KINDS:
            raise ValueError(f"{self.kind!r} is not a known evid.artifacts.kind")
        if self.ttl_days < 0:
            raise ValueError("ttl_days must be >= 0")


@dataclass(frozen=True)
class ArtifactRecord:
    """One `evid.artifacts` row plus the two facts this decision needs from
    `evid.artifact_lifecycle`, already resolved by the caller's query:
    `created_at` (the earliest `action='created'` row's `at`, or `None` if
    no such row exists yet — fail-closed, never guessed from another
    table) and whether a `body_deleted` row already exists for it.
    """

    artifact_id: str
    kind: str
    created_at: datetime | None
    already_purged: bool


@dataclass(frozen=True)
class PurgeDecision:
    artifact_id: str
    action: str
    policy_kind: str
    ttl_days: int
    age_days: float


def artifacts_due_for_purge(
    artifacts: list[ArtifactRecord],
    policies: list[RetentionPolicy],
    *,
    now: datetime,
) -> list[PurgeDecision]:
    """Which artifacts are due for body deletion right now, in stable input
    order (never reordered — the caller inserts `evid.artifact_lifecycle`
    rows in exactly this order, so a test asserting on insertion order is
    asserting on this function's own output order, not an accident of a
    dict/set somewhere).

    Fail-closed by construction, three separate ways:
    - no policy row for an artifact's `kind` -> never purged (absence of a
      decided retention period is not treated as "purge immediately" nor
      as "never expires" in some other hidden sense — it is simply not
      decidable yet, so nothing happens, matching I3/I5's own "no inference
      past what the evidence/decision actually supports").
    - `created_at is None` (no recorded creation timestamp yet) -> never
      purged; age cannot be computed from nothing.
    - `already_purged` -> never purged again (idempotent: a second run
      against the same facts proposes nothing new for that artifact).
    """
    by_kind = {p.kind: p for p in policies}
    decisions: list[PurgeDecision] = []
    for artifact in artifacts:
        if artifact.already_purged:
            continue
        policy = by_kind.get(artifact.kind)
        if policy is None or artifact.created_at is None:
            continue
        age_days = (now - artifact.created_at).total_seconds() / 86400.0
        if age_days >= policy.ttl_days:
            decisions.append(
                PurgeDecision(
                    artifact_id=artifact.artifact_id,
                    action=PURGE_ACTION,
                    policy_kind=policy.kind,
                    ttl_days=policy.ttl_days,
                    age_days=age_days,
                )
            )
    return decisions


__all__ = [
    "ARTIFACT_KINDS",
    "PURGE_ACTION",
    "ArtifactRecord",
    "PurgeDecision",
    "RetentionPolicy",
    "artifacts_due_for_purge",
]

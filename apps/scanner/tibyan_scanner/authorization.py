"""The authorization half of I8 — Analysis/Detailed Analysis 3.txt §4.4.7:
"رمز تفويض الهدف (I8) يُنشئه مستوى التحكم بعد قبول الإقرار ويسمّي الأصل
(origin) المسموح. الوكيل يرفض أي اتصال بنطاق لا يخص ذلك الأصل أو أطرافه
الثالثة المنبثقة منه."

`core.authorized_domains` (`apps/api/migrations/sql/0002_core.sql`) is the
control plane's allow-list of which top-level *targets* may be audited at
all (SEC-06: "قائمة مواقع مصرَّح بها أثناء التطوير والعرض فقط"). The scanner
never reads that table directly (it has no database role at all, A4/A7) —
it receives one `TargetAuthorization` per job, issued by the control plane
once it already checked that table, over `/jobs/claim` (`protocol/models.py
.JobClaimResponse.authorization`).

**What this does and does not gate (`doc/DECISIONS.md#D-ENG-B7-2` — a
judgment call Analysis 3 states as a principle but not as an algorithm):**
the authorization check answers one question only — "is this audit allowed
to touch the declared top-level origin at all" — and is satisfied either by
an exact origin match or, once that match holds, by any other host
discovered while rendering pages under that origin (a tracker pixel's
domain was never going to be separately pre-authorized; observing exactly
such third parties is the product's purpose, matching A1 and the whole
premise of the tool). It is deliberately *not* a second SSRF check — every
single one of those hosts, authorized or not, still has to separately pass
`tibyan_scanner.ssrf.resolve_and_pin` before any connection happens. The two
gates answer different questions and `fetch_gate.guarded_fetch` enforces
both unconditionally.
"""

from __future__ import annotations

from dataclasses import dataclass


class AuthorizationError(RuntimeError):
    """Raised when a target has not been authorized for this job — fail
    closed, never silently skipped (A5)."""


@dataclass(frozen=True)
class TargetAuthorization:
    """One job's authorization, as handed to the scanner by the control
    plane over `/jobs/claim`. Immutable and non-extensible by the scanner
    itself — it cannot widen its own authorization.
    """

    origin_etld1: str
    allow_discovered_third_parties: bool = True

    def covers(self, etld1: str) -> bool:
        if etld1 == self.origin_etld1:
            return True
        return self.allow_discovered_third_parties

    def require(self, etld1: str) -> None:
        if not self.covers(etld1):
            raise AuthorizationError(
                f"{etld1!r} is not covered by the authorization for "
                f"{self.origin_etld1!r} (I8)"
            )


__all__ = ["AuthorizationError", "TargetAuthorization"]

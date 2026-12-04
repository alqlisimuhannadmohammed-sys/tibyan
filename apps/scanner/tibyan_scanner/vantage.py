"""Vantage verification — Analysis/Detailed Analysis 3.txt §4.4.6/§4.4.1:
egress-echo + local GeoIP confirming the node is really inside the declared
`pool` (KSA for `pool='sa'`), and the explicit "no silent fallback" rule
CLAUDE.md names by name: "عدم التطابق يضع العقدة في حالة degraded وترفض
المهام (فشل مغلق)" / "التراجع لا يتم إلا بخيار صريح allow_fallback_vantage
=true ويُسجَّل في المانيفست".

**Disclosed scope (`doc/phases/B7-report.md`):** no real GeoIP database or
service is reachable from this sandbox. `GeoIPProvider` is the real
interface a production MaxMind-or-equivalent adapter implements; tests use
`FakeGeoIPProvider` with a small in-memory table, exactly like B5's
`FakeLLMProvider` stood in for a real provider while the real HTTP
adapters were still built and tested for their request/response shape.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class GeoIPProvider(Protocol):
    """The real interface a production GeoIP adapter (MaxMind GeoLite2 or
    equivalent — licensing to be checked before production use, per
    Analysis 3 §4.4.6's own note) must implement."""

    def lookup_country(self, ip: str) -> str | None: ...
    def lookup_asn(self, ip: str) -> int | None: ...


@dataclass(frozen=True)
class FakeGeoIPProvider:
    """Test double only — an explicit, disclosed in-memory table, never
    used outside `apps/scanner/tests/`."""

    table: dict[str, tuple[str, int]]

    def lookup_country(self, ip: str) -> str | None:
        entry = self.table.get(ip)
        return entry[0] if entry else None

    def lookup_asn(self, ip: str) -> int | None:
        entry = self.table.get(ip)
        return entry[1] if entry else None


class VantageMismatchError(RuntimeError):
    """Raised when the node's actual egress country does not match its
    configured `pool` and no explicit fallback was authorized — fail
    closed (A5), never a silent switch to a different vantage."""


class FallbackVantageNotAllowedError(RuntimeError):
    """Raised instead of `VantageMismatchError` once a caller *has*
    `allow_fallback_vantage=True` for this audit, so that `verify_vantage`
    can still structurally refuse to proceed when the caller does not also
    acknowledge the fallback explicitly through `accept_fallback=True` —
    the owner decision the flag represents must be exercised explicitly
    each time, not merely stored once on the audit."""


@dataclass(frozen=True)
class VantageResult:
    """What is kept and surfaced — `egress_country`/`egress_asn`, never
    the raw egress IP itself (Analysis 3 §4.4.6 point 4: "لا يظهر العنوان
    في أي تقرير عام")."""

    pool: str
    egress_country: str | None
    egress_asn: int | None
    matched: bool
    used_fallback: bool


_POOL_EXPECTED_COUNTRY: dict[str, str] = {"sa": "SA"}


def verify_vantage(
    *,
    pool: str,
    egress_ip: str,
    geoip: GeoIPProvider,
    allow_fallback_vantage: bool = False,
    accept_fallback: bool = False,
) -> VantageResult:
    """Confirm the node's real egress location matches its declared
    `pool`. Never resolves the mismatch silently: a mismatch without an
    explicit, logged fallback decision raises.
    """
    expected = _POOL_EXPECTED_COUNTRY.get(pool)
    country = geoip.lookup_country(egress_ip)
    asn = geoip.lookup_asn(egress_ip)
    matched = expected is not None and country == expected

    if matched:
        return VantageResult(
            pool=pool, egress_country=country, egress_asn=asn, matched=True, used_fallback=False
        )

    if not allow_fallback_vantage:
        raise VantageMismatchError(
            f"pool={pool!r} expected egress_country={expected!r}, observed {country!r} "
            "(no_scan_node_available — allow_fallback_vantage is not set)"
        )
    if not accept_fallback:
        raise FallbackVantageNotAllowedError(
            f"pool={pool!r} mismatch observed ({country!r}) and allow_fallback_vantage=True, "
            "but this call did not explicitly accept_fallback=True — the decision must be "
            "exercised per verification, not assumed from the audit's stored flag alone."
        )
    return VantageResult(
        pool=pool, egress_country=country, egress_asn=asn, matched=False, used_fallback=True
    )


__all__ = [
    "FakeGeoIPProvider",
    "FallbackVantageNotAllowedError",
    "GeoIPProvider",
    "VantageMismatchError",
    "VantageResult",
    "verify_vantage",
]

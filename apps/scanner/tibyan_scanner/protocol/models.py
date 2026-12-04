"""Typed request/response shapes for the `/agent/v1` endpoint table
(Analysis/Detailed Analysis 3.txt §4.4.7). Deliberately plain dataclasses
with hand-written `to_dict`/`from_dict` (no Pydantic dependency added to
this independent package) — the authoritative JSON Schemas for the wire
format live in `packages/schemas/agent/*.schema.json` per Analysis 3
§4.7.5 and are not re-specified here; these types exist only so the client
in `client.py` has something typed to build requests from and parse
responses into.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tibyan_scanner.authorization import TargetAuthorization


@dataclass(frozen=True)
class HeartbeatRequest:
    node_id: str
    agent_version: str
    chromium_version: str
    capacity: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "agent_version": self.agent_version,
            "chromium_version": self.chromium_version,
            "capacity": self.capacity,
        }


@dataclass(frozen=True)
class JobClaimRequest:
    queue: str
    pools: tuple[str, ...]
    capabilities: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"queue": self.queue, "pools": list(self.pools), "capabilities": self.capabilities}


@dataclass(frozen=True)
class JobClaimResponse:
    job_id: str
    stage: str
    target_url: str
    scan_profile_id: str
    fp_key_hex: str
    authorization: TargetAuthorization
    # B29 Part A1: a generic passthrough of this job's own `ops.jobs.payload`
    # (minus the keys already mapped to dedicated fields above) — lets a
    # stage carry extra parameters (e.g. `fetch_policy`'s `site_url`/
    # `discover_policy_link`/`policy_text`) without growing this dataclass's
    # own fixed fields for every new stage-specific need.
    stage_params: dict[str, Any] = field(default_factory=dict)

    @staticmethod
    def from_dict(data: dict[str, Any]) -> JobClaimResponse:
        auth = data["authorization"]
        return JobClaimResponse(
            job_id=data["job_id"],
            stage=data["stage"],
            target_url=data["target_url"],
            scan_profile_id=data["scan_profile_id"],
            fp_key_hex=data["fp_key_hex"],
            authorization=TargetAuthorization(
                origin_etld1=auth["origin_etld1"],
                allow_discovered_third_parties=auth.get("allow_discovered_third_parties", True),
            ),
            stage_params=dict(data.get("stage_params") or {}),
        )


@dataclass(frozen=True)
class CompleteJobRequest:
    bundle: dict[str, Any]
    bundle_sha256_hex: str

    def to_dict(self) -> dict[str, Any]:
        return {"bundle": self.bundle, "bundle_sha256_hex": self.bundle_sha256_hex}


# Closed failure-code vocabulary — matches `evid.sessions.failure_code`'s own
# CHECK list (`apps/api/migrations/sql/0003_evid.sql`), reused rather than
# inventing a second, looser set of agent-level failure codes (I17's spirit:
# no new ad-hoc vocabulary where a closed one already exists for the same
# concept).
FAIL_CODES = frozenset(
    {
        "dns_failure",
        "tls_error",
        "connection_reset",
        "http_blocked",
        "bot_wall",
        "nav_timeout",
        "target_forbidden",
        "browser_crash",
        "out_of_memory",
        "agent_error",
        "schema_invalid",
        # B29 Part A1: two new, real, honest `fetch_policy` failure modes —
        # neither existed before this phase because `fetch_policy` had no
        # discovery/format-check logic of its own to fail this way yet.
        "policy_not_found",
        "policy_format_unsupported",
        # B29 Part A1: the response-size cap `fetch_gate.guarded_fetch`/
        # `browser_session.render_page_html` now enforce (see
        # `fetch_gate.ResponseTooLargeError`).
        "response_too_large",
    }
)


@dataclass(frozen=True)
class FailJobRequest:
    code: str

    def __post_init__(self) -> None:
        if self.code not in FAIL_CODES:
            raise ValueError(f"{self.code!r} is not a closed agent failure code")

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code}


@dataclass(frozen=True)
class EgressEchoResponse:
    observed_ip: str

    @staticmethod
    def from_dict(data: dict[str, Any]) -> EgressEchoResponse:
        return EgressEchoResponse(observed_ip=data["observed_ip"])


__all__ = [
    "FAIL_CODES",
    "CompleteJobRequest",
    "EgressEchoResponse",
    "FailJobRequest",
    "HeartbeatRequest",
    "JobClaimRequest",
    "JobClaimResponse",
]

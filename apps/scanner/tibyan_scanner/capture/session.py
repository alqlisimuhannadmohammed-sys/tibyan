"""The static-HTML session runner — fetches one entrypoint URL through the
real I8 gate (`fetch_gate.guarded_fetch`), discovers sub-resources in the
response body, and fetches each of those through the *same* gate, so
nothing it observes bypassed SSRF/authorization validation. Produces
`CapturedRequest`/`CapturedSession` — neutral observation records with no
notion of "entity"/"identifier class"/"matches_recipient" at all, matching
A1 ("المستشعر لا يحلّل"): turning a captured host into those judgements is
downstream analysis this package deliberately does not (and, per the
`scanner-never-imports-api` import-linter contract, structurally cannot)
perform.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urljoin

from tibyan_common.etld1 import etld1
from tibyan_scanner.authorization import AuthorizationError, TargetAuthorization
from tibyan_scanner.capture.html_links import extract_subresource_urls
from tibyan_scanner.fetch_gate import guarded_fetch
from tibyan_scanner.ssrf import LabResolver, SSRFBlockedError


@dataclass(frozen=True)
class CapturedRequest:
    target_host: str
    target_etld1: str
    status: int
    blocked_reason: str | None = None


@dataclass(frozen=True)
class CapturedSession:
    flow: str
    entrypoint_url: str
    requests: tuple[CapturedRequest, ...] = field(default_factory=tuple)


def run_session(
    entrypoint_url: str,
    *,
    flow: str,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None = None,
    env: dict[str, str] | None = None,
) -> CapturedSession:
    """Fetch `entrypoint_url` and every sub-resource it references, each
    independently through the I8 gate. A sub-resource that fails SSRF or
    authorization is recorded (not raised) — the session itself is still
    real evidence (`client_blocked`-style outcome at the individual request
    level), matching how `evid.events.client_blocked` already models a
    captured-but-blocked request rather than losing the observation.
    """
    main = guarded_fetch(
        entrypoint_url, authorization=authorization, lab_resolver=lab_resolver, env=env
    )
    requests = [
        CapturedRequest(
            target_host=main.final_target.host,
            target_etld1=etld1(main.final_target.host),
            status=main.status,
        )
    ]

    body_text = main.body.decode("utf-8", errors="replace")
    for raw_url in extract_subresource_urls(body_text):
        absolute = urljoin(entrypoint_url, raw_url)
        try:
            sub = guarded_fetch(
                absolute, authorization=authorization, lab_resolver=lab_resolver, env=env
            )
        except (SSRFBlockedError, AuthorizationError) as exc:
            # Still a real, recorded observation: a blocked sub-resource
            # fetch attempt, not a silently dropped one.
            from urllib.parse import urlsplit

            host = urlsplit(absolute).hostname or absolute
            requests.append(
                CapturedRequest(
                    target_host=host,
                    target_etld1=etld1(host),
                    status=0,
                    blocked_reason=getattr(exc, "reason", type(exc).__name__),
                )
            )
            continue
        requests.append(
            CapturedRequest(
                target_host=sub.final_target.host,
                target_etld1=etld1(sub.final_target.host),
                status=sub.status,
            )
        )

    return CapturedSession(flow=flow, entrypoint_url=entrypoint_url, requests=tuple(requests))


__all__ = ["CapturedRequest", "CapturedSession", "run_session"]

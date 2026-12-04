"""The SSRF half of the "egress-guard" — Analysis/Detailed Analysis 3.txt
§4.4.4 point 1: "يحلّ DNS بنفسه، ويفحص كل عنوان ... يثبّت العنوان المفحوص عند
فتح الاتصال، ويعيد الفحص عند كل إعادة توجيه وكل طلب فرعي ... لا يسمح إلا
بـ http/https."

This module only ever does three things, in this order, for every single
connection the scanner ever makes (main target or sub-resource, first hop or
a redirect's destination — there is no second code path that skips it):

1. resolve the host to IP address(es) (DNS, or the one declared `*.lab`
   exception — see below) and reject any address that classifies as
   internal/reserved/metadata (`classify_ip`);
2. **pin** the specific validated IP (never re-resolve at connect time —
   the classic TOCTOU/DNS-rebinding bug Analysis 3 names explicitly);
3. forbid every scheme except `http`/`https`.

**The one declared exception (Analysis 3 §4.4.4 point 1 / §1 of
`doc/spec/security-ops.md`):** a `*.lab` host, and *only* while
`TIBYAN_LAB_MODE_ENABLED` is actually set in this process's environment
(`tibyan_common.lab_mode.lab_mode_enabled`) — checked fresh on every single
call, never cached, so there is no state in this module that could let a
lab-mode decision outlive the environment it was made in. A `*.lab` host
with Lab Mode disabled is blocked exactly like any other address that fails
classification; it is never a special case that short-circuits the
`lab_mode_enabled()` check itself.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

from tibyan_common.lab_mode import is_lab_host, lab_mode_enabled

ALLOWED_SCHEMES = frozenset({"http", "https"})


class SSRFBlockedError(RuntimeError):
    """Raised for every rejected connection attempt. `reason` is one of the
    closed `_REASON_*` codes below — never free text alone, so a test can
    assert on *why* a given attack URL was blocked, not only that it was.
    """

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


REASON_BAD_SCHEME = "scheme_not_allowed"
REASON_DNS_FAILURE = "dns_resolution_failed"
REASON_BLOCKED_ADDRESS = "address_class_blocked"
REASON_LAB_HOST_MODE_DISABLED = "lab_host_requires_lab_mode"
REASON_TOO_MANY_REDIRECTS = "too_many_redirects"
REASON_OWN_HOST_BLOCKED = "own_host_blocked"
# B35: this stack's own control-plane hosts -- blocked by HOSTNAME (never
# an IP-class check alone, since the public ngrok domain resolves to a
# real, ordinary public IP that `classify_ip` would otherwise wave
# through), so an open-target audit can never be pointed back at its own
# tunnel/API/DB and loop. Checked case-insensitively, exact-or-subdomain.
# "localhost" is deliberately NOT listed here -- it already resolves to a
# loopback address `classify_ip` catches on its own (verified by this
# module's own existing tests), so it does not need a second, redundant
# hostname-based path.
OWN_HOST_SUFFIXES: tuple[str, ...] = (
    "matted-remember-crushable.ngrok-free.dev",
    "agent_api",
)


@dataclass(frozen=True)
class ResolvedTarget:
    """A validated, pinned connection target. The only way to get one of
    these is through `resolve_and_pin` below — nothing in this module
    builds one by hand, which is what makes "fetch before validation"
    structurally impossible rather than merely a convention.
    """

    host: str
    port: int
    ip: str
    scheme: str
    via_lab_override: bool = False


class LabResolver(Protocol):
    """Supplies the loopback/test-server address a `*.lab` host should pin
    to during a lab run — the manifest-declared mapping Analysis 3 requires
    ("معلَّمة في manifest كل فحص"). Production code never implements this
    with anything other than the default (reject — Lab Mode is off in
    production), so there is no protocol method that *returns* an address
    unconditionally; the caller must hand one in explicitly per lab run.
    """

    def __call__(self, host: str) -> tuple[str, int] | None: ...


# B35: RFC 6598 shared/CGNAT address space (100.64.0.0/10) -- a real gap
# found while implementing open-target mode: Python's own `ipaddress`
# module does NOT classify this range as private/reserved/link-local at
# all (verified directly), so without this explicit check every address
# in it would pass `classify_ip` as an ordinary public one despite being
# carrier-internal, never meant to be reached from the public internet.
_CGNAT_NETWORKS: tuple[ipaddress.IPv4Network, ...] = (
    ipaddress.IPv4Network("100.64.0.0/10"),
)


def classify_ip(ip_str: str) -> str | None:
    """Return a blocking reason code if `ip_str` must never be connected
    to, or `None` if it is an ordinary public address.

    Covers: loopback (127.0.0.0/8, ::1), link-local including the cloud
    metadata address 169.254.169.254 (169.254.0.0/16), private ranges
    (RFC1918, IPv6 ULA fc00::/7), multicast, reserved, unspecified
    (0.0.0.0, ::), and RFC 6598 CGNAT (100.64.0.0/10, B35).
    """
    addr = ipaddress.ip_address(ip_str)
    if (
        addr.is_loopback
        or addr.is_link_local
        or addr.is_private
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    ):
        return REASON_BLOCKED_ADDRESS
    if isinstance(addr, ipaddress.IPv4Address) and any(
        addr in net for net in _CGNAT_NETWORKS
    ):
        return REASON_BLOCKED_ADDRESS
    return None


def _is_own_host(host: str) -> bool:
    host_lower = host.strip(".").lower()
    return any(
        host_lower == suffix or host_lower.endswith(f".{suffix}") for suffix in OWN_HOST_SUFFIXES
    )


def _resolve_dns(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise SSRFBlockedError(REASON_DNS_FAILURE, f"{host}: {exc}") from None
    if not infos:
        raise SSRFBlockedError(REASON_DNS_FAILURE, f"{host}: no addresses returned")
    # Validate every address DNS returned, not just the first — a resolver
    # that mixes one public and one internal address must still be refused,
    # since nothing guarantees which one an OS socket layer will actually
    # connect to.
    ips = [str(info[4][0]) for info in infos]
    for ip in ips:
        blocked = classify_ip(ip)
        if blocked is not None:
            raise SSRFBlockedError(blocked, f"{host} resolved to {ip}")
    return ips[0]


def resolve_and_pin(
    url: str,
    *,
    lab_resolver: LabResolver | None = None,
    env: dict[str, str] | None = None,
) -> ResolvedTarget:
    """Validate `url` and return the single pinned target to connect to.

    This is the *only* function in the scanner that performs DNS
    resolution and IP classification. Everything downstream (the actual
    socket connect, redirect handling) must take a `ResolvedTarget`, never
    a bare URL/host string, which is what makes "connect without having
    passed this function" something `fetch_gate.py`'s callers cannot
    express even by mistake.
    """
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise SSRFBlockedError(REASON_BAD_SCHEME, f"{scheme!r} in {url!r}")
    host = parts.hostname
    if not host:
        raise SSRFBlockedError(REASON_DNS_FAILURE, f"no host in {url!r}")
    if _is_own_host(host):
        raise SSRFBlockedError(REASON_OWN_HOST_BLOCKED, host)
    port = parts.port or (443 if scheme == "https" else 80)

    if is_lab_host(host):
        if not lab_mode_enabled(env=env):
            raise SSRFBlockedError(REASON_LAB_HOST_MODE_DISABLED, host)
        mapped = lab_resolver(host) if lab_resolver is not None else None
        if mapped is None:
            # Lab Mode is on but nothing declared where this *.lab host
            # actually lives — fail closed rather than guessing an address.
            raise SSRFBlockedError(REASON_DNS_FAILURE, f"{host}: no lab_resolver mapping")
        lab_ip, lab_port = mapped
        return ResolvedTarget(
            host=host, port=lab_port, ip=lab_ip, scheme=scheme, via_lab_override=True
        )

    ip = _resolve_dns(host, port)
    return ResolvedTarget(host=host, port=port, ip=ip, scheme=scheme, via_lab_override=False)


__all__ = [
    "ALLOWED_SCHEMES",
    "OWN_HOST_SUFFIXES",
    "REASON_BAD_SCHEME",
    "REASON_BLOCKED_ADDRESS",
    "REASON_DNS_FAILURE",
    "REASON_LAB_HOST_MODE_DISABLED",
    "REASON_OWN_HOST_BLOCKED",
    "REASON_TOO_MANY_REDIRECTS",
    "LabResolver",
    "ResolvedTarget",
    "SSRFBlockedError",
    "classify_ip",
    "resolve_and_pin",
]

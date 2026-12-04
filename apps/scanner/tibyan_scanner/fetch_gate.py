"""The single fetch entrypoint — I8's hard gate.

`guarded_fetch()` is the *only* function in `tibyan_scanner` that opens a
socket to a scan target. Its call order is fixed and cannot be bypassed by
a caller:

    1. `authorization.require(etld1)`           — I8, authorization half
    2. `ssrf.resolve_and_pin(url)`               — I8, SSRF half
    3. connect to the *pinned* IP from step 2, never re-resolving

Every redirect response restarts at step 1 for the redirect's destination
URL — Analysis 3 §4.4.4: "يعيد الفحص عند كل إعادة توجيه وكل طلب فرعي". There
is no lower-level "just connect" function exported from this module (see
`__all__`): the private `_connect_and_request` helper takes a
`ResolvedTarget`, which only `ssrf.resolve_and_pin` can construct, so a
caller cannot reach the network without having gone through both gates —
this is enforced by what the functions require as arguments, not merely by
convention or call-site discipline.
"""

from __future__ import annotations

import socket
import ssl
from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPSConnection
from urllib.parse import urljoin, urlsplit

from tibyan_common.etld1 import etld1
from tibyan_scanner.authorization import TargetAuthorization
from tibyan_scanner.ssrf import LabResolver, ResolvedTarget, SSRFBlockedError, resolve_and_pin

MAX_REDIRECTS = 5
DEFAULT_TIMEOUT_S = 10.0
# B29 Part A1: a real response-size cap for `guarded_fetch` — before this,
# `_connect_and_request` called `response.read()` unconditionally, reading an
# arbitrarily large body fully into memory. 10 MiB comfortably covers any
# real privacy-policy HTML page while bounding worst-case memory/time for a
# hostile or misconfigured target.
DEFAULT_MAX_BODY_BYTES = 10 * 1024 * 1024
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_READ_CHUNK_BYTES = 65536
# FINAL-POLISH-2 item 1: a real, descriptive User-Agent — found live that
# sending none at all gets a real 403 bot-wall from at least one real site
# (wikipedia.org's own CDN) even on its bare homepage, while a normal
# browser/any client with a UA reaches it fine. Honest identification
# (a real name + real purpose), never a disguise as a browser — this
# changes nothing about the SSRF/authorization gates above, only this one
# extra request header.
DEFAULT_USER_AGENT = "TibyanBot/1.0 (privacy-policy consistency audit)"


class ResponseTooLargeError(Exception):
    """Raised by `guarded_fetch` the moment a response body would exceed
    `max_body_bytes` — the connection is closed immediately (no attempt to
    keep reading/discarding the rest), so a hostile/misconfigured target
    cannot use an unbounded body to hold a worker busy indefinitely.
    """

    def __init__(self, url: str, max_body_bytes: int) -> None:
        super().__init__(f"response body for {url!r} exceeded {max_body_bytes} bytes")
        self.url = url
        self.max_body_bytes = max_body_bytes


@dataclass(frozen=True)
class FetchResult:
    status: int
    headers: tuple[tuple[str, str], ...]
    body: bytes
    final_url: str
    final_target: ResolvedTarget
    redirect_chain: tuple[ResolvedTarget, ...] = field(default_factory=tuple)


class _PinnedHTTPSConnection(HTTPSConnection):
    """`HTTPSConnection` that connects to a pinned IP while still sending
    SNI/validating the certificate against the *original* hostname — so TLS
    verification is not weakened by pinning, only DNS re-resolution is
    removed.
    """

    def __init__(self, target: ResolvedTarget, *, timeout: float) -> None:
        super().__init__(target.ip, target.port, timeout=timeout)
        self._sni_hostname = target.host
        self._ssl_context = ssl.create_default_context()

    def connect(self) -> None:  # pragma: no cover - exercised only with real TLS
        sock = socket.create_connection((self.host, self.port), self.timeout)
        self.sock = self._ssl_context.wrap_socket(sock, server_hostname=self._sni_hostname)


def _connect_and_request(
    target: ResolvedTarget,
    *,
    method: str,
    path: str,
    extra_headers: dict[str, str],
    timeout: float,
    max_body_bytes: int,
    url_for_error: str,
) -> tuple[int, list[tuple[str, str]], bytes]:
    """The one place a socket is actually opened. Only reachable with a
    `ResolvedTarget` — never a bare string — which only `resolve_and_pin`
    produces.
    """
    conn: HTTPConnection
    if target.scheme == "https":
        conn = _PinnedHTTPSConnection(target, timeout=timeout)
    else:
        conn = HTTPConnection(target.ip, target.port, timeout=timeout)
    try:
        headers = {"Host": target.host, **extra_headers}
        conn.putrequest(method, path, skip_host=True)
        for name, value in headers.items():
            conn.putheader(name, value)
        conn.endheaders()
        response = conn.getresponse()
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = response.read(_READ_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > max_body_bytes:
                raise ResponseTooLargeError(url_for_error, max_body_bytes)
            chunks.append(chunk)
        return response.status, response.getheaders(), b"".join(chunks)
    finally:
        conn.close()


def guarded_fetch(
    url: str,
    *,
    authorization: TargetAuthorization,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    lab_resolver: LabResolver | None = None,
    env: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT_S,
    max_redirects: int = MAX_REDIRECTS,
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES,
) -> FetchResult:
    """Fetch `url` only after both I8 gates pass — for `url` AND, on every
    hop, for whatever URL a redirect points to next. Raises
    `ResponseTooLargeError` (never silently truncates) the moment any single
    hop's body would exceed `max_body_bytes`.
    """
    current_url = url
    chain: list[ResolvedTarget] = []
    extra_headers = dict(headers or {})
    if not any(k.lower() == "user-agent" for k in extra_headers):
        extra_headers["User-Agent"] = DEFAULT_USER_AGENT

    for _ in range(max_redirects + 1):
        parts = urlsplit(current_url)
        authorization.require(etld1(parts.hostname or ""))
        target = resolve_and_pin(current_url, lab_resolver=lab_resolver, env=env)

        path = parts.path or "/"
        if parts.query:
            path = f"{path}?{parts.query}"
        status, resp_headers, body = _connect_and_request(
            target,
            method=method,
            path=path,
            extra_headers=extra_headers,
            timeout=timeout,
            max_body_bytes=max_body_bytes,
            url_for_error=current_url,
        )

        if status in _REDIRECT_STATUSES:
            location = next((v for k, v in resp_headers if k.lower() == "location"), None)
            if location is None:
                return FetchResult(
                    status=status,
                    headers=tuple(resp_headers),
                    body=body,
                    final_url=current_url,
                    final_target=target,
                    redirect_chain=tuple(chain),
                )
            chain.append(target)
            current_url = urljoin(current_url, location)
            continue

        return FetchResult(
            status=status,
            headers=tuple(resp_headers),
            body=body,
            final_url=current_url,
            final_target=target,
            redirect_chain=tuple(chain),
        )

    raise SSRFBlockedError("too_many_redirects", f"exceeded {max_redirects} redirects from {url!r}")


__all__ = [
    "DEFAULT_MAX_BODY_BYTES",
    "DEFAULT_TIMEOUT_S",
    "DEFAULT_USER_AGENT",
    "MAX_REDIRECTS",
    "FetchResult",
    "ResponseTooLargeError",
    "guarded_fetch",
]

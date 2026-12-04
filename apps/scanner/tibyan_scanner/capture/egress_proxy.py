"""The local egress-guard forward proxy — Analysis/Detailed Analysis
3.txt §4.4.4 point 1: "وكيل أمامي محلي يعمل داخل حاوية العقدة، ومتصفح
Chromium مضبوط على استخدامه ... يثبّت العنوان المفحوص عند فتح الاتصال،
ويعيد الفحص عند كل إعادة توجيه وكل طلب فرعي."

**Why a real browser needs a proxy and not just `page.route()`:** a real
browser resolves DNS and opens its own TCP connections for every request it
makes. Playwright's `page.route()` can only allow/abort/modify a request
Playwright already knows about — it cannot force Chromium to connect to a
specific, already-validated IP address instead of re-resolving the hostname
itself at connect time, which is exactly the TOCTOU/DNS-rebinding gap
`tibyan_scanner.ssrf.resolve_and_pin`'s pinning exists to close (see that
module's docstring). Routing every one of Chromium's requests through this
proxy (Chromium launched with `--proxy-server=http://127.0.0.1:<port>`)
means the *actual* TCP connection for each request is the one this module
opens, to the IP `resolve_and_pin` validated immediately before — so pinning
is real for a browser-driven capture too, not only for the static-fetch path
in `tibyan_scanner.fetch_gate`.

**What this reuses, not reimplements (DRY/I8):** every validation decision
is made by calling the exact same `tibyan_scanner.authorization.
TargetAuthorization.require` and `tibyan_scanner.ssrf.resolve_and_pin` that
`fetch_gate.guarded_fetch` already uses for the non-browser capture path —
there is no second SSRF/authorization implementation here, only a second
*transport* (a byte-relay instead of `http.client`) that still must pass
through the one real gate before opening any socket.

**What this does and does not do (I7 scope boundary):** this proxy is a
validating relay, nothing more — for a CONNECT (HTTPS) tunnel it never sees
anything past the `CONNECT host:port` line (the rest is opaque encrypted
bytes, relayed unmodified); for a plain-HTTP absolute-form request it relays
headers/body unmodified, including any `Set-Cookie`. It does not redact
anything in transit — the browser needs real cookies/storage to behave
like a real browser. Redaction-at-source (I7) happens downstream, once,
when `tibyan_scanner.capture.browser_session` reads back what the browser
itself stored (`context.cookies()`, `localStorage`) through
`tibyan_scanner.redaction.FpKeyScope` — never here.
"""

from __future__ import annotations

import contextlib
import socket
import threading
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from tibyan_common.etld1 import etld1
from tibyan_scanner.authorization import AuthorizationError, TargetAuthorization
from tibyan_scanner.ssrf import LabResolver, ResolvedTarget, SSRFBlockedError, resolve_and_pin

_RECV_CHUNK = 65536
_HEADER_READ_LIMIT = 1 << 20  # 1 MiB of request-line+headers is already generous
_RELAY_TIMEOUT_S = 30.0


@dataclass(frozen=True)
class ProxiedRequestEvent:
    """One real, recorded decision the proxy made for one request/tunnel —
    the browser-driven equivalent of `tibyan_scanner.capture.session.
    CapturedRequest`. A blocked request is recorded, never silently
    dropped (same "still real evidence" principle `capture.session` already
    documents for the static-fetch path)."""

    target_host: str
    target_etld1: str
    method: str  # "CONNECT" or the original HTTP method
    allowed: bool
    blocked_reason: str | None = None


@dataclass
class _ProxyState:
    events: list[ProxiedRequestEvent] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def record(self, event: ProxiedRequestEvent) -> None:
        with self.lock:
            self.events.append(event)


def _read_until_double_crlf(sock: socket.socket) -> bytes:
    buf = b""
    while b"\r\n\r\n" not in buf:
        if len(buf) > _HEADER_READ_LIMIT:
            raise ValueError("request header too large")
        chunk = sock.recv(_RECV_CHUNK)
        if not chunk:
            break
        buf += chunk
    return buf


def _validate(
    *,
    host: str,
    port: int,
    scheme: str,
    method: str,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None,
    env: dict[str, str] | None,
    state: _ProxyState,
) -> ResolvedTarget | None:
    """The one place this proxy calls the real I8 gate. Returns the pinned
    target on success, or records a blocked event and returns `None` — the
    caller never gets to "forget" to check the return value meaningfully,
    since there is nothing else it could connect to."""
    host_etld1 = etld1(host)
    try:
        authorization.require(host_etld1)
        target = resolve_and_pin(
            f"{scheme}://{host}:{port}/", lab_resolver=lab_resolver, env=env
        )
    except (AuthorizationError, SSRFBlockedError) as exc:
        reason = getattr(exc, "reason", type(exc).__name__)
        state.record(
            ProxiedRequestEvent(
                target_host=host,
                target_etld1=host_etld1,
                method=method,
                allowed=False,
                blocked_reason=reason,
            )
        )
        return None
    state.record(
        ProxiedRequestEvent(
            target_host=host, target_etld1=host_etld1, method=method, allowed=True
        )
    )
    return target


def _relay(a: socket.socket, b: socket.socket) -> None:
    """Pump bytes from `a` to `b` until `a` closes or errors — used in both
    directions of a CONNECT tunnel, each half on its own thread."""
    try:
        while True:
            chunk = a.recv(_RECV_CHUNK)
            if not chunk:
                break
            b.sendall(chunk)
    except OSError:
        pass
    finally:
        for s in (a, b):
            with contextlib.suppress(OSError):
                s.shutdown(socket.SHUT_RDWR)


def _handle_connect(
    client: socket.socket,
    *,
    host: str,
    port: int,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None,
    env: dict[str, str] | None,
    state: _ProxyState,
) -> None:
    target = _validate(
        host=host,
        port=port,
        scheme="https",
        method="CONNECT",
        authorization=authorization,
        lab_resolver=lab_resolver,
        env=env,
        state=state,
    )
    if target is None:
        client.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
        return
    upstream = socket.create_connection((target.ip, target.port), timeout=_RELAY_TIMEOUT_S)
    try:
        client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        t1 = threading.Thread(target=_relay, args=(client, upstream), daemon=True)
        t2 = threading.Thread(target=_relay, args=(upstream, client), daemon=True)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
    finally:
        upstream.close()


def _rewrite_headers_force_close(rest: bytes) -> bytes:
    """Strip any `Connection`/`Proxy-Connection` header the client sent and
    force `Connection: close` — every plain-HTTP request this proxy
    forwards gets its own freshly-validated upstream connection (one
    request per validated connect), never a persistent connection a later,
    unvalidated request could silently ride along on."""
    try:
        decoded = rest.decode("latin-1")
    except UnicodeDecodeError:
        return rest
    head_part, _, body_part = decoded.partition("\r\n\r\n")
    lines = [
        line
        for line in head_part.split("\r\n")
        if line and not line.lower().startswith(("connection:", "proxy-connection:"))
    ]
    lines.append("Connection: close")
    rebuilt = "\r\n".join(lines) + "\r\n\r\n" + body_part
    return rebuilt.encode("latin-1")


def _handle_plain(
    client: socket.socket,
    head: bytes,
    *,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None,
    env: dict[str, str] | None,
    state: _ProxyState,
) -> None:
    """A plain (non-CONNECT) proxy request: the request line carries an
    absolute URI (`GET http://host/path HTTP/1.1`), per the HTTP proxy
    protocol a browser configured with `--proxy-server` uses for `http://`
    targets. Handles exactly one request per accepted connection (see
    `_rewrite_headers_force_close`) — a request body beyond what was read
    with the headers (POST/forms) is a disclosed non-goal of this first
    slice, matching Analysis 3 §4.4.2's own "لا ترسل نماذج" scope for the
    scanner itself."""
    line_end = head.index(b"\r\n")
    request_line = head[:line_end].decode("latin-1", errors="replace")
    parts = request_line.split(" ")
    if len(parts) < 2:
        client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
        return
    method, absolute_uri = parts[0], parts[1]
    url_parts = urlsplit(absolute_uri)
    host = url_parts.hostname
    if not host:
        client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
        return
    scheme = url_parts.scheme or "http"
    port = url_parts.port or (443 if scheme == "https" else 80)

    target = _validate(
        host=host,
        port=port,
        scheme=scheme,
        method=method,
        authorization=authorization,
        lab_resolver=lab_resolver,
        env=env,
        state=state,
    )
    if target is None:
        client.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
        return

    origin_form_path = url_parts.path or "/"
    if url_parts.query:
        origin_form_path = f"{origin_form_path}?{url_parts.query}"
    rest = _rewrite_headers_force_close(head[line_end + 2 :])
    rewritten_line = f"{method} {origin_form_path} HTTP/1.1\r\n".encode("latin-1")

    upstream = socket.create_connection((target.ip, target.port), timeout=_RELAY_TIMEOUT_S)
    try:
        upstream.sendall(rewritten_line + rest)
        # One direction is enough: the whole request (no body beyond what
        # was already buffered with the headers) was just sent in full
        # above; relay the response back until the upstream closes
        # (guaranteed by the forced `Connection: close`).
        _relay(upstream, client)
    finally:
        upstream.close()


class EgressGuardProxy:
    """A real, local, per-audit forward proxy a real browser is launched
    against. Every request it carries is independently re-validated
    through I8 (`authorization.require` + `ssrf.resolve_and_pin`) before
    any upstream socket opens — there is no code path in this class that
    opens a socket without having called `_validate` first.
    """

    def __init__(
        self,
        *,
        authorization: TargetAuthorization,
        lab_resolver: LabResolver | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        self._authorization = authorization
        self._lab_resolver = lab_resolver
        self._env = env
        self._state = _ProxyState()
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind(("127.0.0.1", 0))
        self._server.listen(64)
        self._port: int = self._server.getsockname()[1]
        self._thread: threading.Thread | None = None
        self._stopping = False

    @property
    def port(self) -> int:
        return self._port

    @property
    def proxy_url(self) -> str:
        return f"http://127.0.0.1:{self._port}"

    @property
    def events(self) -> tuple[ProxiedRequestEvent, ...]:
        with self._state.lock:
            return tuple(self._state.events)

    def _serve_one(self, client: socket.socket) -> None:
        try:
            head = _read_until_double_crlf(client)
            if not head:
                return
            if head.startswith(b"CONNECT "):
                line_end = head.index(b"\r\n")
                target_spec = head[len(b"CONNECT ") : line_end].split(b" ")[0].decode(
                    "latin-1"
                )
                host, _, port_s = target_spec.rpartition(":")
                _handle_connect(
                    client,
                    host=host or target_spec,
                    port=int(port_s) if port_s.isdigit() else 443,
                    authorization=self._authorization,
                    lab_resolver=self._lab_resolver,
                    env=self._env,
                    state=self._state,
                )
            else:
                _handle_plain(
                    client,
                    head,
                    authorization=self._authorization,
                    lab_resolver=self._lab_resolver,
                    env=self._env,
                    state=self._state,
                )
        except (OSError, ValueError):
            pass
        finally:
            with contextlib.suppress(OSError):
                client.close()

    def _accept_loop(self) -> None:
        while not self._stopping:
            try:
                client, _addr = self._server.accept()
            except OSError:
                break
            threading.Thread(target=self._serve_one, args=(client,), daemon=True).start()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping = True
        with contextlib.suppress(OSError):
            self._server.close()


__all__ = ["EgressGuardProxy", "ProxiedRequestEvent"]

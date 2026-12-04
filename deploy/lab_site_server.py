#!/usr/bin/env python3
"""DEPLOY-1 — production lab-fixture HTTP server.

Serves all `*.lab` fixture sites (`lab/tibyan_lab/scenarios/registry.py`'s
`ALL_SCENARIOS`) from ONE real `http.server.ThreadingHTTPServer`, exactly
the same pattern every real end-to-end test in this repo already uses
(`apps/api/tests/db/test_lab_pipeline_e2e.py::_make_lab_site_server` etc.):
one process, one port, requests differentiated by the HTTP `Host` header.

This is new deployment-support code, not a change to any gate/predicate
logic or generated schema — it only serves the SAME HTML the existing
`tibyan_lab.generator` functions already produce for tests.

Host naming convention (DEPLOY-1's own, documented in doc/DEPLOY.md):
  main site   : "<scenario_id>.lab"   e.g. "s1_honors_reject.lab"
  third party : whatever `SiteConfig.third_party_domains` already names
                (e.g. "ads.lab", "analytics.lab") — served as a 1x1 GIF
                tracking pixel from this SAME server/port.

Paired with `tibyan_scanner`'s `TIBYAN_LAB_HTTP_PORT`/`TIBYAN_LAB_HTTP_HOST`
env vars (`apps/scanner/tibyan_scanner/__main__.py::_build_lab_resolver`),
which make every `*.lab` hostname resolve to this one server for the
in-container scanner — no real DNS, no /etc/hosts edit, no real internet
egress for lab scans, matching this project's own existing test harness
exactly, just running continuously instead of per-test.
"""

from __future__ import annotations

import http.server
import os
import sys
from urllib.parse import parse_qs, urlsplit

from tibyan_lab.generator import render_index_html_for_consent_state, render_policy_html
from tibyan_lab.scenarios.registry import ALL_SCENARIOS

_TRACKER_PIXEL = b"GIF89a-tibyan-lab-synthetic-pixel"


def _main_host(scenario_id: str) -> str:
    return f"{scenario_id}.lab"


def _build_site_index() -> dict[str, object]:
    """host -> {'policy': bytes, 'scenario': Scenario} for every main site,
    plus a set of every third-party tracker host (served identically, a
    synthetic pixel, regardless of which scenario named it)."""
    sites: dict[str, object] = {}
    trackers: set[str] = set()
    for scenario in ALL_SCENARIOS:
        host = _main_host(scenario.scenario_id)
        sites[host] = {
            "scenario": scenario,
            "policy_html": render_policy_html(scenario).encode("utf-8"),
        }
        trackers.update(scenario.site_config.third_party_domains)
    return {"sites": sites, "trackers": trackers}


def make_handler(index: dict[str, object]) -> type[http.server.BaseHTTPRequestHandler]:
    sites: dict[str, dict[str, object]] = index["sites"]  # type: ignore[assignment]
    trackers: set[str] = index["trackers"]  # type: ignore[assignment]

    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 - stdlib handler method name
            host = (self.headers.get("Host") or "").split(":")[0].lower()
            if host in trackers:
                self._send(200, _TRACKER_PIXEL, "image/gif")
                return
            site = sites.get(host)
            if site is None:
                self._send(
                    404,
                    f"no tibyan lab fixture for Host={host!r}".encode(),
                    "text/plain; charset=utf-8",
                )
                return
            scenario = site["scenario"]
            path = urlsplit(self.path).path
            if path.startswith("/privacy-policy"):
                self._send(200, site["policy_html"], "text/html; charset=utf-8")
                return
            query = parse_qs(urlsplit(self.path).query)
            consent_state = query.get("consent", ["before"])[0]
            body = render_index_html_for_consent_state(scenario, consent_state).encode(
                "utf-8"
            )
            self._send(200, body, "text/html; charset=utf-8")

        def log_message(self, fmt: str, *args: object) -> None:  # noqa: D401
            sys.stderr.write(
                "tibyan-lab-site-server: " + (fmt % args) + "\n"
            )

    return Handler


def main() -> None:
    host = os.environ.get("TIBYAN_LAB_HTTP_HOST", "127.0.0.1")
    port = int(os.environ.get("TIBYAN_LAB_HTTP_PORT", "8700"))
    index = _build_site_index()
    handler = make_handler(index)
    server = http.server.ThreadingHTTPServer((host, port), handler)
    hosts = ", ".join(sorted(index["sites"].keys())) if isinstance(index["sites"], dict) else ""
    print(
        f"tibyan-lab-site-server: listening on {host}:{port} — serving: {hosts}",
        flush=True,
    )
    server.serve_forever()


if __name__ == "__main__":
    main()

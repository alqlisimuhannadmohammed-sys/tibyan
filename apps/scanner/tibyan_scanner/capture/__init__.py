"""Real capture primitives — HTML subresource discovery and the guarded
session runner built on `tibyan_scanner.fetch_gate`.

**Disclosed scope boundary (`doc/phases/B7-report.md`, `doc/ASSUMPTIONS.md`):**
Analysis 3 §4.4 specifies a Chromium/Playwright-driven capture (real DOM,
JS execution, CDP network events, screenshots, consent-UI automation/E3).
This sandbox has no network path to the Playwright/Chrome-for-Testing CDN
(two real attempts during this phase both failed with DNS/connection
errors — recorded in `doc/phases/B7-report.md`, not assumed), so no
Chromium binary could be installed here, and no untested Playwright glue
code is shipped as if it were verified. What *is* real here: an HTML
subresource parser and a session runner that performs genuine TCP/HTTP I/O
through the real `fetch_gate.guarded_fetch` (DNS resolution, IP
classification, pinning, redirect re-validation, authorization — all of
it) against a real local HTTP server, and discovers/loads whatever
`<img>`/`<script>`/`<iframe>`/`<link>` resources a fetched page actually
references. It cannot execute JavaScript or click a consent banner — the
first real end-to-end integration test (`apps/scanner/tests/
test_lab_integration.py`) accounts for consent state through which page
*variant* it requests (a server-side selection), not through driving a
browser UI. Full browser-driven capture (and the consent-automation engine,
E3) remains unbuilt, to be completed once Chromium is actually installable
in the target environment.
"""

from __future__ import annotations

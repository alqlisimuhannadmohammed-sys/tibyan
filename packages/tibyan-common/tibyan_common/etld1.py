"""A deliberately minimal eTLD+1 ("registrable domain") extractor.

**Disclosed simplification (`doc/ASSUMPTIONS.md`):** this is *not* backed by
the real Public Suffix List. It returns the last two dot-separated labels of
a hostname (e.g. `sub.ads.lab` -> `ads.lab`, `tracker.example.com` ->
`example.com`), which is wrong for any domain under a multi-label public
suffix such as `example.co.uk` (would wrongly return `co.uk`). No caller in
this phase (`apps/scanner`'s egress-guard/authorization gates, which only
ever see literal IPs, `localhost`, and synthetic `*.lab` hosts) is affected
by that gap, but a real production entity-resolution/authorization engine
(E5, B8+) must replace this with a real PSL-backed implementation
(`publicsuffix2`/`tldextract` or equivalent) before it is trusted for real
third-party-domain classification. Kept in `tibyan_common` (not duplicated
in `apps/scanner` and `apps/api` separately) per CLAUDE.md's DRY rule.
"""

from __future__ import annotations

import ipaddress


def etld1(host: str) -> str:
    """Best-effort registrable domain for `host`.

    An IP-literal host (either family) or a bare single-label host (e.g.
    `localhost`) is returned unchanged — there is no "registrable domain"
    narrower than the host itself in either case.
    """
    normalized = host.strip().lower().rstrip(".")
    try:
        ipaddress.ip_address(normalized)
        return normalized
    except ValueError:
        pass
    labels = normalized.split(".")
    if len(labels) <= 2:
        return normalized
    return ".".join(labels[-2:])


__all__ = ["etld1"]

"""Re-export of `tibyan_common.signing` — moved there in B8
(`doc/DECISIONS.md#D-ENG-B8-1`) so `apps/api`'s real `agent_api` server can
verify the exact signature scheme this module's callers sign with, without
either side importing the other (`.importlinter#api-never-imports-scanner`
/ `#scanner-never-imports-api`). No behaviour changed; every name below is
identical to B7's original module. See `tibyan_common.signing` for the
full docstring.
"""

from __future__ import annotations

from tibyan_common.signing import (
    MAX_CLOCK_SKEW_SECONDS,
    NodeIdentity,
    SignatureVerificationError,
    SignedRequestHeaders,
    generate_node_identity,
    public_key_from_bytes,
    sign_request,
    verify_signature,
)

__all__ = [
    "MAX_CLOCK_SKEW_SECONDS",
    "NodeIdentity",
    "SignatureVerificationError",
    "SignedRequestHeaders",
    "generate_node_identity",
    "public_key_from_bytes",
    "sign_request",
    "verify_signature",
]

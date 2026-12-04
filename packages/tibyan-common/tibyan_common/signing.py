"""Ed25519 request signing — shared between `apps/scanner` (the signer) and
`apps/api`'s `agent_api` (the verifier) for the `/agent/v1` protocol
(Analysis/Detailed Analysis 3.txt §4.4.7: "توقيع الطلبات بمفتاح Ed25519 لكل
عقدة"). Moved here from `apps/scanner/tibyan_scanner/protocol/signing.py`
(B7) in B8 (`doc/DECISIONS.md#D-ENG-B8-1`), for the same structural reason
B7 moved Lab Mode down a layer (`D-ENG-B7-1`): the real `agent_api` server
built in B8 must *verify* the exact same signature scheme the scanner
*signs* with, but `tibyan` (apps/api) may never import `tibyan_scanner`
(`.importlinter#api-never-imports-scanner`) and `tibyan_scanner` may never
import `tibyan` (`#scanner-never-imports-api`) — so the one shared
primitive has to live one layer down, in `packages/tibyan-common`, which
both sides are already allowed to import. `tibyan_scanner.protocol.signing`
now only re-exports this module (same names, same behaviour, no call site
elsewhere had to change).

The signed string is a canonical concatenation of method, path, a UTC
timestamp, and the SHA-256 of the body — so a signature cannot be replayed
against a different method/path/body, and `verify_signature` additionally
enforces a maximum clock skew to bound replay of an intercepted signed
request.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

MAX_CLOCK_SKEW_SECONDS = 300


class SignatureVerificationError(RuntimeError):
    """Raised for a missing, malformed, mismatched, or stale signature —
    the agent_api gateway is expected to reject the whole request on this,
    never attempt a partial/soft acceptance.
    """


@dataclass(frozen=True)
class NodeIdentity:
    """One scan node's Ed25519 keypair + its `ops.nodes.key_id`."""

    key_id: str
    private_key: Ed25519PrivateKey

    @property
    def public_key(self) -> Ed25519PublicKey:
        return self.private_key.public_key()

    @property
    def public_key_bytes(self) -> bytes:
        from cryptography.hazmat.primitives import serialization

        return self.public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )


def generate_node_identity(key_id: str) -> NodeIdentity:
    """Generate a fresh test keypair. Production node keys are provisioned
    out-of-band and registered in `ops.nodes.public_key` — this helper is
    for tests and local development only.
    """
    return NodeIdentity(key_id=key_id, private_key=Ed25519PrivateKey.generate())


def public_key_from_bytes(raw: bytes) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(raw)


def _signing_string(*, method: str, path: str, timestamp: str, body_sha256_hex: str) -> bytes:
    return f"{method.upper()}\n{path}\n{timestamp}\n{body_sha256_hex}".encode()


@dataclass(frozen=True)
class SignedRequestHeaders:
    key_id: str
    timestamp: str
    signature_hex: str

    def as_headers(self) -> dict[str, str]:
        return {
            "X-Node-Key-Id": self.key_id,
            "X-Node-Timestamp": self.timestamp,
            "X-Node-Signature": self.signature_hex,
        }


def sign_request(
    identity: NodeIdentity, *, method: str, path: str, body: bytes, now: float | None = None
) -> SignedRequestHeaders:
    timestamp = str(int(now if now is not None else time.time()))
    body_sha256_hex = hashlib.sha256(body).hexdigest()
    signature = identity.private_key.sign(
        _signing_string(
            method=method, path=path, timestamp=timestamp, body_sha256_hex=body_sha256_hex
        )
    )
    return SignedRequestHeaders(
        key_id=identity.key_id, timestamp=timestamp, signature_hex=signature.hex()
    )


def verify_signature(
    public_key: Ed25519PublicKey,
    *,
    method: str,
    path: str,
    body: bytes,
    timestamp: str,
    signature_hex: str,
    now: float | None = None,
    max_skew_seconds: int = MAX_CLOCK_SKEW_SECONDS,
) -> None:
    """Raise `SignatureVerificationError` unless the signature is valid
    for exactly this (method, path, body) AND the timestamp is within the
    allowed clock skew of `now`.
    """
    try:
        ts = int(timestamp)
    except ValueError as exc:
        raise SignatureVerificationError(f"malformed timestamp {timestamp!r}") from exc

    current = now if now is not None else time.time()
    if abs(current - ts) > max_skew_seconds:
        raise SignatureVerificationError(
            f"timestamp {ts} outside allowed skew of {max_skew_seconds}s from {current}"
        )

    body_sha256_hex = hashlib.sha256(body).hexdigest()
    signing_string = _signing_string(
        method=method, path=path, timestamp=timestamp, body_sha256_hex=body_sha256_hex
    )
    try:
        signature = bytes.fromhex(signature_hex)
    except ValueError as exc:
        raise SignatureVerificationError("malformed signature hex") from exc
    try:
        public_key.verify(signature, signing_string)
    except InvalidSignature as exc:
        raise SignatureVerificationError("signature does not match request") from exc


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

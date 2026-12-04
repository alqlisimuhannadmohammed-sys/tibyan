"""B28 — a scan node's persisted Ed25519 identity file: shared by the
node-registration tool (`tools/register_scan_node.py`, which calls
`tibyan.agent_api.nodes.register_node`) and the real scanner loop
(`python -m tibyan_scanner`, `apps/scanner/tibyan_scanner/__main__.py`),
both of which need the exact same on-disk private key so a node registered
once keeps signing `/agent/v1` requests with the identity `ops.nodes`
actually has on file — never a fresh key generated independently by each
process (which would make every scanner run fail `agent_api`'s real
Ed25519 verification with a real 401, `unregistered_key`).

Lives in `tibyan_common` — not duplicated in `apps/api` and `apps/scanner`
separately — per CLAUDE.md's own rule for exactly this situation ("الدوال
المشتركة بين الماسح وAPI ... في packages/tibyan-common حصراً"): the
registration tool needs `tibyan.agent_api.nodes`/a DSN (API-side), the
scanner loop needs none of that and must never import `tibyan`
(`.importlinter#scanner-never-imports-api`) — the one thing both genuinely
share is "load/create this file", which is what this module is.

The private key is raw 32 bytes on disk (`Ed25519PrivateKey`'s own
`Encoding.Raw`/`PrivateFormat.Raw` — no PEM wrapper, no passphrase: this is
a local-dev convenience file, not a production KMS-backed secret). The
node's `key_id` (the string `ops.nodes.key_id`/`X-Node-Key-Id` carries) is
derived deterministically from the public key (`public_key_bytes.hex()`)
rather than stored separately, so the file alone is sufficient to
reconstruct the full `NodeIdentity` — no second piece of state to keep in
sync with it.

I7: this module never logs/prints the private key bytes or their hex
encoding anywhere; callers must not either (the key file path itself is
not a secret and may be logged).
"""

from __future__ import annotations

import contextlib
import os
import stat
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

from tibyan_common.signing import NodeIdentity

_RAW_KEY_LENGTH_BYTES = 32


def _key_id_for(private_key: Ed25519PrivateKey) -> str:
    """Deterministic, derivable-from-the-key-alone node identifier — the
    public key itself, hex-encoded. Not a secret (a public key is, by
    definition, meant to be shared); this is what makes the key *file* the
    single source of truth with nothing else to persist alongside it.
    """
    public_bytes = private_key.public_key().public_bytes(
        encoding=Encoding.Raw, format=PublicFormat.Raw
    )
    return public_bytes.hex()


def load_node_identity(key_file: str | Path) -> NodeIdentity:
    """Load an existing key file. Raises `FileNotFoundError` with a clear
    message if it does not exist yet — a scanner loop started before the
    node was ever registered is a real operator error, not something to
    paper over by silently generating a throwaway identity that `ops.nodes`
    has never heard of (that would just turn into a confusing real 401
    later instead of a clear startup error now).
    """
    path = Path(key_file)
    if not path.is_file():
        raise FileNotFoundError(
            f"لا يوجد ملف مفتاح عقدة في {path} — شغّل أداة التسجيل أولاً "
            "(tools/register_scan_node.py) قبل بدء حلقة الماسح."
        )
    raw = path.read_bytes()
    if len(raw) != _RAW_KEY_LENGTH_BYTES:
        raise ValueError(
            f"{path}: expected a {_RAW_KEY_LENGTH_BYTES}-byte raw Ed25519 private key, "
            f"got {len(raw)} bytes — refusing to guess."
        )
    private_key = Ed25519PrivateKey.from_private_bytes(raw)
    return NodeIdentity(key_id=_key_id_for(private_key), private_key=private_key)


def _restrict_permissions(path: Path) -> None:
    """Best-effort restriction to owner-only read/write. POSIX honors this
    exactly (0o600); Windows' own ACL model does not map onto `os.chmod`
    the same way, so this is a defense-in-depth best effort there, not a
    guarantee — never raises if the underlying platform refuses it (a
    missing permission tightening must not be the reason the whole tool
    fails), see the module's own callers for the accompanying `.gitignore`
    coverage, which is the restriction that actually matters most here.
    """
    with contextlib.suppress(OSError):
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def ensure_node_identity_file(key_file: str | Path) -> NodeIdentity:
    """Idempotent: if `key_file` already holds a valid raw Ed25519 private
    key, load and return it unchanged (a second call — by the registration
    tool re-run, or by the scanner loop after the tool already ran — must
    reuse the same identity, never silently rotate it). Otherwise generate
    a fresh one, write it to `key_file` (parent directories created as
    needed) with best-effort restricted permissions, and return it.

    Never logs/prints the raw key. The caller is responsible for making
    sure `key_file`'s location is covered by `.gitignore` (the default this
    project's own scripts use, `.local-run/`, already is).
    """
    path = Path(key_file)
    if path.is_file():
        return load_node_identity(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    private_key = Ed25519PrivateKey.generate()
    raw = private_key.private_bytes(
        encoding=Encoding.Raw, format=PrivateFormat.Raw, encryption_algorithm=NoEncryption()
    )
    path.write_bytes(raw)
    _restrict_permissions(path)
    return NodeIdentity(key_id=_key_id_for(private_key), private_key=private_key)


__all__ = ["ensure_node_identity_file", "load_node_identity"]

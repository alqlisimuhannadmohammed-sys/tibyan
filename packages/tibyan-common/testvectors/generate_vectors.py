"""Generates `redaction-vectors.json` — the AC-8.7 shared test vectors
(entropy/fingerprint/charset/path-redaction) consumed by BOTH the Python
implementation's own regression test (`packages/tibyan-common/tests/
test_shared_vectors.py`) and the TypeScript port used by `apps/extension`
(`apps/extension/src/core/redaction/vectors.test.ts`).

Run once (`python packages/tibyan-common/testvectors/generate_vectors.py`)
whenever a case is added; the output is checked into git like any other
fixture — this script is not executed by CI itself, only by a human/agent
extending the vector set, exactly like `packages/schemas/testvectors` (B2)
already established the pattern for.

`fp_key_hex` is a FIXED, PUBLIC, test-only 32-byte key (never a production
value — `tibyan_common.fingerprint.generate_fp_key` forbids a fixed key in
production precisely so fingerprints cannot be correlated across audits;
this file exists only to make ONE recorded fingerprint reproducible for a
cross-language equality test).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_THIS_DIR.parent))

from tibyan_common.charset import classify_charset  # noqa: E402
from tibyan_common.entropy import entropy_millibits  # noqa: E402
from tibyan_common.fingerprint import fingerprint  # noqa: E402
from tibyan_common.path_redaction import redact_path  # noqa: E402

FP_KEY_HEX = "".join(f"{i:02x}" for i in range(32))

ENTROPY_CASES = ["", "aaaa", "ab", "sid_a1b2c3d4e5f6a7b8", "مرحبا بالعالم", "0123456789"]
FINGERPRINT_CASES = ["", "s3cr3t_cookie_value_123", "مرحبا", "AbCdEf0123456789"]
CHARSET_CASES = [
    "",
    "12345",
    "deadBEEF01",
    "aGVsbG8td29ybGQ_",
    "abcXYZ789",
    "token-with.punct_chars:ok",
    "مرحبا",
    "a!@#$%^&*()",
]
PATH_CASES = [
    "",
    "/",
    "/privacy-policy",
    "/users/3f9ab12c8e0d4f6a9b1c2d3e4f5a6b7c/profile",
    "/a1b2c3d4e5f6a7b8",
    "/cookie-policy-and-privacy-notice",
    "/segment1/segment2/12345678901234567",
    "/f47ac10b-58cc-4372-a567-0e02b2c3d479/edit",
]


def main() -> None:
    fp_key = bytes.fromhex(FP_KEY_HEX)
    out = {
        "fp_key_hex": FP_KEY_HEX,
        "entropy_millibits": [
            {"input_utf8": s, "expected_millibits": entropy_millibits(s.encode("utf-8"))}
            for s in ENTROPY_CASES
        ],
        "fingerprint_hex": [
            {"input_utf8": s, "expected_fp_hex": fingerprint(fp_key, s.encode("utf-8")).hex()}
            for s in FINGERPRINT_CASES
        ],
        "charset_class": [
            {"input_utf8": s, "expected_class": classify_charset(s.encode("utf-8"))}
            for s in CHARSET_CASES
        ],
        "path_redaction": [{"input_path": p, "expected": redact_path(p)} for p in PATH_CASES],
    }
    target = _THIS_DIR / "redaction-vectors.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {target}")


if __name__ == "__main__":
    main()

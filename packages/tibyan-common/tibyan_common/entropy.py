"""Shannon entropy over bytes, scaled to an integer number of millibits.

CLAUDE.md names entropy explicitly as one of the functions that must have a
single source of truth in `tibyan_common` ("الإنتروبيا، البصمة HMAC، التطبيع،
تنقيح المسار ... مصدر واحد للحقيقة"), shared between `apps/scanner` (which
computes it at capture time, I7 redaction-at-source) and any future consumer
in `apps/api`. It was deliberately *not* built in B4 (`doc/DECISIONS.md
#D-ENG-B4-6`: "لا مستدعٍ فعلي بعد") — B7 is that first real caller.

Analysis 4 §4.5.1 is explicit that fractional quantities are never hashed or
stored as floats ("لا أعداد عشرية في ما يُجزَّأ: الإنتروبيا تُخزَّن
entropy_millibits integer"), matching `evid.value_observations
.entropy_millibits integer` (`apps/api/migrations/sql/0003_evid.sql`). This
module is the only place that computes the float Shannon entropy and scales
it to that integer column shape — scanner and any other consumer must call
this, never recompute their own rounding.
"""

from __future__ import annotations

import math
from collections import Counter

_MILLIBITS_PER_BIT = 1000


def shannon_entropy_bits(data: bytes) -> float:
    """Shannon entropy of `data`, in bits per byte, over the byte alphabet.

    Empty input has zero entropy by definition (no symbols to be uncertain
    about) rather than raising — a zero-length captured value is a real,
    representable observation (e.g. an empty cookie value), not an error.
    """
    if not data:
        return 0.0
    counts = Counter(data)
    n = len(data)
    entropy = 0.0
    for count in counts.values():
        p = count / n
        entropy -= p * math.log2(p)
    return entropy


def entropy_millibits(data: bytes) -> int:
    """Total Shannon entropy of `data` (bits-per-byte * length), scaled to an
    integer number of millibits and rounded to the nearest integer — the
    exact shape `evid.value_observations.entropy_millibits` requires.
    """
    total_bits = shannon_entropy_bits(data) * len(data)
    return round(total_bits * _MILLIBITS_PER_BIT)


__all__ = ["entropy_millibits", "shannon_entropy_bits"]

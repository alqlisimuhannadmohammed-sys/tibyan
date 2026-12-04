"""BEH-04: سلسلة المُبادِر (الاسم الحرفي في قسم الجسم: "سلسلة المُطلِق") —
Analysis/Detailed Analysis 4.txt §5.4(ج), quoted in full:

> من `initiator` في الحدث إلى سكربت المصدر، ثم إلى الطلب الذي حمّل ذلك
> السكربت، صعوداً حتى أول سكربت طرف أول أو المحلّل (parser).
> **المُطلِق != المستقبِل.** مدير الوسوم (مثل GTM) قد يكون مُطلِقاً بينما
> المستقبِل مضيف آخر. تُخزَّن السلسلة في `initiator_chain`، ويُحدَّد
> المستقبِل بـ `target_host` فقط.
> الأحداث التي ينشئها سكربت مضمَّن في صفحة طرف ثالث (iframe) تُسجَّل مع
> نطاق الإطار.

(The catalog table in Analysis 1 §2.3 names this item "سلسلة المُبادِر" —
same feature, the body section header spells it "سلسلة المُطلِق"; both
names are kept in this docstring since the source itself is inconsistent,
not this module.)

**Where this lives, and why (`doc/DECISIONS.md#D-ENG-B20-*`):** this is a
raw, observational capture-time fact — `evid.events.initiator_chain jsonb`
(`apps/api/migrations/sql/0003_evid.sql`) stores exactly what CDP reported
for that request, climbed once at capture time, the same way
`tibyan_scanner.redaction.FpKeyScope` computes `value_fp`/`entropy_millibits`
at capture time rather than deferring them to the worker. Unlike BEH-06/07/08
(E4's identifier *classification*, which Analysis 4 §5.6(أ) explicitly says
runs in the worker because it needs cross-session comparison and reference
dictionaries), nothing about climbing an already-captured initiator stack
needs a database, a reference table, or cross-session data — it is a pure
function of the CDP events a single browser session already produced. It is
scanner-local (not `apps/api/tibyan/domain`) because `apps/scanner` must
never be imported by `apps/api` and vice versa (`.importlinter`'s
`scanner-never-imports-api`/`api-never-imports-scanner` contracts) — the two
packages share nothing but `packages/schemas`/`tibyan_common`, and this
logic has no reason to cross that boundary.

**What CDP actually reports (per `Network.requestWillBeSent`'s `initiator`
field — checked against the installed Playwright/Chromium's own CDP
protocol spec at build time, not assumed from memory, matching Analysis
4 §5.4(ب)'s explicit instruction "أسماء الأحداث والحقول في CDP تُتحقق من
وثائق نسخة Chromium/Playwright المثبّتة... لا أفترض تطابقها مع ما أذكره من
الذاكرة"):** `initiator.type` is one of `"parser"`, `"script"`, `"preload"`,
`"SignedExchange"`, or `"other"`; for `"script"`, `initiator.stack.
callFrames[]` is an ordered list of call frames, each carrying a `url` —
`callFrames[0].url` is the immediate initiating script. This module reads
only `type` and the first call frame's URL per hop (deeper frames in the
same stack are the same script's own call stack, not a different
initiating script, so they do not change which script is credited).

**Climbing logic, pure, no I/O:** given the raw initiator of a request, and
a map from script URL to *that script's own* raw initiator (built by the
caller from every request the same session observed, since a script is
itself the body of some earlier request), climb parent-initiator links
until one of:
- the initiator is `"parser"` (reached the document parser — the chain's
  root, nothing to climb further);
- the climbed-to script's own eTLD+1 equals the first-party eTLD+1 passed
  in ("حتى أول سكربت طرف أول") — Analysis is explicit the tag-manager
  example (GTM) can be this first-party initiator while the eventual
  *recipient* (`target_host` on the original request, untouched by this
  module) is a different, third-party host;
- no further data is available (the script that loaded the current script
  was never itself observed as a request in this session — a real,
  disclosed limitation, not a bug: e.g. it was already cached/not
  re-fetched, or capture started after it loaded);
- a cycle is detected, or `max_depth` hops have been climbed (defensive
  bounds — Analysis does not specify a depth limit; this is a reasonable,
  disclosed safety bound against malformed/cyclical data, not a feature).

**iframe scoping ("نطاق الإطار")**: this module does not itself resolve
frame scoping — `RawInitiator.frame_etld1`, when the caller has it (CDP's
`Network.requestWillBeSent` also carries a `frameId`, separately resolvable
to a frame URL via `Page.frameAttached`/`Page.frameNavigated`), is carried
through unchanged onto every `InitiatorFrame` so a caller can attach it to
the stored chain; this module's own climbing logic (which script loaded
which) is identical regardless of which frame it ran in.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

INITIATOR_KINDS: frozenset[str] = frozenset(
    {"parser", "script", "preload", "SignedExchange", "other"}
)

DEFAULT_MAX_DEPTH = 10


@dataclass(frozen=True)
class RawInitiator:
    """What one captured request's CDP `initiator` field reported, reduced
    to only what `build_initiator_chain` needs."""

    kind: str  # one of INITIATOR_KINDS
    script_url: str | None = None  # callFrames[0].url, for kind == "script"
    frame_etld1: str | None = None  # the frame this request ran in, if known

    def __post_init__(self) -> None:
        if self.kind not in INITIATOR_KINDS:
            raise ValueError(f"{self.kind!r} is not one of {sorted(INITIATOR_KINDS)}")


@dataclass(frozen=True)
class InitiatorFrame:
    """One hop of the stored `initiator_chain`, immediate initiator first."""

    kind: str  # "script" | "parser"
    url: str | None = None
    frame_etld1: str | None = None


@dataclass(frozen=True)
class InitiatorChainResult:
    chain: tuple[InitiatorFrame, ...]
    truncated_reason: str | None = None  # None | "no_further_data" | "cycle" | "max_depth"


def build_initiator_chain(
    initiator: RawInitiator,
    *,
    loaded_by: Mapping[str, RawInitiator],
    first_party_etld1: str,
    etld1_of_url: Callable[[str], str],
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> InitiatorChainResult:
    """Climb from `initiator` up to the first first-party script or the
    parser, per the Analysis 4 §5.4(ج) algorithm quoted in this module's
    docstring. `loaded_by` maps a script URL to the `RawInitiator` of the
    request that itself fetched that script (built by the caller from every
    request observed in one session) — a script URL absent from it means
    this session never observed that script being fetched, a real,
    disclosed capture limitation (`truncated_reason="no_further_data"`),
    not an error.
    """
    chain: list[InitiatorFrame] = []
    current = initiator
    seen_urls: set[str] = set()

    for _hop in range(max_depth):
        if current.kind != "script" or not current.script_url:
            if current.kind == "parser":
                chain.append(InitiatorFrame(kind="parser", frame_etld1=current.frame_etld1))
            return InitiatorChainResult(chain=tuple(chain), truncated_reason=None)

        script_url = current.script_url
        chain.append(
            InitiatorFrame(kind="script", url=script_url, frame_etld1=current.frame_etld1)
        )

        if etld1_of_url(script_url) == first_party_etld1:
            return InitiatorChainResult(chain=tuple(chain), truncated_reason=None)

        if script_url in seen_urls:
            return InitiatorChainResult(chain=tuple(chain), truncated_reason="cycle")
        seen_urls.add(script_url)

        nxt = loaded_by.get(script_url)
        if nxt is None:
            return InitiatorChainResult(chain=tuple(chain), truncated_reason="no_further_data")
        current = nxt

    return InitiatorChainResult(chain=tuple(chain), truncated_reason="max_depth")


def initiator_chain_to_jsonable(result: InitiatorChainResult) -> list[dict[str, object]]:
    """The literal shape stored in `evid.events.initiator_chain jsonb` —
    plain, schema-free list of `{kind, url, frame_etld1}` objects, immediate
    initiator first. A separate function (not a `dataclasses.asdict` call
    site scattered across callers) so the stored shape has exactly one
    definition."""
    return [
        {"kind": f.kind, "url": f.url, "frame_etld1": f.frame_etld1} for f in result.chain
    ]


__all__ = [
    "DEFAULT_MAX_DEPTH",
    "INITIATOR_KINDS",
    "InitiatorChainResult",
    "InitiatorFrame",
    "RawInitiator",
    "build_initiator_chain",
    "initiator_chain_to_jsonable",
]

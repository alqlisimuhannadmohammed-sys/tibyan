"""B29 Part A2 (F3): HTML -> clean text for a fetched policy document.

Uses `BeautifulSoup` (MIT, `doc/licenses.md`'s B29 entry) with Python's own
built-in `html.parser` backend — no extra native-parser dependency
(`lxml`/`html5lib`) was added or audited for this phase. The output is
`evid.documents.text_original`: every later claim quote is verified
byte-for-byte against exactly this string (`core.verify_claim_quote`,
I2) — so this function must be a pure, deterministic text transform with no
network/DB access of its own (testable standalone, no fixture server
needed).

What it strips: `<script>`/`<style>`/`<noscript>`/`<template>`/
`<svg>`/HTML comments (never real policy prose). What it keeps: every other
visible text node, including Arabic RTL content unchanged (BeautifulSoup
operates on Unicode codepoints throughout, so right-to-left text is never
reordered or mis-decoded here) and template placeholder tokens like
`{{var}}`/`{% tag %}` left as literal text (a real unrendered template
leaking into text_original is an honest fetch-time fact, not something this
function is allowed to silently guess a replacement for).
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Comment

_STRIP_TAGS: tuple[str, ...] = ("script", "style", "noscript", "template", "svg", "head")
_BLANK_LINE_RE = re.compile(r"[ \t ]*\n[ \t ]*")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_TRAILING_WS_RE = re.compile(r"[ \t ]+$", re.MULTILINE)


def html_to_text(html: str) -> str:
    """Deterministic HTML -> text. Never raises on malformed markup
    (`html.parser` is lenient by design, matching real-world policy pages);
    an empty/non-HTML input returns an empty-ish string rather than
    crashing the caller.
    """
    soup = BeautifulSoup(html, "html.parser")

    for tag_name in _STRIP_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()
    for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()

    raw_text = soup.get_text(separator="\n")
    # Collapse horizontal whitespace around newlines, then collapse runs of
    # blank lines to at most one — never touches the characters WITHIN a
    # line (a verbatim Arabic/English sentence survives exactly).
    text = _TRAILING_WS_RE.sub("", raw_text)
    text = _BLANK_LINE_RE.sub("\n", text)
    text = _MULTI_NEWLINE_RE.sub("\n\n", text)
    return text.strip("\n")


def looks_js_rendered(html: str, extracted_text: str) -> bool:
    """Heuristic-but-disclosed signal that `html` is a JS-rendered shell
    whose real content never appears in the static response body at all
    (A1's "صفحات JS" case) — used by the caller to decide whether a
    Chromium-rendered re-fetch is worth attempting. Never used to REJECT a
    real static page; only to trigger one extra, already-guarded fetch
    attempt. Two independent signals, either one is enough:

    1. The extracted text is implausibly short (a real privacy policy is
       always at least a few hundred characters of prose) while the raw
       HTML itself is not similarly short (so this isn't just a genuinely
       tiny/empty document).
    2. A known SPA root-mount marker (`id="root"`/`id="app"`/
       `ng-app`/`data-reactroot`) is present in the markup — the standard
       empty-shell fingerprint every major JS framework leaves behind.
    """
    stripped = extracted_text.strip()
    if len(html) > 300 and len(stripped) < 200:
        return True
    lowered = html.lower()
    spa_markers = ('id="root"', "id='root'", 'id="app"', "id='app'", "ng-app", "data-reactroot")
    return any(marker in lowered for marker in spa_markers) and len(stripped) < 400


__all__ = ["html_to_text", "looks_js_rendered"]

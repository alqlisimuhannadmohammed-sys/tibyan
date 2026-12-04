#!/usr/bin/env python3
"""B32b: regenerates `apps/renderer/tibyan_renderer/assets/fonts/
NotoNaskhArabic-Regular-static.ttf` from the variable font in the same
directory (`NotoNaskhArabic-Regular.ttf`, Google Fonts' published Noto
Naskh Arabic, SIL OFL 1.1 -- see `OFL.txt` in that directory).

Why a static instance at all: a *variable* TrueType font (one `fvar`
"wght" axis) embeds unreliably across PDF readers/extractors -- a single
static weight (400, "Regular") is all a report needs and embeds cleanly.
Re-run this only if the source variable font is ever updated/replaced;
the static output is committed to the repo, so this script does not need
to run as part of any build.

Usage (repo root): uv run python scripts/instance_arabic_font.py
"""

from __future__ import annotations

from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

_FONTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "apps"
    / "renderer"
    / "tibyan_renderer"
    / "assets"
    / "fonts"
)
_SOURCE = _FONTS_DIR / "NotoNaskhArabic-Regular.ttf"
_INSTANCES = {
    400: _FONTS_DIR / "NotoNaskhArabic-Regular-static.ttf",
    700: _FONTS_DIR / "NotoNaskhArabic-Bold-static.ttf",
}


def main() -> int:
    if not _SOURCE.exists():
        print(f"source variable font not found: {_SOURCE}")
        return 1
    for weight, output in _INSTANCES.items():
        font = TTFont(str(_SOURCE))
        if "fvar" not in font:
            print(f"{_SOURCE} has no 'fvar' table -- is it already static?")
            return 1
        instance = instantiateVariableFont(font, {"wght": weight})
        instance.save(str(output))
        print(f"wrote {output} (wght={weight})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

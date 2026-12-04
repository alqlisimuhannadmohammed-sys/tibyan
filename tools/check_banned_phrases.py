#!/usr/bin/env python3
"""ماسح العبارات الممنوعة (I12) — بوابة CI إلزامية (doc/spec/gates.md §"مسح العبارات الممنوعة").

يقرأ doc/spec/banned-phrases.md (مسودة حالياً — تُعتمد نهائياً في B2 بعد
مراجعة قانونية/لغوية، انظر doc/OPEN_QUESTIONS.md) ويستخرج كل عبارة من
أعمدة "عربي"/"إنجليزي" في جدول Markdown، ثم يبحث عنها حرفياً (lowercased
للإنجليزية) داخل مسارات مُعطاة (قوالب الأحكام الستة وحقل explain_ar عند
وجودها في B2+). B1: لا قوالب حقيقية بعد — هذا السكربت نفسه + بنيته هما
الهدف المُثبَت الآن؛ المسح الفعلي على المحتوى الحقيقي يبدأ في B2.

الاستخدام:
    python tools/check_banned_phrases.py <path> [<path> ...]

خروج 0 إن لم يوجد أي تطابق، وخروج 1 مع تفصيل كل تطابق لو وُجد.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BANNED_PHRASES_MD = REPO_ROOT / "doc" / "spec" / "banned-phrases.md"

# Markdown table rows look like: | التصنيف | عربي الأول، عربي الثاني | English one, english two |
_TABLE_ROW = re.compile(r"^\|(?P<cells>.+)\|\s*$")


def load_banned_phrases(md_path: Path) -> list[str]:
    phrases: list[str] = []
    for line in md_path.read_text(encoding="utf-8").splitlines():
        match = _TABLE_ROW.match(line.strip())
        if not match:
            continue
        cells = [c.strip() for c in match.group("cells").split("|")]
        if len(cells) < 3:
            continue
        # skip header / separator rows
        if cells[0] in ("التصنيف", "") or set(cells[0]) <= {"-", ":"}:
            continue
        for cell in cells[1:]:
            for phrase in cell.split("،") if "،" in cell else cell.split(","):
                phrase = phrase.strip()
                if phrase and len(phrase) > 1:
                    phrases.append(phrase)
    return phrases


def scan_file(path: Path, phrases: list[str]) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, IsADirectoryError):
        return hits
    lowered = text.lower()
    for phrase in phrases:
        needle = phrase.lower()
        if needle and needle in lowered:
            hits.append((str(path), phrase))
    return hits


def main(argv: list[str]) -> int:
    # Windows consoles default to a legacy codepage (cp1252) that cannot
    # encode Arabic text; force UTF-8 on stdout so this never crashes the
    # gate instead of reporting it. No-op on platforms already UTF-8.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]

    if not argv:
        print("Usage: python tools/check_banned_phrases.py <path> [<path> ...]")
        return 2

    phrases = load_banned_phrases(BANNED_PHRASES_MD)
    if not phrases:
        print(f"WARNING: no banned phrases loaded from {BANNED_PHRASES_MD}")

    all_hits: list[tuple[str, str]] = []
    for arg in argv:
        target = Path(arg)
        files = [target] if target.is_file() else sorted(target.rglob("*"))
        for file_path in files:
            if file_path.is_file():
                all_hits.extend(scan_file(file_path, phrases))

    if all_hits:
        print("BANNED PHRASES FOUND (I12 violation):")
        for file_path, phrase in all_hits:
            print(f"  {file_path}: {phrase!r}")
        return 1

    print(f"OK: no banned phrases found in {len(argv)} path(s), checked against "
          f"{len(phrases)} phrases from {BANNED_PHRASES_MD.relative_to(REPO_ROOT)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

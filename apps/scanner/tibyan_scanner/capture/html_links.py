"""Minimal subresource-URL discovery for the static HTML capture path.

Not an HTML renderer and not a JavaScript engine — it finds exactly the
attributes a real browser would also fetch as sub-resources on a page with
no client-side script (`src=`/`href=` on `img`/`script`/`iframe`/`link`),
nothing more. See `tibyan_scanner.capture.__init__` for the disclosed scope
boundary this exists within.
"""

from __future__ import annotations

from html.parser import HTMLParser

_SUBRESOURCE_ATTR: dict[str, str] = {
    "img": "src",
    "script": "src",
    "iframe": "src",
    "link": "href",
}


class _SubresourceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        wanted_attr = _SUBRESOURCE_ATTR.get(tag)
        if wanted_attr is None:
            return
        for name, value in attrs:
            if name == wanted_attr and value:
                self.urls.append(value)


def extract_subresource_urls(html: str) -> list[str]:
    """Every `src`/`href` value on a subresource-bearing tag, in document
    order, duplicates included (a page loading the same pixel twice is a
    real, observable fact, not something to silently dedupe)."""
    parser = _SubresourceParser()
    parser.feed(html)
    return parser.urls


__all__ = ["extract_subresource_urls"]

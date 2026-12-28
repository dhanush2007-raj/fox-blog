from __future__ import annotations

import math
import re
from typing import Any

import markdown
import nh3
from markdown.extensions import Extension
from markdown.inlinepatterns import SimpleTagInlineProcessor


class _StrikethroughExtension(Extension):
    def extendMarkdown(self, md: markdown.Markdown) -> None:
        md.inlinePatterns.register(
            SimpleTagInlineProcessor(r"(~{2})(.+?)\1", "del"),
            "strikethrough",
            175,
        )


ALLOWED_TAGS = {
    "a", "abbr", "audio", "b", "blockquote", "br", "code", "dd", "del", "details",
    "div", "dl", "dt", "em", "figcaption", "figure", "h1", "h2", "h3", "h4",
    "h5", "h6", "hr", "i", "img", "ins", "kbd", "li", "mark", "ol", "p",
    "pre", "q", "s", "samp", "small", "source", "span", "strong", "sub", "summary",
    "sup", "table", "tbody", "td", "tfoot", "th", "thead", "time", "tr", "ul", "video",
}

ALLOWED_ATTRIBUTES: dict[str, set[str]] = {
    "a": {"href", "title", "id", "download"},
    "abbr": {"title"},
    "audio": {"src", "controls", "preload"},
    "code": {"class"},
    "div": {"class", "id"},
    "h1": {"id"}, "h2": {"id"}, "h3": {"id"}, "h4": {"id"}, "h5": {"id"}, "h6": {"id"},
    "img": {"src", "alt", "title", "width", "height", "loading"},
    "li": {"id"},
    "ol": {"start"},
    "pre": {"class"},
    "source": {"src", "type"},
    "span": {"class"},
    "sup": {"id"},
    "td": {"align"},
    "th": {"align"},
    "time": {"datetime"},
    "video": {"src", "controls", "preload", "poster", "width", "height", "muted", "loop", "playsinline"},
}

ALLOWED_URL_SCHEMES = {"http", "https", "mailto"}


def render_markdown(source: str) -> str:
    """Convert Markdown into strict, XSS-sanitized HTML with zero-JS syntax highlighting."""
    md = markdown.Markdown(
        extensions=[
            "fenced_code",
            "codehilite",
            "tables",
            "footnotes",
            "sane_lists",
            "smarty",
            "toc",
            _StrikethroughExtension(),
        ],
        extension_configs={
            "codehilite": {"css_class": "highlight", "guess_lang": False, "noclasses": False},
            "toc": {"permalink": False},
        },
        output_format="html",
    )
    raw_html = md.convert(source or "")
    return nh3.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=ALLOWED_URL_SCHEMES,
        link_rel="noopener noreferrer",
    )


def estimate_reading_minutes(source: str) -> int:
    words = re.findall(r"\b\w+\b", source or "")
    return max(1, math.ceil(len(words) / 220))


def plain_excerpt(source: str, max_len: int = 160) -> str:
    text = re.sub(r"```.*?```", " ", source or "", flags=re.DOTALL)
    text = re.sub(r"[#*_`>\[\]\(\)]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def parse_markdown_with_frontmatter(raw_text: str) -> dict[str, Any]:
    text = raw_text.lstrip("\ufeff")
    meta: dict[str, str] = {}
    body = text
    match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n(.*)$", text, flags=re.DOTALL)
    if match:
        header_block, body = match.group(1), match.group(2)
        for line in header_block.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    else:
        bear_match = re.match(r"^(.*?)\r?\n___\s*\r?\n(.*)$", text, flags=re.DOTALL)
        if bear_match:
            header_block, body = bear_match.group(1), bear_match.group(2)
            for line in header_block.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip().lower()] = v.strip()

    return {
        "title": meta.get("title", "Untitled Note"),
        "slug": meta.get("slug") or meta.get("link", ""),
        "published_date": meta.get("published_date") or meta.get("date", ""),
        "tags": meta.get("tags", ""),
        "meta_description": meta.get("meta_description") or meta.get("description", ""),
        "is_page": meta.get("is_page", "false").lower() in {"true", "1", "yes"},
        "is_published": meta.get("publish", meta.get("is_published", "true")).lower() not in {"false", "0", "no"},
        "content": body.strip(),
    }

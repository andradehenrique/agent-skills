#!/usr/bin/env python3
"""Block catalog and renderer for brand-engine v0.5.

A composed page is a shell plus an ordered list of blocks. Each block is one
HTML fragment under ``assets/blocks`` carrying a ``<!-- BLOCK: name -->``
marker and a ``data-block="name"`` root. :func:`render_block` fills it from two
inputs:

- ``mapping`` — the page title, purpose and the fixed ``DEMO_*`` tokens. The
  caller already HTML-escaped these values.
- ``content`` — the per-block slots from the BRIEF. The renderer escapes them
  with :func:`html.escape` before insertion.

A missing or whitespace-only ``{{C_KEY}}`` slot becomes an empty string; the
block's first opening tag receives ``data-scaffold="key1 key2"`` so
``check_page.py`` can fail the unfinished page without placing markup inside an
attribute. Any other unreplaced ``{{...}}`` in the template is a caller bug and
raises :class:`BlockError`; literal placeholder braces in copy are preserved.

``custom`` is a sentinel, not a catalog block: it renders a composition comment
inside ``data-scaffold="custom"`` until handwritten HTML replaces it.

Run the tests directly::

    python3 skills/brand-engine/tests/test_blocks.py
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

# ---------------------------------------------------------------------------
# Public contract
# ---------------------------------------------------------------------------


class BlockError(ValueError):
    """An unknown block name or a block template left with placeholders."""


#: Landing blocks first, then app/surface, deck, report and social; ``custom``
#: is deliberately absent: it is a sentinel comment.
BLOCK_NAMES: tuple[str, ...] = (
    "hero-split",
    "proof",
    "steps",
    "cta",
    "app-board",
    "app-detail",
    "app-schedule",
    "app-form",
    "app-states",
    "deck-cover",
    "deck-statement",
    "deck-number",
    "deck-quote",
    "deck-closing",
    "report-cover",
    "report-summary",
    "report-table",
    "report-chart",
    "report-findings",
    "report-recommendations",
    "social-feed",
    "social-story",
    "social-post",
)

CUSTOM_BLOCK = "custom"
CUSTOM_COMMENT = "<!-- compose: custom section -->"
CUSTOM_SCAFFOLD = (
    '<div data-block="custom" data-scaffold="custom">'
    + CUSTOM_COMMENT
    + "</div>"
)

_BLOCK_DIR = Path(__file__).resolve().parents[1] / "assets" / "blocks"
_CONTENT_TOKEN = re.compile(r"\{\{C_([A-Z0-9_]+)\}\}")
_ANY_TOKEN = re.compile(r"\{\{([^{}]+)\}\}")
_FIRST_TAG = re.compile(r"<[A-Za-z][^>]*>")


def block_path(name: str) -> Path:
    """Return the fragment path for a catalog ``name``; fail with the catalog."""

    if name not in BLOCK_NAMES:
        available = ", ".join(BLOCK_NAMES)
        raise BlockError(
            f"unknown block {name!r}; available blocks: {available}"
        )
    return _BLOCK_DIR / f"{name}.html"


def render_block(
    name: str,
    mapping: dict[str, str],
    content: dict[str, str] | None = None,
) -> str:
    """Render block ``name`` with already-escaped ``mapping`` and raw ``content``.

    Content is escaped here because it comes from BRIEF prose. Empty and
    whitespace-only values are missing, exactly like absent slots. Substitution
    is a single pass over the original template, so literal ``{{...}}`` text in
    copy is preserved instead of being interpreted by a second pass.
    """

    if name == CUSTOM_BLOCK:
        return CUSTOM_SCAFFOLD

    path = block_path(name)
    try:
        template = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise BlockError(
            f"cannot read block {name!r} at {path}: {exc}"
        ) from exc

    raw_content = {
        str(key).upper(): str(value) for key, value in (content or {}).items()
    }
    escaped_content = {
        key: html.escape(value, quote=True)
        for key, value in raw_content.items()
        if value.strip()
    }
    values = dict(mapping)
    if name == "report-chart":
        values["REPORT_CHART_CONFIG"] = _report_chart_config(raw_content)

    missing: list[str] = []
    unknown: list[str] = []

    def fill_token(match: re.Match[str]) -> str:
        token = match.group(0)
        content_match = _CONTENT_TOKEN.fullmatch(token)
        if content_match is not None:
            key = content_match.group(1)
            if key in escaped_content:
                return escaped_content[key]
            missing.append(key)
            return ""

        key = match.group(1)
        if key in values:
            return str(values[key])
        unknown.append(key)
        return token

    text = _ANY_TOKEN.sub(fill_token, template)
    if unknown:
        names = ", ".join(_unique(unknown))
        raise BlockError(
            f"block {name!r} has unreplaced placeholder(s): {names}"
        )

    if missing:
        keys = " ".join(key.lower() for key in _unique(missing))
        text = _mark_scaffold(text, keys)

    return text


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _chart_value(value: str) -> int | float | str:
    """Keep chart labels/data faithful while normalizing simple numeric strings."""

    stripped = value.strip()
    if re.fullmatch(r"[+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+)", stripped):
        normalized = stripped.replace(",", ".")
        number = float(normalized)
        return int(number) if number.is_integer() else number
    return value


def _report_chart_config(content: dict[str, str]) -> str:
    """Build safe JSON chart config from the same four rows as the fallback."""

    labels = [content.get(f"ROW_{index}_PERIOD", "") for index in range(1, 5)]
    data = [
        _chart_value(content.get(f"ROW_{index}_VALUE", ""))
        for index in range(1, 5)
    ]
    config = {
        "type": "line",
        "data": {
            "labels": labels,
            "datasets": [
                {
                    "label": content.get("TITLE", ""),
                    "data": data,
                    "tension": 0.3,
                }
            ],
        },
        "options": {
            "plugins": {"legend": {"display": False}},
            "scales": {"y": {"beginAtZero": True}},
        },
    }
    # JSON remains valid after escaping HTML-significant characters, and no
    # content string can close the application/json script element early.
    return (
        json.dumps(config, ensure_ascii=True, separators=(",", ":"))
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def _unique(values: list[str]) -> list[str]:
    """Deduplicate while preserving first-seen order (template order)."""

    return list(dict.fromkeys(values))


def _mark_scaffold(text: str, keys: str) -> str:
    """Add ``data-scaffold="keys"`` to the block's first opening tag."""

    tag = _FIRST_TAG.search(text)
    if tag is None:
        raise BlockError("cannot mark data-scaffold: block has no opening tag")

    opening = tag.group(0)
    if opening.endswith("/>"):
        marked = opening[:-2].rstrip() + f' data-scaffold="{keys}" />'
    else:
        marked = opening[:-1].rstrip() + f' data-scaffold="{keys}">'
    return text[: tag.start()] + marked + text[tag.end() :]

#!/usr/bin/env python3
"""Composition ``BRIEF.md`` parser for brand-engine v0.5.

A BRIEF is Markdown whose first fenced ```` ```yaml ```` block is the
machine-readable contract consumed by the composition generator. ``DESIGN.md``
remains the brand state; the BRIEF only plans pages, blocks, content and
acceptance criteria.

The model is intentionally small::

    Brief(type, pages, signature=None)
    PagePlan(role, format, file, title, nav, blocks=(), interactions=(), content={}, recipe=None)

``content`` is nested per block: ``content[block_name][slot]`` holds strings.
A flat mapping (``content: {block: "text"}``) is rejected instead of silently
degrading into a scaffold. ``interactions`` carries the named interactions the
manual summary and the page plan document.

Validation fails loudly with :class:`BriefError`:

- ``type`` is one of ``formats``/``surface``/``application``;
- every page requires ``role``, ``format``, ``file``, ``title`` and ``nav``;
- ``role`` and ``format`` come from the catalog sets below;
- ``file`` is a normalized relative path that never starts with ``..``;
- page files are unique;
- ``surface`` has exactly one page and its role is ``surface``;
- ``application`` has at least one page with role ``app``.

Run the tests directly::

    python3 skills/brand-engine/tests/test_composition.py
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# ---------------------------------------------------------------------------
# Public contract
# ---------------------------------------------------------------------------


class BriefError(ValueError):
    """A malformed ``BRIEF.md`` or an unusable ``--brief`` path."""


@dataclass(frozen=True)
class PagePlan:
    """One page of a composition brief.

    ``role`` decides the shell, chrome, container and scripts; ``format``
    decides the base grammar; ``recipe`` (when present) overrides the format
    default. ``blocks`` names catalog blocks, ``interactions`` names the page's
    interactions and ``content`` carries block slot values, keyed by block
    name.
    """

    role: str
    format: str
    file: str
    title: str
    nav: str
    blocks: tuple[str, ...] = ()
    interactions: tuple[str, ...] = ()
    content: dict[str, dict[str, str]] = field(default_factory=dict)
    recipe: str | None = None


@dataclass(frozen=True)
class Brief:
    """The parsed BRIEF: experience type, page map and real signature prose."""

    type: str
    pages: tuple[PagePlan, ...]
    signature: str | None = None


BRIEF_TYPES: tuple[str, ...] = ("formats", "surface", "application")
PAGE_ROLES: tuple[str, ...] = (
    "landing",
    "app",
    "deck",
    "report",
    "social",
    "surface",
)
PAGE_FORMATS: tuple[str, ...] = (
    "onepage",
    "app",
    "deck",
    "report",
    "social",
    "blank",
)


def expected_experience(brief_type: str, role: str) -> str:
    """Return the required ``data-experience`` for a mapped delivery page.

    Only an ``app`` role inside an application is itself an application. The
    landing and other delivery pieces around it remain formats, while every
    page in a surface brief is a surface. Keeping this rule beside the parser
    lets both the generator and checker apply exactly the same contract.
    """

    if brief_type == "application":
        return "application" if role == "app" else "formats"
    if brief_type == "surface":
        return "surface"
    if brief_type == "formats":
        return "formats"
    raise ValueError(f"unknown BRIEF type {brief_type!r}")


_OPEN_YAML = re.compile(r"^[ \t]*```yaml[ \t]*$", re.MULTILINE)
_CLOSE_FENCE = re.compile(r"^[ \t]*```[ \t]*$", re.MULTILINE)
_REQUIRED_PAGE_KEYS: tuple[str, ...] = ("role", "format", "file", "title", "nav")
_ALLOWED_PAGE_KEYS: tuple[str, ...] = (
    *_REQUIRED_PAGE_KEYS,
    "blocks",
    "interactions",
    "content",
    "recipe",
)


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------


def load_brief(path: str | Path) -> Brief:
    """Read ``path`` and return its validated :class:`Brief`."""

    brief_path = Path(path)
    try:
        text = brief_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise BriefError(f"cannot read BRIEF at {brief_path}: {exc}") from exc

    data = _yaml_block(text, brief_path)
    return _parse_brief(data, brief_path)


def page_for(brief: Brief, file: str) -> PagePlan:
    """Return the page whose ``file`` matches exactly; fail with the full map."""

    for page in brief.pages:
        if page.file == file:
            return page
    available = ", ".join(page.file for page in brief.pages) or "(none)"
    raise BriefError(
        f"unknown page file {file!r}; available files: {available}"
    )


# ---------------------------------------------------------------------------
# Markdown / YAML
# ---------------------------------------------------------------------------


def _yaml_block(text: str, path: Path) -> dict[str, Any]:
    opening = _OPEN_YAML.search(text)
    if opening is None:
        raise BriefError(
            f"{path}: BRIEF.md needs a machine-readable ```yaml block"
        )
    closing = _CLOSE_FENCE.search(text, opening.end())
    if closing is None:
        raise BriefError(f"{path}: the ```yaml block is not closed")

    block = text[opening.end() : closing.start()]
    if not block.strip():
        raise BriefError(f"{path}: the ```yaml block is empty")

    try:
        data = yaml.safe_load(block)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = (
            f" at line {mark.line + 1}, column {mark.column + 1}"
            if mark is not None
            else ""
        )
        raise BriefError(
            f"{path}: invalid YAML in the ```yaml block{where}: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise BriefError(
            f"{path}: the ```yaml block must be a mapping, got "
            f"{type(data).__name__}"
        )
    return data


# ---------------------------------------------------------------------------
# Brief validation
# ---------------------------------------------------------------------------


def _parse_brief(data: dict[str, Any], path: Path) -> Brief:
    brief_type = data.get("type")
    if not isinstance(brief_type, str) or brief_type not in BRIEF_TYPES:
        raise BriefError(
            f"{path}: `type` must be one of {_choices(BRIEF_TYPES)}; "
            f"got {brief_type!r}"
        )

    signature = data.get("signature")
    if signature is not None and (
        not isinstance(signature, str) or not signature.strip()
    ):
        raise BriefError(
            f"{path}: `signature` must be a non-empty string when present"
        )
    if isinstance(signature, str):
        signature = signature.strip()

    raw_pages = data.get("pages")
    if not isinstance(raw_pages, list):
        raise BriefError(f"{path}: `pages` must be a list")
    if not raw_pages:
        raise BriefError(f"{path}: `pages` must not be empty")

    pages: list[PagePlan] = []
    seen: dict[str, int] = {}
    for index, raw_page in enumerate(raw_pages, start=1):
        page = _parse_page(raw_page, index, path)
        if page.file in seen:
            raise BriefError(
                f"{path}: duplicate page file {page.file!r} "
                f"(pages {seen[page.file]} and {index})"
            )
        seen[page.file] = index
        pages.append(page)

    if brief_type == "surface":
        if len(pages) != 1 or pages[0].role != "surface":
            raise BriefError(
                f"{path}: a `surface` BRIEF must have exactly one page with "
                "role 'surface'"
            )
    if brief_type == "application" and not any(
        page.role == "app" for page in pages
    ):
        raise BriefError(
            f"{path}: an `application` BRIEF needs at least one page with "
            "role 'app'"
        )

    return Brief(type=brief_type, pages=tuple(pages), signature=signature)


def _parse_page(raw: Any, index: int, path: Path) -> PagePlan:
    label = f"page {index}"
    if not isinstance(raw, dict):
        raise BriefError(f"{path}: {label} must be a mapping")

    unknown = [key for key in raw if key not in _ALLOWED_PAGE_KEYS]
    if unknown:
        names = ", ".join(repr(key) for key in unknown)
        raise BriefError(
            f"{path}: {label} has unknown page key(s) {names}; "
            f"allowed keys: {_choices(_ALLOWED_PAGE_KEYS)}"
        )

    for key in _REQUIRED_PAGE_KEYS:
        value = raw.get(key)
        if not isinstance(value, str) or not value.strip():
            raise BriefError(f"{path}: {label} needs a non-empty `{key}`")

    role = raw["role"]
    if role not in PAGE_ROLES:
        raise BriefError(
            f"{path}: {label} has unknown role {role!r}; "
            f"use one of {_choices(PAGE_ROLES)}"
        )

    fmt = raw["format"]
    if fmt not in PAGE_FORMATS:
        raise BriefError(
            f"{path}: {label} has unknown format {fmt!r}; "
            f"use one of {_choices(PAGE_FORMATS)}"
        )

    recipe = raw.get("recipe")
    if recipe is not None and (
        not isinstance(recipe, str) or not recipe.strip()
    ):
        raise BriefError(
            f"{path}: {label} `recipe` must be a non-empty string"
        )

    interactions = (
        _page_interactions(raw["interactions"], label, path)
        if "interactions" in raw
        else ()
    )

    return PagePlan(
        role=role,
        format=fmt,
        file=_page_file(raw["file"], label, path),
        title=raw["title"],
        nav=raw["nav"],
        blocks=_page_blocks(raw.get("blocks"), label, path),
        interactions=interactions,
        content=_page_content(raw.get("content"), label, path),
        recipe=recipe,
    )


def _page_file(value: str, label: str, path: Path) -> str:
    if posixpath.isabs(value):
        raise BriefError(
            f"{path}: {label} `file` must be relative, got {value!r}"
        )

    normalized = posixpath.normpath(value)
    if normalized != value or normalized == "." or value.startswith(".."):
        raise BriefError(
            f"{path}: {label} `file` must be a normalized relative path "
            f"without `..`, got {value!r}"
        )
    return value


def _page_blocks(value: Any, label: str, path: Path) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise BriefError(
            f"{path}: {label} `blocks` must be a list of block names"
        )

    names: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise BriefError(
                f"{path}: {label} `blocks` must contain non-empty block names"
            )
        names.append(item)
    return tuple(names)


def _page_interactions(
    value: Any, label: str, path: Path
) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise BriefError(
            f"{path}: {label} `interactions` must be a list of names"
        )

    names: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise BriefError(
                f"{path}: {label} `interactions` must contain non-empty names"
            )
        names.append(item.strip())
    return tuple(names)


def _page_content(
    value: Any, label: str, path: Path
) -> dict[str, dict[str, str]]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise BriefError(
            f"{path}: {label} `content` must be a mapping of block name to "
            "slot values"
        )

    content: dict[str, dict[str, str]] = {}
    for block, slots in value.items():
        if not isinstance(block, str) or not block.strip():
            raise BriefError(
                f"{path}: {label} `content` keys must be non-empty block names"
            )
        if not isinstance(slots, dict):
            raise BriefError(
                f"{path}: {label} content block {block!r} must be a mapping "
                "of slot names to strings; a flat mapping is not valid "
                "(use content[block][slot])"
            )

        slot_map: dict[str, str] = {}
        for slot, text in slots.items():
            if not isinstance(slot, str) or not slot.strip():
                raise BriefError(
                    f"{path}: {label} content {block!r} has a non-string "
                    "slot name"
                )
            if not isinstance(text, str):
                raise BriefError(
                    f"{path}: {label} content {block!r}.{slot!r} must be a "
                    f"string, got {type(text).__name__}"
                )
            slot_map[slot] = text
        content[block] = slot_map

    return content


def _choices(values: tuple[str, ...]) -> str:
    return ", ".join(values)

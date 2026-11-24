#!/usr/bin/env python3
"""Canonical ``DESIGN.md`` state parser for brand-engine v0.4.

``DESIGN.md`` replaces ``brand.json`` as the single source of truth. It has two
layers, mirroring the Google ``@google/design.md`` format:

1. **YAML front matter** (between ``---`` fences) holds the normative tokens:
   the brand palette (``colors`` with ``canvas``/``surface``/``ink``/``primary``
   and optional ``accent``/``support``), dark-mode overrides (``colors.dark``),
   ``typography``, ``rounded`` and ``spacing``.
2. **Markdown prose** with the canonical ``##`` sections. The ``## Overview``
   section carries a ``| Campo | Valor |`` metadata table that records the
   discovery decisions (purpose, persona, language, theme, recipes, aceite...).
   ``brand["content"]`` is ``demo`` (default) or ``real``; in demo mode the
   ``## Demo`` section carries the fictional content table, and
   ``brand["demo"]`` is the defaults-filled field dict (empty in real mode).

This module turns that document into a :class:`DesignDoc`. ``doc.brand`` is a
v2-shaped dict (the shape ``build_theme._build_model`` consumes); ``doc.tokens``
holds the colour tokens including dark overrides and any derived semantic
colours. The semantic tokens are *read*, never derived here: compilation is the
job of ``build_theme.py`` in a later task.

PyYAML is the primary YAML parser. If it is unavailable, the front matter is
reconstructed from ``npx -y @google/design.md@0.4.0 export --format dtcg``;
if both fail, a :class:`DesignError` with an actionable install line is raised.
When PyYAML *is* installed, a malformed document raises an actionable
``DesignError`` (path plus PyYAML's line/column) instead of falling back; the
dtcg export is never a silent repair path. The markdown table/section parsers
are pure-Python and need neither dependency.

Resolution order: an explicit ``--brand`` flag wins; otherwise the only default
is ``./brand/DESIGN.md``. There is no automatic ``./DESIGN.md`` read. Legacy v2
state (``./brand.json`` / ``./brand/brand.json``) is detected but never parsed.

The module also *writes* the canonical state: :func:`new_design` renders a fresh
``DESIGN.md`` from a v2 brand dict, :func:`apply_compiled` replaces only the
compiled YAML front matter (preserving prose), and :func:`write_design` writes it
with force semantics.

Run the tests directly::

    python3 skills/brand-engine/tests/test_design_md.py
"""

from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from demo import DEMO_FIELDS, merge_demo

# ---------------------------------------------------------------------------
# Public contract
# ---------------------------------------------------------------------------


class DesignError(ValueError):
    """A malformed ``DESIGN.md`` or an unusable ``--brand`` path."""


@dataclass(frozen=True)
class DesignDoc:
    """Parsed canonical state: path, metadata, prose, v2 brand dict, tokens."""

    path: Path
    meta: dict[str, str]
    sections: dict[str, str]
    brand: dict[str, Any]
    tokens: dict[str, Any]


# Brand palette roles, in canonical order. ``design.colors`` is keyed by these;
# everything else in the front-matter ``colors`` group is a derived/override
# token and lives in ``doc.tokens`` instead.
COLOR_ROLES: tuple[str, ...] = (
    "canvas",
    "surface",
    "ink",
    "primary",
    "accent",
    "support",
)

# Exact metadata table keys (accent-insensitive matching is applied when rows
# are read, so ``Proposito`` and ``Propósito`` resolve to the same canonical key).
CANONICAL_META_KEYS: tuple[str, ...] = (
    "Propósito",
    "Persona",
    "Território",
    "Arquétipo",
    "Atributos",
    "Idioma",
    "Conteúdo",
    "Tema",
    "Escala",
    "Unidade",
    "Sombras",
    "Gradiente",
    "Feedback",
    "Charts",
    "Ícones",
    "Imagem",
    "Logo",
    "Tom",
    "Medida",
    "Grid",
    "Receita",
    "Receitas",
    "Aceite",
)

_ACTIONS = (
    "install PyYAML (python3 -m pip install pyyaml) or Node "
    "(for the @google/design.md dtcg export fallback)."
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _fold(value: Any) -> str:
    """Fold a label for accent/case/punctuation-insensitive matching."""

    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", text.lower())


_CANON: dict[str, str] = {_fold(key): key for key in CANONICAL_META_KEYS}
_DEMO_CANON: dict[str, str] = {_fold(field): field for field in DEMO_FIELDS}


def _split_front_matter(markdown: str) -> tuple[str | None, str]:
    """Return ``(front_matter_text_or_None, body)`` for a leading ``---`` block."""

    text = markdown[1:] if markdown.startswith("\ufeff") else markdown
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            fm = "\n".join(lines[1:index])
            body = "\n".join(lines[index + 1 :])
            return fm, body
    return None, text


def _cells(line: str) -> list[str] | None:
    """Split a markdown table row into stripped cells, or ``None``."""

    stripped = line.strip()
    if not stripped.startswith("|"):
        return None
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def _clean_cell(cell: str) -> str:
    """Trim whitespace and inline-code ticks from a metadata table cell."""

    return str(cell).replace("`", "").strip()


def _hex_of(value: Any) -> str:
    """Extract a hex string from a scalar colour or a ``{name,hex,note}`` object."""

    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return str(value.get("hex") or "").strip()
    return str(value).strip() if value is not None else ""


# List carriers (``attributes``, voice lists, logo notes) live in single table
# cells. ``;`` separates items; ``·`` is also a separator (and the pipe
# replacement used by table cells). A backslash escape keeps both literal.
_LIST_SEPARATORS = ";\u00b7"


def _escape_list_item(item: str) -> str:
    """Backslash-escape a list item so separators survive the table cell."""

    return (
        str(item)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace("\u00b7", "\\\u00b7")
    )


def _join_list(items: list[str]) -> str:
    """Escape items and join them with the canonical ``"; "`` separator."""

    return "; ".join(_escape_list_item(item) for item in items if str(item).strip())


def _split_escaped(value: str, separators: str = _LIST_SEPARATORS) -> list[str]:
    """Split on unescaped separators, keeping escapes in every raw part."""

    parts: list[str] = []
    buffer: list[str] = []
    escaped = False
    for char in str(value):
        if escaped:
            buffer.append("\\")
            buffer.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char in separators:
            parts.append("".join(buffer))
            buffer = []
        else:
            buffer.append(char)
    if escaped:
        buffer.append("\\")
    parts.append("".join(buffer))
    return parts


def _unescape_list_item(value: str) -> str:
    """Resolve the ``\\`` / ``\\;`` / ``\\·`` escapes written by ``_join_list``."""

    result: list[str] = []
    escaped = False
    for char in str(value):
        if escaped:
            if char in "\\" + _LIST_SEPARATORS:
                result.append(char)
            else:
                result.append("\\")
                result.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        else:
            result.append(char)
    if escaped:
        result.append("\\")
    return "".join(result)


def _split_list(value: str) -> list[str]:
    """Split a list cell on unescaped ``;``/``·``; unescape and drop empties."""

    items = (_unescape_list_item(part).strip() for part in _split_escaped(value))
    return [item for item in items if item]


# ---------------------------------------------------------------------------
# Markdown parsing (pure Python: no YAML / Node needed)
# ---------------------------------------------------------------------------


def parse_metadata(markdown: str) -> dict[str, str]:
    """Parse the ``| Campo | Valor |`` table from ``## Overview``.

    Returns a plain ``dict`` keyed by the canonical (accented) field names. Row
    labels are normalised accent-insensitively to their canonical key. An absent
    table yields an empty dict so the caller can fail loudly with an actionable
    ``DesignError``.
    """

    _, body = _split_front_matter(markdown)
    lines = body.splitlines()

    header = None
    for index, line in enumerate(lines):
        cells = _cells(line)
        if cells and len(cells) >= 2:
            folded = {_fold(cell) for cell in cells}
            if {"campo", "valor"} <= folded or {"field", "value"} <= folded:
                header = index
                break

    result: dict[str, str] = {}
    if header is None:
        return result

    for line in lines[header + 1 :]:
        cells = _cells(line)
        if cells is None:
            if result:  # the table ended
                break
            continue
        # Skip the ``| --- | --- |`` alignment row (single dashes are valid).
        if cells and all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        if len(cells) < 2:
            continue
        key = _clean_cell(cells[0])
        value = _clean_cell(cells[1])
        if not key:
            continue
        result[_CANON.get(_fold(key), key)] = value
    return result


def parse_sections(markdown: str) -> dict[str, str]:
    """Split the markdown body into ``{heading: prose}`` by ``##`` headings."""

    _, body = _split_front_matter(markdown)
    sections: dict[str, str] = {}
    current: str | None = None
    buffer: list[str] = []
    for line in body.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            if current is not None:
                sections[current] = "\n".join(buffer).strip()
            current = match.group(1).strip()
            buffer = []
        elif current is not None:
            buffer.append(line)
    if current is not None:
        sections[current] = "\n".join(buffer).strip()
    return sections


def _slug(name: str) -> str:
    """CSS-token slug of a colour name (mirrors ``build_theme._slug``)."""

    normalized = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "color"


def _is_alignment_row(cells: list[str]) -> bool:
    """True for a markdown ``| --- | :---: |`` alignment row.

    Markdown accepts a single dash (``|-|-|``), so the check must not insist
    on two or more.
    """

    return bool(cells) and all(re.fullmatch(r":?-+:?", cell) for cell in cells)


def _first_table(prose: str) -> list[list[str]]:
    """Every cell row of the first markdown table, header included.

    Parsing stops at the first non-table line after the table started.
    """

    rows: list[list[str]] = []
    started = False
    for line in prose.splitlines():
        cells = _cells(line)
        if cells is None:
            if started:
                break
            continue
        started = True
        rows.append([_clean_cell(cell) for cell in cells])
    return rows


def _table_rows(prose: str) -> list[list[str]]:
    """Cell rows of the first markdown table, header and alignment dropped."""

    rows = _first_table(prose)
    if not rows:
        return []
    return [row for row in rows[1:] if not _is_alignment_row(row)]


def _section_table(section: str) -> dict[str, str]:
    """First table of a section as ``{canonicalized first cell: second cell}``."""

    return {
        _fold(row[0]): row[1]
        for row in _table_rows(section)
        if len(row) >= 2 and row[0]
    }


def _find_section(sections: dict[str, str], folded_heading: str) -> str:
    """Prose of the section whose heading folds to ``folded_heading`` (or "")."""

    for heading, prose in sections.items():
        if _fold(heading) == folded_heading:
            return prose
    return ""


def _color_table(sections: dict[str, str]) -> dict[str, dict[str, str]]:
    """Read ``## Colors``'s ``| Papel | Token | Hex | Nota |`` table.

    Keys are the canonical role tokens: ``canvas``/``surface``/``ink``/
    ``primary``/``accent``/``support`` plus ``support-2``, ``support-3``... for
    additional support colours. Values carry ``name``/``hex``/``note``.
    """

    result: dict[str, dict[str, str]] = {}
    for row in _table_rows(_find_section(sections, "colors")):
        if len(row) < 3:
            continue
        name, token, hexv = row[0], row[1], row[2]
        note = row[3] if len(row) > 3 else ""
        key = _fold(token)
        if key.startswith("support"):
            suffix = key[len("support") :]
            if suffix in ("", "1"):
                key = "support"
            elif suffix.isdigit():
                key = f"support-{int(suffix)}"
            else:
                continue
        elif key not in COLOR_ROLES:
            continue
        result[key] = {"name": name, "hex": hexv, "note": note}
    return result


def _type_table(sections: dict[str, str]) -> dict[str, dict[str, str]]:
    """Read ``## Typography``'s ``| Papel | Peso | Tracking | Caixa | Fallback |``
    table. Legacy 4-column tables (no Fallback) still parse."""

    result: dict[str, dict[str, str]] = {}
    for row in _table_rows(_find_section(sections, "typography")):
        if len(row) < 4:
            continue
        role = _fold(row[0])
        if role not in ("display", "body"):
            continue
        result[role] = {
            "weight": row[1],
            "tracking": row[2],
            "case": row[3],
            "fallback": row[4] if len(row) > 4 else "",
        }
    return result


def _voice_table(sections: dict[str, str]) -> dict[str, str]:
    """Read ``## Voice & Content Strategy``'s ``| Campo | Valor |`` table.

    Keys fold to ``resumo``/``principios``/``evitar``/``pessoa``/``emoji``.
    """

    return _section_table(_find_section(sections, "voicecontentstrategy"))


def parse_demo(sections: dict[str, str]) -> dict[str, str]:
    """Read ``## Demo``'s ``| Campo | Valor |`` table.

    Keys are canonical :data:`demo.DEMO_FIELDS` entries (labels match
    accent-insensitively). Only the rows the table actually carries are
    returned, so the caller merges them over :func:`demo.default_demo` and a
    partial hand-written table stays usable.

    Raises :class:`DesignError` when the section has a table whose second header
    does not fold to ``valor``, when a row names an unknown field, or when the
    table has no recognizable field row: a malformed table must never silently
    replace demo values with prose or a description column.
    """

    prose = _find_section(sections, "demo")
    if not prose:
        return {}

    table = _first_table(prose)
    if not table:
        return {}

    header = table[0]
    if len(header) < 2 or _fold(header[1]) != "valor":
        found = " | ".join(header) if header else "(empty header)"
        raise DesignError(
            "`## Demo` must use a `| Campo | Valor |` table: the second header "
            f"must be `Valor`, but this table starts with `| {found} |`. "
            "Use `| Campo | Valor |` and put each fictional value in the "
            "second column."
        )

    result: dict[str, str] = {}
    unknown: list[str] = []
    for row in table[1:]:
        if _is_alignment_row(row):
            continue
        if len(row) < 2:
            if row and row[0]:
                raise DesignError(
                    "`## Demo` row "
                    f"`| {row[0]} |` has no value column; every row needs two "
                    "cells, as in `| Empresa | Casa Fornalha |`."
                )
            continue
        label, value = row[0], row[1]
        if not label:
            continue
        key = _DEMO_CANON.get(_fold(label))
        if key is None:
            unknown.append(label)
        elif value:
            result[key] = value

    if unknown:
        labels = ", ".join(f"`{label}`" for label in unknown)
        raise DesignError(
            f"`## Demo` has unknown field(s): {labels}. Allowed fields: "
            + ", ".join(DEMO_FIELDS)
            + ". Fix the labels or remove the row."
        )
    if not result:
        raise DesignError(
            "`## Demo` has a `| Campo | Valor |` header but no recognized "
            "field rows. Add at least one row such as "
            "`| Empresa | Casa Fornalha |`."
        )
    return result


# ---------------------------------------------------------------------------
# YAML front matter (PyYAML primary; dtcg export fallback)
# ---------------------------------------------------------------------------


def _coerce_fm(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalise a PyYAML front-matter mapping into the internal ``fm`` shape.

    Accepts colour roles either inside a ``colors:`` group (Google format) or as
    top-level keys, and dark/light overrides either as ``colors.dark`` / nested
    groups or as top-level ``dark:`` / ``light:`` groups.
    """

    src = raw.get("colors") if isinstance(raw.get("colors"), dict) else {}
    colors: dict[str, Any] = {}
    dark: dict[str, str] = {}
    light: dict[str, str] = {}

    for key, value in src.items():
        if key in ("dark", "light") and isinstance(value, dict):
            target = dark if key == "dark" else light
            for leaf, leaf_value in value.items():
                target[leaf] = _hex_of(leaf_value)
        else:
            colors[key] = value

    # Tolerate top-level role scalars (alternate authoring style).
    for role in COLOR_ROLES:
        if role in raw and role not in colors:
            colors[role] = raw[role]

    for key, target in (("dark", dark), ("light", light)):
        block = raw.get(key)
        if isinstance(block, dict) and not target:
            for leaf, leaf_value in block.items():
                target[leaf] = _hex_of(leaf_value)

    return {
        "name": raw.get("name") or "Brand",
        "colors": colors,
        "dark": dark,
        "light": light,
        "typography": raw.get("typography")
        if isinstance(raw.get("typography"), dict)
        else {},
        "rounded": raw.get("rounded", "soft"),
        "spacing": raw.get("spacing") if isinstance(raw.get("spacing"), dict) else {},
        "recipe": raw.get("recipe"),
    }


def _coerce_dtcg(data: dict[str, Any]) -> dict[str, Any]:
    """Rebuild the internal ``fm`` shape from a W3C DTCG export (fallback)."""

    color = data.get("color") if isinstance(data.get("color"), dict) else {}
    colors: dict[str, Any] = {}
    dark: dict[str, str] = {}
    light: dict[str, str] = {}

    for key, entry in color.items():
        if key.startswith("$"):
            continue
        value = entry.get("$value") if isinstance(entry, dict) else None
        hexv = value.get("hex") if isinstance(value, dict) else value
        if not isinstance(hexv, str):
            continue
        hexv = hexv.upper()  # dtcg export emits lowercase hex
        if "." in key:
            group, leaf = key.split(".", 1)
            if group == "dark":
                dark[leaf] = hexv
            elif group == "light":
                light[leaf] = hexv
            else:
                colors.setdefault(group, {})[leaf] = hexv
        else:
            colors[key] = hexv

    typography: dict[str, Any] = {}
    block = data.get("typography")
    if isinstance(block, dict):
        for name, entry in block.items():
            if name.startswith("$"):
                continue
            value = entry.get("$value") if isinstance(entry, dict) else {}
            family = value.get("fontFamily") if isinstance(value, dict) else None
            if family:
                typography[name] = {"fontFamily": family}

    rounded: Any = "soft"
    block = data.get("rounded")
    if isinstance(block, dict):
        for key in block:
            if not key.startswith("$") and key in ("sharp", "soft", "round"):
                rounded = key

    return {
        "name": "Brand",  # dtcg has no brand name (only $description prose)
        "colors": colors,
        "dark": dark,
        "light": light,
        "typography": typography,
        "rounded": rounded,
        "spacing": {},
        "recipe": None,
    }


def _front_matter_via_dtcg(path: Path) -> dict[str, Any] | None:
    """Best-effort front matter via ``npx @google/design.md export --format dtcg``."""

    try:
        proc = subprocess.run(
            [
                "npx",
                "-y",
                "@google/design.md@0.4.0",
                "export",
                "--format",
                "dtcg",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            return None
        data = json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return _coerce_dtcg(data)


def _load_front_matter(fm_text: str | None, path: Path) -> dict[str, Any]:
    """Parse front matter with PyYAML; use the dtcg export only when absent.

    The Node dtcg export is a *fallback for a missing PyYAML*, never a silent
    repair path: when PyYAML is installed and rejects the document, the typo
    surfaces as an actionable :class:`DesignError` (line and column included)
    instead of a degraded brand with a missing palette.
    """

    if fm_text is None:
        raise DesignError(f"{path}: DESIGN.md is missing YAML front matter (--- ... ---)")

    try:
        import yaml  # type: ignore[import-not-found]  # noqa: PLC0415
    except ImportError:
        yaml = None  # type: ignore[assignment]

    if yaml is None:
        fm = _front_matter_via_dtcg(path)
        if fm is not None:
            return fm
        raise DesignError(_ACTIONS)

    try:
        loaded = yaml.safe_load(fm_text)
    except yaml.YAMLError as exc:
        raise DesignError(f"{path}: invalid YAML: {exc}") from exc
    if loaded is None:
        loaded = {}
    if not isinstance(loaded, dict):
        raise DesignError(
            f"{path}: YAML front matter must be a mapping, got "
            f"{type(loaded).__name__}"
        )
    return _coerce_fm(loaded)


# ---------------------------------------------------------------------------
# front matter + metadata -> v2 brand dict / token dict
# ---------------------------------------------------------------------------


def _family(typography: dict[str, Any], role: str, default: str) -> str:
    spec = typography.get(role)
    if isinstance(spec, str) and spec.strip():
        return spec.strip()
    if isinstance(spec, dict):
        return str(spec.get("fontFamily") or spec.get("family") or default).strip()
    return default


def _radius(rounded: Any) -> Any:
    if isinstance(rounded, str):
        return rounded if rounded in ("sharp", "soft", "round") else "soft"
    if isinstance(rounded, dict):
        for profile in ("sharp", "soft", "round"):
            if profile in rounded:
                return profile
    return "soft"


def _color_obj(
    role: str, value: Any, row: dict[str, str] | None = None
) -> dict[str, str]:
    row = row or {}
    if isinstance(value, dict):
        return {
            "name": str(value.get("name") or row.get("name") or role.capitalize()),
            "hex": _hex_of(value),
            "note": str(value.get("note") or row.get("note") or ""),
        }
    return {
        "name": str(row.get("name") or role.capitalize()),
        "hex": _hex_of(value),
        "note": str(row.get("note") or ""),
    }


def content_value(raw: Any) -> str:
    """Return ``"demo"``/``"real"`` for a raw ``Conteúdo`` value.

    An absent/blank value defaults to ``"demo"``. Any other value raises
    :class:`DesignError`: silently treating a typo as demo would fabricate
    fictional content the author did not ask for.
    """

    mode = str(raw or "").strip().lower()
    if not mode:
        return "demo"
    if mode in ("demo", "real"):
        return mode
    raise DesignError(
        f"Invalid `Conteúdo` value {raw!r}: use `demo` (fictional demo content) "
        "or `real` (only supplied facts, `[placeholder]` elsewhere)."
    )


#: Actionable line printed by the CLIs when a DESIGN.md predates the
#: ``Conteúdo`` row (a v0.3 document).
MISSING_CONTENT_WARNING = (
    "no `Conteúdo` row; assuming demo; set `| Conteúdo | real |` "
    "to keep placeholders"
)


def content_row_missing(doc_or_meta: Any) -> bool:
    """True when the parsed metadata has no ``Conteúdo`` row.

    Accepts a :class:`DesignDoc` or its ``meta`` dict. Demo stays the default
    for an absent row, but the CLIs use this to tell a returning v0.3 brand
    exactly how to keep the placeholder contract.
    """

    meta = getattr(doc_or_meta, "meta", doc_or_meta)
    return isinstance(meta, dict) and "Conteúdo" not in meta


def _content_mode(brand: dict[str, Any]) -> str:
    """Return ``"demo"`` (the default) or ``"real"`` from the content mode."""

    return content_value(brand.get("content"))


def _demo_block(
    brand: dict[str, Any], rows: dict[str, str] | None = None
) -> dict[str, str]:
    """Complete ``## Demo`` block: derived defaults plus overrides.

    Delegates to :func:`demo.merge_demo`, which re-derives ``Contato``/``Legal``/
    ``Case`` when ``Empresa`` is overridden and ``Autor`` when ``Empresa`` or
    ``Pessoa 1`` changes, so the block never mixes a company with another
    company's contact data or attribution.
    """

    return merge_demo(brand, rows)


def _build_brand(
    fm: dict[str, Any], meta: dict[str, str], sections: dict[str, str]
) -> dict[str, Any]:
    """Assemble the v2-shaped brand dict from front matter + metadata + prose.

    The ``## Colors`` / ``## Typography`` / ``## Voice & Content Strategy``
    tables are the lossless carriers for what the token schema cannot hold:
    colour names/notes, type weight/tracking/case/fallback and the voice block.
    """

    def bare(key: str) -> str:
        return str(meta.get(key, "")).replace("`", "").strip()

    # --- Colours (only the six roles; derived tokens stay in doc.tokens) ----
    # Built first: the gradient may reference palette colours by name/slug.
    fm_colors = fm.get("colors") if isinstance(fm.get("colors"), dict) else {}
    color_rows = _color_table(sections)
    support_rows = [
        row
        for key, row in color_rows.items()
        if key == "support" or key.startswith("support-")
    ]
    colors: dict[str, Any] = {}
    for role in COLOR_ROLES:
        if role not in fm_colors:
            continue
        value = fm_colors[role]
        if role != "support":
            colors[role] = _color_obj(role, value, color_rows.get(role))
            continue
        # support arrives as a scalar, a colour object, a grouped name->hex map
        # (2+ colours) or the compiled list form; always rebuild a v2 list.
        if isinstance(value, list):
            entries: list[tuple[str | None, Any]] = [(None, item) for item in value]
        elif isinstance(value, dict) and "hex" not in value:
            entries = [(str(key), item) for key, item in value.items()]
        else:
            entries = [(None, value)]
        support: list[dict[str, str]] = []
        used_rows: set[int] = set()
        for index, (key, item) in enumerate(entries):
            hexv = _hex_of(item)
            row = None
            for position, candidate in enumerate(support_rows):
                if position not in used_rows and candidate["hex"].upper() == hexv.upper():
                    row = candidate
                    used_rows.add(position)
                    break
            if isinstance(item, dict):
                support.append(_color_obj("support", item, row))
                continue
            from_key = (
                " ".join(part.capitalize() for part in str(key).split("-") if part)
                if key
                else ""
            )
            support.append(
                {
                    "name": (row or {}).get("name")
                    or from_key
                    or ("Support" if index == 0 else f"Support {index + 1}"),
                    "hex": hexv,
                    "note": (row or {}).get("note", ""),
                }
            )
        colors[role] = support

    # --- Theme -------------------------------------------------------------
    tema = bare("Tema")
    modes = [mode for mode in ("light", "dark") if re.search(rf"\b{mode}\b", tema, re.I)]
    if not modes:
        modes = ["light", "dark"]
    default_match = re.search(
        r"(?:default|padr[ãa]o)\s*[:\-]?\s*(light|dark)", tema, re.I
    )
    default = (
        default_match.group(1).lower()
        if default_match
        else ("light" if "light" in modes else modes[0])
    )

    grad = bare("Gradiente")
    gradient: dict[str, Any] | None = None
    if grad.lower() not in ("", "none", "null", "sem", "não", "nao", "no"):
        palette: dict[str, str] = {}
        for role, obj in colors.items():
            for item in obj if isinstance(obj, list) else [obj]:
                palette[str(item["name"]).casefold()] = item["hex"].upper()
                palette[_slug(item["name"])] = item["hex"].upper()
                palette.setdefault(role, item["hex"].upper())

        def stop(key: str) -> str | None:
            """Resolve a gradient stop: ``#RRGGBB`` or a palette name/slug."""
            hex_m = re.search(rf"\b{key}\b\s*[=:]?\s*(#[0-9a-fA-F]{{6}})", grad, re.I)
            if hex_m:
                return hex_m.group(1).upper()
            name_m = re.search(rf"\b{key}\b\s*[=:]?\s*([^;]+)", grad, re.I)
            if not name_m:
                return None
            ref = name_m.group(1).strip().strip("`")
            return palette.get(ref.casefold()) or palette.get(_slug(ref))

        frm, to = stop("from"), stop("to")
        if frm and to:
            angle = re.search(r"angle\s*[=:]?\s*([\d.]+)", grad, re.I)
            gradient = {
                "from": frm,
                "to": to,
                "angle": float(angle.group(1)) if angle else 45.0,
                "via": stop("via"),
            }

    # --- Feedback / charts -------------------------------------------------
    feedback_raw = bare("Feedback")
    if feedback_raw.lower() in ("", "auto"):
        feedback: Any = "auto"
    else:
        pairs = re.findall(
            r"(success|warning|danger|info)\s*[=:]\s*(#[0-9a-fA-F]{6})",
            feedback_raw,
            re.I,
        )
        feedback = {role.lower(): hexv.upper() for role, hexv in pairs} or "auto"

    charts_raw = bare("Charts")
    if charts_raw.lower() in ("", "auto"):
        charts: Any = "auto"
    else:
        charts = [h.upper() for h in re.findall(r"#[0-9a-fA-F]{6}", charts_raw)] or "auto"

    # --- Type ---------------------------------------------------------------
    escala = bare("Escala")
    base_m = re.search(r"base\s*[=:]?\s*([\d.]+)", escala, re.I)
    ratio_m = re.search(r"ratio\s*[=:]?\s*([\d.]+)", escala, re.I)
    typography = fm.get("typography") if isinstance(fm.get("typography"), dict) else {}
    type_rows = _type_table(sections)

    def type_spec(role: str, default_weight: int) -> dict[str, Any]:
        row = type_rows.get(role, {})
        spec = typography.get(role)
        spec = spec if isinstance(spec, dict) else {}
        weight = default_weight
        for candidate in (row.get("weight"), spec.get("fontWeight")):
            try:
                weight = int(str(candidate).strip())
                break
            except (TypeError, ValueError):
                continue
        tracking = (
            row.get("tracking")
            or str(spec.get("letterSpacing") or "").strip()
            or "normal"
        )
        return {
            "family": _family(typography, role, "system-ui"),
            "fallback": row.get("fallback") or "sans-serif",
            "weight": weight,
            "tracking": tracking,
            "case": row.get("case") or "none",
        }

    type_block = {
        "display": type_spec("display", 600),
        "body": type_spec("body", 400),
        "scale": {
            "base": float(base_m.group(1)) if base_m else 16.0,
            "ratio": float(ratio_m.group(1)) if ratio_m else 1.25,
        },
    }

    # --- Shape --------------------------------------------------------------
    unit_m = re.search(r"\d+", bare("Unidade"))
    unit = int(unit_m.group(0)) if unit_m else 8
    if unit not in (4, 8):
        unit = 8
    shadows = bare("Sombras").lower()
    if shadows not in ("none", "soft", "strong"):
        shadows = "soft"
    rounded = fm.get("rounded")
    radius: Any = _radius(rounded)
    if isinstance(rounded, dict):
        # Step keys (xs/sm/md/lg/xl/full) beside the profile carry a custom
        # radius object losslessly; the profile alone is the default scale.
        steps: dict[str, int] = {}
        for key in ("xs", "sm", "md", "lg", "xl", "full"):
            if key in rounded:
                raw = str(rounded[key]).strip().removesuffix("px").strip()
                try:
                    steps[key] = int(float(raw))
                except ValueError:
                    continue
        if steps:
            radius = steps
    shape = {"radius": radius, "unit": unit, "shadows": shadows}

    # --- Icons --------------------------------------------------------------
    icons_raw = bare("Ícones")
    icon_family = "fluent"
    for family in ("fluent", "lucide", "phosphor", "tabler"):
        if re.search(rf"\b{family}\b", icons_raw, re.I):
            icon_family = family
            break
    size_m = re.search(r"\b(\d{1,3})\b", icons_raw)
    icon_size = int(size_m.group(1)) if size_m else 16
    if not (8 <= icon_size <= 64):
        icon_size = 16
    icons = {"family": icon_family, "size": icon_size}

    # --- Imagery ------------------------------------------------------------
    imagem = bare("Imagem")
    mode_head, _, treatment = imagem.partition(";")
    imagery_mode = mode_head.strip().lower().split()[0] if mode_head.strip() else "abstract"
    if imagery_mode not in ("photo", "illustration", "abstract", "none"):
        imagery_mode = "abstract"
    imagery = {"mode": imagery_mode, "treatment": treatment.strip()}

    # --- Logo ---------------------------------------------------------------
    logo_parts = [part.strip() for part in _split_escaped(bare("Logo"), ";")]
    variant = logo_parts[0] if logo_parts and logo_parts[0] in ("C", "B", "A") else "C"
    logo = {
        "variant": variant,
        "name": logo_parts[1] if len(logo_parts) > 1 else "",
        "notes": _unescape_list_item(logo_parts[2]) if len(logo_parts) > 2 else "",
    }

    # --- Composition --------------------------------------------------------
    direction = bare("Tom").lower()
    if direction not in ("editorial", "structured", "poster", "minimal"):
        direction = "structured"
    recipes: dict[str, str] = {}
    for part in re.split(r"[,;]", bare("Receitas")):
        if "=" in part:
            fmt, recipe = part.split("=", 1)
            fmt, recipe = fmt.strip(), recipe.strip()
            if fmt and recipe:
                recipes[fmt] = recipe
    composition: dict[str, Any] = {
        "direction": direction,
        "measure": bare("Medida") or "65ch",
        "grid": bare("Grid") or "12",
        "recipes": recipes,
    }
    recipe_override = bare("Receita") or (
        fm.get("recipe") if isinstance(fm.get("recipe"), str) else None
    )
    if recipe_override:
        composition["recipe"] = recipe_override

    design: dict[str, Any] = {
        "colors": colors,
        "feedback": feedback,
        "charts": charts,
        "type": type_block,
        "shape": shape,
        "theme": {"modes": modes, "default": default, "gradient": gradient},
        "icons": icons,
        "imagery": imagery,
        "composition": composition,
        "logo": logo,
    }

    # ``voice`` is optional in the v2 brand contract. When the
    # ``## Voice & Content Strategy`` prose carries its ``| Campo | Valor |``
    # table, the block is reconstructed losslessly; without the table the key
    # is omitted and the consumer (build_theme) applies its own default.
    voice_rows = _voice_table(sections)
    voice: dict[str, Any] | None = None
    if voice_rows:

        def voice_list(key: str) -> list[str]:
            return _split_list(voice_rows.get(key, ""))

        voice = {
            "summary": voice_rows.get("resumo", ""),
            "principles": voice_list("principios"),
            "avoid": voice_list("evitar"),
            "person": voice_rows.get("pessoa") or "você",
            "emoji": voice_rows.get("emoji") or "none",
        }

    brand: dict[str, Any] = {
        "version": 2,
        "name": fm.get("name") or "Brand",
        "language": bare("Idioma") or "pt-BR",
        "content": content_value(bare("Conteúdo")),
        "purpose": bare("Propósito"),
        "persona": bare("Persona"),
        "territory": bare("Território"),
        "archetype": bare("Arquétipo"),
        "attributes": _split_list(bare("Atributos")),
        "design": design,
        "aceite": bare("Aceite").lower() == "true",
    }
    if voice is not None:
        brand["voice"] = voice
    brand["demo"] = (
        _demo_block(brand, parse_demo(sections)) if brand["content"] == "demo" else {}
    )
    return brand


def _build_tokens(fm: dict[str, Any]) -> dict[str, Any]:
    """Build the token layer: colour roles + derived + dark/light overrides."""

    fm_colors = fm.get("colors") if isinstance(fm.get("colors"), dict) else {}
    colors: dict[str, Any] = {}
    for key, value in fm_colors.items():
        if isinstance(value, list):
            colors[key] = [_hex_of(item) for item in value]
        elif isinstance(value, dict) and not _hex_of(value):
            colors[key] = value
        else:
            colors[key] = _hex_of(value)
    for key in ("dark", "light"):
        block = fm.get(key)
        if isinstance(block, dict) and block:
            colors[key] = dict(block)
    return {"colors": colors}


# ---------------------------------------------------------------------------
# Public loaders / resolvers
# ---------------------------------------------------------------------------


def load_design(path: str | Path) -> DesignDoc:
    """Read and parse a ``DESIGN.md`` into a :class:`DesignDoc`.

    Raises :class:`DesignError` for an unreadable file, missing YAML front
    matter (with both parsers unavailable), or a missing metadata table.
    """

    design_path = Path(path)
    try:
        text = design_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DesignError(f"{design_path}: cannot read DESIGN.md ({exc})") from exc

    fm_text, body = _split_front_matter(text)
    fm = _load_front_matter(fm_text, design_path)

    meta = parse_metadata(body)
    if not meta:
        raise DesignError(
            f"{design_path}: missing metadata table "
            "('| Campo | Valor |' under ## Overview)"
        )
    sections = parse_sections(body)

    return DesignDoc(
        path=design_path,
        meta=meta,
        sections=sections,
        brand=_build_brand(fm, meta, sections),
        tokens=_build_tokens(fm),
    )


def load_brand(path: str | Path) -> dict[str, Any]:
    """Return the v2-shaped brand dict from a ``DESIGN.md`` (``doc.brand``)."""

    return load_design(path).brand


def resolve_design_path(
    flag: str | Path | None = None, cwd: str | Path | None = None
) -> Path | None:
    """Resolve the DESIGN.md source: ``--brand`` flag > ``./brand/DESIGN.md``.

    ``None`` means the caller must ask for a path or run discovery. A root-level
    ``./DESIGN.md`` is deliberately never auto-discovered.
    """

    base = Path(cwd) if cwd is not None else Path.cwd()
    if flag:
        candidate = Path(flag).expanduser()
        if not candidate.is_absolute():
            candidate = base / candidate
        if not candidate.is_file():
            raise DesignError(f"{candidate}: DESIGN.md not found (--brand path)")
        return candidate

    candidate = base / "brand" / "DESIGN.md"
    if candidate.is_file():
        return candidate
    return None


def legacy_brand_path(cwd: str | Path | None = None) -> Path | None:
    """Detect legacy v2 state (``./brand.json`` / ``./brand/brand.json``).

    The file is never parsed here: its presence signals a one-way migration.
    """

    base = Path(cwd) if cwd is not None else Path.cwd()
    for candidate in (base / "brand.json", base / "brand" / "brand.json"):
        if candidate.is_file():
            return candidate
    return None


# ---------------------------------------------------------------------------
# DESIGN.md writer / compiled front-matter block
# ---------------------------------------------------------------------------

TEMPLATE_FILE = (
    Path(__file__).resolve().parent.parent / "assets" / "design-md-template.md"
)


def _yaml_scalar(value: Any) -> str:
    """Render one YAML scalar. Strings use JSON-style double quotes (valid YAML).

    Double quotes keep hex colours (``#111111``) from being read as comments and
    keep ``fontFamily``/``description`` values intact; nested containers fall
    back to JSON flow style, which YAML also accepts.
    """

    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    return json.dumps(str(value), ensure_ascii=False)


def _dump_yaml(data: dict[str, Any]) -> str:
    """Serialize a small token mapping to block YAML (no trailing newline).

    Keys are emitted unquoted (front-matter identifiers); every string value is
    double-quoted. This is dependency-free (JSON scalars are valid YAML), so the
    writer works even when PyYAML is unavailable.
    """

    lines: list[str] = []

    def emit(mapping: dict[str, Any], indent: int) -> None:
        pad = "  " * indent
        for key, value in mapping.items():
            key_text = str(key)
            if isinstance(value, dict):
                if value:
                    lines.append(f"{pad}{key_text}:")
                    emit(value, indent + 1)
                else:
                    lines.append(f"{pad}{key_text}: {{}}")
            elif isinstance(value, (list, tuple)):
                if value:
                    lines.append(f"{pad}{key_text}:")
                    for item in value:
                        lines.append(f"{pad}  - {_yaml_scalar(item)}")
                else:
                    lines.append(f"{pad}{key_text}: []")
            else:
                lines.append(f"{pad}{key_text}: {_yaml_scalar(value)}")

    emit(data, 0)
    return "\n".join(lines)


# A valid ``letterSpacing`` dimension: px/em/rem (optionally negative/decimal)
# or bare zero. Percentages and nonzero unitless numbers are not valid CSS
# letter-spacing values here; ``normal``/``none``/``""`` are not dimensions
# either, and the linter rejects all of them.
_DIMENSION_RE = re.compile(r"^(?:-?\d*\.?\d+(?:px|em|rem)|0(?:\.0+)?)$")


def _is_dimension(value: Any) -> bool:
    return bool(_DIMENSION_RE.match(str(value).strip()))


def _design_front_matter(brand: dict[str, Any]) -> dict[str, Any]:
    """Build the normative YAML front matter from a v2 brand dict.

    Only the six palette roles, typography families, the radius profile and the
    spacing unit are normative here. Derived/semantic tokens and dark overrides
    are *compiled* by the builder and land via :func:`apply_compiled`.
    """

    design = brand.get("design") if isinstance(brand.get("design"), dict) else {}

    colors_src = design.get("colors") if isinstance(design.get("colors"), dict) else {}
    color_map: dict[str, Any] = {}
    for role in COLOR_ROLES:
        spec = colors_src.get(role)
        if spec is None:
            continue
        if role == "support":
            # Scalar when one colour, a grouped name-slug -> hex map when 2+,
            # omitted when none. Never a YAML list (the linter rejects it).
            items = spec if isinstance(spec, list) else [spec]
            pairs: list[tuple[str, str]] = []
            for item in items:
                hexv = _hex_of(item)
                if not hexv:
                    continue
                name = str(item.get("name") or "").strip() if isinstance(item, dict) else ""
                pairs.append((name, hexv))
            if len(pairs) == 1:
                color_map[role] = pairs[0][1]
            elif pairs:
                grouped: dict[str, str] = {}
                for index, (name, hexv) in enumerate(pairs):
                    key = _slug(name) if name else f"support-{index + 1}"
                    while key in grouped:
                        key = f"{key}-{index + 1}"
                    grouped[key] = hexv
                color_map[role] = grouped
            continue
        hexv = _hex_of(spec) if isinstance(spec, dict) else str(spec).strip()
        if hexv:
            color_map[role] = hexv

    type_block = design.get("type") if isinstance(design.get("type"), dict) else {}
    typography: dict[str, Any] = {}
    for role in ("display", "body"):
        spec = type_block.get(role)
        family = ""
        if isinstance(spec, dict):
            family = str(spec.get("family") or spec.get("fontFamily") or "").strip()
        elif isinstance(spec, str):
            family = spec.strip()
        if family:
            entry: dict[str, Any] = {"fontFamily": family}
            if isinstance(spec, dict):
                if spec.get("weight") is not None:
                    entry["fontWeight"] = spec["weight"]
                tracking = spec.get("tracking")
                if tracking is not None and _is_dimension(tracking):
                    entry["letterSpacing"] = tracking
            typography[role] = entry

    shape = design.get("shape") if isinstance(design.get("shape"), dict) else {}
    radius: Any = shape.get("radius", "soft")
    if isinstance(radius, dict):
        radius = next((p for p in ("sharp", "soft", "round") if p in radius), "soft")
    if radius not in ("sharp", "soft", "round"):
        radius = "soft"
    unit = shape.get("unit", 8)
    if not isinstance(unit, int) or isinstance(unit, bool):
        unit = 8

    fm: dict[str, Any] = {
        "version": "alpha",
        "name": str(brand.get("name") or "Brand"),
        "colors": color_map,
    }
    purpose = str(brand.get("purpose") or "").strip()
    if purpose:
        fm["description"] = purpose
    if typography:
        fm["typography"] = typography
    rounded_map: dict[str, Any] = {radius: f"{unit}px"}
    custom_radius = shape.get("radius")
    if isinstance(custom_radius, dict):
        # Custom step overrides ride beside the profile so the object survives
        # the round-trip (the profile alone only carries the default scale).
        for key in ("xs", "sm", "md", "lg", "xl", "full"):
            if key in custom_radius:
                rounded_map[key] = f"{int(custom_radius[key])}px"
    fm["rounded"] = rounded_map
    fm["spacing"] = {"base": unit}
    return fm


def _design_metadata(brand: dict[str, Any]) -> str:
    """Build the ``| Campo | Valor |`` discovery-decisions table from a brand."""

    def group(key: str) -> dict[str, Any]:
        value = (brand.get("design") or {}).get(key)
        return value if isinstance(value, dict) else {}

    theme = group("theme")
    shape = group("shape")
    scale = group("type").get("scale")
    scale = scale if isinstance(scale, dict) else {}
    icons = group("icons")
    imagery = group("imagery")
    logo = group("logo")
    composition = group("composition")

    modes = [str(m) for m in (theme.get("modes") or ["light", "dark"])]
    default = theme.get("default") or (modes[0] if modes else "light")
    tema = f"{', '.join(modes)}; default {default}"

    grad = theme.get("gradient")
    if isinstance(grad, dict) and grad.get("from") and grad.get("to"):
        gradiente = f"from {grad['from']}; to {grad['to']}"
        if grad.get("angle") is not None:
            gradiente += f"; angle {grad['angle']}"
        if grad.get("via"):
            gradiente += f"; via {grad['via']}"
    else:
        gradiente = "none"

    feedback = (brand.get("design") or {}).get("feedback", "auto")
    feedback_text = (
        ", ".join(f"{k}={v}" for k, v in feedback.items())
        if isinstance(feedback, dict)
        else str(feedback or "auto")
    )
    charts = (brand.get("design") or {}).get("charts", "auto")
    charts_text = (
        ", ".join(str(c) for c in charts)
        if isinstance(charts, (list, tuple))
        else str(charts or "auto")
    )

    recipes = composition.get("recipes") or {}
    receitas = (
        ", ".join(f"{k}={v}" for k, v in recipes.items())
        if isinstance(recipes, dict)
        else str(recipes)
    )

    logo_notes = str(logo.get("notes", ""))
    logo_text = "; ".join(
        (
            str(logo.get("variant", "")),
            str(logo.get("name", "")),
            _escape_list_item(logo_notes),
        )
    )
    if not logo_notes.strip():
        # Drop the trailing separator(s) of an absent notes value; never strip
        # the escaped notes themselves.
        logo_text = logo_text.rstrip("; ")

    rows: list[tuple[str, Any]] = [
        ("Propósito", brand.get("purpose") or ""),
        ("Persona", brand.get("persona") or ""),
        ("Território", brand.get("territory") or ""),
        ("Arquétipo", brand.get("archetype") or ""),
        (
            "Atributos",
            _join_list([str(a) for a in (brand.get("attributes") or [])]),
        ),
        ("Idioma", brand.get("language") or ""),
        ("Conteúdo", _content_mode(brand)),
        ("Tema", tema),
        ("Escala", f"base {scale.get('base', 16)}; ratio {scale.get('ratio', 1.25)}"),
        ("Unidade", shape.get("unit", 8)),
        ("Sombras", shape.get("shadows", "soft")),
        ("Gradiente", gradiente),
        ("Feedback", feedback_text),
        ("Charts", charts_text),
        ("Ícones", f"{icons.get('family', 'fluent')} {icons.get('size', 16)}"),
        (
            "Imagem",
            f"{imagery.get('mode', 'abstract')}; {imagery.get('treatment', '')}".strip().rstrip("; "),
        ),
        ("Logo", logo_text),
        ("Tom", composition.get("direction", "structured")),
        ("Medida", composition.get("measure", "65ch")),
        ("Grid", composition.get("grid", "12")),
        ("Receita", composition.get("recipe") or ""),
        ("Receitas", receitas),
        ("Aceite", "true" if brand.get("aceite") else "false"),
    ]

    def cell(value: Any) -> str:
        # Collapse whitespace and neutralise pipes so rows stay single-line and
        # never break the markdown table (parse_metadata splits on a bare "|").
        return " ".join(str(value).split()).replace("|", "·")

    lines = ["| Campo | Valor |", "| --- | --- |"]
    for key, value in rows:
        lines.append(f"| {key} | {cell(value)} |")
    return "\n".join(lines)


def _table_cell(value: Any) -> str:
    """Single-line markdown cell: collapse whitespace, neutralise pipes."""

    return " ".join(str(value).split()).replace("|", "·")


def _design_colors_table(brand: dict[str, Any]) -> str:
    """``| Papel | Token | Hex | Nota |`` — the lossless name/note carrier."""

    design = brand.get("design") if isinstance(brand.get("design"), dict) else {}
    colors = design.get("colors") if isinstance(design.get("colors"), dict) else {}
    lines = ["| Papel | Token | Hex | Nota |", "| --- | --- | --- | --- |"]
    for role in COLOR_ROLES:
        spec = colors.get(role)
        if spec is None:
            continue
        items = spec if isinstance(spec, list) else [spec]
        for index, item in enumerate(items):
            token = role if index == 0 else f"{role}-{index + 1}"
            if isinstance(item, dict):
                name = str(item.get("name") or role.capitalize())
                hexv = _hex_of(item)
                note = str(item.get("note") or "")
            else:
                name, hexv, note = role.capitalize(), _hex_of(item), ""
            lines.append(
                f"| {_table_cell(name)} | {token} | {_table_cell(hexv)} | {_table_cell(note)} |"
            )
    return "\n".join(lines)


def _design_type_table(brand: dict[str, Any]) -> str:
    """``| Papel | Peso | Tracking | Caixa | Fallback |`` — the type carrier."""

    design = brand.get("design") if isinstance(brand.get("design"), dict) else {}
    type_block = design.get("type") if isinstance(design.get("type"), dict) else {}
    lines = [
        "| Papel | Peso | Tracking | Caixa | Fallback |",
        "| --- | --- | --- | --- | --- |",
    ]
    for role, default_weight in (("display", 600), ("body", 400)):
        spec = type_block.get(role)
        spec = spec if isinstance(spec, dict) else {}
        weight = spec.get("weight", default_weight)
        tracking = spec.get("tracking", "normal")
        case = spec.get("case", "none")
        fallback = spec.get("fallback", "sans-serif")
        lines.append(
            f"| {role} | {_table_cell(weight)} | {_table_cell(tracking)} "
            f"| {_table_cell(case)} | {_table_cell(fallback)} |"
        )
    return "\n".join(lines)


def _design_voice_table(brand: dict[str, Any]) -> str:
    """``| Campo | Valor |`` voice carrier; empty when the brand has no voice."""

    voice = brand.get("voice")
    if not isinstance(voice, dict):
        return ""

    def joined(key: str) -> str:
        items = voice.get(key) or []
        if isinstance(items, list):
            return _join_list([str(item) for item in items])
        return _escape_list_item(str(items))

    rows = [
        ("Resumo", voice.get("summary") or ""),
        ("Princípios", joined("principles")),
        ("Evitar", joined("avoid")),
        ("Pessoa", voice.get("person") or "você"),
        ("Emoji", voice.get("emoji") or "none"),
    ]
    lines = ["| Campo | Valor |", "| --- | --- |"]
    for key, value in rows:
        lines.append(f"| {key} | {_table_cell(value)} |")
    return "\n".join(lines)


def _design_demo_section(brand: dict[str, Any]) -> str:
    """``## Demo`` heading + ``| Campo | Valor |`` table, or ``""`` in real mode.

    Demo is the default; the table is filled from ``brand['demo']`` and falls
    back to :func:`demo.default_demo` so a brand without a hand-written block
    still renders complete fictional content. Real mode omits the section: the
    v0.3 placeholder contract is unchanged and demo content is never implied.
    """

    if _content_mode(brand) != "demo":
        return ""
    values = _demo_block(
        brand,
        brand.get("demo") if isinstance(brand.get("demo"), dict) else {},
    )
    lines = [
        "## Demo",
        "",
        "Caso fictício de demonstração: empresa, pessoas, números, contato e dados "
        "legais são inventados. Substitua antes de publicar.",
        "",
        "| Campo | Valor |",
        "| --- | --- |",
    ]
    for field in DEMO_FIELDS:
        lines.append(f"| {field} | {_table_cell(values.get(field, ''))} |")
    return "\n".join(lines)


def new_design(brand: dict[str, Any]) -> str:
    """Render a canonical ``DESIGN.md`` from a v2 brand dict.

    Fills the YAML front matter, the ``## Overview`` metadata table and the
    lossless prose tables (Colors, Typography, Voice & Content Strategy) from
    ``brand``; every other prose section is seeded with ``[placeholder]`` lines
    for the agent to write. In demo mode (the default) a ``## Demo`` table sits
    between Overview and Colors; in real mode the section is omitted and no demo
    content is written. Extension sections (Iconography, Imagery, Logo, Recipes)
    follow the canonical ones in order.
    """

    template = TEMPLATE_FILE.read_text(encoding="utf-8")
    demo_section = _design_demo_section(brand)
    voice_table = _design_voice_table(brand)
    text = template.replace("{{FRONT_MATTER}}", _dump_yaml(_design_front_matter(brand)))
    text = text.replace("{{META_TABLE}}", _design_metadata(brand))

    # Slot-local: a slot that resolves empty (real-mode Demo, brand without a
    # voice block) loses its surrounding blank lines. No global newline
    # collapsing, so intentional spacing elsewhere is preserved.
    def fill_slot(slot: str, value: str) -> str:
        if value:
            return text.replace(f"\n\n{slot}\n\n", f"\n\n{value}\n\n")
        return text.replace(f"\n\n{slot}\n\n", "\n\n")

    text = fill_slot("{{DEMO_SECTION}}", demo_section)
    text = text.replace("{{COLORS_TABLE}}", _design_colors_table(brand))
    text = text.replace("{{TYPE_TABLE}}", _design_type_table(brand))
    text = fill_slot("{{VOICE_TABLE}}", voice_table)
    return text


def apply_compiled(doc: DesignDoc, compiled: dict[str, Any]) -> str:
    """Return the document with only its YAML front matter replaced.

    Re-reads ``doc.path`` so every prose line and the ``## Overview`` metadata
    table is preserved verbatim, including edits made after generation. The
    builder-provided ``compiled`` dict becomes the new single front-matter block.
    This is the update path and never needs ``--force``.
    """

    try:
        text = doc.path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DesignError(f"{doc.path}: cannot read DESIGN.md ({exc})") from exc

    bom = "\ufeff" if text.startswith("\ufeff") else ""
    raw = text[1:] if bom else text
    fm_text, body = _split_front_matter(raw)
    if fm_text is None:
        raise DesignError(
            f"{doc.path}: DESIGN.md is missing YAML front matter (--- ... ---)"
        )
    return f"{bom}---\n{_dump_yaml(compiled)}\n---\n{body}"


def write_design(path: str | Path, text: str, force: bool = False) -> Path:
    """Write ``text`` to ``path`` as UTF-8, refusing to overwrite without force."""

    target = Path(path)
    if target.exists() and not force:
        raise DesignError(
            f"{target}: DESIGN.md already exists (use apply_compiled to update, "
            "or pass force=True to overwrite)"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    # Write beside the target and rename, so a crash mid-write cannot leave a
    # truncated DESIGN.md (the canonical state) behind.
    temporary = target.with_name(f".{target.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(target)
    return target

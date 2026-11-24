#!/usr/bin/env python3
"""Canonical ``DESIGN.md`` state parser for brand-engine v0.3.

``DESIGN.md`` replaces ``brand.json`` as the single source of truth. It has two
layers, mirroring the Google ``@google/design.md`` format:

1. **YAML front matter** (between ``---`` fences) holds the normative tokens:
   the brand palette (``colors`` with ``canvas``/``surface``/``ink``/``primary``
   and optional ``accent``/``support``), dark-mode overrides (``colors.dark``),
   ``typography``, ``rounded`` and ``spacing``.
2. **Markdown prose** with the canonical ``##`` sections. The ``## Overview``
   section carries a ``| Campo | Valor |`` metadata table that records the
   discovery decisions (purpose, persona, language, theme, recipes, aceite...).

This module turns that document into a :class:`DesignDoc`. ``doc.brand`` is a
v2-shaped dict (the shape ``build_theme._build_model`` consumes); ``doc.tokens``
holds the colour tokens including dark overrides and any derived semantic
colours. The semantic tokens are *read*, never derived here: compilation is the
job of ``build_theme.py`` in a later task.

PyYAML is the primary YAML parser. If it is unavailable, the front matter is
reconstructed from ``npx -y @google/design.md@0.4.0 export --format dtcg``;
if both fail, a :class:`DesignError` with an actionable install line is raised.
The markdown table/section parsers are pure-Python and need neither dependency.

Resolution order: an explicit ``--brand`` flag wins; otherwise the only default
is ``./brand/DESIGN.md``. There is no automatic ``./DESIGN.md`` read. Legacy v2
state (``./brand.json`` / ``./brand/brand.json``) is detected but never parsed.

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


class _MetaDict(dict):
    """A ``dict`` whose lookups fold accents/case/punctuation.

    ``parse_metadata`` stores canonical (accented) keys, but a consumer may ask
    for ``meta["Proposito"]`` or ``meta.get("IDIOMA")``; both resolve.
    """

    def _resolve(self, key: Any) -> Any:
        if dict.__contains__(self, key):
            return key
        folded = _fold(key)
        for existing in self:
            if _fold(existing) == folded:
                return existing
        return None

    def __getitem__(self, key: Any) -> Any:
        resolved = self._resolve(key)
        if resolved is None:
            raise KeyError(key)
        return dict.__getitem__(self, resolved)

    def get(self, key: Any, default: Any = None) -> Any:  # type: ignore[override]
        resolved = self._resolve(key)
        return dict.__getitem__(self, resolved) if resolved is not None else default

    def __contains__(self, key: Any) -> bool:  # type: ignore[override]
        return self._resolve(key) is not None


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


# ---------------------------------------------------------------------------
# Markdown parsing (pure Python: no YAML / Node needed)
# ---------------------------------------------------------------------------


def parse_metadata(markdown: str) -> dict[str, str]:
    """Parse the ``| Campo | Valor |`` table from ``## Overview``.

    Returns a ``dict`` keyed by the canonical (accented) field names. Row labels
    are matched accent-insensitively. An absent table yields an empty dict so
    the caller can fail loudly with an actionable ``DesignError``.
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

    result: dict[str, str] = _MetaDict()
    if header is None:
        return result

    for line in lines[header + 1 :]:
        cells = _cells(line)
        if cells is None:
            if result:  # the table ended
                break
            continue
        # Skip the ``| --- | --- |`` alignment row.
        if cells and all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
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
    """Parse front matter with PyYAML, falling back to the dtcg export."""

    if fm_text is None:
        raise DesignError(f"{path}: DESIGN.md is missing YAML front matter (--- ... ---)")

    raw: dict[str, Any] | None = None
    try:
        import yaml  # type: ignore[import-not-found]  # noqa: PLC0415
    except ImportError:
        yaml = None  # type: ignore[assignment]
    if yaml is not None:
        try:
            loaded = yaml.safe_load(fm_text) or {}
            if isinstance(loaded, dict):
                raw = loaded
        except Exception:  # noqa: BLE001 - fall through to the Node fallback
            raw = None
    if raw is not None:
        return _coerce_fm(raw)

    fm = _front_matter_via_dtcg(path)
    if fm is not None:
        return fm
    raise DesignError(_ACTIONS)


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


def _color_obj(role: str, value: Any) -> dict[str, str]:
    if isinstance(value, dict):
        return {
            "name": str(value.get("name") or role.capitalize()),
            "hex": _hex_of(value),
            "note": str(value.get("note") or ""),
        }
    return {"name": role.capitalize(), "hex": _hex_of(value), "note": ""}


def _build_brand(fm: dict[str, Any], meta: dict[str, str]) -> dict[str, Any]:
    """Assemble the v2-shaped brand dict from front matter + metadata."""

    def bare(key: str) -> str:
        return str(meta.get(key, "")).replace("`", "").strip()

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
        frm = re.search(r"from\s*[=:]?\s*(#[0-9a-fA-F]{6})", grad, re.I)
        to = re.search(r"to\s*[=:]?\s*(#[0-9a-fA-F]{6})", grad, re.I)
        if frm and to:
            angle = re.search(r"angle\s*[=:]?\s*(\d+)", grad, re.I)
            via = re.search(r"via\s*[=:]?\s*(#[0-9a-fA-F]{6})", grad, re.I)
            gradient = {
                "from": frm.group(1).upper(),
                "to": to.group(1).upper(),
                "angle": float(angle.group(1)) if angle else 45.0,
                "via": via.group(1).upper() if via else None,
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
    type_block = {
        "display": {
            "family": _family(typography, "display", "system-ui"),
            "fallback": "sans-serif",
            "weight": 600,
            "tracking": "normal",
            "case": "none",
        },
        "body": {
            "family": _family(typography, "body", "system-ui"),
            "fallback": "sans-serif",
            "weight": 400,
            "tracking": "normal",
            "case": "none",
        },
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
    shape = {"radius": _radius(fm.get("rounded")), "unit": unit, "shadows": shadows}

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
    logo_parts = [part.strip() for part in bare("Logo").split(";")]
    variant = logo_parts[0] if logo_parts and logo_parts[0] in ("C", "B", "A") else "C"
    logo = {
        "variant": variant,
        "name": logo_parts[1] if len(logo_parts) > 1 else "",
        "notes": logo_parts[2] if len(logo_parts) > 2 else "",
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

    # --- Colours (only the six roles; derived tokens stay in doc.tokens) ----
    fm_colors = fm.get("colors") if isinstance(fm.get("colors"), dict) else {}
    colors = {
        role: _color_obj(role, fm_colors[role])
        for role in COLOR_ROLES
        if role in fm_colors
    }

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

    voice = {
        "summary": "[placeholder — resumo da voz]",
        "principles": [],
        "avoid": [],
        "person": "você",
        "emoji": "none",
    }

    return {
        "version": 2,
        "name": fm.get("name") or "Brand",
        "language": bare("Idioma") or "pt-BR",
        "purpose": bare("Propósito"),
        "persona": bare("Persona"),
        "territory": bare("Território"),
        "archetype": bare("Arquétipo"),
        "attributes": [
            attribute.strip()
            for attribute in re.split(r"[,;·]", bare("Atributos"))
            if attribute.strip()
        ],
        "voice": voice,
        "design": design,
        "aceite": bare("Aceite").lower() in ("true", "sim", "yes", "1", "aprovado", "ok"),
    }


def _build_tokens(fm: dict[str, Any]) -> dict[str, Any]:
    """Build the token layer: colour roles + derived + dark/light overrides."""

    fm_colors = fm.get("colors") if isinstance(fm.get("colors"), dict) else {}
    colors: dict[str, Any] = {}
    for key, value in fm_colors.items():
        colors[key] = value if isinstance(value, dict) and not _hex_of(value) else _hex_of(value)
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
        brand=_build_brand(fm, meta),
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

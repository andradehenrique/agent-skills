#!/usr/bin/env python3
"""Brand Engine brand model (schema v2) and DESIGN.md theme compiler.

Reads and validates the approved brand contract. The canonical source is
``DESIGN.md`` (parsed by :mod:`design_md`); its ``doc.brand`` is a v2-shaped
dict. This module is the single source of truth for the brand contract: every
other script (theme builder, page generator, checker) consumes
``load_brand``/``_build_model`` instead of re-parsing the document.

Contract (schema v2, the final one -- there is no v1 compatibility)::

    {
      "version": 2,
      "name": "...",                     # optional, defaults to "Brand"
      "language": "pt-BR",               # optional BCP-47 tag, defaults to pt-BR
      "purpose": "...",                  # required
      "persona": "...",                  # required
      "territory": "...",                # required
      "archetype": "...",                # required
      "attributes": ["...", ...],        # required, non-empty
      "content": "demo" | "real",        # optional, defaults to "demo"
      "demo": {                          # demo-only fictional content block
        "Empresa": "...", "Oferta": "...", ...   # see scripts/demo.py
      },
      "voice": {                         # optional, see DEFAULT_VOICE
        "summary": "...", "principles": ["..."], "avoid": ["..."],
        "person": "você", "emoji": "none" | "social-only"
      },
      "design": {
        "colors": {                      # canvas, surface, ink, primary required
          "canvas": {"name": "...", "hex": "#RRGGBB", "note": "..."},
          "surface": {...}, "ink": {...}, "primary": {...},
          "accent": {...},               # optional
          "support": [{...}, ...]        # optional
        },
        "feedback": "auto" | {"success": "#RRGGBB", ...},
        "charts": "auto" | ["#RRGGBB", ...],
        "type": {
          "display": {"family": "...", "fallback": "...", "weight": 600,
                      "tracking": "normal", "case": "none"},
          "body": {...},
          "scale": {"base": 16, "ratio": 1.25}
        },
        "shape": {"radius": "soft" | {...}, "unit": 8, "shadows": "soft"},
        "theme": {"modes": ["light", "dark"], "default": "light",
                  "gradient": null | {"from": "...", "to": "...",
                                      "angle": 45, "via": "..."}},
        "icons": {"family": "fluent", "size": 16},
        "imagery": {"mode": "abstract", "treatment": "..."},
        "composition": {"direction": "structured", "measure": "65ch", "grid": "12"},
        "logo": {"variant": "C", "name": "...", "notes": "..."}
      },
      "aceite": false                    # manual approval flag
    }

``version: 1``, ``colors.primary``/``colors.secondary`` lists, ``allowed_pairs``
and a fixed ``unit: 8`` are rejected on purpose: the v2 schema is the final
contract. ``design.colors.support`` accepts a single colour object/string or a
list (normalized to a list); ``design.composition`` accepts ``recipe``/``recipes``.

Brand discovery order (CLI): ``--brand <path>`` > ``./brand/DESIGN.md`` > ask the
user. A legacy ``./brand.json`` / ``./brand/brand.json`` raises ``BrandError``
pointing to ``scripts/migrate_brand_json.py``. A missing brand never raises a
traceback: callers use :func:`resolve_brand_path` and
:func:`missing_brand_behavior`.
"""

from __future__ import annotations

import argparse
import copy
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, NamedTuple

import design_md
from demo import merge_demo
from recipes import RECIPES

# ---------------------------------------------------------------------------
# Contract constants
# ---------------------------------------------------------------------------

REQUIRED_COLOR_ROLES: tuple[str, ...] = ("canvas", "surface", "ink", "primary")
OPTIONAL_COLOR_ROLES: tuple[str, ...] = ("accent", "support")
FEEDBACK_ROLES: tuple[str, ...] = ("success", "warning", "danger", "info")
THEME_MODES: tuple[str, ...] = ("light", "dark")
SHADOWS: tuple[str, ...] = ("none", "soft", "strong")
ICON_FAMILIES: tuple[str, ...] = ("fluent", "lucide", "phosphor", "tabler")
IMAGERY_MODES: tuple[str, ...] = ("photo", "illustration", "abstract", "none")
COMPOSITION_DIRECTIONS: tuple[str, ...] = ("editorial", "structured", "poster", "minimal")
LOGO_VARIANTS: tuple[str, ...] = ("C", "B", "A")
TEXT_CASES: tuple[str, ...] = ("none", "uppercase", "lowercase", "capitalize")
VOICE_EMOJI: tuple[str, ...] = ("none", "social-only")

DESIGN_KEYS: tuple[str, ...] = (
    "colors",
    "feedback",
    "charts",
    "type",
    "shape",
    "theme",
    "icons",
    "imagery",
    "composition",
    "logo",
)

# Top-level keys from the v1 schema. They are rejected explicitly so a stale
# brand.json fails loudly instead of being silently ignored.
V1_TOP_LEVEL_KEYS: tuple[str, ...] = (
    "colors",
    "allowed_pairs",
    "gradient",
    "fonts",
    "scale",
    "unit",
    "logo",
)

# Radius profiles: xs, sm, md, lg, xl (+ full). The defaults in the builder
# mirror the design spec: sharp 0/0/2/4/4, soft 4/8/12/16/24, round
# 8/12/16/24/9999.
RADIUS_PROFILES: dict[str, dict[str, float]] = {
    "sharp": {"xs": 0, "sm": 0, "md": 2, "lg": 4, "xl": 4, "full": 9999},
    "soft": {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "full": 9999},
    "round": {"xs": 8, "sm": 12, "md": 16, "lg": 24, "xl": 9999, "full": 9999},
}
RADIUS_KEYS: tuple[str, ...] = ("xs", "sm", "md", "lg", "xl", "full")

DEFAULT_UNIT = 8
DEFAULT_RADIUS = "soft"
DEFAULT_SHADOWS = "soft"
DEFAULT_MODES: tuple[str, ...] = ("light", "dark")
DEFAULT_TYPE_FAMILY = "system-ui"
DEFAULT_SCALE = (16.0, 1.25)
DEFAULT_ICONS: dict[str, Any] = {"family": "fluent", "size": 16}
DEFAULT_IMAGERY: dict[str, Any] = {
    "mode": "abstract",
    "treatment": "",
}
DEFAULT_COMPOSITION: dict[str, Any] = {
    "direction": "structured",
    "measure": "65ch",
    "grid": "12",
}
DEFAULT_LOGO: dict[str, str] = {"variant": "C", "name": "", "notes": ""}
DEFAULT_VOICE_SUMMARY = "[placeholder — resumo da voz]"

# Layout geometry per recipe. ``--b-container``/``--b-container-wide`` bound the
# content column; ``--b-section-y`` is the vertical section rhythm; ``--b-chrome-h``
# is the top bar height. Values are binding (see references/tokens.md).
LAYOUT_RECIPES: dict[str, dict[str, str]] = {
    "launch": {"container": "1120px", "container-wide": "1280px", "section-y": "64px", "chrome-h": "72px"},
    "showcase": {"container": "1280px", "container-wide": "1440px", "section-y": "96px", "chrome-h": "64px"},
    "catalog": {"container": "1360px", "container-wide": "1520px", "section-y": "48px", "chrome-h": "64px"},
    "app": {"container": "1280px", "container-wide": "1440px", "section-y": "48px", "chrome-h": "64px"},
    "document": {"container": "896px", "container-wide": "1056px", "section-y": "64px", "chrome-h": "68px"},
    "editorial": {"container": "720px", "container-wide": "880px", "section-y": "96px", "chrome-h": "72px"},
    "poster": {"container": "100%", "container-wide": "100%", "section-y": "48px", "chrome-h": "0px"},
}
DEFAULT_RECIPE = "launch"

THEME_FILE = "theme.css"
TAILWIND_FILE = "tailwind-theme.css"
COMPONENTS_DIR = "components"
COMPONENT_SHEET_FILE = "controls.html"
README_FILE = "README.md"

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
TEMPLATE_FILE = ASSETS_DIR / "theme-template.css"
BASE_FILE = ASSETS_DIR / "base.html"
COMPONENT_SHEET_TEMPLATE = ASSETS_DIR / "component-sheet.html"
README_TEMPLATE = ASSETS_DIR / "brand-readme-template.md"

# Twelve steps: xs..8xl. 4xl/5xl cover hero and deck headlines. The size is
# ``base * ratio**exponent``; leading shrinks as the size grows (floor 1.05).
TYPE_STEPS: tuple[tuple[str, int], ...] = (
    ("xs", -2),
    ("sm", -1),
    ("base", 0),
    ("lg", 1),
    ("xl", 2),
    ("2xl", 3),
    ("3xl", 4),
    ("4xl", 5),
    ("5xl", 6),
    ("6xl", 7),
    ("7xl", 8),
    ("8xl", 9),
)

# Feedback anchors: functional hues that are readable on light surfaces. Every
# token derived from them is re-checked against the brand surfaces.
FEEDBACK_ANCHORS: dict[str, str] = {
    "success": "#1E7A3C",
    "warning": "#B26A00",
    "danger": "#B3261E",
    "info": "#0B6E99",
}

# Chart anchors: eight distinguishable hues (data, not text; 3:1 vs surface).
CHART_ANCHORS: tuple[str, ...] = (
    "#0B6E99",
    "#B26A00",
    "#1E7A3C",
    "#B3261E",
    "#6A4C93",
    "#0F7C7B",
    "#8A5A2B",
    "#4B6A88",
)

SHADOW_SCALES: dict[str, tuple[str, str, str]] = {
    "none": ("none", "none", "none"),
    "soft": (
        "0 1px 2px rgba(0, 0, 0, 0.06), 0 1px 3px rgba(0, 0, 0, 0.08)",
        "0 4px 8px rgba(0, 0, 0, 0.08), 0 2px 4px rgba(0, 0, 0, 0.06)",
        "0 12px 24px rgba(0, 0, 0, 0.12), 0 4px 8px rgba(0, 0, 0, 0.08)",
    ),
    "strong": (
        "0 1px 2px rgba(0, 0, 0, 0.16), 0 2px 4px rgba(0, 0, 0, 0.14)",
        "0 6px 12px rgba(0, 0, 0, 0.18), 0 3px 6px rgba(0, 0, 0, 0.12)",
        "0 16px 32px rgba(0, 0, 0, 0.22), 0 6px 12px rgba(0, 0, 0, 0.14)",
    ),
}

SEMANTIC_COLOR_KEYS: tuple[str, ...] = (
    "canvas",
    "surface",
    "surface-muted",
    "surface-raised",
    "band",
    "on-band",
    "on-band-muted",
    "band-accent",
    "fg",
    "fg-muted",
    "fg-subtle",
    "fg-disabled",
    "line",
    "line-strong",
    "line-input",
    "primary",
    "primary-hover",
    "on-primary",
    "primary-soft",
    "on-primary-soft",
    "accent",
    "accent-soft",
    "on-accent",
    "link",
    "focus",
    "highlight",
    "on-highlight",
) + tuple(
    key
    for role in FEEDBACK_ROLES
    for key in (role, f"{role}-soft", f"{role}-solid", f"on-{role}", f"on-{role}-soft")
) + tuple(f"chart-{index}" for index in range(1, 9))

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
# Deliberately permissive BCP-47 shape: language (2-3 letters) plus optional
# alphanumeric subtags. The exact registry is not the skill's job.
_LANGUAGE_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*$")
DEFAULT_LANGUAGE = "pt-BR"


class BrandError(ValueError):
    """A malformed or incomplete DESIGN.md, or an unusable --brand path."""


class ThemeBuild(NamedTuple):
    """The two generated stylesheets plus the complete compiled front matter.

    ``compiled`` is the **complete** YAML front matter for ``DESIGN.md`` (brand
    input palette + typography + rounded + spacing + default-mode semantic
    colors + the non-default mode override map + the fixed spacing scale +
    components). It is what :func:`design_md.apply_compiled` writes back, so it
    must carry the brand inputs, not only the derived tokens.
    """

    theme_css: str
    tailwind_theme_css: str
    compiled: dict[str, Any]


@dataclass(frozen=True)
class _Color:
    name: str
    hex: str
    slug: str
    role: str
    note: str


@dataclass(frozen=True)
class _Model:
    """Validated DESIGN.md brand model, ready for the theme builder and generators.

    ``tracking`` and ``case`` are ``(display, body)`` tuples; ``scale`` is
    ``(base, ratio)``. ``feedback`` is ``"auto"`` or a ``{role: hex}`` dict.
    ``charts`` is ``"auto"`` or a tuple of hex strings. ``radius`` is a
    normalized dict with ``xs/sm/md/lg/xl/full`` keys.
    """

    name: str
    language: str
    purpose: str
    persona: str
    territory: str
    archetype: str
    attributes: tuple[str, ...]
    voice: dict[str, Any]
    colors: tuple[_Color, ...]
    lookup: dict[str, _Color]
    feedback: Any
    charts: Any
    display_stack: str
    body_stack: str
    display_weight: int
    body_weight: int
    tracking: tuple[str, str]
    case: tuple[str, str]
    scale: tuple[float, float]
    radius: dict[str, float]
    unit: int
    shadows: str
    modes: tuple[str, ...]
    default_mode: str
    gradient: dict[str, Any] | None
    icons: dict[str, Any]
    imagery: dict[str, Any]
    composition: dict[str, Any]
    logo: dict[str, str]


# ---------------------------------------------------------------------------
# Colour maths (WCAG 2.x)
# ---------------------------------------------------------------------------


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def _rgb_to_hex(rgb: Iterable[float]) -> str:
    channels = [min(255, max(0, int(round(channel)))) for channel in rgb]
    return "#{:02X}{:02X}{:02X}".format(*channels)


def mix(color_a: str, color_b: str, amount: float) -> str:
    """Mix two hex colours in sRGB. ``amount=0`` returns ``color_a``."""

    ratio = min(1.0, max(0.0, amount))
    a_r, a_g, a_b = _hex_to_rgb(color_a)
    b_r, b_g, b_b = _hex_to_rgb(color_b)
    return _rgb_to_hex(
        (
            a_r + (b_r - a_r) * ratio,
            a_g + (b_g - a_g) * ratio,
            a_b + (b_b - a_b) * ratio,
        )
    )


def _linear_channel(channel: int) -> float:
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    red, green, blue = _hex_to_rgb(color)
    return (
        0.2126 * _linear_channel(red)
        + 0.7152 * _linear_channel(green)
        + 0.0722 * _linear_channel(blue)
    )


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio between two hex colours (1.0 to 21.0)."""

    first = relative_luminance(foreground)
    second = relative_luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def ensure_contrast(foreground: str, background: str, minimum: float = 4.5) -> str:
    """Return ``foreground`` or the nearest black/white mix that reaches ``minimum``."""

    if contrast_ratio(foreground, background) >= minimum:
        return foreground.upper()

    target = "#000000" if relative_luminance(background) > 0.18 else "#FFFFFF"
    for step in range(1, 21):
        candidate = mix(foreground, target, step / 20)
        if contrast_ratio(candidate, background) >= minimum:
            return candidate
    return target


def ensure_background_contrast(
    foreground: str, background: str, minimum: float = 4.5
) -> str:
    """Shift a background away from ``foreground`` until the pair reaches ``minimum``.

    Used for hover fills: the same ``on-primary`` foreground must stay readable
    when the button background moves to ``primary-hover``.
    """

    if contrast_ratio(foreground, background) >= minimum:
        return background.upper()

    target = "#FFFFFF" if relative_luminance(foreground) < 0.18 else "#000000"
    for step in range(1, 21):
        candidate = mix(background, target, step / 20)
        if contrast_ratio(foreground, candidate) >= minimum:
            return candidate
    return target


def _ensure_contrast_all(
    foreground: str, backgrounds: Iterable[str], minimum: float = 4.5
) -> str:
    """Ensure one foreground clears ``minimum`` against every background."""

    color = foreground.upper()
    options = tuple(backgrounds)
    for _ in range(5):
        worst = min(options, key=lambda background: contrast_ratio(color, background))
        if contrast_ratio(color, worst) >= minimum:
            return color
        color = ensure_contrast(color, worst, minimum)
    return color


def _on_color(background: str) -> str:
    """Pick a readable foreground for a filled colour (buttons, badges)."""

    dark = ensure_contrast("#141110", background, 4.5)
    light = ensure_contrast("#FFFFFF", background, 4.5)
    return max((dark, light), key=lambda candidate: contrast_ratio(candidate, background))


def _first_with_contrast(candidates: Iterable[str], background: str, minimum: float) -> str:
    options = list(candidates)
    for candidate in options:
        if contrast_ratio(candidate, background) >= minimum:
            return candidate
    return ensure_contrast(options[0], background, minimum)


# ---------------------------------------------------------------------------
# Primitive validators
# ---------------------------------------------------------------------------


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BrandError(f"DESIGN.md: {field} must be a non-empty string")
    return value.strip()


def _string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list):
        raise BrandError(f"DESIGN.md: {field} must be a list of strings")
    return [_text(item, f"{field}[{index}]") for index, item in enumerate(value)]


def _number(value: Any, field: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BrandError(f"DESIGN.md: {field} must be a number")
    if not minimum <= float(value) <= maximum:
        raise BrandError(f"DESIGN.md: {field} must be between {minimum:g} and {maximum:g}")
    return float(value)


def _integer(value: Any, field: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BrandError(f"DESIGN.md: {field} must be an integer")
    if not minimum <= value <= maximum:
        raise BrandError(f"DESIGN.md: {field} must be between {minimum} and {maximum}")
    return value


def _hex(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _HEX_RE.match(value):
        raise BrandError(
            f"DESIGN.md: {field} must be a 6-digit hex colour (#RRGGBB) "
            f"such as #A6402F (got {value!r})"
        )
    return value.upper()


def _slug(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "color"


def _object(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BrandError(f"DESIGN.md: {field} must be an object")
    return value


def _reject_unknown(block: dict[str, Any], field: str, allowed: Iterable[str]) -> None:
    unknown = sorted(set(block) - set(allowed))
    if unknown:
        raise BrandError(
            f"DESIGN.md: {field} has unknown key(s) {', '.join(unknown)} "
            f"(allowed: {', '.join(allowed)})"
        )


def _choice(value: Any, field: str, options: Iterable[str]) -> str:
    options = tuple(options)
    if value not in options:
        raise BrandError(
            f"DESIGN.md: {field} must be one of {', '.join(options)} (got {value!r})"
        )
    return value


# ---------------------------------------------------------------------------
# Colour parsing
# ---------------------------------------------------------------------------


def _parse_color_role(value: Any, field: str, role: str) -> _Color:
    spec = _object(value, field)
    _reject_unknown(spec, field, ("name", "hex", "note"))
    name = _text(spec.get("name"), f"{field}.name")
    note = spec.get("note", "")
    if note is None:
        note = ""
    if not isinstance(note, str):
        raise BrandError(f"DESIGN.md: {field}.note must be a string when present")
    return _Color(
        name=name,
        hex=_hex(spec.get("hex"), f"{field}.hex"),
        slug=_slug(name),
        role=role,
        note=note.strip(),
    )


def _parse_colors(design: dict[str, Any]) -> tuple[_Color, ...]:
    block = design.get("colors")
    if not isinstance(block, dict):
        raise BrandError(
            "DESIGN.md: design.colors must be an object with canvas, surface, "
            "ink and primary roles"
        )
    _reject_unknown(
        block,
        "design.colors",
        REQUIRED_COLOR_ROLES + OPTIONAL_COLOR_ROLES,
    )

    colors: list[_Color] = []
    for role in REQUIRED_COLOR_ROLES:
        if role not in block:
            raise BrandError(
                f"DESIGN.md: design.colors.{role} is required "
                f"(roles: {', '.join(REQUIRED_COLOR_ROLES + OPTIONAL_COLOR_ROLES)})"
            )
        colors.append(_parse_color_role(block[role], f"design.colors.{role}", role))

    if block.get("accent") is not None:
        colors.append(_parse_color_role(block["accent"], "design.colors.accent", "accent"))

    support = block.get("support")
    if support is not None:
        # DESIGN.md authoring commonly uses a single colour object/string; the
        # v2 list form is also accepted. Normalize to a list of colour objects.
        if isinstance(support, (dict, str)):
            support = [support]
        if not isinstance(support, list):
            raise BrandError(
                "DESIGN.md: design.colors.support must be a colour, a colour "
                "object, or a list of colours"
            )
        for index, item in enumerate(support):
            if isinstance(item, str):
                item = {
                    "name": "Support" if index == 0 else f"Support {index + 1}",
                    "hex": item,
                }
            colors.append(
                _parse_color_role(item, f"design.colors.support[{index}]", "support")
            )

    seen_names: dict[str, str] = {}
    seen_slugs: dict[str, _Color] = {}
    for color in colors:
        name_key = color.name.casefold()
        if name_key in seen_names:
            raise BrandError(
                f"DESIGN.md: duplicate colour name {color.name!r} "
                f"(already used by {seen_names[name_key]})"
            )
        if color.slug in seen_slugs:
            other = seen_slugs[color.slug]
            raise BrandError(
                f"DESIGN.md: colour names {other.name!r} and {color.name!r} "
                f"produce the same CSS token {color.slug!r} (duplicate slug)"
            )
        seen_names[name_key] = color.role
        seen_slugs[color.slug] = color

    return tuple(colors)


def _color_index(colors: Iterable[_Color]) -> dict[str, _Color]:
    index: dict[str, _Color] = {}
    for color in colors:
        index[color.name.casefold()] = color
        index[color.slug] = color
    return index


def _lookup_color(index: dict[str, _Color], reference: Any, field: str) -> _Color:
    name = _text(reference, field)
    color = index.get(name.casefold()) or index.get(_slug(name))
    if color is None:
        known = ", ".join(sorted({item.name for item in index.values()}))
        raise BrandError(
            f"DESIGN.md: {field} references unknown colour {name!r} "
            f"(known colours: {known})"
        )
    return color


# ---------------------------------------------------------------------------
# Design blocks
# ---------------------------------------------------------------------------


def _parse_feedback(value: Any) -> Any:
    if value == "auto":
        return "auto"
    if not isinstance(value, dict):
        raise BrandError(
            'DESIGN.md: design.feedback must be "auto" or an object with '
            f"{', '.join(FEEDBACK_ROLES)} overrides"
        )
    _reject_unknown(value, "design.feedback", FEEDBACK_ROLES)

    overrides: dict[str, str] = {}
    for role, spec in value.items():
        field = f"design.feedback.{role}"
        if isinstance(spec, str):
            overrides[role] = _hex(spec, field)
        elif isinstance(spec, dict):
            overrides[role] = _parse_color_role(spec, field, role).hex
        else:
            raise BrandError(
                f"DESIGN.md: {field} must be a hex colour or an object with name and hex"
            )
    return overrides


def _parse_charts(value: Any) -> Any:
    if value == "auto":
        return "auto"
    if not isinstance(value, list) or not value:
        raise BrandError(
            'DESIGN.md: design.charts must be "auto" or a non-empty list of colours'
        )

    charts: list[str] = []
    for index, item in enumerate(value):
        field = f"design.charts[{index}]"
        if isinstance(item, str):
            charts.append(_hex(item, field))
        elif isinstance(item, dict):
            charts.append(_parse_color_role(item, field, "chart").hex)
        else:
            raise BrandError(
                f"DESIGN.md: {field} must be a hex colour or an object with name and hex"
            )
    return tuple(charts)


def _parse_type(
    design: dict[str, Any],
) -> tuple[
    str,
    str,
    int,
    int,
    tuple[str, str],
    tuple[str, str],
    tuple[float, float],
]:
    block = _object(design.get("type", {}), "design.type")
    _reject_unknown(block, "design.type", ("display", "body", "scale"))

    stacks: list[str] = []
    weights: list[int] = []
    trackings: list[str] = []
    cases: list[str] = []

    for role, default_fallback, default_weight in (
        ("display", "sans-serif", 600),
        ("body", "sans-serif", 400),
    ):
        field = f"design.type.{role}"
        spec = _object(block.get(role, {}), field)
        _reject_unknown(spec, field, ("family", "fallback", "weight", "tracking", "case"))

        family = _text(spec.get("family", DEFAULT_TYPE_FAMILY), f"{field}.family")
        family = family.strip('"').strip("'")
        if "," in family or '"' in family:
            raise BrandError(f"DESIGN.md: {field}.family must be a single font family name")

        fallback = _text(spec.get("fallback", default_fallback), f"{field}.fallback")
        weight = _integer(spec.get("weight", default_weight), f"{field}.weight", 100, 900)
        if weight % 100:
            raise BrandError(f"DESIGN.md: {field}.weight must be a multiple of 100")

        tracking = spec.get("tracking", "normal")
        if not isinstance(tracking, str) or not tracking.strip():
            raise BrandError(f"DESIGN.md: {field}.tracking must be a non-empty string")

        case = _choice(spec.get("case", "none"), f"{field}.case", TEXT_CASES)

        stacks.append(f'"{family}", {fallback}')
        weights.append(weight)
        trackings.append(tracking.strip())
        cases.append(case)

    scale_block = block.get("scale", {})
    scale_block = _object(scale_block, "design.type.scale")
    _reject_unknown(scale_block, "design.type.scale", ("base", "ratio"))
    base = _number(scale_block.get("base", DEFAULT_SCALE[0]), "design.type.scale.base", 12, 32)
    ratio = _number(scale_block.get("ratio", DEFAULT_SCALE[1]), "design.type.scale.ratio", 1.05, 1.8)

    return (
        stacks[0],
        stacks[1],
        weights[0],
        weights[1],
        (trackings[0], trackings[1]),
        (cases[0], cases[1]),
        (base, ratio),
    )


def _parse_radius(value: Any) -> dict[str, float]:
    if isinstance(value, str):
        profile = _choice(
            value,
            "design.shape.radius",
            tuple(RADIUS_PROFILES),
        )
        return dict(RADIUS_PROFILES[profile])
    if isinstance(value, dict):
        _reject_unknown(value, "design.shape.radius", RADIUS_KEYS)
        radius = dict(RADIUS_PROFILES[DEFAULT_RADIUS])
        for key, raw in value.items():
            radius[key] = float(
                _integer(raw, f"design.shape.radius.{key}", 0, 9999)
            )
        return radius
    raise BrandError(
        "DESIGN.md: design.shape.radius must be a profile "
        f"({', '.join(RADIUS_PROFILES)}) or an object with "
        f"{', '.join(RADIUS_KEYS)}"
    )


def _parse_shape(design: dict[str, Any]) -> tuple[dict[str, float], int, str]:
    block = design.get("shape", {})
    block = _object(block, "design.shape")
    _reject_unknown(block, "design.shape", ("radius", "unit", "shadows"))

    radius = _parse_radius(block.get("radius", DEFAULT_RADIUS))

    unit = block.get("unit", DEFAULT_UNIT)
    if isinstance(unit, bool) or unit not in (4, 8):
        raise BrandError(
            f"DESIGN.md: design.shape.unit must be 4 or 8 (got {unit!r})"
        )

    shadows = _choice(block.get("shadows", DEFAULT_SHADOWS), "design.shape.shadows", SHADOWS)
    return radius, int(unit), shadows


def _gradient_reference(reference: Any, field: str, index: dict[str, _Color]) -> str:
    if isinstance(reference, str) and reference.startswith("#"):
        return _hex(reference, field)
    return _lookup_color(index, reference, field).hex


def _parse_gradient(value: Any, index: dict[str, _Color]) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise BrandError(
            "DESIGN.md: design.theme.gradient must be null or an object "
            "with from, to and angle"
        )
    _reject_unknown(value, "design.theme.gradient", ("from", "to", "angle", "via"))

    start = _gradient_reference(value.get("from"), "design.theme.gradient.from", index)
    end = _gradient_reference(value.get("to"), "design.theme.gradient.to", index)
    if start == end:
        raise BrandError(
            "DESIGN.md: design.theme.gradient.from and .to must be different colours"
        )

    angle = _number(value.get("angle", 45), "design.theme.gradient.angle", 0, 360)

    via = value.get("via")
    via_hex = None
    if via is not None:
        via_hex = _gradient_reference(via, "design.theme.gradient.via", index)

    return {"from": start, "to": end, "angle": angle, "via": via_hex}


def _parse_theme(
    design: dict[str, Any], index: dict[str, _Color]
) -> tuple[tuple[str, ...], str, dict[str, Any] | None]:
    block = design.get("theme", {})
    block = _object(block, "design.theme")
    _reject_unknown(block, "design.theme", ("modes", "default", "gradient"))

    modes_raw = block.get("modes", list(DEFAULT_MODES))
    if not isinstance(modes_raw, list) or not modes_raw:
        raise BrandError(
            "DESIGN.md: design.theme.modes must be a non-empty list containing "
            f"{' and/or '.join(THEME_MODES)}"
        )

    modes: list[str] = []
    for position, mode in enumerate(modes_raw):
        mode = _choice(mode, f"design.theme.modes[{position}]", THEME_MODES)
        if mode in modes:
            raise BrandError(f"DESIGN.md: design.theme.modes repeats {mode!r}")
        modes.append(mode)

    default = block.get("default", "light" if "light" in modes else modes[0])
    if default not in modes:
        raise BrandError(
            f"DESIGN.md: design.theme.default must be one of the enabled modes "
            f"({', '.join(modes)}), got {default!r}"
        )

    gradient = _parse_gradient(block.get("gradient"), index)
    return tuple(modes), default, gradient


def _parse_icons(design: dict[str, Any]) -> dict[str, Any]:
    block = design.get("icons", {})
    block = _object(block, "design.icons")
    _reject_unknown(block, "design.icons", ("family", "size"))

    family = _choice(block.get("family", "fluent"), "design.icons.family", ICON_FAMILIES)
    size = _integer(block.get("size", 16), "design.icons.size", 8, 64)
    return {"family": family, "size": size}


def _parse_imagery(design: dict[str, Any]) -> dict[str, Any]:
    block = design.get("imagery", {})
    block = _object(block, "design.imagery")
    _reject_unknown(block, "design.imagery", ("mode", "treatment"))

    mode = _choice(block.get("mode", "abstract"), "design.imagery.mode", IMAGERY_MODES)

    treatment = block.get("treatment", "")
    if treatment is None:
        treatment = ""
    if not isinstance(treatment, str):
        raise BrandError("DESIGN.md: design.imagery.treatment must be a string")

    return {"mode": mode, "treatment": treatment.strip()}


def _parse_composition(design: dict[str, Any]) -> dict[str, Any]:
    block = design.get("composition", {})
    block = _object(block, "design.composition")
    _reject_unknown(
        block, "design.composition", ("direction", "measure", "grid", "recipe", "recipes")
    )

    direction = _choice(
        block.get("direction", "structured"),
        "design.composition.direction",
        COMPOSITION_DIRECTIONS,
    )
    measure = _text(block.get("measure", "65ch"), "design.composition.measure")

    grid_raw = block.get("grid", "12")
    if isinstance(grid_raw, int) and not isinstance(grid_raw, bool):
        grid = str(grid_raw)
    elif isinstance(grid_raw, str):
        grid = _text(grid_raw, "design.composition.grid")
    else:
        raise BrandError(
            "DESIGN.md: design.composition.grid must be a string such as \"12\""
        )

    composition: dict[str, Any] = {
        "direction": direction,
        "measure": measure,
        "grid": grid,
    }

    # ``recipe`` (the layout recipe active for this brand/page) and ``recipes``
    # (format -> recipe map) share the recipe vocabulary in scripts/recipes.py;
    # selection precedence lives in ``recipes.recipe_for``.
    if "recipe" in block:
        composition["recipe"] = _choice(
            _text(block.get("recipe"), "design.composition.recipe"),
            "design.composition.recipe",
            RECIPES,
        )
    if "recipes" in block:
        recipes_raw = block.get("recipes")
        if not isinstance(recipes_raw, dict):
            raise BrandError(
                "DESIGN.md: design.composition.recipes must be an object "
                "mapping format to recipe"
            )
        composition["recipes"] = {
            _text(fmt, "design.composition.recipes key"): _choice(
                _text(recipe, f"design.composition.recipes[{fmt!r}]"),
                f"design.composition.recipes[{fmt!r}]",
                RECIPES,
            )
            for fmt, recipe in recipes_raw.items()
        }

    return composition


def _parse_logo(design: dict[str, Any]) -> dict[str, str]:
    block = design.get("logo", {})
    block = _object(block, "design.logo")
    _reject_unknown(block, "design.logo", ("variant", "name", "notes"))

    variant = _choice(block.get("variant", "C"), "design.logo.variant", LOGO_VARIANTS)

    name = block.get("name", "")
    notes = block.get("notes", "")
    if name is None:
        name = ""
    if notes is None:
        notes = ""
    if not isinstance(name, str):
        raise BrandError("DESIGN.md: design.logo.name must be a string when present")
    if not isinstance(notes, str):
        raise BrandError("DESIGN.md: design.logo.notes must be a string when present")

    return {"variant": variant, "name": name.strip(), "notes": notes.strip()}


def _parse_language(brand: dict[str, Any]) -> str:
    value = brand.get("language")
    if value is None:
        return DEFAULT_LANGUAGE
    if not isinstance(value, str) or not _LANGUAGE_RE.match(value.strip()):
        raise BrandError(
            "DESIGN.md: language must be a BCP-47 tag such as pt-BR or en "
            f"(got {value!r})"
        )
    return value.strip()


def _parse_voice(brand: dict[str, Any]) -> dict[str, Any]:
    value = brand.get("voice")
    if value is None:
        return {
            "summary": DEFAULT_VOICE_SUMMARY,
            "principles": [],
            "avoid": [],
            "person": "você",
            "emoji": "none",
        }
    if not isinstance(value, dict):
        raise BrandError("DESIGN.md: voice must be an object when present")
    _reject_unknown(value, "voice", ("summary", "principles", "avoid", "person", "emoji"))

    return {
        "summary": _text(value.get("summary"), "voice.summary"),
        "principles": _string_list(value.get("principles", []), "voice.principles"),
        "avoid": _string_list(value.get("avoid", []), "voice.avoid"),
        "person": _text(value.get("person", "você"), "voice.person"),
        "emoji": _choice(value.get("emoji", "none"), "voice.emoji", VOICE_EMOJI),
    }


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


def _build_model(brand: Any) -> _Model:
    if not isinstance(brand, dict):
        raise BrandError("DESIGN.md: top level must be a mapping")

    version = brand.get("version")
    if isinstance(version, bool) or version != 2:
        raise BrandError(
            "DESIGN.md: version must be 2 (the v2 schema is the final contract; "
            "v1 front matter is not supported)"
        )

    v1_keys = [key for key in V1_TOP_LEVEL_KEYS if key in brand]
    if v1_keys:
        raise BrandError(
            f"DESIGN.md: {', '.join(v1_keys)} belong to schema v1 and are not "
            "accepted in v2 (colors/type/shape/theme live under design)"
        )

    name = "Brand"
    if brand.get("name") is not None:
        name = _text(brand.get("name"), "name")

    language = _parse_language(brand)

    purpose = _text(brand.get("purpose"), "purpose")
    persona = _text(brand.get("persona"), "persona")
    territory = _text(brand.get("territory"), "territory")
    archetype = _text(brand.get("archetype"), "archetype")

    attributes = _string_list(brand.get("attributes"), "attributes")
    if not attributes:
        raise BrandError("DESIGN.md: attributes must be a non-empty list of strings")

    voice = _parse_voice(brand)

    design = _object(brand.get("design"), "design")
    _reject_unknown(design, "design", DESIGN_KEYS)
    colors = _parse_colors(design)
    index = _color_index(colors)

    feedback = _parse_feedback(design.get("feedback", "auto"))
    charts = _parse_charts(design.get("charts", "auto"))

    (
        display_stack,
        body_stack,
        display_weight,
        body_weight,
        tracking,
        case,
        scale,
    ) = _parse_type(design)

    radius, unit, shadows = _parse_shape(design)
    modes, default_mode, gradient = _parse_theme(design, index)
    icons = _parse_icons(design)
    imagery = _parse_imagery(design)
    composition = _parse_composition(design)
    logo = _parse_logo(design)

    aceite = brand.get("aceite")
    if not isinstance(aceite, bool):
        raise BrandError("DESIGN.md: aceite must be true or false (manual approval flag)")

    return _Model(
        name=name,
        language=language,
        purpose=purpose,
        persona=persona,
        territory=territory,
        archetype=archetype,
        attributes=tuple(attributes),
        voice=voice,
        colors=colors,
        lookup=index,
        feedback=feedback,
        charts=charts,
        display_stack=display_stack,
        body_stack=body_stack,
        display_weight=display_weight,
        body_weight=body_weight,
        tracking=tracking,
        case=case,
        scale=scale,
        radius=radius,
        unit=unit,
        shadows=shadows,
        modes=modes,
        default_mode=default_mode,
        gradient=gradient,
        icons=icons,
        imagery=imagery,
        composition=composition,
        logo=logo,
    )


# ---------------------------------------------------------------------------
# Semantic tokens
# ---------------------------------------------------------------------------


def _stack_family(stack: str) -> str:
    """Extract the first, quoted family from a generated CSS stack."""
    return stack.split('"', 2)[1]


def _stack_fallback(stack: str, default: str) -> str:
    """Extract the fallback tail from ``"Family", fallback``."""
    if '", ' not in stack:
        return default
    return stack.split('", ', 1)[1]


def normalize_brand(brand: dict[str, Any]) -> dict[str, Any]:
    """Return a validated brand object with every optional block filled in.

    ``render_theme``/``render_page`` must never raw-access an optional block:
    the parser defaults ``feedback``, ``charts``, ``type``, ``shape``, ``theme``,
    ``icons``, ``imagery``, ``composition`` and ``logo``, so the generator
    consumes this defaults-filled object instead.

    ``content``/``demo`` are copied through as well: demo is the default and a
    demo block missing rows is filled by :func:`demo.merge_demo` (which also
    re-derives contact/legal/case for an overridden company and author for an
    overridden company or person); real mode always carries an empty ``demo``
    dict. An invalid non-empty ``content`` value
    raises :class:`design_md.DesignError`.
    """

    model = _build_model(brand)
    design = brand.get("design") or {}

    # Demo content rides through the normalized brand: rendering in Task 2 reads
    # ``content``/``demo`` from here. Real mode carries an empty demo block.
    content = design_md.content_value(brand.get("content"))
    raw_demo = brand.get("demo")
    if content == "demo":
        demo = merge_demo(brand, raw_demo if isinstance(raw_demo, dict) else {})
    else:
        demo = {}

    def type_block(stack: str, weight: int, tracking: str, case: str) -> dict[str, Any]:
        return {
            "family": _stack_family(stack),
            "fallback": _stack_fallback(stack, "sans-serif"),
            "weight": weight,
            "tracking": tracking,
            "case": case,
        }

    return {
        "version": 2,
        "name": model.name,
        "language": model.language,
        "purpose": model.purpose,
        "persona": model.persona,
        "territory": model.territory,
        "archetype": model.archetype,
        "attributes": list(model.attributes),
        "voice": copy.deepcopy(model.voice),
        "design": {
            "colors": copy.deepcopy(design.get("colors") or {}),
            "feedback": copy.deepcopy(model.feedback),
            "charts": "auto" if model.charts == "auto" else list(model.charts),
            "type": {
                "display": type_block(
                    model.display_stack,
                    model.display_weight,
                    model.tracking[0],
                    model.case[0],
                ),
                "body": type_block(
                    model.body_stack,
                    model.body_weight,
                    model.tracking[1],
                    model.case[1],
                ),
                "scale": {"base": model.scale[0], "ratio": model.scale[1]},
            },
            "shape": {
                "radius": {key: int(value) for key, value in model.radius.items()},
                "unit": model.unit,
                "shadows": model.shadows,
            },
            "theme": {
                "modes": list(model.modes),
                "default": model.default_mode,
                "gradient": copy.deepcopy(model.gradient),
            },
            "icons": dict(model.icons),
            "imagery": dict(model.imagery),
            "composition": dict(model.composition),
            "logo": dict(model.logo),
        },
        "aceite": brand.get("aceite"),
        "content": content,
        "demo": demo,
    }


def _role_hex(model: _Model, role: str) -> str:
    """Return the approved hex for a colour role (accent falls back to primary)."""

    for color in model.colors:
        if color.role == role:
            return color.hex
    if role == "accent":
        return _role_hex(model, "primary")
    raise RuntimeError(f"brand model has no {role!r} colour role")


def _type_steps(model: _Model) -> tuple[tuple[str, int, float], ...]:
    base, ratio = model.scale
    steps: list[tuple[str, int, float]] = []
    for name, exponent in TYPE_STEPS:
        size = int(round(base * (ratio**exponent)))
        if exponent <= 0:
            leading = 1.6
        else:
            leading = max(1.05, 1.6 - 0.07 * exponent)
        steps.append((name, size, round(leading, 2)))
    return tuple(steps)


def _layout_tokens(model: _Model, recipe: str | None = None) -> dict[str, str]:
    """Layout/control/icon/tile/stack geometry, keyed without the ``--b-`` prefix.

    Container, section rhythm and chrome height follow ``recipe`` when the caller
    renders a page (the format's recipe), and otherwise the brand-wide
    ``composition.recipe`` (default ``launch``); the remaining scales are fixed.
    """

    recipe = recipe or model.composition.get("recipe", DEFAULT_RECIPE)
    base = LAYOUT_RECIPES.get(recipe, LAYOUT_RECIPES[DEFAULT_RECIPE])
    tokens: dict[str, str] = {
        "container": base["container"],
        "container-wide": base["container-wide"],
        "gutter": "24px",
        "section-y": base["section-y"],
        "chrome-h": base["chrome-h"],
        "control-sm": "32px",
        "control-md": "40px",
        "control-lg": "48px",
        "logo-header": "32px",
        "logo-mark": "28px",
        "icon-16": "16px",
        "icon-20": "20px",
        "icon-24": "24px",
        "icon-32": "32px",
        "tile-32": "32px",
        "tile-36": "36px",
        "tile-40": "40px",
        "tile-48": "48px",
        "stack-tight": "0px",
        "stack-compact": "8px",
        "stack-block": "16px",
        "stack-section": "24px",
        "measure": model.composition.get("measure", "65ch"),
    }
    return tokens


def _gradient_css(gradient: dict[str, Any]) -> str:
    stops = [f"{gradient['from']} 0%"]
    if gradient.get("via"):
        stops.append(f"{gradient['via']} 50%")
    stops.append(f"{gradient['to']} 100%")
    return f"linear-gradient({gradient['angle']:g}deg, {', '.join(stops)})"


def _mode_surfaces(model: _Model, mode: str) -> tuple[str, str, str]:
    """Return ``(canvas, surface, fg_seed)`` for a mode.

    The approved canvas/surface are role colours, not per-mode values: a light
    brand that enables dark (and vice versa) would otherwise get an identical
    dark block. When the approved surface sits on the wrong side of the mode,
    derive the opposite paper from ``ink``/``primary`` instead.
    """

    canvas_approved = _role_hex(model, "canvas")
    surface_approved = _role_hex(model, "surface")
    ink = _role_hex(model, "ink")
    primary = _role_hex(model, "primary")

    if mode == "light":
        canvas = (
            canvas_approved
            if relative_luminance(canvas_approved) >= 0.5
            else mix("#FFFFFF", ink, 0.04)
        )
        surface = (
            surface_approved
            if relative_luminance(surface_approved) >= 0.5
            else mix(canvas, "#FFFFFF", 0.5)
        )
        fg_seed = ink if relative_luminance(ink) < 0.5 else mix("#141110", ink, 0.08)
    else:
        canvas = (
            canvas_approved
            if relative_luminance(canvas_approved) < 0.2
            else mix(ink, primary, 0.06)
        )
        surface = (
            surface_approved
            if relative_luminance(surface_approved) < 0.2
            else mix(canvas, "#FFFFFF", 0.05)
        )
        fg_seed = (
            ink
            if relative_luminance(ink) >= 0.5
            else mix("#FFFFFF", canvas_approved, 0.06)
        )

    return canvas, surface, fg_seed


def _chart_tokens(model: _Model, mode: str, surface: str) -> dict[str, str]:
    """Eight chart colours that clear 3:1 against ``surface``, unique and stable."""

    primary = _role_hex(model, "primary")
    anchors = model.charts if isinstance(model.charts, tuple) else CHART_ANCHORS

    shift_target = "#000000" if mode == "light" else "#FFFFFF"
    bases: list[str] = []
    variants: list[list[str]] = []
    for anchor in anchors:
        base = (
            mix(anchor, primary, 0.10)
            if mode == "light"
            else mix(anchor, "#FFFFFF", 0.15)
        )
        bases.append(_ensure_contrast_all(base, (surface,), 3.0))
        variants.append(
            [
                _ensure_contrast_all(mix(base, shift_target, step * 0.06), (surface,), 3.0)
                for step in range(1, 9)
            ]
        )

    # One base hue per anchor first, so eight brands of colour survive; shifted
    # variants only fill the gaps left by contrast collisions.
    candidates = bases + [candidate for group in variants for candidate in group]

    unique: list[str] = []
    for candidate in candidates:
        if candidate not in unique:
            unique.append(candidate)
        if len(unique) == 8:
            break

    # Deterministic grayscale fallback for pathological palettes.
    for step in range(0, 21):
        if len(unique) == 8:
            break
        grey = mix("#808080", "#000000" if mode == "light" else "#FFFFFF", step / 20)
        candidate = _ensure_contrast_all(grey, (surface,), 3.0)
        if candidate not in unique:
            unique.append(candidate)

    if len(unique) != 8:
        raise RuntimeError("could not derive eight unique chart colours")

    return {f"chart-{index}": value for index, value in enumerate(unique, start=1)}


def _semantic_tokens(model: _Model, mode: str) -> dict[str, str]:
    """Full semantic colour set for one mode.

    Surfaces keep the approved canvas/surface hex; text, action, accent,
    feedback and chart tokens may shift to meet WCAG contrast.
    """

    if mode not in THEME_MODES:
        raise ValueError(f"unknown theme mode: {mode}")

    ink = _role_hex(model, "ink")
    primary_source = _role_hex(model, "primary")
    accent_source = _role_hex(model, "accent")
    canvas, surface, fg_seed = _mode_surfaces(model, mode)

    light = mode == "light"
    surface_muted = mix(surface, canvas, 0.55)
    if light:
        surface_raised = surface
        band_seed = ink if relative_luminance(ink) < 0.18 else "#141110"
        band = mix(band_seed, primary_source, 0.38)
        highlight = mix(surface, accent_source, 0.22)
        primary_soft = mix(canvas, primary_source, 0.14)
        accent_soft = mix(canvas, accent_source, 0.14)
        feedback_soft = 0.14
    else:
        surface_raised = mix(surface, "#FFFFFF", 0.04)
        band_seed = ink if relative_luminance(ink) < 0.18 else "#0B0A09"
        band = mix(band_seed, primary_source, 0.30)
        highlight = mix(canvas, accent_source, 0.38)
        primary_soft = mix(canvas, primary_source, 0.24)
        accent_soft = mix(canvas, accent_source, 0.24)
        feedback_soft = 0.24

    fg = _ensure_contrast_all(fg_seed, (canvas, surface), 7.0)
    on_highlight = ensure_contrast(fg_seed if light else "#FFFFFF", highlight, 4.5)

    primary = ensure_contrast(primary_source, canvas, 3.0)
    on_primary = _on_color(primary)
    primary_hover = mix(primary, "#000000" if light else "#FFFFFF", 0.12)
    # The hover fill must keep the same on-primary readable (no contrast dip).
    primary_hover = ensure_background_contrast(on_primary, primary_hover, 4.5)
    on_primary_soft = ensure_contrast(primary_source, primary_soft, 4.5)

    accent = _ensure_contrast_all(accent_source, (surface, canvas), 4.5)
    on_accent = _on_color(accent)
    link = _ensure_contrast_all(primary_source, (surface, canvas), 4.5)
    focus = _ensure_contrast_all(accent_source, (surface, canvas), 3.0)

    on_band = _on_color(band)
    on_band_muted = ensure_contrast(mix(on_band, band, 0.25), band, 4.5)
    band_accent = _first_with_contrast((accent, highlight, "#FFFFFF"), band, 4.5)

    tokens: dict[str, str] = {
        "canvas": canvas,
        "surface": surface,
        "surface-muted": surface_muted,
        "surface-raised": surface_raised,
        "band": band,
        "on-band": on_band,
        "on-band-muted": on_band_muted,
        "band-accent": band_accent,
        "fg": fg,
        "fg-muted": _ensure_contrast_all(mix(fg, canvas, 0.30), (canvas, surface), 4.5),
        "fg-subtle": _ensure_contrast_all(mix(fg, canvas, 0.42), (canvas, surface), 4.5),
        "fg-disabled": mix(fg, canvas, 0.62),
        "line": mix(canvas, fg, 0.12),
        "line-strong": mix(canvas, fg, 0.24),
        "line-input": _ensure_contrast_all(
            mix(canvas, fg, 0.45), (surface, canvas), 3.0
        ),
        "primary": primary,
        "primary-hover": primary_hover,
        "on-primary": on_primary,
        "primary-soft": primary_soft,
        "on-primary-soft": on_primary_soft,
        "accent": accent,
        "accent-soft": accent_soft,
        "on-accent": on_accent,
        "link": link,
        "focus": focus,
        "highlight": highlight,
        "on-highlight": on_highlight,
    }

    overrides = model.feedback if isinstance(model.feedback, dict) else {}
    for role in FEEDBACK_ROLES:
        anchor = overrides.get(role, FEEDBACK_ANCHORS[role])
        soft = mix(canvas, anchor, feedback_soft)
        solid = _ensure_contrast_all(anchor, (canvas, surface), 3.0)
        text = _ensure_contrast_all(anchor, (canvas, surface), 4.5)
        tokens[role] = text
        tokens[f"{role}-soft"] = soft
        tokens[f"{role}-solid"] = solid
        tokens[f"on-{role}"] = _on_color(solid)
        tokens[f"on-{role}-soft"] = ensure_contrast(text, soft, 4.5)

    tokens.update(_chart_tokens(model, mode, surface))

    if set(tokens) != set(SEMANTIC_COLOR_KEYS):
        raise RuntimeError("semantic token set drifted from SEMANTIC_COLOR_KEYS")
    return tokens


# ---------------------------------------------------------------------------
# CSS rendering
# ---------------------------------------------------------------------------


def _comment(text: Any) -> str:
    return " ".join(str(text).split()).replace("*/", "* /")


def _css_px(value: float) -> str:
    return f"{value:g}px"


def _declarations(tokens: dict[str, str]) -> list[str]:
    lines: list[str] = []
    for key in SEMANTIC_COLOR_KEYS:
        if key == "line":
            lines.append(
                "  /* line and line-strong are decorative separators. "
                "Use --b-line-input (>=3:1) for control boundaries (WCAG 1.4.11). */"
            )
        if key == "primary":
            lines.append(
                "  /* primary is UI and large text only (>=3:1 vs canvas). "
                "For body text use --b-link or --b-fg. */"
            )
        lines.append(f"  --b-{key}: {tokens[key]};")
    return lines


def _common_declarations(model: _Model, recipe: str | None = None) -> list[str]:
    lines: list[str] = ["  /* Brand palette — approved hex, theme invariant */"]
    lines.extend(
        f"  --b-color-{color.slug}: {color.hex}; "
        f"/* {_comment(color.name)} · {color.role} */"
        for color in model.colors
    )

    lines.extend(
        (
            "",
            "  /* Type — display for headlines, body for reading. */",
            f"  --b-display: {model.display_stack};",
            f"  --b-body: {model.body_stack};",
            f"  --b-weight-display: {model.display_weight};",
            f"  --b-weight-body: {model.body_weight};",
            f"  --b-tracking-display: {model.tracking[0]};",
            f"  --b-tracking-body: {model.tracking[1]};",
            f"  --b-case-display: {model.case[0]};",
            f"  --b-case-body: {model.case[1]};",
            "",
            "  /* Type scale — size = base * ratio^n; leading = 1.6 - 0.07n (floor 1.05). */",
        )
    )
    for name, size, leading in _type_steps(model):
        lines.append(f"  --b-text-{name}: {size}px;")
        lines.append(f"  --b-leading-{name}: {leading:g};")

    lines.extend(
        (
            "",
            f"  /* Spacing — multiples of the {model.unit}px unit */",
            f"  --b-unit: {model.unit}px;",
        )
    )
    for step in range(0, 17):
        lines.append(f"  --b-space-{step}: {step * model.unit}px;")

    lines.extend(("", "  /* Radius */"))
    for key in RADIUS_KEYS:
        lines.append(f"  --b-radius-{key}: {_css_px(model.radius[key])};")

    lines.extend(("", "  /* Elevation */"))
    for index, value in enumerate(SHADOW_SCALES[model.shadows], start=1):
        lines.append(f"  --b-shadow-{index}: {value};")

    if model.gradient is not None:
        lines.extend(
            ("", "  /* Brand gradient */", f"  --b-gradient: {_gradient_css(model.gradient)};")
        )

    active_recipe = recipe or model.composition.get("recipe", DEFAULT_RECIPE)
    lines.extend(
        ("", f"  /* Layout — container, rhythm and control geometry (recipe: {active_recipe}) */")
    )
    for name, value in _layout_tokens(model, active_recipe).items():
        lines.append(f"  --b-{name}: {value};")
    return lines


def _static_component_css() -> str:
    """The component CSS every generated page carries, read from ``base.html``.

    The sheet needs the same primitive/layout CSS as a page; keeping one source
    (the ``<style>`` blocks of ``base.html`` that hold no ``{{...}}``
    placeholder) means the sheet can never drift from the pages.
    """

    markup = BASE_FILE.read_text(encoding="utf-8")
    blocks = [
        match.group(1).strip()
        for match in re.finditer(r"<style\b[^>]*>(.*?)</style>", markup, re.S | re.I)
        if "{{" not in match.group(1)
    ]
    if not blocks:
        raise BrandError(f"base.html has no static component CSS: {BASE_FILE}")
    return "\n".join(blocks)


def _theme_css(model: _Model, recipe: str | None = None) -> str:
    header = "\n".join(
        (
            "/* Brand Engine · theme.css — generated by scripts/build_theme.py from DESIGN.md.",
            "   Do not edit by hand; change DESIGN.md and regenerate.",
            f"   Brand: {_comment(model.name)}",
            f"   Purpose: {_comment(model.purpose)}",
            "   --b-color-* keeps the approved hex; semantic tokens may shift for contrast.",
            f"   Modes: {', '.join(model.modes)} (default: {model.default_mode}). "
            f"Gradient: {'yes' if model.gradient else 'none'}. */",
        )
    )

    tokens = {mode: _semantic_tokens(model, mode) for mode in THEME_MODES}
    root_mode = "light" if "light" in model.modes else "dark"

    lines: list[str] = [":root {", f"  color-scheme: {root_mode};", ""]
    lines.extend(_common_declarations(model, recipe))
    lines.extend(("", f"  /* Semantic tokens — {root_mode} */"))
    lines.extend(_declarations(tokens[root_mode]))
    lines.append("}")

    if "light" in model.modes and "dark" in model.modes:
        lines.extend(
            (
                "",
                '[data-theme="dark"] {',
                "  color-scheme: dark;",
                "",
                "  /* Semantic tokens — dark */",
            )
        )
        lines.extend(_declarations(tokens["dark"]))
        lines.append("}")

    tokens_block = "\n".join(lines)
    template = TEMPLATE_FILE.read_text(encoding="utf-8")
    if "{{BRAND_HEADER}}" not in template or "{{BRAND_TOKENS}}" not in template:
        raise BrandError(f"theme template is missing placeholders: {TEMPLATE_FILE}")
    return template.replace("{{BRAND_HEADER}}", header).replace(
        "{{BRAND_TOKENS}}", tokens_block
    )


def _tailwind_css(model: _Model) -> str:
    lines: list[str] = [
        "/* Brand Engine · tailwind-theme.css — generated by scripts/build_theme.py.",
        '   Load inside <style type="text/tailwindcss">. Colors point at --b-* tokens,',
        "   so bg-surface and text-fg-muted switch with the theme automatically.",
        "   Semantic utilities only: bg-surface, text-fg-muted, border-line, bg-primary,",
        "   text-on-primary, text-accent, bg-highlight, and the brand gradient utility.",
        "   primary is UI and large text only (>=3:1 vs canvas); use text-link or text-fg for body text.",
        "   line and line-strong are decorative separators; use line-input for control boundaries.",
        "   Never use palette utilities such as bg-blue-600 or a bare hex in content. */",
        "",
        "@custom-variant dark (&:where([data-theme=dark], [data-theme=dark] *));",
        "",
        "@theme inline {",
        "  --font-sans: var(--b-body);",
        "  --font-display: var(--b-display);",
        "",
        "  /* Semantic colors */",
    ]
    lines.extend(f"  --color-{key}: var(--b-{key});" for key in SEMANTIC_COLOR_KEYS)
    lines.extend(
        (
            "}",
            "",
            "@theme {",
            f"  --spacing: {model.unit}px;",
            "",
            "  /* Type scale — size and coupled line-height */",
        )
    )
    for name, size, leading in _type_steps(model):
        lines.append(f"  --text-{name}: {size}px;")
        lines.append(f"  --text-{name}--line-height: {leading:g};")

    lines.extend(("", "  /* Radius */"))
    for key in RADIUS_KEYS:
        lines.append(f"  --radius-{key}: {_css_px(model.radius[key])};")

    lines.extend(("", "  /* Elevation */"))
    for index, value in enumerate(SHADOW_SCALES[model.shadows], start=1):
        lines.append(f"  --shadow-{index}: {value};")

    lines.append("}")

    if model.gradient is not None:
        lines.extend(
            (
                "",
                "/* Brand gradient utility (emitted only when DESIGN.md defines a gradient). */",
                "@utility bg-grad-brand { background-image: var(--b-gradient); }",
            )
        )
    return "\n".join(lines) + "\n"


def _compiled_front_matter(model: _Model, brand: dict[str, Any]) -> dict[str, Any]:
    """Assemble the **complete** YAML front matter for ``DESIGN.md``.

    Keeps the brand inputs (palette, typography, rounded, spacing) and adds the
    derived semantic colors, the override block for the non-default mode, the
    spacing scale and a components map. ``apply_compiled`` replaces the whole
    front matter, so a partial dict would drop the brand inputs.

    The top level is the **default mode** (the spec's rule), the other enabled
    mode is the override group under ``colors.dark`` or ``colors.light``. A
    dark-first brand therefore gets light text at the top instead of a dark
    canvas paired with a light-mode ``fg``.
    """

    fm = design_md._design_front_matter(brand)

    # ``_design_front_matter`` already emits the brand palette in the linter's
    # shape (hex strings; ``support`` as a scalar or a name->hex map). Keep it
    # and merge the default-mode semantic tokens only where a role is absent;
    # the approved roles keep their values. The non-default mode is a map of
    # strings, never a nested colour object.
    colors = fm.get("colors")
    if not isinstance(colors, dict):
        colors = {}
        fm["colors"] = colors
    default = _semantic_tokens(model, model.default_mode)
    for key in SEMANTIC_COLOR_KEYS:
        if key not in colors:
            colors[key] = default[key]
    other_mode = "dark" if model.default_mode == "light" else "light"
    if other_mode in model.modes:
        overrides = _semantic_tokens(model, other_mode)
        colors[other_mode] = {key: overrides[key] for key in SEMANTIC_COLOR_KEYS}

    # No ``recipe`` key here on purpose. Writing the resolved brand-wide recipe
    # into the front matter re-pins the default: ``recipes.recipe_for`` would
    # then read it back as an explicit ``composition.recipe`` and every format
    # would lose its own starter (report/manual = document, app = app, deck =
    # poster). The brand-wide override belongs in the metadata table
    # (``| Receita | ... |``), which ``apply_compiled`` leaves untouched, so it
    # still survives the build and keeps precedence in ``recipe_for``.

    # The body's radius scale, not the profile name: components reference
    # ``{rounded.sm}``/``{rounded.md}``/``{rounded.full}`` and must resolve to
    # the same values the CSS `RADIUS_PROFILES` projects.
    fm["rounded"] = {key: _css_px(model.radius[key]) for key in RADIUS_KEYS}

    layout = _layout_tokens(model)
    # The fixed control/icon/tile/stack scales are spacing tokens: keep them in
    # the supported ``spacing`` map (with the authored unit) instead of the five
    # engine side-maps the linter reported as ``token-like-ignored``. The
    # per-recipe geometry stays in ``theme.css`` only (it differs per format).
    spacing = fm.get("spacing") if isinstance(fm.get("spacing"), dict) else {}
    spacing = dict(spacing)
    spacing.setdefault("base", model.unit)
    for key in (
        "control-sm",
        "control-md",
        "control-lg",
        "icon-16",
        "icon-20",
        "icon-24",
        "icon-32",
        "tile-32",
        "tile-36",
        "tile-40",
        "tile-48",
        "stack-tight",
        "stack-compact",
        "stack-block",
        "stack-section",
    ):
        spacing[key] = layout[key]
    fm["spacing"] = spacing

    # Components use only the linter's sub-token vocabulary
    # (backgroundColor, textColor, typography, rounded, padding, size, height,
    # width) and reference tokens that exist in this compiled map. Geometry
    # comes from the spacing scale above.
    def color_ref(key: str) -> str | None:
        return f"{{colors.{key}}}" if key in colors else None

    components: dict[str, dict[str, str]] = {}

    def add(name: str, **tokens: str | None) -> None:
        entry = {key: value for key, value in tokens.items() if value is not None}
        if entry:
            components[name] = entry

    add(
        "button",
        height=layout["control-md"],
        rounded="{rounded.sm}",
        backgroundColor=color_ref("primary"),
        textColor=color_ref("on-primary"),
    )
    add("input", height=layout["control-lg"], rounded="{rounded.sm}")
    add("chip", height=layout["control-sm"], rounded="{rounded.full}")
    add("icon", size=layout["icon-20"])
    add("tile", size=layout["tile-40"])
    # ``ink`` is the brand's text role and is mode-agnostic: the approved
    # ``surface`` can be dark (a dark-first brand) while the derived light
    # ``fg`` is not. Pairing the two brand roles clears WCAG AA for every
    # sampled brand; the derived ``fg``/``surface`` pairing does not (rebs
    # read 1.20:1 and the linter must stay clean).
    add(
        "card",
        rounded="{rounded.md}",
        backgroundColor=color_ref("surface"),
        textColor=color_ref("ink"),
    )
    fm["components"] = components
    return fm


def render_theme(brand: dict[str, Any], recipe: str | None = None) -> ThemeBuild:
    """Render both stylesheets and the compiled front matter from a brand object.

    ``recipe`` is the format recipe an individual page renders with; when it is
    omitted the brand-wide ``composition.recipe`` governs, which is what the
    ``build_theme`` CLI and the compiled ``DESIGN.md`` keep.
    """

    model = _build_model(brand)
    return ThemeBuild(
        theme_css=_theme_css(model, recipe),
        tailwind_theme_css=_tailwind_css(model),
        compiled=_compiled_front_matter(model, brand),
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def load_brand(brand_path: str | Path) -> dict[str, Any]:
    """Read, validate and normalize ``DESIGN.md`` (optional blocks filled in).

    The returned object is what the theme builder, the page generator and the
    checker consume: no consumer has to raw-access an optional block.
    """

    try:
        data = design_md.load_brand(brand_path)
    except design_md.DesignError as exc:
        raise BrandError(str(exc)) from exc
    return normalize_brand(data)


def resolve_brand_path(
    brand_flag: str | Path | None = None, cwd: str | Path | None = None
) -> Path | None:
    """Resolve the brand source: flag > ./brand/DESIGN.md > None.

    ``None`` means the caller must ask the user for a path or run discovery. A
    legacy ``brand.json`` is never parsed: its presence raises ``BrandError``
    pointing to the one-way migrator.
    """

    base = Path(cwd) if cwd is not None else Path.cwd()
    if brand_flag:
        candidate = Path(brand_flag).expanduser()
        if not candidate.is_absolute():
            candidate = base / candidate
        if not candidate.is_file():
            raise BrandError(f"{candidate}: DESIGN.md not found (--brand path)")
        return candidate

    candidate = base / "brand" / "DESIGN.md"
    if candidate.is_file():
        return candidate

    legacy = design_md.legacy_brand_path(base)
    if legacy is not None:
        raise BrandError(
            f"{legacy}: legacy brand.json is not supported; run "
            "scripts/migrate_brand_json.py to create brand/DESIGN.md"
        )
    return None


def missing_brand_behavior() -> str:
    """The contract for a missing brand: ask for a path or run discovery."""

    return "ask-for-path-or-discovery"


# One stable example glyph per supported family: the sheet proves the icon
# scale without inventing semantic names.
COMPONENT_ICON_SAMPLES: dict[str, str] = {
    "fluent": "fluent:checkmark-circle-24-regular",
    "lucide": "lucide:check-circle",
    "phosphor": "ph:check-circle",
    "tabler": "tabler:circle-check",
}


def _component_brand_fields(brand: dict[str, Any]) -> dict[str, str]:
    design = brand.get("design") or {}
    icons = design.get("icons") or {}
    family = str(icons.get("family") or "fluent")
    return {
        "BRAND_NAME": str(brand.get("name") or "Brand"),
        "LANGUAGE": str(brand.get("language") or DEFAULT_LANGUAGE),
        "ICON_SAMPLE": COMPONENT_ICON_SAMPLES.get(
            family, COMPONENT_ICON_SAMPLES["fluent"]
        ),
    }


def write_component_sheet(
    out_dir: str | Path,
    brand: dict[str, Any],
    theme_css: str,
    tailwind_css: str,
    force: bool = False,
) -> Path:
    """Write ``<out_dir>/components/controls.html`` from the sheet template.

    The sheet is standalone: ``theme_css``, ``tailwind_css`` and the component
    CSS from ``base.html`` are inlined, so it never links a local theme file.
    It is part of the same ``--force`` contract as the two stylesheets.
    """

    out = Path(out_dir)
    target = out / COMPONENTS_DIR / COMPONENT_SHEET_FILE
    if target.exists() and not force:
        raise FileExistsError(f"refusing to overwrite {target} without --force")

    markup = COMPONENT_SHEET_TEMPLATE.read_text(encoding="utf-8")
    mapping = {
        **_component_brand_fields(brand),
        "THEME_CSS": theme_css.strip(),
        "TAILWIND_THEME": tailwind_css.strip(),
        "COMPONENT_CSS": _static_component_css(),
    }
    for key, value in mapping.items():
        markup = markup.replace("{{" + key + "}}", value)
    leftover = re.findall(r"\{\{[A-Z0-9_]+\}\}", markup)
    if leftover:
        raise BrandError(
            f"component sheet has unreplaced placeholders: {sorted(set(leftover))}"
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markup, encoding="utf-8")
    return target


def write_brand_readme(
    out_dir: str | Path, brand: dict[str, Any], force: bool = False
) -> Path:
    """Write ``<out_dir>/README.md``: the portable, AI-friendly package guide."""

    out = Path(out_dir)
    target = out / README_FILE
    if target.exists() and not force:
        raise FileExistsError(f"refusing to overwrite {target} without --force")

    markup = README_TEMPLATE.read_text(encoding="utf-8")
    mapping = {
        "BRAND_NAME": str(brand.get("name") or "Brand"),
        "LANGUAGE": str(brand.get("language") or DEFAULT_LANGUAGE),
    }
    for key, value in mapping.items():
        markup = markup.replace("{{" + key + "}}", value)
    leftover = re.findall(r"\{\{[A-Z0-9_]+\}\}", markup)
    if leftover:
        raise BrandError(
            f"brand README has unreplaced placeholders: {sorted(set(leftover))}"
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markup, encoding="utf-8")
    return target


def build_theme(
    brand_path: str | Path, out_dir: str | Path | None = None, force: bool = False
) -> ThemeBuild:
    """Build the brand artifacts and compile the input DESIGN.md.

    Writes ``theme.css``, ``tailwind-theme.css``, ``components/controls.html``
    and ``README.md`` into ``out_dir`` (default: the ``DESIGN.md`` parent, so
    the brand system never lands in the root by accident), refusing
    to overwrite any of them without ``force``. Then replaces only the generated
    YAML front matter of the input ``DESIGN.md`` via ``apply_compiled`` +
    ``write_design``; the prose and metadata table survive.
    """

    path = Path(brand_path)
    try:
        doc = design_md.load_design(path)
    except design_md.DesignError as exc:
        raise BrandError(str(exc)) from exc

    result = render_theme(doc.brand)

    out = Path(out_dir) if out_dir is not None else path.parent
    if out.exists() and not out.is_dir():
        raise BrandError(f"{out}: --out must be a directory")
    out.mkdir(parents=True, exist_ok=True)

    targets = (
        out / THEME_FILE,
        out / TAILWIND_FILE,
        out / COMPONENTS_DIR / COMPONENT_SHEET_FILE,
        out / README_FILE,
    )
    if not force:
        existing = [str(target) for target in targets if target.exists()]
        if existing:
            raise FileExistsError(
                f"refusing to overwrite {', '.join(existing)} without --force"
            )

    # DESIGN.md is the canonical state: compile it before the CSS projections
    # (and atomically inside ``write_design``), so the document never lags the
    # stylesheets it describes.
    try:
        updated = design_md.apply_compiled(doc, result.compiled)
        design_md.write_design(path, updated, force=True)
    except design_md.DesignError as exc:
        raise BrandError(str(exc)) from exc

    targets[0].write_text(result.theme_css, encoding="utf-8")
    targets[1].write_text(result.tailwind_theme_css, encoding="utf-8")
    write_component_sheet(
        out,
        doc.brand,
        result.theme_css,
        result.tailwind_theme_css,
        force=True,
    )
    write_brand_readme(out, doc.brand, force=True)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build theme.css and tailwind-theme.css from DESIGN.md and compile it."
    )
    parser.add_argument("--brand", help="path to DESIGN.md (flag wins over discovery)")
    parser.add_argument(
        "--brand-dir",
        help="directory containing DESIGN.md (alias for --brand <dir>/DESIGN.md)",
    )
    parser.add_argument(
        "--out", default=None, help="output directory (default: the DESIGN.md parent)"
    )
    parser.add_argument("--force", action="store_true", help="replace existing output files")
    args = parser.parse_args(argv)

    try:
        flag = args.brand
        if not flag and args.brand_dir:
            flag = Path(args.brand_dir) / "DESIGN.md"
        brand_path = resolve_brand_path(flag)
        if brand_path is None:
            print(
                "No DESIGN.md found. Pass --brand <path>, create ./brand/DESIGN.md, "
                "or run discovery first (see SKILL.md, Phase 0).",
                file=sys.stderr,
            )
            return 2
        build_theme(brand_path, args.out, force=args.force)
    except (BrandError, FileExistsError, OSError) as exc:
        print(f"build_theme: {exc}", file=sys.stderr)
        return 2

    try:
        doc = design_md.load_design(brand_path)
    except design_md.DesignError:
        doc = None
    if doc is not None and design_md.content_row_missing(doc):
        print(
            f"build_theme: {design_md.MISSING_CONTENT_WARNING}",
            file=sys.stderr,
        )

    out = Path(args.out) if args.out is not None else brand_path.parent
    sheet = out / COMPONENTS_DIR / COMPONENT_SHEET_FILE
    print(
        f"wrote {out / THEME_FILE}, {out / TAILWIND_FILE}, {sheet} and "
        f"{out / README_FILE}; compiled {brand_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

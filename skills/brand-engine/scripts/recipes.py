#!/usr/bin/env python3
"""Composition recipes: the grammar shared by every format.

A recipe is not a new skeleton. It is the composition layer on top of one:
which header chrome, which footer chrome, which theme toggle, which main
container and which density the page uses. ``direction`` still guides the
sections; the recipe decides the frame around them.

The tables below are binding (see ``references/tokens.md`` and the manual).
Consumers:

- ``new_page.render_page`` marks ``<body data-recipe="...">`` and gives
  ``<main>`` the ``container_class(recipe)`` class;
- the page chrome renders headers, footers and toggles from
  ``HEADER``/``FOOTER``/``TOGGLE``;
- the manual documents the same values.

Selection precedence (``recipe_for``): the per-format entry in
``design.composition.recipes`` wins, then the brand-wide
``design.composition.recipe``, then ``DEFAULT_RECIPE[fmt]``. Unknown recipe
names fail loudly instead of silently falling back.

Public API::

    RECIPES, DEFAULT_RECIPE
    HEADER, FOOTER, TOGGLE, CONTAINER, DENSITY
    recipe_for(fmt, design) -> str
    container_class(recipe) -> str
"""

from __future__ import annotations

from typing import Any

RECIPES: tuple[str, ...] = (
    "launch",
    "showcase",
    "catalog",
    "app",
    "document",
    "editorial",
    "poster",
)

# The starter each format gets when DESIGN.md does not choose one.
DEFAULT_RECIPE: dict[str, str] = {
    "onepage": "launch",
    "report": "document",
    "manual": "document",
    "brand-kit": "showcase",
    "app": "app",
    "deck": "poster",
    "social": "poster",
    "blank": "poster",
}

# Chrome and rhythm per recipe. Values come from the composition table and are
# consumed by the page chrome and the manual.
HEADER: dict[str, str] = {
    "launch": "bar",
    "showcase": "minimal",
    "catalog": "bar",
    "app": "shell",
    "document": "band",
    "editorial": "minimal",
    "poster": "none",
}

FOOTER: dict[str, str] = {
    "launch": "columns",
    "showcase": "columns",
    "catalog": "columns",
    "app": "utility",
    "document": "minimal",
    "editorial": "minimal",
    "poster": "none",
}

TOGGLE: dict[str, str] = {
    "launch": "icon",
    "showcase": "icon",
    "catalog": "icon",
    "app": "icon",
    "document": "label",
    "editorial": "label",
    "poster": "icon",
}

CONTAINER: dict[str, str] = {
    "launch": "contained",
    "showcase": "full",
    "catalog": "catalog",
    "app": "shell",
    "document": "reading",
    "editorial": "reading",
    "poster": "full",
}

DENSITY: dict[str, str] = {
    "launch": "regular",
    "showcase": "airy",
    "catalog": "compact",
    "app": "compact",
    "document": "regular",
    "editorial": "airy",
    "poster": "variable",
}

# Container value -> main container class. ``poster`` manages its own width and
# renders the full-width container; ``shell`` and ``catalog`` still bound
# ``<main>`` to ``--b-container`` (the recipe's own 1280/1360), not to the wide
# derivative.
_CONTAINER_CLASS: dict[str, str] = {
    "reading": "be-container--reading",
    "contained": "be-container--contained",
    "catalog": "be-container--catalog",
    "wide": "be-container--wide",
    "full": "be-container--full",
    "shell": "be-container--shell",
}


def _check_recipe(recipe: Any, source: str) -> str:
    if not isinstance(recipe, str) or recipe not in RECIPES:
        raise ValueError(
            f"unknown recipe {recipe!r} in {source} "
            f"(choose from {', '.join(RECIPES)})"
        )
    return recipe


def recipe_for(fmt: str, design: dict[str, Any]) -> str:
    """Return the recipe selected for ``fmt`` (per format > brand > default)."""

    if fmt not in DEFAULT_RECIPE:
        raise ValueError(
            f"unknown format {fmt!r} has no default recipe "
            f"(choose from {', '.join(DEFAULT_RECIPE)})"
        )

    composition = design.get("composition") or {}
    if not isinstance(composition, dict):
        raise ValueError("design.composition must be an object mapping to recipe data")

    per_format = composition.get("recipes") or {}
    if not isinstance(per_format, dict):
        raise ValueError(
            "design.composition.recipes must be an object mapping format to recipe"
        )

    if fmt in per_format:
        return _check_recipe(per_format[fmt], f"design.composition.recipes[{fmt!r}]")
    if composition.get("recipe"):
        return _check_recipe(composition["recipe"], "design.composition.recipe")
    return DEFAULT_RECIPE[fmt]


def container_class(recipe: str) -> str:
    """Return the ``<main>`` container class for ``recipe``."""

    recipe = _check_recipe(recipe, "container_class")
    container = CONTAINER[recipe]
    return _CONTAINER_CLASS[container]

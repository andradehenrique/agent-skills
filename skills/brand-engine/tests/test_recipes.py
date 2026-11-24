"""Tests for the composition recipes and the per-format starter selection.

The recipe is the composition grammar: it picks the chrome, the main container
and the density for a format, while the skeleton keeps its job. The table in
``scripts/recipes.py`` is binding and shared with the manual (Task 7).

Run with the stdlib runner (pytest is unavailable in this repo)::

    python3 skills/brand-engine/tests/test_recipes.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

sys.path.insert(0, str(SCRIPTS))

try:  # RED phase: recipes.py may not exist yet.
    import build_theme as bt
    import new_page as npg
    import recipes
except ImportError as exc:  # pragma: no cover - only on the first red run
    bt = None  # type: ignore[assignment]
    npg = None  # type: ignore[assignment]
    recipes = None  # type: ignore[assignment]
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

import design_md as dm  # noqa: E402


def recipe_mod():
    assert recipes is not None, f"recipes not importable ({IMPORT_ERROR})"
    return recipes


def generator():
    assert npg is not None, f"new_page not importable ({IMPORT_ERROR})"
    return npg


def builder():
    assert bt is not None, f"build_theme not importable ({IMPORT_ERROR})"
    return bt


def brand_data() -> dict:
    return dm.load_design(FIXTURES / "forno-e-brasa.design.md").brand


def start_tag(html: str, tag: str) -> str:
    match = re.search(rf"<{tag}\b[^>]*>", html)
    assert match, f"page has no <{tag}> start tag"
    return match.group(0)


# ---------------------------------------------------------------------------
# The recipe map
# ---------------------------------------------------------------------------

# Binding table (task 4 brief). Do not invent values: header, footer, toggle,
# container and density per recipe.
BINDING_TABLE = {
    "launch": ("bar", "columns", "icon", "contained", "regular"),
    "showcase": ("minimal", "columns", "icon", "full", "airy"),
    "catalog": ("bar", "columns", "icon", "catalog", "compact"),
    "app": ("shell", "utility", "icon", "shell", "compact"),
    "document": ("band", "minimal", "icon", "reading", "regular"),
    "editorial": ("minimal", "minimal", "icon", "reading", "airy"),
    "poster": ("none", "none", "icon", "full", "variable"),
}


def test_recipes_are_the_seven_names() -> None:
    mod = recipe_mod()
    assert mod.RECIPES == (
        "launch",
        "showcase",
        "catalog",
        "app",
        "document",
        "editorial",
        "poster",
    )


def test_default_recipe_per_format() -> None:
    mod = recipe_mod()
    assert mod.DEFAULT_RECIPE["onepage"] == "launch"
    assert mod.DEFAULT_RECIPE["report"] == "document"
    assert mod.DEFAULT_RECIPE["deck"] == "poster"


def test_default_recipe_map_is_complete() -> None:
    mod = recipe_mod()
    assert mod.DEFAULT_RECIPE == {
        "onepage": "launch",
        "report": "document",
        "manual": "document",
        "brand-kit": "document",
        "app": "app",
        "deck": "poster",
        "social": "poster",
        "blank": "poster",
    }
    assert set(mod.DEFAULT_RECIPE) == set(generator().FORMATS)


def test_every_recipe_is_in_every_table() -> None:
    mod = recipe_mod()
    for recipe in mod.RECIPES:
        for table in (mod.HEADER, mod.FOOTER, mod.TOGGLE, mod.CONTAINER, mod.DENSITY):
            assert recipe in table, (recipe, table)
        assert set(BINDING_TABLE[recipe]) == {
            mod.HEADER[recipe],
            mod.FOOTER[recipe],
            mod.TOGGLE[recipe],
            mod.CONTAINER[recipe],
            mod.DENSITY[recipe],
        }


def test_chrome_container_density_table_is_binding() -> None:
    mod = recipe_mod()
    for recipe, expected in BINDING_TABLE.items():
        actual = (
            mod.HEADER[recipe],
            mod.FOOTER[recipe],
            mod.TOGGLE[recipe],
            mod.CONTAINER[recipe],
            mod.DENSITY[recipe],
        )
        assert actual == expected, (recipe, actual, expected)


# ---------------------------------------------------------------------------
# Selection precedence
# ---------------------------------------------------------------------------


def test_default_when_design_has_no_recipe() -> None:
    mod = recipe_mod()
    assert mod.recipe_for("onepage", {}) == "launch"
    assert mod.recipe_for("report", {"composition": {}}) == "document"
    assert mod.recipe_for("deck", {"composition": {"recipes": {}}}) == "poster"


def test_design_recipe_overrides_default() -> None:
    design = {"composition": {"recipes": {"onepage": "catalog"}}}
    assert recipe_mod().recipe_for("onepage", design) == "catalog"


def test_brand_wide_recipe_overrides_default() -> None:
    design = {"composition": {"recipe": "editorial"}}
    assert recipe_mod().recipe_for("onepage", design) == "editorial"


def test_format_recipe_beats_brand_wide_recipe() -> None:
    design = {
        "composition": {
            "recipe": "editorial",
            "recipes": {"onepage": "catalog", "report": "document"},
        }
    }
    mod = recipe_mod()
    assert mod.recipe_for("onepage", design) == "catalog"
    assert mod.recipe_for("report", design) == "document"
    # Formats without an entry fall back to the brand-wide override.
    assert mod.recipe_for("deck", design) == "editorial"


def test_unknown_recipe_rejected() -> None:
    mod = recipe_mod()
    for design in (
        {"composition": {"recipe": "magazine"}},
        {"composition": {"recipes": {"onepage": "magazine"}}},
    ):
        try:
            mod.recipe_for("onepage", design)
        except ValueError as exc:
            assert "magazine" in str(exc), exc
        else:
            raise AssertionError(f"unknown recipe must fail: {design}")


def test_unknown_format_rejected() -> None:
    mod = recipe_mod()
    try:
        mod.recipe_for("magazine", {})
    except ValueError as exc:
        assert "magazine" in str(exc), exc
    else:
        raise AssertionError("unknown format must fail")


# ---------------------------------------------------------------------------
# Container class
# ---------------------------------------------------------------------------


def test_build_model_rejects_unknown_recipe() -> None:
    mod = builder()
    for key, value in (
        ("recipe", "magazine"),
        ("recipes", {"onepage": "magazine"}),
    ):
        data = brand_data()
        data["design"]["composition"][key] = value
        try:
            mod._build_model(data)
        except mod.BrandError as exc:
            assert "magazine" in str(exc), exc
        else:
            raise AssertionError(f"build_theme must reject unknown recipe {value!r}")


def test_container_class_mapping() -> None:
    mod = recipe_mod()
    assert mod.CONTAINER["launch"] == "contained"
    assert mod.container_class("launch") == "be-container--contained"
    assert mod.container_class("showcase") == "be-container--full"
    assert mod.container_class("catalog") == "be-container--catalog"
    assert mod.container_class("document") == "be-container--reading"
    assert mod.container_class("editorial") == "be-container--reading"
    # The brand-kit is a proof document, not a full-bleed showcase: its main
    # container matches the manual's reading width.
    assert mod.DEFAULT_RECIPE["brand-kit"] == "document"
    assert mod.container_class(mod.DEFAULT_RECIPE["brand-kit"]) == "be-container--reading"
    # The app shell is bounded by the brand container; the poster manages its
    # own frame and keeps the full-width class.
    assert mod.container_class("app") == "be-container--shell"
    assert mod.container_class("poster") == "be-container--full"
    # The social reference board is bounded; the deck and blank keep poster's
    # full-bleed frame.
    assert mod.container_class("poster", "social") == "be-container--board"
    assert mod.container_class("poster", "deck") == "be-container--full"


# ---------------------------------------------------------------------------
# Rendered pages
# ---------------------------------------------------------------------------


def test_render_page_marks_recipe() -> None:
    page = generator().render_page("onepage", brand_data(), "Título")
    assert 'data-recipe="launch"' in page


def test_every_format_marks_its_recipe() -> None:
    mod = recipe_mod()
    for fmt in generator().FORMATS:
        page = generator().render_page(fmt, brand_data(), "Título")
        expected = mod.DEFAULT_RECIPE[fmt]
        assert f'data-recipe="{expected}"' in start_tag(page, "body"), fmt
        assert f'data-format="{fmt}"' in start_tag(page, "body"), fmt
        assert mod.container_class(expected, fmt) in start_tag(page, "main"), fmt


def test_render_page_uses_the_design_recipe() -> None:
    design = brand_data()
    design["design"]["composition"]["recipes"] = {"onepage": "catalog"}
    page = generator().render_page("onepage", design, "Título")
    assert 'data-recipe="catalog"' in start_tag(page, "body")
    assert "be-container--catalog" in start_tag(page, "main")
    assert "be-container--contained" not in start_tag(page, "main")


def test_layout_tokens_follow_the_format_recipe() -> None:
    mod = generator()
    brand = brand_data()

    report = mod.render_page("report", brand, "Título")
    assert "--b-container: 896px;" in report, "report uses the document recipe"

    app = mod.render_page("app", brand, "Título")
    assert "--b-chrome-h: 64px;" in app, "app uses the app recipe"

    deck = mod.render_page("deck", brand, "Título")
    assert "--b-section-y: 48px;" in deck, "deck uses the poster recipe"

    onepage = mod.render_page("onepage", brand, "Título")
    assert "--b-container: 1120px;" in onepage, "onepage uses the launch recipe"


def test_document_reading_shell_matches_the_container() -> None:
    page = generator().render_page("report", brand_data(), "Título")
    assert "--b-container: 896px;" in page
    assert ".be-container--reading { max-width: var(--b-container); }" in page
    assert ".be-prose { max-width: var(--b-measure); }" in page
    assert "min(var(--b-measure), var(--b-container))" not in page, (
        "the reading shell must not shrink to the prose measure"
    )


if __name__ == "__main__":
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except Exception as exc:  # noqa: BLE001 - stdlib runner reports every failure
                failures += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    raise SystemExit(1 if failures else 0)

"""Tests for the page chrome: headers, footers, toggle and containers.

The recipe chooses the chrome: ``recipes.HEADER``/``FOOTER``/``TOGGLE`` pick
one partial each and the container class bounds ``<main>``. The chrome is
rendered from ``assets/partials`` so a page stays a single file.

Run with the stdlib runner (pytest is unavailable in this repo)::

    python3 skills/brand-engine/tests/test_chrome.py
"""

from __future__ import annotations

import html
import re
import sys
import tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PARTIALS = ROOT / "assets" / "partials"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

sys.path.insert(0, str(SCRIPTS))

try:  # RED phase: the chrome renderers may not exist yet.
    import new_page as npg
    import recipes
except ImportError as exc:  # pragma: no cover - only on the first red run
    npg = None  # type: ignore[assignment]
    recipes = None  # type: ignore[assignment]
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

import design_md as dm  # noqa: E402

HEADER_VARIANTS = ("minimal", "bar", "band", "editorial", "shell")
FOOTER_VARIANTS = ("minimal", "columns", "cta", "utility")


def generator():
    assert npg is not None, f"new_page not importable ({IMPORT_ERROR})"
    return npg


def brand_data() -> dict:
    return dm.load_design(FIXTURES / "forno-e-brasa.design.md").brand


def start_tag(html: str, tag: str) -> str:
    match = re.search(rf"<{tag}\b[^>]*>", html)
    assert match, f"page has no <{tag}> start tag"
    return match.group(0)


# ---------------------------------------------------------------------------
# The three tests from the task brief
# ---------------------------------------------------------------------------


def test_header_and_footer_vary_by_recipe() -> None:
    launch = generator().render_page("onepage", brand_data(), "Título")
    assert 'data-chrome="bar"' in launch
    assert 'data-chrome="columns"' in launch

    editorial_brand = brand_data()
    editorial_brand["design"]["composition"] = {"recipe": "editorial"}
    editorial = generator().render_page("onepage", editorial_brand, "Título")
    assert 'data-chrome="minimal"' in editorial
    assert 'data-chrome="bar"' not in editorial
    assert 'data-chrome="columns"' not in editorial


def test_toggle_shape_follows_radius() -> None:
    sharp = brand_data()
    sharp["design"]["shape"]["radius"] = "sharp"
    page = generator().render_page("onepage", sharp, "Título")
    assert "be-toggle--square" in page

    round_brand = brand_data()
    round_brand["design"]["shape"]["radius"] = "round"
    page = generator().render_page("onepage", round_brand, "Título")
    assert "be-toggle--pill" in page

    page = generator().render_page("onepage", brand_data(), "Título")
    assert "be-toggle--soft" in page


def test_page_is_single_file() -> None:
    page = generator().render_page("onepage", brand_data(), "Título")
    assert '<link rel="stylesheet" href="brand/theme.css">' not in page
    assert "--b-container:" in page
    assert "--b-section-y:" in page


def test_container_bleed_and_section() -> None:
    page = generator().render_page("onepage", brand_data(), "Título")
    assert "be-container--contained" in page
    assert "be-section" in page
    assert ".be-bleed { width: 100%; max-width: none; }" in page


def test_recipe_change_requires_force() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        brand_path = Path(tmp) / "brand" / "DESIGN.md"
        brand_path.parent.mkdir()
        brand_path.write_text(dm.new_design(brand_data()), encoding="utf-8")
        out = Path(tmp) / "index.html"
        generator().new_page("onepage", brand_path, "Título", out)
        try:
            generator().new_page("onepage", brand_path, "Título", out)
        except FileExistsError:
            pass
        else:
            raise AssertionError("recomposition must not overwrite without --force")


# ---------------------------------------------------------------------------
# Partials and renderers
# ---------------------------------------------------------------------------


def test_every_chrome_partial_exists_and_is_marked() -> None:
    for variant in HEADER_VARIANTS:
        path = PARTIALS / f"header-{variant}.html"
        assert path.is_file(), f"missing header partial: {path.name}"
        text = path.read_text(encoding="utf-8")
        assert f'data-chrome="{variant}"' in text, path.name
        assert text.lstrip().startswith("<header"), path.name
        assert "{{THEME_TOGGLE}}" in text, f"{path.name} has no toggle slot"
        assert "data-nav-disclosure" in text, f"{path.name} has no 375px disclosure"
        assert "<h1" not in text, f"{path.name} must not carry an h1"
    for variant in FOOTER_VARIANTS:
        path = PARTIALS / f"footer-{variant}.html"
        assert path.is_file(), f"missing footer partial: {path.name}"
        text = path.read_text(encoding="utf-8")
        assert f'data-chrome="{variant}"' in text, path.name
        assert text.lstrip().startswith("<footer"), path.name
        assert "{{BRAND_NAME}}" in text, f"{path.name} has no brand name"
        assert "<h1" not in text, f"{path.name} must not carry an h1"


def test_render_header_and_footer_follow_the_recipe() -> None:
    mod = generator()
    brand = brand_data()

    bar = mod.render_header("launch", brand)
    assert 'data-chrome="bar"' in bar
    assert "data-theme-toggle" in bar
    assert "{{" not in bar

    document = mod.render_header("document", brand)
    assert 'data-chrome="band"' in document
    assert 'data-chrome="bar"' not in document

    assert mod.render_header("poster", brand) == ""
    assert mod.render_footer("poster", brand) == ""

    footer = mod.render_footer("launch", brand)
    assert 'data-chrome="columns"' in footer
    assert html.escape(brand["name"]) in footer
    assert "{{" not in footer


def test_render_header_uses_sections_for_nav_and_cta() -> None:
    mod = generator()
    header = mod.render_header(
        "launch",
        brand_data(),
        {"historia": "História", "contato": "Contato"},
    )
    assert 'href="#historia"' in header
    assert ">História<" in header
    assert 'href="#contato"' in header

    default = mod.render_header("launch", brand_data())
    assert 'href="#conteudo"' in default, "the default nav needs a safe anchor"


def test_band_header_nav_uses_on_band_tokens() -> None:
    """The band is dark in light mode: nav links need on-band colors.

    Regression: ``document`` renders the band header, but the nav link kept
    ``text-fg-muted`` (#605E58 in light mode) on the dark band (2.04:1), while
    the same ``{{NAV}}`` inside the mobile disclosure sits on a light surface.
    The shared ``.be-nav-link`` therefore reads its tone from the parent, and
    only the desktop band nav opts into the on-band pair.
    """

    mod = generator()
    band = mod.render_header("document", brand_data())
    assert 'data-chrome="band"' in band
    assert "be-nav--band" in band
    assert "be-nav-link" in band
    assert "text-on-band-muted" not in band

    bar = mod.render_header("launch", brand_data())
    assert "be-nav-link" in bar
    assert "be-nav--band" not in bar

    base = (PARTIALS.parent / "base.html").read_text(encoding="utf-8")
    assert ".be-nav--band .be-nav-link { color: var(--b-on-band-muted); }" in base
    assert ".be-nav-link { color: var(--b-fg-muted); }" in base


def test_toggle_variants_and_accessible_control() -> None:
    mod = generator()
    brand = brand_data()

    icon = mod.render_toggle("launch", brand)
    assert "be-toggle" in icon and "be-toggle--icon" in icon
    assert 'aria-label="Alternar tema claro/escuro"' in icon
    assert 'aria-pressed="false"' in icon
    assert "type=\"button\"" in icon

    for recipe in ("document", "editorial"):
        icon_only = mod.render_toggle(recipe, brand)
        assert "be-toggle--icon" in icon_only
        assert "Tema" not in icon_only
        assert "be-toggle__label" not in icon_only

    floating = mod.render_toggle("launch", brand, placement="floating")
    assert "data-theme-toggle" in floating
    assert "iconify-icon" not in floating, (
        "blank/deck/social do not load Iconify; the floating toggle needs inline SVG"
    )


# ---------------------------------------------------------------------------
# Wiring in the rendered pages
# ---------------------------------------------------------------------------


def test_app_and_catalog_mains_use_the_brand_container() -> None:
    """The app shell and the catalog are bounded by ``--b-container``.

    Regression for the documented-width drift: ``app`` rendered
    ``be-container--full`` (max-width:none, dead ``--b-container: 1280px``) and
    ``catalog`` rendered ``be-container--wide`` (1520px) while the docs promised
    1360px. The CSS rule must be the one that applies the recipe width.
    """

    app = generator().render_page("app", brand_data(), "Título")
    app_main = start_tag(app, "main")
    assert "be-container--shell" in app_main, app_main
    assert "be-container--full" not in app_main, app_main
    assert ".be-container--shell { max-width: var(--b-container); }" in app
    assert "--b-container: 1280px;" in app

    catalog_brand = brand_data()
    catalog_brand["design"]["composition"]["recipes"] = {"onepage": "catalog"}
    catalog = generator().render_page("onepage", catalog_brand, "Título")
    catalog_main = start_tag(catalog, "main")
    assert "be-container--catalog" in catalog_main, catalog_main
    assert "be-container--wide" not in catalog_main, catalog_main
    assert ".be-container--catalog { max-width: var(--b-container); }" in catalog
    assert "--b-container: 1360px;" in catalog

    # ``contained`` had no rule at all; it now applies the same brand width.
    onepage = generator().render_page("onepage", brand_data(), "Título")
    assert ".be-container--contained { max-width: var(--b-container); }" in onepage
    assert "--b-container: 1120px;" in onepage


def test_app_nav_targets_exist_in_a_visible_section() -> None:
    """Every APP_NAV anchor resolves, including on mobile where the aside hides."""

    page = generator().render_page("app", brand_data(), "Título")
    for slug in generator().APP_NAV:
        assert f'id="{slug}"' in page, slug
    main = re.search(r"<main\b.*?</main>", page, re.S)
    assert main is not None
    assert 'id="conta"' in main.group(0), (
        "the Conta target must live inside <main>, not only in the hidden sidebar"
    )


def test_chrome_controls_use_the_primitives_and_icon_scale() -> None:
    page = generator().render_page(
        "onepage", brand_data(), "Título", sections={"contato": "Contato"}
    )
    header = re.search(r"<header\b.*?</header>", page, re.S)
    assert header is not None
    header_markup = header.group(0)
    # Header CTA is the button primitive, not a hand-sized anchor.
    assert "be-btn be-btn--primary be-btn--sm" in header_markup, header_markup
    assert "h-6" not in header_markup, header_markup
    # Toggle and disclosure glyphs are sized by the icon primitive.
    assert "be-icon--20" in header_markup
    assert re.search(
        r'aria-label="Abrir menu"[^>]*>\s*<iconify-icon[^>]*class="be-icon--20"',
        header_markup,
    ), "the disclosure summary icon must carry be-icon--20"
    assert re.search(
        r'<iconify-icon[^>]*class="be-icon be-icon-(?:sun|moon) be-icon--20"',
        header_markup,
    ), "the theme toggle glyphs must carry be-icon--20"


def test_no_tailwind_max_width_on_the_main_container() -> None:
    mod = generator()
    brand = brand_data()
    for fmt in mod.FORMATS:
        page = mod.render_page(fmt, brand, "Título")
        main = start_tag(page, "main")
        assert "max-w-" not in main, (fmt, main)
        assert "mx-auto" not in main, (fmt, main)


def test_landing_page_sections_use_the_section_primitive() -> None:
    page = generator().render_page("onepage", brand_data(), "Título")
    assert 'class="be-section"' in page or "be-section " in page
    main = start_tag(page, "main")
    assert "be-container" in main
    assert "be-container--contained" in main


def test_chrome_boundaries_per_format() -> None:
    mod = generator()
    brand = brand_data()

    onepage = mod.render_page("onepage", brand, "Título")
    assert 'data-chrome="bar"' in onepage
    assert 'data-chrome="columns"' in onepage

    report = mod.render_page("report", brand, "Título")
    assert 'data-chrome="band"' in report
    assert 'data-chrome="minimal"' in report

    manual = mod.render_page("manual", brand, "Título")
    assert 'data-chrome="band"' in manual
    assert manual.lower().count("<h1") == 1, "the manual keeps one h1 in the content"

    app = mod.render_page("app", brand, "Título")
    assert 'data-chrome="shell"' in app
    assert 'data-chrome="utility"' in app

    blank = mod.render_page("blank", brand, "Título")
    assert "<header" not in blank, "blank keeps its floating toggle, no header"
    assert "<footer" not in blank, "blank keeps no footer"
    assert "data-theme-toggle" in blank

    deck = mod.render_page("deck", brand, "Título")
    assert 'data-chrome="' not in deck, "deck keeps its format chrome"

    social = mod.render_page("social", brand, "Título")
    assert 'data-chrome="' not in social, "social keeps its format chrome"


def test_app_topbar_does_not_clamp_the_sticky_header() -> None:
    page = generator().render_page("app", brand_data(), "Título")
    assert '<div data-region="topbar" class="contents">' in page, (
        "the topbar wrapper must not create a box that clamps the sticky header"
    )
    assert not re.search(r'<div data-region="topbar">\s*<header', page), (
        "a plain block wrapper would stop `sticky top-0` from sticking"
    )
    header = re.search(r'<header data-chrome="shell".*?</header>', page, re.S)
    assert header, "the app page needs the shell header"
    assert "sticky top-0" in header.group(0)


def test_app_header_keeps_navigation_across_the_sidebar_breakpoint() -> None:
    page = generator().render_page("app", brand_data(), "Título")
    header = re.search(r'<header data-chrome="shell".*?</header>', page, re.S)
    assert header, "the app page needs the shell header"
    shell = header.group(0)

    for label in ("Visão geral", "Registros", "Relatórios", "Conta"):
        assert label in shell, f"app header nav is missing {label!r}"
    assert 'aria-current="page"' in shell, "the current app section needs aria-current"

    assert "lg:block" in shell, "the desktop app nav must switch with the sidebar (lg)"
    assert "lg:hidden" in shell, "the disclosure must switch with the sidebar (lg)"
    assert "md:block" not in shell and "md:hidden" not in shell, (
        "md breakpoints leave 768–1023px without navigation"
    )

    # The app nav anchors must resolve in the page (check_page enforces this too).
    for slug in ("conteudo", "lista", "tendencia", "conta"):
        assert f'href="#{slug}"' in shell, slug
        assert f'id="{slug}"' in page, slug


def test_blank_keeps_a_reading_measure() -> None:
    page = generator().render_page("blank", brand_data(), "Título")
    assert ".be-prose { max-width: var(--b-measure); }" in page
    prose = re.search(r'<div class="be-prose">(.*?)</div>', page, re.S)
    assert prose, "blank must wrap the title and purpose in .be-prose"
    assert "<h1" in prose.group(1)
    assert "text-lg text-fg-muted" in prose.group(1)


def test_theme_chrome_respects_single_mode_brand() -> None:
    mod = generator()
    light_only = dm.load_design(FIXTURES / "brutalist.design.md").brand
    page = mod.render_page("onepage", light_only, "Título")
    # The base shell CSS names the selector; the button is what must be gone.
    assert "data-theme-toggle aria-label" not in page
    assert 'data-chrome="bar"' in page

    # A both-mode brand rendered with an explicit lock also drops the button.
    locked = mod.render_page("onepage", brand_data(), "Título", "light-only")
    assert "data-theme-toggle aria-label" not in locked
    assert 'data-theme-lock="light"' in locked


def test_footer_carries_the_demo_note_only_in_demo_mode() -> None:
    mod = generator()
    for recipe in ("launch", "document", "app"):
        demo = mod.render_footer(recipe, brand_data())
        assert "data-demo-note" in demo, recipe
        assert "Demonstração · conteúdo fictício" in demo, recipe

        real = brand_data()
        real["content"] = "real"
        real["demo"] = {}
        plain = mod.render_footer(recipe, real)
        assert "data-demo-note" not in plain, recipe
        assert "Demonstração · conteúdo fictício" not in plain, recipe


def test_every_demo_page_carries_the_note() -> None:
    mod = generator()
    for fmt in mod.FORMATS:
        page = mod.render_page(fmt, brand_data(), "Título")
        assert "data-demo-note" in page, fmt
        assert 'data-content="demo"' in page, fmt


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

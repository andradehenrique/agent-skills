"""Tests for the v2 branded single-file page generator.

Run with the stdlib runner (pytest is unavailable in this repo)::

    python3 skills/brand-engine/tests/test_new_page.py

The generated HTML is the contract the checker consumes: a single file with
the logo sprite at the top of ``<body>``, semantic tokens only, one
``<main>``/``<h1>`` per page, and conditional CDN scripts (Iconify only where
icons are used, Chart.js only on formats with a chart).

Every format reads the v2 brand model: all visual data lives under
``design`` and the raw dict returned by ``build_theme.load_brand`` is what
``render_page`` receives.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

sys.path.insert(0, str(SCRIPTS))

try:  # RED phase: the v2 generator may not be importable yet.
    import check_page as checking
    import new_page as npg
except ImportError as exc:  # pragma: no cover - only on the first red run
    checking = None  # type: ignore[assignment]
    npg = None  # type: ignore[assignment]
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

import blocks  # noqa: E402
import composition  # noqa: E402

import design_md as dm  # noqa: E402

EXPECTED_FORMATS = (
    "manual",
    "onepage",
    "deck",
    "report",
    "social",
    "app",
    "brand-kit",
    "blank",
)


def generator():
    assert npg is not None, f"new_page not importable ({IMPORT_ERROR})"
    return npg


def checker():
    assert checking is not None, f"check_page not importable ({IMPORT_ERROR})"
    return checking


def brand(fixture: str) -> dict:
    """v2 dict for the render assertions, from the canonical DESIGN.md.

    ``design_md.load_design(...).brand`` round-trips voice, colour names,
    custom type weights/tracking/case and named gradients losslessly, so the
    render tests exercise exactly the representation production produces."""
    return dm.load_design(FIXTURES / f"{fixture}.design.md").brand


def render(fmt: str, theme: str | None = None, fixture: str = "forno-e-brasa") -> str:
    return generator().render_page(fmt, brand(fixture), "Forno & Brasa", theme)


def generate(fmt: str, out: str | Path, **kwargs: object) -> str:
    mod = generator()
    path = mod.new_page(fmt, FIXTURES / "forno-e-brasa.design.md", "Forno & Brasa", out, **kwargs)
    assert isinstance(path, Path), f"new_page must return a path, got {type(path)}"
    return path.read_text(encoding="utf-8")


def html_start_tag(html: str) -> str:
    match = re.search(r"<html\b[^>]*>", html)
    assert match, "page has no <html> start tag"
    return match.group(0)


def headings(html: str) -> list[str]:
    found = re.findall(r"<h[123][^>]*>(.*?)</h[123]>", html, flags=re.S | re.I)
    return [re.sub(r"<[^>]+>", "", item).strip().casefold() for item in found]


# ---------------------------------------------------------------------------
# Every format
# ---------------------------------------------------------------------------


def test_render_every_format() -> None:
    mod = generator()
    assert mod.FORMATS == EXPECTED_FORMATS, mod.FORMATS
    assert tuple(mod.FORMATS) == EXPECTED_FORMATS

    for fmt in EXPECTED_FORMATS:
        html = render(fmt)
        assert html.lower().count("<main") == 1, fmt
        assert html.lower().count("<h1") == 1, fmt
        assert not re.search(r"\{\{[A-Z0-9_]+\}\}", html), fmt
        assert "<svg><symbol" in html, f"{fmt} has no logo sprite"
        assert html.index("<svg><symbol") < html.index("<main"), fmt
        assert "--b-canvas:" in html and "--b-color-" in html, f"{fmt} has no theme CSS"
        assert f'data-format="{fmt}"' in html, fmt
        assert "prefers-color-scheme" in html, fmt


def test_all_formats_pass_checker() -> None:
    for fmt in EXPECTED_FORMATS:
        findings = checker().check_html(render(fmt))
        errors = [item for item in findings if item.startswith("ERROR")]
        assert not errors, f"{fmt} has checker errors: {errors}"


def test_icon_family_applied() -> None:
    mod = generator()
    # The `luxury` fixture uses design.icons.family "phosphor".
    data = brand("luxury")
    assert data["design"]["icons"]["family"] == "phosphor"

    for fmt in EXPECTED_FORMATS:
        html = render(fmt, fixture="luxury")
        assert 'icon="fluent:' not in html, f"{fmt} still renders Fluent icon names"

    for fmt in ("manual", "onepage", "report", "app", "brand-kit"):
        assert 'icon="ph:' in render(fmt, fixture="luxury"), (
            f"{fmt} must use the brand's phosphor icon names"
        )

    # Unknown Fluent names are left untouched instead of guessed.
    markup = '<iconify-icon icon="fluent:not-in-the-map"></iconify-icon>'
    assert mod._resolve_icon_family(markup, data) == markup


def test_format_scripts_are_conditional() -> None:
    report = render("report")
    assert "cdn.jsdelivr.net/npm/chart.js" in report, "report must load the Chart.js CDN"
    assert "chart.umd" in report, "report must load the Chart.js UMD build"
    assert "BrandCharts" in report, "report must load the BrandCharts helper"

    onepage = render("onepage")
    assert "chart.umd" not in onepage, "onepage has no chart and must not load Chart.js"
    assert "BrandCharts" not in onepage

    # The shared base CSS contains a bare `iconify-icon` selector, so only the
    # CDN URL proves the script was injected for this format.
    for fmt in ("onepage", "app", "brand-kit", "manual", "report"):
        assert "cdn.jsdelivr.net/npm/iconify-icon" in render(fmt), (
            f"{fmt} uses Iconify icons and must load the CDN"
        )

    blank = render("blank")
    assert "chart.umd" not in blank
    assert "cdn.jsdelivr.net/npm/iconify-icon" not in blank, (
        "blank has no icons and must not load Iconify"
    )


def test_brand_charts_asset_has_no_file_closing_script_tag() -> None:
    source = (ROOT / "assets" / "brand-charts.js").read_text(encoding="utf-8")
    assert "</script" not in source.lower(), (
        "brand-charts.js is inlined verbatim; a literal closing script tag would truncate it"
    )


def test_inline_script_escapes_closing_tag() -> None:
    mod = generator()
    assert mod._inline_script("</script>") == r"<\/script>"
    assert mod._inline_script("</SCRIPT>") == r"<\/script>"
    assert mod._inline_script("<script>ok</script>") == r"<script>ok<\/script>"


def test_chart_pages_inline_the_complete_helper() -> None:
    mod = generator()
    helper = mod._inline_script(
        (ROOT / "assets" / "brand-charts.js").read_text(encoding="utf-8").strip()
    )
    init_ids = {"brand-kit": "kit-chart", "report": "report-chart", "app": "app-chart"}
    for fmt, canvas_id in init_ids.items():
        html = render(fmt)
        assert "window.BrandCharts = {" in html, fmt
        assert helper in html, f"{fmt} split or dropped the BrandCharts helper"
        assert '*   <script src="brand-charts.js"></script>' not in html, fmt
        init = f'BrandCharts.create("{canvas_id}"'
        assert html.index(init) > html.index(helper), (
            f"{fmt} init script must come after the complete helper"
        )


# ---------------------------------------------------------------------------
# placehold.co
# ---------------------------------------------------------------------------


def test_placehold_url_uses_brand_colors() -> None:
    data = brand("forno-e-brasa")
    canvas = data["design"]["colors"]["canvas"]["hex"].lstrip("#").upper()
    primary = data["design"]["colors"]["primary"]["hex"].lstrip("#").upper()

    html = render("brand-kit")
    urls = re.findall(r"https://placehold\.co/[^\s\"'<>]+", html)
    assert urls, "brand-kit needs a placehold.co image sample"
    assert any(canvas in url and primary in url for url in urls), urls
    assert not any("#" in url for url in urls), "placehold colours carry no #"


def test_placehold_theme_swap() -> None:
    html = render("brand-kit")
    assert "data-placehold-dark" in html
    assert "data-placehold-light" in html
    assert "img[data-placehold-dark]" in html, (
        "the rendered page's theme script must swap img[data-placehold-dark]"
    )

    light_only = render("brand-kit", fixture="brutalist")
    assert "data-placehold-dark=" not in light_only


def test_social_placehold_uses_brand_colors() -> None:
    data = brand("forno-e-brasa")
    canvas = data["design"]["colors"]["canvas"]["hex"].lstrip("#").upper()
    primary = data["design"]["colors"]["primary"]["hex"].lstrip("#").upper()

    html = render("social")
    urls = re.findall(r"https://placehold\.co/[^\s\"'<>]+", html)
    assert urls, "social needs a placehold.co image sample"
    assert any(canvas in url and primary in url for url in urls), urls
    assert any("1080x1350" in url for url in urls), urls


def test_imagery_mode_none_renders_texture_note() -> None:
    for fmt in ("manual", "brand-kit", "social"):
        html = render(fmt, fixture="brutalist")
        assert "https://placehold.co" not in html, (
            f"{fmt} must not ship photo placeholders when imagery.mode is none"
        )
        assert "Sem imagem de banco" in html, (
            f"{fmt} must render the generated no-imagery note"
        )
        assert "design.imagery.mode · none" in html, (
            f"{fmt} must render the generated texture mode marker"
        )


# ---------------------------------------------------------------------------
# Voice, type and logo fields reach the output
# ---------------------------------------------------------------------------


def test_manual_wires_voice_and_logo_name() -> None:
    html = render("manual")
    assert "Fala de forno, farinha e bairro" in html
    assert "matéria concreta" in html
    assert "gourmetização" in html
    assert 'data-logo-name="Chama"' in html


def test_generated_manual_and_kit_never_mention_brand_json() -> None:
    for fmt in ("manual", "brand-kit"):
        html = render(fmt)
        assert "brand.json" not in html, (
            f"generated {fmt} still sends the user to the retired brand.json"
        )

    manual = render("manual")
    assert "Aceite" in manual, "the manual must document the Aceite metadata row"
    assert "DESIGN.md" in manual, "the manual must record approval in DESIGN.md"


def test_type_weight_tracking_and_case_reach_css() -> None:
    data = json.loads(json.dumps(brand("forno-e-brasa")))
    data["design"]["type"]["display"].update(
        {"weight": 700, "tracking": "0.2em", "case": "lowercase"}
    )
    data["design"]["type"]["body"].update(
        {"weight": 300, "tracking": "0.05em", "case": "uppercase"}
    )

    html = generator().render_page("blank", data, "Tipografia", None)
    assert "--b-weight-display: 700;" in html
    assert "--b-tracking-display: 0.2em;" in html
    assert "--b-case-display: lowercase;" in html
    assert "--b-weight-body: 300;" in html
    assert "--b-tracking-body: 0.05em;" in html
    assert "--b-case-body: uppercase;" in html
    assert "font-weight: var(--b-weight-display)" in html
    assert "letter-spacing: var(--b-tracking-body)" in html
    assert "text-transform: var(--b-case-display)" in html


def test_manual_spacing_follows_the_theme_unit() -> None:
    unit_4 = render("manual", fixture="brutalist")
    assert "A unidade é 4px" in unit_4
    assert "todos múltiplos de 4px" in unit_4
    assert "<td>--b-space-1</td><td>4px</td>" in unit_4
    assert "<td>--b-space-2</td><td>8px</td>" in unit_4
    assert "<td>--b-space-1</td><td>8px</td>" not in unit_4

    unit_8 = render("manual")
    assert "A unidade é 8px" in unit_8
    assert "<td>--b-space-1</td><td>8px</td>" in unit_8


def test_language_field_renders_html_lang() -> None:
    data = json.loads(json.dumps(brand("forno-e-brasa")))
    data["language"] = "en"
    html = generator().render_page("blank", data, "English page", None)
    assert '<html lang="en"' in html

    assert '<html lang="pt-BR"' in render("blank")


# ---------------------------------------------------------------------------
# Defaults-filled model
# ---------------------------------------------------------------------------


def test_every_format_accepts_a_minimal_brand() -> None:
    """A brand accepted by render_theme must also be accepted by render_page."""

    minimal = {
        "version": 2,
        "purpose": "Explicar o mínimo.",
        "persona": "Quem lê.",
        "territory": "claro e direto",
        "archetype": "Sábio",
        "attributes": ["claro"],
        "design": {
            "colors": {
                "canvas": {"name": "Papel", "hex": "#FFFFFF"},
                "surface": {"name": "Branco", "hex": "#FFFFFF"},
                "ink": {"name": "Tinta", "hex": "#111111"},
                "primary": {"name": "Azul", "hex": "#0B5CAB"},
            }
        },
        "aceite": False,
    }
    mod = generator()
    built = mod.render_theme(minimal)
    assert "--b-canvas:" in built.theme_css

    for fmt in EXPECTED_FORMATS:
        html = mod.render_page(fmt, minimal, "Mínima", None)
        assert f'data-format="{fmt}"' in html, fmt
        assert not re.search(r"\{\{[A-Z0-9_]+\}\}", html), fmt


# ---------------------------------------------------------------------------
# Post-delivery restyle
# ---------------------------------------------------------------------------


def test_restyle_updates_theme_blocks_and_preserves_body() -> None:
    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "page.html"
        generate("blank", target)
        original = target.read_text(encoding="utf-8")
        marker = original.replace(
            "</main>", '<p id="copy-marker">COPY PRESERVADA</p></main>'
        )
        assert marker != original
        target.write_text(marker, encoding="utf-8")

        data = brand("forno-e-brasa")
        data["design"]["colors"]["primary"]["hex"] = "#123456"
        brand_file = Path(tmp) / "DESIGN.md"
        brand_file.write_text(dm.new_design(data), encoding="utf-8")

        mod.restyle(target, brand_file)  # in place, no --force

        restyled = target.read_text(encoding="utf-8")
        assert "COPY PRESERVADA" in restyled
        assert 'id="copy-marker"' in restyled
        assert "#123456" in restyled
        assert "#A6402F" not in restyled
        assert "text-transform: var(--b-case-display)" in restyled


def test_restyle_keeps_the_page_recipe() -> None:
    """Restyle is brand-wide content-wise but must keep the page's format geometry."""

    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "report.html"
        generate("report", target)
        assert "--b-container: 896px;" in target.read_text(encoding="utf-8")

        data = brand("forno-e-brasa")
        data["design"]["colors"]["primary"]["hex"] = "#123456"
        brand_file = Path(tmp) / "DESIGN.md"
        brand_file.write_text(dm.new_design(data), encoding="utf-8")

        mod.restyle(target, brand_file)

        restyled = target.read_text(encoding="utf-8")
        assert "#123456" in restyled
        assert 'data-recipe="document"' in restyled
        assert "--b-container: 896px;" in restyled
        assert "--b-chrome-h: 68px;" in restyled
        assert "--b-container: 1120px;" not in restyled


def test_restyle_falls_back_to_the_brand_recipe_without_the_marker() -> None:
    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "report.html"
        generate("report", target)
        unmarked = re.sub(r'\s*data-recipe="[^"]*"', "", target.read_text(encoding="utf-8"))
        assert 'data-recipe="' not in unmarked
        target.write_text(unmarked, encoding="utf-8")

        data = brand("forno-e-brasa")
        data["design"]["colors"]["primary"]["hex"] = "#123456"
        brand_file = Path(tmp) / "DESIGN.md"
        brand_file.write_text(dm.new_design(data), encoding="utf-8")

        mod.restyle(target, brand_file)

        restyled = target.read_text(encoding="utf-8")
        assert "#123456" in restyled
        assert "--b-container: 1120px;" in restyled


def test_restyle_cli_refuses_incompatible_flags() -> None:
    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "page.html"
        generate("blank", target)
        before = target.read_text(encoding="utf-8")

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = mod.main(
                [
                    "--brand",
                    str(FIXTURES / "forno-e-brasa.design.md"),
                    "--restyle",
                    "--theme",
                    "dark",
                    "--out",
                    str(target),
                ]
            )
        message = stderr.getvalue()
        assert code == 2, message
        assert "--restyle" in message and "--theme" in message
        assert target.read_text(encoding="utf-8") == before

        data = brand("forno-e-brasa")
        data["design"]["colors"]["primary"]["hex"] = "#123456"
        brand_file = Path(tmp) / "DESIGN.md"
        brand_file.write_text(dm.new_design(data), encoding="utf-8")

        with contextlib.redirect_stderr(io.StringIO()):
            code = mod.main(
                ["--brand", str(brand_file), "--restyle", "--out", str(target)]
            )
        assert code == 0
        assert "#123456" in target.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Theme modes
# ---------------------------------------------------------------------------


def test_theme_modes() -> None:
    mod = generator()

    dark_only = render("blank", fixture="luxury")
    start = html_start_tag(dark_only)
    assert 'data-theme-default="dark"' in start
    assert 'data-theme="dark"' in start
    assert 'data-theme-lock="dark"' in start
    # The shared bare CSS mentions [data-theme-toggle]; the button is what is gone.
    assert "data-theme-toggle aria-label" not in dark_only
    assert 'd === "dark" ? "dark" : "light"' in dark_only

    light_only = render("blank", fixture="brutalist")
    assert 'data-theme-default="light"' in light_only
    assert 'data-theme-lock="light"' in light_only
    assert "data-theme-toggle aria-label" not in light_only
    assert '[data-theme="dark"] {' not in light_only

    both = render("blank")
    assert "data-theme-toggle" in both
    assert 'data-theme-lock="' not in both
    assert '[data-theme="dark"] {' in both

    # A single-mode brand rejects a mode it does not have and `system`.
    for bad in ("light", "system", "light-only"):
        try:
            mod.render_page("blank", brand("luxury"), "X", bad)
        except ValueError as exc:
            assert "theme" in str(exc)
        else:
            raise AssertionError(f"{bad!r} must be rejected by a dark-only brand")

    # `theme=None` follows design.theme.default.
    assert 'data-theme-default="dark"' in render("blank", fixture="luxury")


def test_theme_default_dark_applies_dark() -> None:
    data = brand("forno-e-brasa")
    data = json.loads(json.dumps(data))
    data["design"]["theme"]["default"] = "dark"

    html = generator().render_page("blank", data, "Forno & Brasa", None)
    start = html_start_tag(html)
    assert 'data-theme-default="dark"' in start
    assert 'data-theme="dark"' in start


# ---------------------------------------------------------------------------
# New formats and the manual's new sections
# ---------------------------------------------------------------------------


def test_brand_kit_is_supported() -> None:
    html = render("brand-kit")
    assert "<main" in html and "data-theme-toggle" in html
    for case in ("onepage", "report", "deck", "app", "social"):
        assert f'data-case="{case}"' in html, f"brand-kit is missing the {case} mini case"
    for heading in ("logo", "cores", "feedback", "gráficos", "tipografia", "ícones"):
        assert heading in headings(html), heading


def test_app_is_supported() -> None:
    html = render("app")
    assert 'data-region="topbar"' in html
    assert 'data-region="sidebar"' in html
    assert "<table" in html and "<caption" in html
    assert "<dialog" in html


def test_manual_has_brandbook_sections() -> None:
    page = generator().render_page("manual", brand("forno-e-brasa"), "Manual")
    assert page.count("<h1") == 1, "the manual must keep a single h1"

    for heading in ("Grid", "Iconografia", "Imagem", "Logo", "Receitas"):
        assert heading in page, f"manual is missing the {heading} brandbook section"

    expected_order = (
        "propósito e posicionamento",
        "tom de voz",
        "cores",
        "tipografia",
        "logo",
        "grid e espaçamento",
        "iconografia e ícones",
        "imagem",
        "componentes",
        "composição",
        "receitas",
        "aplicações",
        "como assinar",
    )
    found = [heading for heading in headings(page) if heading in expected_order]
    assert found == list(expected_order), (
        f"manual sections are out of order: {found}"
    )


def test_manual_uses_design_md_prose_when_present() -> None:
    doc = dm.load_design(FIXTURES / "minimal.design.md")
    page = generator().render_page("manual", doc.brand, "Manual", sections=doc.sections)

    assert "A unidade de espaçamento é" in page, (
        "the manual must render the ## Layout prose"
    )
    assert "Grades modulares próprias" in page, (
        "the manual must render the ## Iconography prose"
    )
    assert "formas geomônicas" in page, "the manual must render the ## Imagery prose"
    assert "wordmark" in page and "Agentes" in page, (
        "the manual must render the ## Logo prose"
    )
    assert "mapa formato → receita" in page, (
        "the manual must render the ## Recipes prose"
    )


def test_manual_falls_back_to_brandbook_defaults() -> None:
    # forno-e-brasa keeps the `[placeholder — …]` stubs in the extension sections.
    page = generator().render_page("manual", brand("forno-e-brasa"), "Manual")

    assert "12 colunas" in page, "the grid default must use composition.grid"
    assert "Família" in page and "fluent" in page, (
        "the iconography default must use design.icons.family"
    )
    assert "photo" in page and "luz quente" in page, (
        "the imagery default must use design.imagery"
    )
    assert "Logo aprovado · variante C" in page, (
        "the logo section must state the approved variant from the skeleton"
    )
    assert "..</p>" not in page, "the logo section must not emit a double period"
    assert "document" in page and "launch" in page, (
        "the recipes default must show the format → recipe table"
    )


def test_new_page_inlines_the_brand_logo_svg() -> None:
    mod = generator()
    logo = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none">\n'
        '  <title id="logo-title">Marca de teste</title>\n'
        '  <path d="M8 8h16v16H8z" fill="currentColor"/>\n'
        "</svg>\n"
    )
    real_path = "M8 8h16v16H8z"
    placeholder_path = "M4 28V14a12 12"

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        brand_dir = root / "brand"
        brand_dir.mkdir()
        design = brand_dir / "DESIGN.md"
        design.write_text(
            (FIXTURES / "forno-e-brasa.design.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (brand_dir / "logo.svg").write_text(logo, encoding="utf-8")

        page = mod.new_page("manual", design, "Logo real", root / "manual.html").read_text(
            encoding="utf-8"
        )

    assert placeholder_path not in page, (
        "the page must not fall back to the placeholder arch when logo.svg exists"
    )
    sprite = re.search(
        r'<div hidden aria-hidden="true" data-logo-sprite>.*?</div>', page, re.S
    )
    assert sprite, "the page must keep the inline logo sprite"
    assert placeholder_path not in sprite.group(0), (
        "the sprite must carry the real logo path, not the placeholder arch"
    )

    outside_sprite = page.replace(sprite.group(0), "", 1)
    header, body = outside_sprite.split("<main", 1)
    assert real_path in header, "the header must inline the approved logo.svg path"
    assert real_path in body, "the manual body must show the approved logo.svg path"


def test_dark_only_cover_uses_a_surface_not_the_light_band() -> None:
    mod = generator()
    dark = brand("luxury")
    dark["design"]["theme"] = {
        "modes": ["dark"],
        "default": "dark",
        "gradient": None,
    }
    manual = mod.render_page("manual", dark, "Manual")
    cover = re.search(r'<section data-page="cover"[^>]*>', manual)
    assert cover, "manual needs a cover section"
    assert "bg-surface" in cover.group(0), (
        "a dark-only manual cover must sit on the dark surface, not the light band"
    )
    assert "bg-band" not in cover.group(0)

    kit = mod.render_page("brand-kit", dark, "Kit")
    kit_cover = re.search(r'<section aria-labelledby="kit-title"[^>]*>', kit)
    assert kit_cover, "brand-kit needs a cover section"
    assert "bg-surface" in kit_cover.group(0), (
        "a dark-only brand-kit cover must sit on the dark surface"
    )

    light = brand("forno-e-brasa")
    light_cover = re.search(
        r'<section data-page="cover"[^>]*>',
        mod.render_page("manual", light, "Manual"),
    )
    assert light_cover and "bg-band" in light_cover.group(0), (
        "a light or dual-mode manual cover keeps the brand band"
    )


def test_remote_image_manifest_feeds_the_manual_image_specimen() -> None:
    mod = generator()
    image_url = "https://images.example.com/session-01.jpg"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        brand_dir = root / "brand"
        (brand_dir / "assets").mkdir(parents=True)
        brand_dir.joinpath("DESIGN.md").write_text(
            (FIXTURES / "forno-e-brasa.design.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (brand_dir / "assets" / "images.json").write_text(
            json.dumps(
                {
                    "image-1": {
                        "src": image_url,
                        "alt": "Mãos segurando os pés de um recém-nascido.",
                        "caption": "Sessão em casa.",
                        "credit": "Foto de banco, demonstração.",
                    }
                }
            ),
            encoding="utf-8",
        )

        page = mod.new_page(
            "manual", brand_dir / "DESIGN.md", "Manual", root / "manual.html"
        ).read_text(encoding="utf-8")

    assert image_url in page
    assert "Mãos segurando os pés de um recém-nascido." in page
    assert "Sessão em casa." in page
    assert "Foto de banco, demonstração." in page
    assert "https://placehold.co/" not in page, (
        "the supplied image manifest must replace the placeholder image URL"
    )


def test_logo_height_tokens_are_in_the_generated_theme() -> None:
    page = render("manual", fixture="forno-e-brasa")
    assert "--b-logo-header: 32px;" in page
    assert "--b-logo-mark: 28px;" in page
    assert "height: var(--b-logo-header, 32px)" in page
    assert "height: var(--b-logo-mark, 28px)" in page


def test_generated_manual_and_brand_kit_have_no_warnings() -> None:
    mod = generator()
    check = checker()
    brand_path = FIXTURES / "forno-e-brasa.design.md"

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for fmt in ("manual", "brand-kit"):
            path = mod.new_page(fmt, brand_path, "Forno & Brasa", root / f"{fmt}.html")
            findings = check.check_page(path, brand_path)
            warnings = [item for item in findings if item.startswith("WARN")]
            assert not warnings, f"{fmt} has checker warnings: {warnings}"


def test_new_page_loads_design_md_sections() -> None:
    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        path = mod.new_page(
            "manual",
            FIXTURES / "minimal.design.md",
            "Manual",
            Path(tmp) / "manual.html",
        )
        html = path.read_text(encoding="utf-8")
    assert "A unidade de espaçamento é" in html, (
        "new_page must load DESIGN.md and pass doc.sections to render_page"
    )
    assert "Grades modulares próprias" in html


def test_nav_sections_reject_a_long_label_instead_of_dropping_it() -> None:
    mod = generator()
    label = "Fale com a gente sobre o seu próximo projeto"  # 44 chars
    assert len(label) > mod.NAV_LABEL_MAX
    try:
        mod.render_header("launch", brand("forno-e-brasa"), {"contato": label})
    except ValueError as exc:
        assert "40" in str(exc) and "contato" in str(exc)
    else:
        raise AssertionError("a long nav label must raise, not disappear")


def test_nav_sections_treats_design_md_prose_as_prose() -> None:
    mod = generator()
    prose = {"logo": "Variante C aprovada, sem símbolo figurativo."}
    header = mod.render_header("launch", brand("forno-e-brasa"), prose)
    assert 'href="#conteudo"' in header, "DESIGN.md prose must fall back to the default nav"
    assert 'href="#logo"' not in header, "prose headings must not become nav labels"


def test_nav_sections_reject_a_non_slug_key() -> None:
    mod = generator()
    try:
        mod.render_header("launch", brand("forno-e-brasa"), {"Contato": "Contato"})
    except ValueError as exc:
        assert "Contato" in str(exc) and "anchor" in str(exc)
    else:
        raise AssertionError("a non-slug nav key must raise, not be filtered out")


def test_manual_has_feedback_and_chart_sections() -> None:
    html = render("manual")
    found = headings(html)
    for heading in ("feedback", "gráficos", "ícones", "imagem", "componentes", "composição", "aplicações"):
        assert any(heading in item for item in found), heading

    assert "bg-success-soft" in html
    assert "bg-chart-1" in html
    assert "iconify-icon" in html
    assert "placehold.co" in html


def test_gradient_section_only_when_defined() -> None:
    assert "bg-grad-brand" not in render("manual")
    gradient = render("manual", fixture="luxury")
    assert "bg-grad-brand" in gradient


def test_font_links_include_display_and_body() -> None:
    html = render("blank")
    assert html.count("family=Fraunces") == 1
    assert html.count("family=Source+Sans+3") == 1

    # A single-family brand links it once, not twice.
    data = brand("forno-e-brasa")
    data = json.loads(json.dumps(data))
    data["design"]["type"]["body"]["family"] = "Fraunces"
    html = generator().render_page("blank", data, "Uma família", None)
    assert html.count("family=Fraunces") == 1


def test_manual_nao_somos_fallback() -> None:
    data = real_brand()
    data["attributes"] = ["artesanal", "lunar"]

    html = generator().render_page("manual", data, "Manual", None)
    assert "industrial" in html, "a known attribute uses the antonym map"
    assert "[placeholder — oposto de lunar]" in html

    # Demo mode never leaves a placeholder: the unknown attribute gets copy.
    demo = brand("forno-e-brasa")
    demo["attributes"] = ["artesanal", "lunar"]
    html = generator().render_page("manual", demo, "Manual", None)
    assert "industrial" in html
    assert "oposto de lunar" in html
    assert "[placeholder" not in html.lower()


# ---------------------------------------------------------------------------
# Demo content rendering (Conteúdo | demo is the default)
# ---------------------------------------------------------------------------


def real_brand(fixture: str = "forno-e-brasa") -> dict:
    """The same fixture switched to real mode: no demo block, placeholders on."""
    data = json.loads(json.dumps(brand(fixture)))
    data["content"] = "real"
    data["demo"] = {}
    return data


def test_demo_pages_have_no_placeholders_and_carry_the_note() -> None:
    for fmt in EXPECTED_FORMATS:
        html = render(fmt)
        assert 'data-content="demo"' in html, fmt
        assert "[placeholder" not in html.lower(), (
            f"{fmt} still renders a [placeholder] in demo mode"
        )
        assert "data-demo-note" in html, f"{fmt} is missing the demo note"
        assert "Demonstração · conteúdo fictício" in html, fmt


def test_real_pages_keep_placeholders_and_no_note() -> None:
    mod = generator()
    for fmt in EXPECTED_FORMATS:
        html = mod.render_page(fmt, real_brand(), "Forno & Brasa")
        assert 'data-content="real"' in html, fmt
        assert "data-demo-note" not in html, f"{fmt} leaks the demo note in real mode"
        assert "Demonstração · conteúdo fictício" not in html, fmt

    for fmt in ("manual", "onepage", "report", "app", "brand-kit", "deck", "social"):
        html = mod.render_page(fmt, real_brand(), "Forno & Brasa")
        assert "[placeholder" in html, (
            f"{fmt} must keep v0.3 placeholders in real mode"
        )


def test_demo_block_reaches_every_format() -> None:
    data = brand("forno-e-brasa")
    demo = data["demo"]
    metric_value = demo["Métrica 1"].split(" · ")[0]
    metric4_value = demo["Métrica 4"].split(" · ")[0]

    onepage = render("onepage")
    assert demo["Depoimento"] in onepage
    assert demo["Autor"] in onepage
    assert metric_value in onepage
    assert metric4_value in onepage

    report = render("report")
    assert demo["Empresa"] in report
    assert metric4_value in report
    data_table = report.split("<table", 1)[1].split("</table>", 1)[0]
    assert metric4_value in data_table, "Métrica 4 is missing from the report data table"

    app = render("app")
    assert demo["Pessoa 1"].split(" · ")[0] in app
    assert metric4_value in app

    deck = render("deck")
    assert demo["Depoimento"] in deck
    assert demo["Autor"] in deck

    social = render("social")
    assert demo["Oferta"] in social

    manual = render("manual")
    assert demo["Case"] in manual

    kit = render("brand-kit")
    assert demo["Oferta"] in kit


def test_demo_image_inline_svg_for_abstract_and_illustration() -> None:
    mod = generator()
    data = brand("minimal")
    demo = data["demo"]

    for mode in ("abstract", "illustration"):
        markup = mod.demo_image(mode, data, demo)
        assert "<svg" in markup, mode
        assert 'role="img"' in markup, mode
        assert "aria-label=" in markup, mode
        assert "Ilustração de demonstração" in markup, mode
        assert "https://placehold.co" not in markup, mode
        assert "base64" not in markup, mode
        assert "data:image" not in markup, mode


def test_demo_image_photo_uses_themed_placehold() -> None:
    mod = generator()
    data = brand("forno-e-brasa")
    demo = data["demo"]
    canvas = data["design"]["colors"]["canvas"]["hex"].lstrip("#").upper()
    primary = data["design"]["colors"]["primary"]["hex"].lstrip("#").upper()

    markup = mod.demo_image("photo", data, demo)

    assert "https://placehold.co/" in markup
    assert "Imagem de demonstração" in markup
    assert canvas in markup and primary in markup
    assert "base64" not in markup
    assert "data:image" not in markup


def test_demo_images_render_by_imagery_mode() -> None:
    # forno is `photo`: the demo sample is a themed placehold.
    manual = render("manual")
    assert "placehold.co" in manual
    assert "Imagem de demonstração" in manual

    # omnia is `abstract`: inline SVG, no external photo.
    abstract = render("manual", fixture="omnia")
    assert "Ilustração de demonstração" in abstract
    assert "https://placehold.co" not in abstract

    # Real mode keeps the v0.3 placeholder caption.
    real = generator().render_page("manual", real_brand(), "Manual")
    assert "https://placehold.co" in real
    assert "troque pelo asset real" in real


def test_demo_note_is_empty_in_real_mode() -> None:
    mod = generator()
    assert mod.render_page("blank", real_brand(), "X").count("data-demo-note") == 0
    assert "data-demo-note" in mod.render_page("blank", brand("brutalist"), "X")


def test_demo_single_cell_metric_uses_the_whole_string_as_value() -> None:
    data = brand("omnia")
    data["demo"]["Métrica 1"] = "99,9% de disponibilidade no trimestre"

    for fmt in EXPECTED_FORMATS:
        html = generator().render_page(fmt, data, "Omnia Labs")
        assert "[placeholder" not in html.lower(), fmt

    deck = generator().render_page("deck", data, "Omnia Labs")
    assert "99,9% de disponibilidade no trimestre" in deck
    assert "resultado do período" in deck

    # A single-cell metric may leave base/period empty; the KPI grid and the
    # data table must never render an empty <dt>, <p> or <td>.
    for fmt in ("onepage", "report", "app"):
        html = generator().render_page(fmt, data, "Omnia Labs")
        assert not re.search(r"<dt[^>]*>\s*</dt>", html), fmt
        assert not re.search(r"<td[^>]*>\s*</td>", html), fmt
        assert not re.search(r"<p[^>]*>\s*</p>", html), fmt
        assert "Resultado do período" in html, fmt
        if fmt in ("report", "app"):
            assert "período de demonstração" in html, fmt


def test_demo_labels_follow_the_brand_language() -> None:
    mod = generator()
    data = brand("forno-e-brasa")
    data["language"] = "en"
    data["demo"] = {
        **{key: value for key, value in data["demo"].items()},
        "Empresa": "North Studio",
        "Oferta": "A small-batch offer for the demo.",
        "Pessoa 1": "Rafa Nunes · partner",
        "Pessoa 2": "Bia Salles · manager",
        "Case": "North Studio opened a second shift for the demo.",
    }

    onepage = mod.render_page("onepage", data, "North Studio")
    assert "Demo · fictional content" in onepage
    assert 'data-demo-label="demo"' in onepage
    assert "Demonstração · conteúdo fictício" not in onepage
    errors = [
        item for item in checker().check_html(onepage) if item.startswith("ERROR")
    ]
    assert not errors, errors

    manual = mod.render_page("manual", data, "North Studio")
    assert "Demo image" in manual
    assert "Imagem de demonstração" not in manual


def test_demo_illustration_caption_follows_the_brand_language() -> None:
    data = brand("omnia")
    data["language"] = "en"
    manual = generator().render_page("manual", data, "Omnia Labs")
    assert "Demo illustration" in manual
    assert "Ilustração de demonstração" not in manual
    assert "Demo · fictional content" in manual


def test_demo_footer_has_a_neutral_location_and_one_label() -> None:
    report = render("report")
    assert "Cidade de demonstração" in report
    assert "São Paulo" not in report

    app = render("app")
    assert "Demonstração · v1.0" not in app
    assert "Demonstração · conteúdo fictício" in app
    assert app.count("Demonstração · conteúdo fictício") == 1


def test_demo_render_raises_when_a_placeholder_reaches_the_page() -> None:
    data = brand("omnia")
    data["demo"]["Métrica 2"] = "12 · [placeholder — complete] · no mês"

    try:
        generator().render_page("onepage", data, "Omnia Labs")
    except RuntimeError as exc:
        assert "[placeholder" in str(exc)
    else:
        raise AssertionError("demo render must reject a leaked [placeholder]")


def test_ai_ops_brand_has_no_food_specific_scaffolding() -> None:
    data = brand("omnia")
    forbidden = ("mesa", "pão", "forno", "salão", "jantar", "café da casa")

    for fmt in ("app", "brand-kit", "report"):
        html = generator().render_page(fmt, data, "Omnia Labs").lower()
        for word in forbidden:
            assert word not in html, f"{fmt} leaks {word!r} for an AI/ops brand"


def test_demo_drops_mid_string_placeholders_from_brand_scalars() -> None:
    data = brand("omnia")
    data["purpose"] = "Marca de bairro. [placeholder — complete]"
    data["persona"] = "Pessoas do bairro. [placeholder — complete]"
    data["territory"] = "Território claro. [placeholder — complete]"
    data["archetype"] = "Sábio [placeholder — complete]"
    data["voice"]["summary"] = "Fala direta. [placeholder — complete]"
    data["design"]["imagery"]["treatment"] = "Luz lateral. [placeholder — complete]"
    data["design"]["logo"]["notes"] = "Geometria aberta. [placeholder — complete]"
    data["design"]["colors"]["primary"]["note"] = "Cor de ação. [placeholder — complete]"

    for fmt in EXPECTED_FORMATS:
        html = generator().render_page(fmt, data, "Omnia Labs")
        assert "[placeholder" not in html.lower(), fmt

    manual = generator().render_page("manual", data, "Omnia Labs")
    assert "Uma marca em demonstração" in manual
    assert "Fala curta, concreta e sem superlativo." in manual
    assert "Geometria e proporção definidas na fase de logo." in manual
    assert "luz natural e recorte limpo" in manual


def test_real_mode_keeps_the_per_cell_kpi_placeholders() -> None:
    onepage = generator().render_page("onepage", real_brand(), "Forno & Brasa")
    assert "[00]" in onepage
    assert "[00%]" in onepage
    assert "[placeholder — rótulo]" in onepage

    report = generator().render_page("report", real_brand(), "Forno & Brasa")
    assert "[00]" in report
    assert "[00%]" in report
    assert "[placeholder — indicador]" in report
    assert "[placeholder — base e período]" in report


# ---------------------------------------------------------------------------
# Overwrite protection and CLI
# ---------------------------------------------------------------------------


def test_new_page_refuses_overwrite() -> None:
    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "page.html"
        generate("blank", target)
        before = target.read_text(encoding="utf-8")
        assert before

        try:
            generate("blank", target)
        except FileExistsError as exc:
            assert "--force" in str(exc)
        else:
            raise AssertionError("expected FileExistsError without force")
        assert target.read_text(encoding="utf-8") == before

        mod.new_page(
            "blank",
            FIXTURES / "forno-e-brasa.design.md",
            "Outro título",
            target,
            force=True,
        )
        forced = target.read_text(encoding="utf-8")
        assert forced != before
        assert "Outro título" in forced


def test_cli_missing_brand_exits_2() -> None:
    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        previous = os.getcwd()
        os.chdir(tmp)
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr):
                code = mod.main(
                    [
                        "--format",
                        "blank",
                        "--title",
                        "Sem marca",
                        "--out",
                        str(Path(tmp) / "blank.html"),
                    ]
                )
        finally:
            os.chdir(previous)

        message = stderr.getvalue()
        assert code == 2, message
        assert "Traceback" not in message
        assert "--brand" in message
        assert "DESIGN.md" in message


def test_cli_warns_when_design_md_has_no_content_row() -> None:
    mod = generator()
    with tempfile.TemporaryDirectory() as tmp:
        design = Path(tmp) / "DESIGN.md"
        design.write_text(
            (FIXTURES / "minimal.design.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = mod.main(
                [
                    "--brand",
                    str(design),
                    "--format",
                    "blank",
                    "--title",
                    "Sem conteúdo",
                    "--out",
                    str(Path(tmp) / "blank.html"),
                ]
            )
        message = stderr.getvalue()
        assert code == 0, message
        assert "no `Conteúdo` row; assuming demo" in message
        assert "| Conteúdo | real |" in message

        declared = design.read_text(encoding="utf-8").replace(
            "| Idioma | `pt-BR` |",
            "| Idioma | `pt-BR` |\n| Conteúdo | demo |",
        )
        design.write_text(declared, encoding="utf-8")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = mod.main(
                [
                    "--brand",
                    str(design),
                    "--format",
                    "blank",
                    "--title",
                    "Com conteúdo",
                    "--out",
                    str(Path(tmp) / "blank.html"),
                    "--force",
                ]
            )
        assert code == 0, stderr.getvalue()
        assert "no `Conteúdo` row" not in stderr.getvalue()


def test_render_shell_has_one_main_and_no_starter_sections():
    html = npg.render_shell("onepage", brand("forno-e-brasa"), "Prumo")
    assert html.count("<main") == 1
    assert 'data-composition="composed"' in html
    assert "hero-title" not in html
    assert "onepage:proof" not in html


def test_render_shell_keeps_deck_chrome_and_js():
    html = npg.render_shell("deck", brand("forno-e-brasa"), "Prumo")
    assert "be-deck-ui" in html
    assert "data-deck-next" in html
    assert "data-deck-counter" in html


def test_render_page_still_renders_the_starter():
    html = npg.render_page("onepage", brand("forno-e-brasa"), "Prumo")
    assert "onepage:proof" in html
    assert "data-composition=\"starter\"" in html


# ---------------------------------------------------------------------------
# Composition brief assembly (Task 6)
# ---------------------------------------------------------------------------

LANDING_YAML = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [hero-split, proof]
    content:
      hero-split:
        eyebrow: Operação de campo
        body: A operação inteira em uma tela.
        primary: Abrir o app
        primary_href: "app/index.html"
        secondary: Ver o método
        secondary_href: "#como-funciona"
      proof:
        title: O dia inteiro em números
        body: Números do caso com base e período.
"""

LANDING_WITHOUT_CONTENT = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [hero-split, proof]
"""

LANDING_WITHOUT_BLOCKS = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
"""

LANDING_WITH_RECIPE_YAML = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    recipe: showcase
    blocks: [hero-split, proof]
    content:
      hero-split:
        eyebrow: Operação de campo
        body: A operação inteira em uma tela.
        primary: Abrir o app
        primary_href: "app/index.html"
        secondary: Ver o método
        secondary_href: "#como-funciona"
      proof:
        title: O dia inteiro em números
        body: Números do caso com base e período.
"""

LANDING_WITH_BAD_RECIPE_YAML = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    recipe: does-not-exist
    blocks: [hero-split, proof]
    content:
      hero-split:
        eyebrow: Operação de campo
        body: A operação inteira em uma tela.
        primary: Abrir o app
        primary_href: "app/index.html"
        secondary: Ver o método
        secondary_href: "#como-funciona"
      proof:
        title: O dia inteiro em números
        body: Números do caso com base e período.
"""

MULTI_YAML = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [hero-split]
    content:
      hero-split:
        eyebrow: Operação
        body: Corpo
        primary: Abrir
        primary_href: "ordem.html"
        secondary: Ver
        secondary_href: "equipe.html"
  - role: app
    format: app
    file: app/index.html
    title: Despacho
    nav: Despacho
    blocks: [app-board]
    content:
      app-board:
        title: Ordens de hoje
"""

MANUAL_BRIEF_YAML = """
type: application
signature: "Board de quadras <turno> & conflito visível"
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [hero-split]
    interactions: [open-app]
  - role: app
    format: app
    file: app/index.html
    title: Despacho <script>
    nav: Despacho
    blocks: [app-board]
    interactions: [assign-crew, change-status]
"""

APPLICATION_YAML = """
type: application
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [hero-split]
    content:
      hero-split:
        eyebrow: Operação
        body: Corpo
        primary: Abrir
        primary_href: "ordem.html"
        secondary: Ver
        secondary_href: "equipe.html"
  - role: app
    format: app
    file: app/index.html
    title: Despacho
    nav: Despacho
    blocks: [app-board]
    content:
      app-board:
        title: Ordens de hoje
  - role: app
    format: app
    file: app/ordem.html
    title: Ordem
    nav: Ordem
    blocks: [app-board]
    content:
      app-board:
        title: Detalhe da ordem
  - role: app
    format: app
    file: app/equipe.html
    title: Equipe
    nav: Equipe
    blocks: [app-board]
    content:
      app-board:
        title: Equipe do turno
"""

SURFACE_YAML = """
type: surface
pages:
  - role: surface
    format: app
    file: app/index.html
    title: Fila do dia
    nav: Fila
    blocks: [app-board]
"""

SINGLE_APPLICATION_YAML = """
type: application
pages:
  - role: app
    format: app
    file: app/index.html
    title: Despacho
    nav: Despacho
"""

CUSTOM_APPLICATION_YAML = """
type: application
pages:
  - role: app
    format: app
    file: app/index.html
    title: Despacho
    nav: Despacho
    blocks: [custom]
"""

WHITESPACE_DECK_YAML = """
type: formats
pages:
  - role: deck
    format: deck
    file: deck.html
    title: Prumo
    nav: Deck
    blocks: [deck-quote]
    content:
      deck-quote:
        quote: "   "
        author: Prumo
"""

APPLICATION_WITHOUT_APP_YAML = """
type: application
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [hero-split]
"""


def write_brief(tmp_path, yaml_text, name="BRIEF.md"):
    path = tmp_path / name
    path.write_text(
        f"# BRIEF\n\n```yaml\n{yaml_text.strip()}\n```\n",
        encoding="utf-8",
    )
    return path


def test_render_blueprint_assembles_blocks(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_YAML))
    page = composition.page_for(brief, "index.html")
    html = npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    assert 'data-block="hero-split"' in html
    assert "<h1" in html
    assert "Prumo" in html
    assert "data-scaffold" not in html


def test_blueprint_missing_content_marks_scaffold(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_WITHOUT_CONTENT))
    html = npg.render_blueprint(composition.page_for(brief, "index.html"), brief, brand("forno-e-brasa"))
    assert "data-scaffold" in html


def test_blueprint_empty_blocks_marks_scaffold(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_WITHOUT_BLOCKS))
    html = npg.render_blueprint(composition.page_for(brief, "index.html"), brief, brand("forno-e-brasa"))
    assert "data-scaffold" in html


def test_page_recipe_overrides_format_default(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_WITH_RECIPE_YAML))
    page = composition.page_for(brief, "index.html")
    assert page.recipe == "showcase"
    html = npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    assert 'data-recipe="showcase"' in html
    assert "be-container--full" in html


def test_page_recipe_unknown_is_rejected(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_WITH_BAD_RECIPE_YAML))
    page = composition.page_for(brief, "index.html")
    try:
        npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    except ValueError as exc:
        assert "does-not-exist" in str(exc)
    else:
        raise AssertionError("unknown page recipe must raise ValueError")


def test_no_page_recipe_keeps_format_default(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_YAML))
    page = composition.page_for(brief, "index.html")
    assert page.recipe is None
    html = npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    assert 'data-recipe="launch"' in html


def test_cli_brief_requires_page_when_multiple(tmp_path):
    brief = write_brief(tmp_path, MULTI_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "out.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main(["--brand", str(design), "--brief", str(brief), "--out", str(out)])
    assert code == 2
    assert "--page" in stderr.getvalue()


def test_cli_starter_keeps_old_output(tmp_path):
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "onepage.html"
    code = npg.main(["--brand", str(design), "--format", "onepage", "--starter",
                     "--title", "Prumo", "--out", str(out), "--force"])
    assert code == 0
    assert 'data-composition="starter"' in out.read_text(encoding="utf-8")


def test_blueprint_unknown_block_raises(tmp_path):
    bad_yaml = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [does-not-exist]
"""
    brief = composition.load_brief(write_brief(tmp_path, bad_yaml))
    page = composition.page_for(brief, "index.html")
    try:
        npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    except blocks.BlockError as exc:
        assert "does-not-exist" in str(exc)
    else:
        raise AssertionError("unknown block must raise BlockError")


def test_blueprint_duplicate_block_names_raise_with_custom_route(tmp_path):
    duplicate_yaml = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
    blocks: [hero-split, hero-split]
"""
    brief = composition.load_brief(write_brief(tmp_path, duplicate_yaml))
    page = composition.page_for(brief, "index.html")
    try:
        npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    except blocks.BlockError as exc:
        assert "hero-split" in str(exc)
        assert "duplicate" in str(exc).lower()
        assert "custom" in str(exc)
    else:
        raise AssertionError("duplicate block names must raise BlockError")


def test_cli_brief_format_mismatch_exits_2(tmp_path):
    brief = write_brief(tmp_path, LANDING_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "out.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main(["--brand", str(design), "--brief", str(brief),
                         "--format", "deck", "--out", str(out)])
    assert code == 2
    assert "--format" in stderr.getvalue()


def test_cli_brief_application_without_app_exits_2(tmp_path):
    brief = write_brief(tmp_path, APPLICATION_WITHOUT_APP_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "out.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main(["--brand", str(design), "--brief", str(brief),
                         "--out", str(out)])
    assert code == 2


def test_cli_brief_page_selects_right_page(tmp_path):
    brief = write_brief(tmp_path, MULTI_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "app" / "index.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main(["--brand", str(design), "--brief", str(brief),
                         "--page", "app/index.html", "--out", str(out), "--force"])
    assert code == 0, stderr.getvalue()
    html = out.read_text(encoding="utf-8")
    assert "Despacho" in html
    assert 'data-block="app-board"' in html


def test_cli_brief_rejects_a_renamed_file_destination(tmp_path):
    brief = write_brief(tmp_path, MULTI_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "despacho.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main([
            "--brand", str(design), "--brief", str(brief),
            "--page", "app/index.html", "--out", str(out), "--force",
        ])
    assert code == 2
    assert "app/index.html" in stderr.getvalue()
    assert not out.exists()


def test_cli_brief_out_writes(tmp_path):
    brief = write_brief(tmp_path, LANDING_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "index.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main(["--brand", str(design), "--brief", str(brief),
                         "--out", str(out)])
    assert code == 0, stderr.getvalue()
    html = out.read_text(encoding="utf-8")
    assert 'data-block="hero-split"' in html
    assert 'data-composition="composed"' in html


def test_render_blueprint_sets_experience(tmp_path):
    app_brief = composition.load_brief(write_brief(tmp_path, APPLICATION_YAML, name="APP.md"))
    landing = composition.page_for(app_brief, "index.html")
    app_page = composition.page_for(app_brief, "app/index.html")
    landing_html = npg.render_blueprint(landing, app_brief, brand("forno-e-brasa"))
    app_html = npg.render_blueprint(app_page, app_brief, brand("forno-e-brasa"))
    assert 'data-experience="formats"' in landing_html
    assert 'data-experience="application"' in app_html
    surface_brief = composition.load_brief(write_brief(tmp_path, SURFACE_YAML, name="SURFACE.md"))
    surface_page = composition.page_for(surface_brief, "app/index.html")
    surface_html = npg.render_blueprint(surface_page, surface_brief, brand("forno-e-brasa"))
    assert 'data-experience="surface"' in surface_html
    assert 'data-experience="application"' not in surface_html


def _render_application_page(tmp_path, file="app/ordem.html"):
    brief = composition.load_brief(write_brief(tmp_path, APPLICATION_YAML))
    page = composition.page_for(brief, file)
    return npg.render_blueprint(page, brief, brand("forno-e-brasa"))


def test_app_nav_links_sibling_pages(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, APPLICATION_YAML))
    page = composition.page_for(brief, "app/index.html")
    html = npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    assert 'href="ordem.html"' in html
    assert 'href="equipe.html"' in html
    assert 'aria-current="page"' in html
    assert 'data-experience="application"' in html


def test_app_topbar_uses_brief_links(tmp_path):
    html = _render_application_page(tmp_path)
    header = re.search(r"<header\b.*?</header>", html, re.S)
    assert header is not None
    navs = re.findall(r"<nav\b.*?</nav>", header.group(0), re.S)
    assert len(navs) == 2, "the shell header renders desktop and mobile navs"
    for nav in navs:
        # Both topbar navs list the same app pages as the sidebar, with hrefs
        # relative to the page being rendered (app/ordem.html).
        assert 'href="index.html"' in nav
        assert 'href="ordem.html"' in nav
        assert 'href="equipe.html"' in nav
        assert ">Despacho</a>" in nav
        assert ">Ordem</a>" in nav
        assert ">Equipe</a>" in nav
        # No stale static APP_NAV fragments in the topbar.
        assert 'href="#conteudo"' not in nav
        assert 'href="#lista"' not in nav


def test_app_topbar_marks_only_current_page(tmp_path):
    html = _render_application_page(tmp_path)
    header = re.search(r"<header\b.*?</header>", html, re.S)
    assert header is not None
    navs = re.findall(r"<nav\b.*?</nav>", header.group(0), re.S)
    assert len(navs) == 2, "the shell header renders desktop and mobile navs"
    for nav in navs:
        assert nav.count('aria-current="page"') == 1
        assert re.search(r'<a href="ordem\.html"[^>]*aria-current="page"', nav)
        assert not re.search(r'<a href="index\.html"[^>]*aria-current', nav)
        assert not re.search(r'<a href="equipe\.html"[^>]*aria-current', nav)
        # The current link is the current file, not always the first item.
        assert nav.index('href="ordem.html"') > nav.index('href="index.html"')

    aside = re.search(r"<aside\b.*?</aside>", html, re.S)
    assert aside is not None
    assert aside.group(0).count('aria-current="page"') == 1
    assert re.search(r'<a href="ordem\.html"[^>]*aria-current="page"', aside.group(0))

    # Desktop topbar, mobile disclosure and sidebar each mark the current page.
    assert html.count('aria-current="page"') == 3


def test_app_topbar_default_without_brief():
    html = npg.render_shell("app", brand("forno-e-brasa"), "Prumo")
    header = re.search(r"<header\b.*?</header>", html, re.S)
    assert header is not None
    navs = re.findall(r"<nav\b.*?</nav>", header.group(0), re.S)
    assert len(navs) == 2
    for nav in navs:
        assert 'href="#conteudo"' in nav
        assert 'href="#lista"' in nav
        assert 'aria-current="page"' in nav


def test_app_topbar_surface_keeps_default_nav(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, SURFACE_YAML))
    page = composition.page_for(brief, "app/index.html")
    html = npg.render_blueprint(page, brief, brand("forno-e-brasa"))
    header = re.search(r"<header\b.*?</header>", html, re.S)
    assert header is not None
    assert 'href="#conteudo"' in header.group(0)
    assert 'href="#lista"' in header.group(0)
    assert 'href="index.html"' not in header.group(0)


def test_app_nav_links_are_relative_to_the_current_page(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, APPLICATION_YAML, name="APP.md"))
    nav = npg.render_app_nav(brief, "app/ordem.html")
    assert 'href="index.html"' in nav
    assert 'href="equipe.html"' in nav
    assert re.search(r'<a href="ordem\.html"[^>]*aria-current="page"', nav)
    assert nav.count('aria-current="page"') == 1
    assert not re.search(r'<a href="equipe\.html"[^>]*aria-current', nav)
    assert ">Despacho</a>" in nav


def test_manual_includes_brief_summary(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, APPLICATION_YAML))
    html = npg.render_page("manual", brand("forno-e-brasa"), "Manual", brief=brief)
    assert "Composição e aplicação" in html
    assert "Despacho" in html
    assert "[placeholder" not in html


def test_manual_composition_summary_lists_interactions_and_escapes(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, MANUAL_BRIEF_YAML))
    html = npg.render_page("manual", brand("forno-e-brasa"), "Manual", brief=brief)
    assert "assign-crew" in html and "change-status" in html
    assert "open-app" in html
    assert "Despacho &lt;script&gt;" in html
    assert "Despacho <script>" not in html
    assert "Board de quadras &lt;turno&gt; &amp; conflito visível" in html
    assert "Board de quadras <turno>" not in html
    assert "Enquadramento: formato app" in html
    assert "Assinatura: formato app" not in html


def test_manual_composition_section_without_brief_names_route_and_formats():
    html = npg.render_page("manual", brand("forno-e-brasa"), "Manual")
    section = re.search(
        r'<h2 id="composicao"[^>]*>Composição e aplicação</h2>(.*?)</section>',
        html,
        re.S,
    )
    assert section is not None, "manual needs the composition section"
    assert "rota" in section.group(1)
    assert "formatos" in section.group(1)


def test_app_shell_without_brief_keeps_default_nav_and_marks_surface():
    html = npg.render_shell("app", brand("forno-e-brasa"), "Prumo")
    aside = re.search(r"<aside\b.*?</aside>", html, re.S)
    assert aside is not None
    assert 'href="#conteudo"' in aside.group(0)
    assert 'data-experience="surface"' in html
    assert 'data-experience="formats"' not in html


def test_new_shell_writes_shell_marker(tmp_path):
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "shell.html"
    path = npg.new_shell("onepage", design, "Prumo", out)
    html = path.read_text(encoding="utf-8")
    assert 'data-composition="shell"' in html
    assert html.count("<main") == 1


def test_cli_default_is_shell_without_starter(tmp_path):
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "onepage.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main(["--brand", str(design), "--format", "onepage",
                         "--title", "Prumo", "--out", str(out)])
    assert code == 0, stderr.getvalue()
    assert 'data-composition="shell"' in out.read_text(encoding="utf-8")


def test_cli_no_brief_app_is_a_surface_with_default_nav(tmp_path):
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "app.html"
    code = npg.main([
        "--brand", str(design), "--format", "app", "--title", "Prumo",
        "--out", str(out),
    ])
    assert code == 0
    html = out.read_text(encoding="utf-8")
    assert 'data-experience="surface"' in html
    assert 'data-composition="shell"' in html
    assert 'href="#conteudo"' in html


def test_cli_brief_with_manual_renders_summary(tmp_path):
    brief = write_brief(tmp_path, APPLICATION_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "manual.html"
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        code = npg.main(["--brand", str(design), "--format", "manual",
                         "--brief", str(brief), "--title", "Manual",
                         "--out", str(out)])
    assert code == 0, stderr.getvalue()
    html = out.read_text(encoding="utf-8")
    assert "Composição e aplicação" in html
    assert "Despacho" in html
    assert "[placeholder" not in html


def test_new_composition_refuses_overwrite_without_force(tmp_path):
    brief = write_brief(tmp_path, LANDING_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = tmp_path / "index.html"
    first = npg.new_composition(brief, "index.html", design, out)
    assert first.is_file()
    try:
        npg.new_composition(brief, "index.html", design, out)
    except FileExistsError as exc:
        assert "--force" in str(exc)
    else:
        raise AssertionError("expected FileExistsError without force")


def test_generated_one_page_application_with_duplicate_self_links_fails(tmp_path):
    brief_path = write_brief(tmp_path, SINGLE_APPLICATION_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = npg.new_composition(
        brief_path, "app/index.html", design, tmp_path
    )

    findings = checking.check_page(
        out, strict=True, brief=brief_path, root=tmp_path
    )

    assert any(
        item.startswith("ERROR") and "[application]" in item
        for item in findings
    ), findings


def test_generated_application_with_two_distinct_sibling_targets_passes(tmp_path):
    brief_path = write_brief(tmp_path, APPLICATION_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    brief = composition.load_brief(brief_path)
    for planned in brief.pages:
        if planned.role != "app":
            continue
        out = npg.new_composition(brief_path, planned.file, design, tmp_path)
        findings = checking.check_page(out, brief=brief_path, root=tmp_path)
        assert not any("[application]" in item for item in findings), findings


def test_whitespace_only_block_content_fails_generator_to_checker(tmp_path):
    brief_path = write_brief(tmp_path, WHITESPACE_DECK_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = npg.new_composition(brief_path, "deck.html", design, tmp_path)

    findings = checking.check_page(out, brief=brief_path, root=tmp_path)

    assert any(
        item.startswith("ERROR") and "[scaffold]" in item and "quote" in item
        for item in findings
    ), findings


def test_custom_only_application_fails_generator_to_checker(tmp_path):
    brief_path = write_brief(tmp_path, CUSTOM_APPLICATION_YAML)
    design = FIXTURES / "forno-e-brasa.design.md"
    out = npg.new_composition(brief_path, "app/index.html", design, tmp_path)

    findings = checking.check_page(out, brief=brief_path, root=tmp_path)

    assert any(
        item.startswith("ERROR") and "[scaffold]" in item and "custom" in item
        for item in findings
    ), findings


def test_render_blueprint_preserves_literal_placeholders_in_copy(tmp_path):
    yaml_text = LANDING_YAML.replace(
        "body: A operação inteira em uma tela.",
        'body: "Manter {{TITLE}} e {{C_BODY}} literais."',
    )
    brief = composition.load_brief(write_brief(tmp_path, yaml_text))
    planned = composition.page_for(brief, "index.html")

    html = npg.render_blueprint(planned, brief, brand("forno-e-brasa"))

    assert "Manter {{TITLE}} e {{C_BODY}} literais." in html


if __name__ == "__main__":
    import inspect
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                if "tmp_path" in inspect.signature(fn).parameters:
                    with tempfile.TemporaryDirectory() as tmp:
                        fn(Path(tmp))
                else:
                    fn()
            except Exception as exc:  # noqa: BLE001 - stdlib runner reports every failure
                failures += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    raise SystemExit(1 if failures else 0)

"""Contract tests for the brand-engine v2 skeletons and base shell.

These tests pin the v2 expectations Task 7 relies on: semantic tokens only
(no palette utilities or bare hex), Iconify/Chart.js/placehold examples where
the format needs them, the manual's new sections, the conditional gradient
slot, and the shared shell rules.

Run with pytest (``python3 -m pytest
skills/brand-engine/tests/test_skeletons.py``) or directly with Python when
pytest is unavailable
(``python3 skills/brand-engine/tests/test_skeletons.py``).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SKELETONS = ASSETS / "skeletons"

HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")


def read(name: str) -> str:
    path = SKELETONS / name
    assert path.is_file(), f"missing skeleton: {path}"
    return path.read_text(encoding="utf-8")


def test_onepage_uses_v2_tokens_and_icons() -> None:
    page = read("onepage.html")
    for needle in ("bg-surface", "text-fg-muted", "iconify-icon"):
        assert needle in page, f"onepage.html is missing {needle!r}"
    # The toggle moved into the recipe header partial; the skeleton carries
    # {{HEADER}} and the partial carries {{THEME_TOGGLE}}.
    assert any(
        marker in page
        for marker in ("{{THEME_TOGGLE}}", "{{HEADER}}", "data-theme-toggle")
    ), "onepage.html is missing the theme toggle"
    assert "bg-blue-" not in page, "onepage.html still uses a palette utility"
    hexes = HEX_RE.findall(page)
    assert not hexes, f"onepage.html hardcodes hex colours: {hexes}"


def test_report_has_chart_and_feedback() -> None:
    page = read("report.html")
    assert re.search(r"<canvas[^>]*\bid=\"[^\"]+\"", page), "report.html needs a canvas with an id"
    assert "BrandCharts" in page, "report.html needs a BrandCharts example"
    assert (
        ("bg-success-soft" in page and "text-success" in page)
        or "bg-info-soft" in page
    ), "report.html needs a feedback state using v2 feedback tokens"


def test_deck_uses_7xl_or_8xl() -> None:
    page = read("deck.html")
    assert "@5xl:text-7xl" in page or "@5xl:text-8xl" in page, (
        "deck.html needs a hero-size step (@5xl:text-7xl or @5xl:text-8xl)"
    )


def test_social_uses_image_sample_slot() -> None:
    page = read("social.html")
    assert "{{SOCIAL_IMAGE}}" in page, (
        "social.html needs the {{SOCIAL_IMAGE}} slot so the generator can honor imagery.mode"
    )
    assert "placehold.co" not in page, (
        "social.html must not hardcode a placeholder URL; the generator builds it from brand colours"
    )


def test_manual_has_new_sections() -> None:
    page = read("manual.html")
    headings = re.findall(r"<h[23][^>]*>(.*?)</h[23]>", page, flags=re.S)
    plain = [re.sub(r"<[^>]+>", "", heading).strip().lower() for heading in headings]
    for word in (
        "feedback",
        "gráficos",
        "ícones",
        "imagem",
        "componentes",
        "composição",
        "aplicações",
    ):
        assert any(word in heading for heading in plain), (
            f"manual.html has no heading for {word!r}"
        )
    for placeholder in (
        "{{VOICE_SUMMARY}}",
        "{{VOICE_RULES}}",
        "{{FEEDBACK_CARDS}}",
        "{{CHART_SWATCHES}}",
        "{{ICON_SAMPLES}}",
        "{{IMAGE_SAMPLE}}",
        "{{SPACING_UNIT}}",
        "{{SPACING_ROWS}}",
        "{{COMPOSITION_RULES}}",
        "{{ICONIFY_SCRIPT}}",
        "{{CHART_SCRIPT}}",
    ):
        assert placeholder in page, f"manual.html is missing {placeholder}"

    assert 'href="brand-kit.html"' in page, (
        "manual.html must link to the brand-kit as the living proof"
    )
    assert "{{APPLICATION_CARDS}}" not in page, (
        "manual.html no longer renders the removed {{APPLICATION_CARDS}} slot"
    )


def test_manual_has_gradient_placeholder() -> None:
    page = read("manual.html")
    assert "{{GRADIENT_SECTION}}" in page, "manual.html needs the {{GRADIENT_SECTION}} slot"
    without_slot = page.replace("{{GRADIENT_SECTION}}", "")
    assert "bg-grad-brand" not in without_slot, (
        "manual.html hardcodes bg-grad-brand outside {{GRADIENT_SECTION}}"
    )


def test_theme_template_has_band_link_rule() -> None:
    css = (ASSETS / "theme-template.css").read_text(encoding="utf-8")
    assert "--b-band-accent" in css, "theme.css must style links on band surfaces"
    assert re.search(r"\.bg-band\s+a\b", css), "band link rule is missing"


def test_app_has_landmarks_and_navigation() -> None:
    page = read("app.html")
    assert 'data-format="app"' in page, 'app.html needs data-format="app"'
    assert page.count("<main") == 1, "app.html needs exactly one <main>"
    assert 'id="conteudo"' in page, "app.html needs the skip-link target"
    assert "be-skip" in page, "app.html needs the skip link"
    assert re.search(r'<nav[^>]*\baria-label="[^"]+"', page), (
        "app.html needs a labelled <nav> for the sidebar"
    )
    assert 'data-region="topbar"' in page, "app.html needs the topbar marker"
    assert 'data-region="sidebar"' in page, "app.html needs the sidebar marker"
    assert (
        'data-region="mobile-menu"' in page or "{{HEADER}}" in page
    ), "app.html needs the mobile menu (rendered by the shell header partial)"
    assert page.count("<h1") == 1, "app.html needs exactly one <h1>"
    assert 'data-format="app"' in page
    hexes = HEX_RE.findall(page)
    assert not hexes, f"app.html hardcodes hex colours: {hexes}"
    assert "bg-blue-" not in page, "app.html still uses a palette utility"


def test_app_has_table_and_states() -> None:
    page = read("app.html")
    assert re.search(r"<table[^>]*>", page), "app.html needs a table"
    assert "<caption" in page, "app.html table needs a <caption>"
    assert "<th" in page and 'scope="col"' in page, "app.html needs header cells"
    assert 'data-state="empty"' in page, "app.html needs an empty state"
    assert 'data-state="loading"' in page, "app.html needs a loading state"
    assert 'data-state="error"' in page, "app.html needs an error state"
    assert "animate-pulse" in page, "app.html needs a loading skeleton"
    assert 'role="status"' in page, "the loading state needs role=status"
    assert "<dialog" in page, "app.html needs a modal <dialog>"
    assert "<form" in page, "app.html needs a form"


def test_app_has_no_product_flavor() -> None:
    page = read("app.html")
    assert "data-flavor" not in page, "app.html must not carry a product flavor"
    assert "flavor" not in page, "app.html must not mention flavor"
    assert "gc-" not in page, "app.html must not use v1 gc- classes"


def test_brand_kit_has_required_sections() -> None:
    page = read("brand-kit.html")
    assert 'data-format="brand-kit"' in page, 'brand-kit.html needs data-format="brand-kit"'
    assert page.count("<main") == 1, "brand-kit.html needs exactly one <main>"
    assert page.count("<h1") == 1, "brand-kit.html needs exactly one <h1>"

    labelled = re.findall(r'<section[^>]*\baria-labelledby="([^"]+)"', page)
    assert labelled, "brand-kit.html sections need aria-labelledby"
    ids = set(re.findall(r'id="([^"]+)"', page))
    for section_id in labelled:
        assert section_id in ids, f"aria-labelledby points at missing id {section_id!r}"

    headings = re.findall(r"<h[23][^>]*>(.*?)</h[23]>", page, flags=re.S)
    plain = [re.sub(r"<[^>]+>", "", heading).strip().lower() for heading in headings]
    for word in (
        "logo",
        "cores",
        "feedback",
        "gráficos",
        "tipografia",
        "ícones",
        "imagem",
        "componentes",
        "aplicações",
    ):
        assert any(word in heading for heading in plain), (
            f"brand-kit.html has no heading for {word!r}"
        )


def test_brand_kit_has_mini_cases() -> None:
    page = read("brand-kit.html")
    for case in ("onepage", "report", "deck", "app", "social"):
        assert f'data-case="{case}"' in page, (
            f"brand-kit.html is missing the {case} mini case"
        )


def test_brand_kit_has_theme_toggle() -> None:
    page = read("brand-kit.html")
    # The toggle lives in the recipe header partial the skeleton includes.
    assert any(
        marker in page
        for marker in ("{{THEME_TOGGLE}}", "{{HEADER}}", "data-theme-toggle")
    ), "brand-kit.html is missing the theme toggle"


def test_shell_header_carries_the_app_mobile_menu() -> None:
    shell = (ASSETS / "partials" / "header-shell.html").read_text(encoding="utf-8")
    assert 'data-region="mobile-menu"' in shell, (
        "header-shell.html needs the app mobile menu marker"
    )
    assert "data-nav-disclosure" in shell, "header-shell.html needs the 375px disclosure"
    assert re.search(r'<nav[^>]*\baria-label="[^"]+"', shell), (
        "header-shell.html needs a labelled nav"
    )


def test_brand_kit_uses_icons_and_image_placeholder() -> None:
    page = read("brand-kit.html")
    assert "{{ICON_SAMPLES}}" in page, (
        "brand-kit.html needs the {{ICON_SAMPLES}} placeholder in the icons section"
    )
    assert "{{KIT_COMPONENT_SAMPLES}}" in page, (
        "brand-kit.html needs the {{KIT_COMPONENT_SAMPLES}} placeholder in the components section"
    )
    assert "{{IMAGE_SAMPLE}}" in page, (
        "brand-kit.html needs the {{IMAGE_SAMPLE}} placeholder in the imagery section"
    )
    hexes = HEX_RE.findall(page)
    assert not hexes, f"brand-kit.html hardcodes hex colours: {hexes}"
    assert "bg-blue-" not in page, "brand-kit.html still uses a palette utility"
    assert "bg-grad-brand" not in page, "brand-kit.html must not invent a gradient"


def test_brand_kit_chart_uses_demo_tokens() -> None:
    page = read("brand-kit.html")
    for token in (
        "{{DEMO_CHART_LABELS}}",
        "{{DEMO_CHART_SERIES}}",
        "{{DEMO_CHART_DATA}}",
    ):
        assert token in page, f"brand-kit.html is missing {token}"
    assert "beginAtZero: true" in page, (
        "the kit chart must start the y-axis at zero for the demo series"
    )
    assert "Jan" not in page, "the kit chart must not hardcode the month labels"
    assert "38, 45, 42, 58, 66" not in page, (
        "the kit chart must not hardcode the old example series"
    )


def test_base_table_caption_has_breathing_room() -> None:
    base = (ASSETS / "base.html").read_text(encoding="utf-8")
    assert "padding: 12px 16px 8px" in base, (
        "the table caption must align with the th/td padding"
    )


def test_skeleton_copy_points_at_design_md_not_brand_json() -> None:
    for name in ("manual.html", "brand-kit.html"):
        page = read(name)
        assert "brand.json" not in page, (
            f"{name} must send the reader to DESIGN.md, not the retired brand.json"
        )

    manual = read("manual.html")
    assert "| Aceite | true |" in manual and "DESIGN.md" in manual, (
        "manual.html must record approval as | Aceite | true | in DESIGN.md"
    )


def test_every_skeleton_has_logo_breathing_comment() -> None:
    pages = sorted(SKELETONS.glob("*.html"))
    assert pages, "no skeletons found"
    for path in pages:
        text = path.read_text(encoding="utf-8")
        assert "área de respiro = S" in text, (
            f"{path.name} is missing the logo breathing-area comment"
        )


def test_every_skeleton_declares_the_content_mode() -> None:
    pages = sorted(SKELETONS.glob("*.html"))
    assert pages, "no skeletons found"
    for path in pages:
        text = path.read_text(encoding="utf-8")
        assert 'data-content="{{CONTENT}}"' in text, (
            f"{path.name} must mark <body data-content> with the content mode"
        )


def test_skeletons_and_partials_hold_no_literal_placeholders() -> None:
    """Demo mode has zero placeholders, so the templates carry tokens, not copy."""

    pages = sorted(SKELETONS.glob("*.html")) + sorted(
        (ASSETS / "partials").glob("*.html")
    )
    assert pages, "no skeleton or partial found"
    for path in pages:
        text = path.read_text(encoding="utf-8")
        assert "[placeholder" not in text.lower(), (
            f"{path.name} still hardcodes a [placeholder]; use a demo token"
        )


def test_every_footer_renders_the_demo_note_slot() -> None:
    for path in sorted((ASSETS / "partials").glob("footer-*.html")):
        text = path.read_text(encoding="utf-8")
        assert "{{DEMO_NOTE}}" in text, f"{path.name} has no {{DEMO_NOTE}} slot"


if __name__ == "__main__":
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
            else:
                print(f"PASS {name}")
    raise SystemExit(1 if failures else 0)

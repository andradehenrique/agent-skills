"""Tests for the DESIGN.md-fed brand model, validation and theme compilation.

Run directly with Python (pytest is unavailable):

    python3 skills/brand-engine/tests/test_build_theme.py
"""

from __future__ import annotations

import contextlib
import copy
import inspect
import io
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SAMPLE_BRAND = FIXTURES / "forno-e-brasa.design.md"
SAMPLE_DESIGN = FIXTURES / "minimal.design.md"
# Real migration sources (v2 brand.json). Only the migration/build tests read
# them; every other helper consumes the DESIGN.md fixtures.
OMNIA_BRAND_JSON = FIXTURES / "omnia.brand.json"
REBS_BRAND_JSON = FIXTURES / "rebs.brand.json"

sys.path.insert(0, str(SCRIPTS))

try:  # RED phase: the v2 parser does not exist yet.
    import build_theme as bt
except ImportError as exc:  # pragma: no cover - only on the first red run
    bt = None  # type: ignore[assignment]
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

import design_md as dm  # noqa: E402


def builder():
    assert bt is not None, f"build_theme not defined ({IMPORT_ERROR})"
    return bt


def fixture(name: str) -> Path:
    return FIXTURES / f"{name}.design.md"


def brand_data(name: str = "forno-e-brasa") -> dict[str, Any]:
    """Mutable v2 dict for validation/compilation tests, from DESIGN.md.

    ``design_md.load_design(...).brand`` is the lossless reconstruction the
    production path consumes: voice, colour names/notes, type
    weight/tracking/case, custom radius and named gradient stops all survive
    the round-trip via the front matter and the prose tables.
    """
    return dm.load_design(fixture(name)).brand


def expect_error(
    mutate: Callable[[dict[str, Any]], None],
    *needles: str,
    name: str = "forno-e-brasa",
) -> str:
    """Apply ``mutate`` to a fixture copy and assert the v2 model rejects it.

    Validation is exercised on the v2 dict directly (``_build_model``) so the
    checks stay meaningful regardless of the DESIGN.md serialization layer.
    """

    mod = builder()
    data = copy.deepcopy(brand_data(name))
    mutate(data)
    try:
        mod._build_model(data)
    except mod.BrandError as exc:
        message = str(exc)
    else:
        raise AssertionError(f"expected BrandError for {name}: {mutate}")
    for needle in needles:
        assert needle.lower() in message.lower(), (needle, message)
    return message


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def test_loads_v2_brand() -> None:
    mod = builder()
    data = mod.load_brand(SAMPLE_DESIGN)

    assert data["version"] == 2
    assert data["design"]["colors"]["primary"]["hex"] == "#1D3FFF"
    # optional blocks are defaults-filled by normalize_brand
    assert data["design"]["feedback"] == "auto"
    assert data["design"]["theme"]["modes"] == ["light", "dark"]

    model = mod._build_model(brand_data())
    assert model.name == "Forno & Brasa"
    assert model.purpose.startswith("Levar pizza")
    assert model.persona and model.territory and model.archetype == "O Criador"
    assert model.attributes == ("rústico", "caloroso", "direto", "artesanal")
    assert model.lookup["brasa"].hex == "#A6402F"
    assert model.lookup["brasa"].role == "primary"
    assert {color.role for color in model.colors} == {
        "canvas",
        "surface",
        "ink",
        "primary",
        "accent",
        "support",
    }


def test_loads_varied_fixtures() -> None:
    mod = builder()
    for name in ("brutalist", "luxury"):
        model = mod._build_model(brand_data(name))
        assert model.name
        assert model.colors
        assert model.unit in (4, 8)


def test_applies_defaults() -> None:
    mod = builder()
    data = brand_data()

    data["design"].pop("feedback")
    data["design"].pop("charts")
    data["design"].pop("icons")
    data["design"].pop("imagery")
    data["design"]["shape"].pop("shadows")

    model = mod._build_model(data)

    assert model.feedback == "auto"
    assert model.charts == "auto"
    assert model.shadows == "soft"
    assert model.icons == {"family": "fluent", "size": 16}
    assert model.imagery == {"mode": "abstract", "treatment": ""}


def test_voice_is_optional_with_defaults() -> None:
    mod = builder()
    data = brand_data()
    data.pop("voice")

    model = mod._build_model(data)

    assert model.voice == {
        "summary": "[placeholder — resumo da voz]",
        "principles": [],
        "avoid": [],
        "person": "você",
        "emoji": "none",
    }


def test_rejects_invalid_voice() -> None:
    expect_error(lambda d: d["voice"].__setitem__("emoji", "always"), "none", "social-only")
    expect_error(lambda d: d["voice"].__setitem__("principles", [1, 2]), "principles")
    expect_error(lambda d: d["voice"].pop("summary"), "summary")


# ---------------------------------------------------------------------------
# Version and colour roles
# ---------------------------------------------------------------------------


def test_rejects_v1_brand() -> None:
    expect_error(lambda d: d.__setitem__("version", 1), "version must be 2")
    expect_error(lambda d: d.pop("version"), "version must be 2")


def test_rejects_v1_color_shape() -> None:
    expect_error(
        lambda d: d["design"].__setitem__(
            "colors",
            {
                "primary": [{"name": "Brasa", "hex": "#A6402F"}],
                "secondary": [{"name": "Creme", "hex": "#F4E9D8"}],
            },
        ),
        "design.colors",
    )


def test_rejects_v1_leftovers() -> None:
    expect_error(lambda d: d.__setitem__("allowed_pairs", []), "allowed_pairs")
    expect_error(
        lambda d: d.__setitem__("gradient", {"from": "Creme", "to": "Massa", "angle": 45}),
        "schema v1",
    )
    expect_error(
        lambda d: d["design"].__setitem__("allowed_pairs", []),
        "allowed_pairs",
    )
    expect_error(
        lambda d: d.__setitem__("logo", {"variant": "C", "name": "Chama"}),
        "logo",
    )


def test_type_defaults_when_omitted() -> None:
    mod = builder()
    data = brand_data()
    data["design"].pop("type")

    model = mod._build_model(data)

    assert model.display_stack == '"system-ui", sans-serif'
    assert model.body_stack == '"system-ui", sans-serif'
    assert model.display_weight == 600
    assert model.body_weight == 400
    assert model.scale == (16.0, 1.25)


def test_rejects_missing_required_role() -> None:
    expect_error(lambda d: d["design"]["colors"].pop("canvas"), "canvas")
    expect_error(lambda d: d["design"]["colors"].pop("surface"), "surface")
    expect_error(lambda d: d["design"]["colors"].pop("ink"), "ink")
    expect_error(lambda d: d["design"]["colors"].pop("primary"), "primary")


def test_rejects_invalid_hex() -> None:
    expect_error(
        lambda d: d["design"]["colors"]["primary"].__setitem__("hex", "#12345"),
        "#RRGGBB",
    )


def test_rejects_duplicate_color_names() -> None:
    def mutate(data: dict[str, Any]) -> None:
        data["design"]["colors"]["support"][0]["name"] = "Creme"

    expect_error(mutate, "duplicate")


def test_rejects_duplicate_slugs() -> None:
    def mutate(data: dict[str, Any]) -> None:
        data["design"]["colors"]["support"][0]["name"] = "Brasa!"

    expect_error(mutate, "same CSS token")


# ---------------------------------------------------------------------------
# Shape, theme, icons, composition
# ---------------------------------------------------------------------------


def test_rejects_invalid_unit() -> None:
    expect_error(lambda d: d["design"]["shape"].__setitem__("unit", 6), "4 or 8")


def test_accepts_unit_4() -> None:
    mod = builder()
    data = brand_data()
    data["design"]["shape"]["unit"] = 4

    assert mod._build_model(data).unit == 4


def test_rejects_invalid_radius_profile() -> None:
    expect_error(
        lambda d: d["design"]["shape"].__setitem__("radius", "blob"),
        "sharp",
        "soft",
        "round",
    )


def test_radius_profiles_and_custom_object() -> None:
    mod = builder()

    soft = mod._build_model(brand_data())
    assert [soft.radius[key] for key in ("xs", "sm", "md", "lg", "xl")] == [4, 8, 12, 16, 24]

    data = brand_data()
    data["design"]["shape"]["radius"] = "sharp"
    sharp = mod._build_model(data)
    assert [sharp.radius[key] for key in ("xs", "sm", "md", "lg", "xl")] == [0, 0, 2, 4, 4]

    data["design"]["shape"]["radius"] = {"xs": 1, "lg": 10}
    custom = mod._build_model(data)
    assert custom.radius["xs"] == 1
    assert custom.radius["lg"] == 10
    assert custom.radius["sm"] == 8  # filled from the soft profile


def test_rejects_invalid_shadows() -> None:
    expect_error(lambda d: d["design"]["shape"].__setitem__("shadows", "fuzzy"), "none", "soft", "strong")


def test_rejects_invalid_theme_modes() -> None:
    expect_error(lambda d: d["design"]["theme"].__setitem__("modes", []), "modes")
    expect_error(
        lambda d: d["design"]["theme"].__setitem__("modes", ["light", "sepia"]),
        "light",
        "dark",
    )
    expect_error(
        lambda d: d["design"]["theme"].__setitem__("default", "system"),
        "default",
    )


def test_rejects_default_mode_outside_modes() -> None:
    def mutate(data: dict[str, Any]) -> None:
        data["design"]["theme"]["modes"] = ["light"]
        data["design"]["theme"]["default"] = "dark"

    expect_error(mutate, "default")


def test_accepts_null_gradient() -> None:
    mod = builder()
    model = mod._build_model(brand_data())
    assert model.gradient is None


def test_parses_gradient_with_via() -> None:
    mod = builder()
    model = mod._build_model(brand_data("luxury"))

    assert model.gradient is not None
    assert model.gradient["from"] == "#C6A15B"
    assert model.gradient["to"] == "#6E3B52"
    assert model.gradient["via"] == "#F2EBDD"
    assert model.gradient["angle"] == 120


def test_rejects_invalid_gradient() -> None:
    def mutate(data: dict[str, Any]) -> None:
        data["design"]["theme"]["gradient"] = {"from": "Creme", "to": "Creme", "angle": 45}

    expect_error(mutate, "different")

    def unknown_color(data: dict[str, Any]) -> None:
        data["design"]["theme"]["gradient"] = {"from": "Nada", "to": "Creme", "angle": 45}

    expect_error(unknown_color, "unknown colour")


def test_rejects_invalid_icon_family() -> None:
    expect_error(
        lambda d: d["design"]["icons"].__setitem__("family", "material"),
        "fluent",
        "lucide",
        "phosphor",
        "tabler",
    )


def test_rejects_removed_icon_style_and_imagery_placeholder() -> None:
    """Fields removed from the schema fail loudly instead of staying inert."""
    expect_error(
        lambda d: d["design"]["icons"].__setitem__("style", "thin"),
        "unknown",
        "design.icons",
    )
    expect_error(
        lambda d: d["design"]["imagery"].__setitem__("placeholder", "placehold"),
        "unknown",
        "design.imagery",
    )


def test_language_defaults_and_validates() -> None:
    mod = builder()
    data = brand_data()
    assert mod._build_model(data).language == "pt-BR"

    data["language"] = "en"
    assert mod._build_model(data).language == "en"

    data["language"] = "pt_BR"
    expect_error(lambda d: d.__setitem__("language", "pt_BR"), "BCP-47")


def test_rejects_invalid_composition_direction() -> None:
    expect_error(
        lambda d: d["design"]["composition"].__setitem__("direction", "heroic"),
        "editorial",
        "structured",
        "poster",
        "minimal",
    )


def test_rejects_invalid_logo_variant() -> None:
    expect_error(lambda d: d["design"]["logo"].__setitem__("variant", "D"), "C", "B", "A")


def test_rejects_non_boolean_aceite() -> None:
    expect_error(lambda d: d.__setitem__("aceite", "sim"), "aceite")


def test_rejects_missing_design_block() -> None:
    expect_error(lambda d: d.pop("design"), "design")


# ---------------------------------------------------------------------------
# Discovery and error handling
# ---------------------------------------------------------------------------


def test_resolve_brand_path_order() -> None:
    mod = builder()
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        (cwd / "brand").mkdir()
        design = cwd / "brand" / "DESIGN.md"
        design.write_text(SAMPLE_DESIGN.read_text(encoding="utf-8"), encoding="utf-8")
        flag = cwd / "custom.md"
        flag.write_text(SAMPLE_DESIGN.read_text(encoding="utf-8"), encoding="utf-8")

        assert mod.resolve_brand_path(flag, cwd) == flag
        assert mod.resolve_brand_path("custom.md", cwd) == flag
        assert mod.resolve_brand_path(None, cwd) == design

        try:
            mod.resolve_brand_path(cwd / "missing.md", cwd)
        except mod.BrandError as exc:
            assert "not found" in str(exc)
        else:
            raise AssertionError("a missing --brand path must raise BrandError")

        design.unlink()
        assert mod.resolve_brand_path(None, cwd) is None


def test_legacy_json_is_rejected(tmp_path) -> None:
    mod = builder()
    (tmp_path / "brand.json").write_text("{}", encoding="utf-8")
    try:
        mod.resolve_brand_path(cwd=tmp_path)
    except mod.BrandError as exc:
        assert "migrate_brand_json" in str(exc)
    else:
        raise AssertionError("legacy JSON must be rejected")

    (tmp_path / "brand.json").unlink()
    (tmp_path / "brand").mkdir()
    (tmp_path / "brand" / "brand.json").write_text("{}", encoding="utf-8")
    try:
        mod.resolve_brand_path(cwd=tmp_path)
    except mod.BrandError as exc:
        assert "migrate_brand_json" in str(exc)
    else:
        raise AssertionError("legacy brand/brand.json must be rejected")


def test_missing_brand_behavior() -> None:
    assert builder().missing_brand_behavior() == "ask-for-path-or-discovery"


def test_malformed_design_md_is_a_brand_error() -> None:
    mod = builder()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "DESIGN.md"
        path.write_text("## Overview\n\nno front matter here\n", encoding="utf-8")
        try:
            mod.load_brand(path)
        except mod.BrandError as exc:
            assert "front matter" in str(exc)
        else:
            raise AssertionError("malformed DESIGN.md must raise BrandError")


def test_contrast_ratio_matches_wcag_reference() -> None:
    mod = builder()
    assert abs(mod.contrast_ratio("#000000", "#FFFFFF") - 21.0) < 0.01
    assert abs(mod.contrast_ratio("#A6402F", "#A6402F") - 1.0) < 0.001


# ---------------------------------------------------------------------------
# Theme generation
# ---------------------------------------------------------------------------

TYPE_STEP_NAMES = (
    "xs",
    "sm",
    "base",
    "lg",
    "xl",
    "2xl",
    "3xl",
    "4xl",
    "5xl",
    "6xl",
    "7xl",
    "8xl",
)


def render(
    mutate: Callable[[dict[str, Any]], None] | None = None,
    name: str = "forno-e-brasa",
):
    mod = builder()
    data = copy.deepcopy(brand_data(name))
    if mutate is not None:
        mutate(data)
    return mod, data, mod.render_theme(data)


def css_block(css: str, selector: str) -> str:
    pattern = re.escape(selector) + r"\s*\{(.*?)\n\}"
    match = re.search(pattern, css, re.S)
    assert match is not None, f"missing CSS block: {selector}"
    return match.group(1)


def css_tokens(css: str, selector: str = ":root") -> dict[str, str]:
    return dict(re.findall(r"(--b-[a-z0-9-]+):\s*([^;\n]+);", css_block(css, selector)))


def test_theme_has_core_tokens() -> None:
    mod, data, built = render()
    model = mod._build_model(data)
    ink_slug = next(color.slug for color in model.colors if color.role == "ink")
    css = built.theme_css

    for token in (
        "--b-canvas",
        "--b-surface",
        "--b-primary",
        "--b-accent",
        "--b-accent-soft",
        "--b-on-accent",
        "--b-band",
        "--b-fg",
        "--b-link",
        "--b-focus",
        f"--b-color-{ink_slug}",
    ):
        assert f"{token}:" in css, token


def test_feedback_tokens_meet_contrast() -> None:
    mod, _, built = render()
    css = built.theme_css

    for selector in (":root", '[data-theme="dark"]'):
        tokens = css_tokens(css, selector)
        canvas = tokens["--b-canvas"]
        surface = tokens["--b-surface"]
        for role in ("success", "warning", "danger", "info"):
            text = tokens[f"--b-{role}"]
            soft = tokens[f"--b-{role}-soft"]
            solid = tokens[f"--b-{role}-solid"]
            on_soft = tokens[f"--b-on-{role}-soft"]
            on_solid = tokens[f"--b-on-{role}"]

            assert mod.contrast_ratio(text, canvas) >= 4.5, (selector, role, "text on canvas")
            assert mod.contrast_ratio(on_soft, soft) >= 4.5, (selector, role, "on soft")
            assert mod.contrast_ratio(on_solid, solid) >= 4.5, (selector, role, "on solid")
            assert mod.contrast_ratio(solid, surface) >= 3.0, (selector, role, "solid on surface")


def test_chart_tokens_count_and_contrast() -> None:
    mod, _, built = render()
    css = built.theme_css

    for selector in (":root", '[data-theme="dark"]'):
        tokens = css_tokens(css, selector)
        surface = tokens["--b-surface"]
        numbers = {
            int(match.group(1))
            for key in tokens
            if (match := re.match(r"--b-chart-(\d+)$", key))
        }
        assert numbers == set(range(1, 9)), selector
        values = [tokens[f"--b-chart-{index}"] for index in range(1, 9)]
        assert len(set(values)) == 8, (selector, values)
        for value in values:
            assert mod.contrast_ratio(value, surface) >= 3.0, (selector, value)


def test_dark_mode_optional() -> None:
    mod = builder()

    def build(modes: list[str]):
        data = copy.deepcopy(brand_data())
        data["design"]["theme"]["modes"] = modes
        data["design"]["theme"]["default"] = modes[0]
        model = mod._build_model(data)
        return model, mod.render_theme(data)

    light_model, light_built = build(["light"])
    assert '[data-theme="dark"]' not in light_built.theme_css
    assert "color-scheme: light" in light_built.theme_css

    dark_model, dark_built = build(["dark"])
    assert '[data-theme="dark"]' not in dark_built.theme_css
    assert "color-scheme: dark" in dark_built.theme_css
    dark_root = css_tokens(dark_built.theme_css)
    assert dark_root["--b-canvas"] == mod._semantic_tokens(dark_model, "dark")["canvas"]

    light_canvas = css_tokens(light_built.theme_css)["--b-canvas"]
    assert mod.relative_luminance(dark_root["--b-canvas"]) < mod.relative_luminance(
        light_canvas
    )

    both_model, both_built = build(["light", "dark"])
    assert "color-scheme: light" in both_built.theme_css
    assert "color-scheme: dark" in both_built.theme_css
    assert '[data-theme="dark"]' in both_built.theme_css


def test_gradient_optional() -> None:
    _, _, plain = render()
    assert "--b-gradient:" not in plain.theme_css
    assert "bg-grad-brand" not in plain.tailwind_theme_css

    _, _, gradient = render(name="luxury")
    assert "--b-gradient:" in gradient.theme_css
    assert "bg-grad-brand" in gradient.tailwind_theme_css


def test_gradient_three_stops() -> None:
    _, _, built = render(name="luxury")
    assert (
        "linear-gradient(120deg, #C6A15B 0%, #F2EBDD 50%, #6E3B52 100%)"
        in built.theme_css
    )


def test_unit_4_and_8() -> None:
    def build(unit: int) -> str:
        data = copy.deepcopy(brand_data())
        data["design"]["shape"]["unit"] = unit
        return builder().render_theme(data).theme_css

    four = build(4)
    assert "--b-unit: 4px;" in four
    assert "--b-space-1: 4px;" in four

    eight = build(8)
    assert "--b-unit: 8px;" in eight
    assert "--b-space-1: 8px;" in eight


def test_radius_profiles() -> None:
    def radius_tokens(radius: Any) -> list[str]:
        data = copy.deepcopy(brand_data())
        data["design"]["shape"]["radius"] = radius
        tokens = css_tokens(builder().render_theme(data).theme_css)
        return [tokens[f"--b-radius-{key}"] for key in ("xs", "sm", "md", "lg", "xl")]

    assert radius_tokens("sharp") == ["0px", "0px", "2px", "4px", "4px"]
    assert radius_tokens("soft") == ["4px", "8px", "12px", "16px", "24px"]
    assert radius_tokens("round") == ["8px", "12px", "16px", "24px", "9999px"]

    custom = radius_tokens({"xs": 1, "lg": 10})
    assert custom[0] == "1px"
    assert custom[3] == "10px"
    assert custom[1] == "8px"  # filled from the soft profile


def test_type_scale_has_12_steps() -> None:
    _, _, built = render()
    tokens = css_tokens(built.theme_css)

    sizes = [int(tokens[f"--b-text-{name}"].removesuffix("px")) for name in TYPE_STEP_NAMES]
    assert len(sizes) == 12
    assert sizes == sorted(sizes)
    assert len(set(sizes)) == 12
    assert sizes[2] == 16  # base
    assert sizes[3] == 20  # base * 1.25

    for name in TYPE_STEP_NAMES:
        assert f"--b-leading-{name}:" in built.theme_css


def test_tailwind_theme_maps_new_tokens() -> None:
    _, _, built = render()
    css = built.tailwind_theme_css

    for token in (
        "--color-success",
        "--color-chart-1",
        "--color-accent-soft",
        "--font-display",
        "--text-7xl",
        "--radius-xs",
        "--shadow-2",
    ):
        assert f"{token}:" in css, token


def _write_design(dir_path: Path, name: str = "forno-e-brasa") -> Path:
    dir_path.mkdir(parents=True, exist_ok=True)
    design = dir_path / "DESIGN.md"
    design.write_text(dm.new_design(brand_data(name)), encoding="utf-8")
    return design


def test_build_theme_writes_files_and_refuses_overwrite() -> None:
    mod = builder()
    with tempfile.TemporaryDirectory() as tmp:
        design = _write_design(Path(tmp) / "brand")
        out = Path(tmp) / "theme"
        result = mod.build_theme(design, out)

        assert (out / "theme.css").read_text(encoding="utf-8") == result.theme_css
        assert (out / "tailwind-theme.css").read_text(
            encoding="utf-8"
        ) == result.tailwind_theme_css
        readme = (out / "README.md").read_text(encoding="utf-8")
        assert readme.startswith("# ")
        assert "Port to React or Vue" in readme
        assert "{{" not in readme

        try:
            mod.build_theme(design, out)
        except FileExistsError:
            pass
        else:
            raise AssertionError("a second build must raise FileExistsError")

        rewritten = mod.build_theme(design, out, force=True)
        assert (out / "theme.css").read_text(encoding="utf-8") == rewritten.theme_css


def test_build_theme_defaults_out_to_design_parent() -> None:
    mod = builder()
    with tempfile.TemporaryDirectory() as tmp:
        design = _write_design(Path(tmp) / "brand")
        mod.build_theme(design)
        assert (design.parent / "theme.css").is_file()
        assert (design.parent / "tailwind-theme.css").is_file()
        assert (design.parent / "README.md").is_file()
        assert not (Path(tmp) / "theme.css").exists()


def test_build_theme_cli_warns_about_a_missing_content_row() -> None:
    """A v0.3 DESIGN.md still defaults to demo, but the CLI says so."""

    mod = builder()
    with tempfile.TemporaryDirectory() as tmp:
        design = Path(tmp) / "DESIGN.md"
        design.write_text(
            SAMPLE_DESIGN.read_text(encoding="utf-8"), encoding="utf-8"
        )
        assert dm.content_row_missing(dm.load_design(design))
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = mod.main(
                ["--brand", str(design), "--out", str(Path(tmp) / "out")]
            )
        message = stderr.getvalue()
        assert code == 0, message
        assert "no `Conteúdo` row; assuming demo" in message
        assert "| Conteúdo | real |" in message
        assert "to keep placeholders" in message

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
                    "--out",
                    str(Path(tmp) / "out2"),
                ]
            )
        assert code == 0, stderr.getvalue()
        assert "no `Conteúdo` row" not in stderr.getvalue()


# ---------------------------------------------------------------------------
# Task 3: layout tokens, DESIGN.md feed and compiled front matter
# ---------------------------------------------------------------------------


def test_theme_has_layout_and_control_tokens() -> None:
    _, _, built = render(name="forno-e-brasa")
    assert "--b-container: 1120px;" in built.theme_css
    assert "--b-control-md: 40px;" in built.theme_css
    assert "--b-icon-20: 20px;" in built.theme_css


def test_render_theme_layout_tokens_follow_the_page_recipe() -> None:
    mod, data, built = render(name="forno-e-brasa")
    assert "recipe" not in built.compiled, (
        "the compiled front matter must not pin the resolved brand-wide recipe"
    )
    assert built.compiled["spacing"]["control-md"] == "40px"
    assert built.compiled["rounded"]["md"] == "12px"
    assert "layout" not in built.compiled

    expectations = {
        "document": "--b-container: 896px;",
        "app": "--b-chrome-h: 64px;",
        "poster": "--b-section-y: 48px;",
    }
    for recipe, token in expectations.items():
        rendered = mod.render_theme(data, recipe)
        assert token in rendered.theme_css, recipe
        assert "recipe" not in rendered.compiled, (
            "a page recipe must not rewrite the compiled DESIGN.md"
        )


def test_design_md_brand_feeds_build_model() -> None:
    doc = dm.load_design(FIXTURES / "minimal.design.md")
    built = builder().render_theme(doc.brand)
    assert "--b-primary:" in built.theme_css


def test_build_theme_updates_design_md(tmp_path) -> None:
    mod = builder()
    out = tmp_path / "brand"
    out.mkdir()
    design = out / "DESIGN.md"
    design.write_text(dm.new_design(brand_data()), encoding="utf-8")
    mod.build_theme(design, out, force=True)
    assert 'fg: "' in design.read_text(encoding="utf-8")


def test_compiled_design_md_round_trips(tmp_path) -> None:
    """The compiled front matter is complete: reloading it rebuilds identically."""

    mod = builder()
    design = _write_design(tmp_path / "brand")
    first = mod.build_theme(design, force=True)
    assert first.compiled["colors"]["support"], "support must survive compilation"
    second = mod.build_theme(design, force=True)
    assert second.theme_css == first.theme_css
    assert second.compiled == first.compiled
    # prose and the metadata table survive the front-matter replacement
    text = design.read_text(encoding="utf-8")
    assert "| Campo | Valor |" in text
    assert "## Overview" in text


def test_compiled_real_omnia_is_lint_shaped(tmp_path) -> None:
    """A migrated real brand compiles to the front-matter shapes the linter wants.

    Regression for the Task 10 acceptance run: the compiled DESIGN.md used to
    overwrite ``colors`` with ``{name, hex, note}`` objects and a ``support``
    list, emit ``letterSpacing: normal`` and unknown component sub-tokens.
    """

    import migrate_brand_json as mig

    mod = builder()
    design = mig.migrate(OMNIA_BRAND_JSON, tmp_path)
    built = mod.build_theme(design, force=True)
    compiled = built.compiled

    colors = compiled["colors"]
    for key, value in colors.items():
        if key in ("dark", "light"):
            assert isinstance(value, dict) and value, key
            assert all(isinstance(item, str) for item in value.values()), key
        elif key == "support":
            assert not isinstance(value, list), "support must not be a YAML list"
            assert isinstance(value, str) or (
                isinstance(value, dict)
                and all(isinstance(item, str) for item in value.values())
            ), key
        else:
            assert isinstance(value, str), (
                f"colors.{key} must be a CSS colour string (got {value!r})"
            )

    # The written DESIGN.md must reload into the same colour shape (no objects,
    # no support list); a regression here is what made real brands unclean.
    reloaded = dm.load_design(design)
    written = reloaded.tokens["colors"]
    for key, value in written.items():
        if key == "dark":
            assert isinstance(value, dict), key
            assert all(isinstance(item, str) for item in value.values()), key
        else:
            assert not isinstance(value, (list, dict)) or key == "support", key
    assert isinstance(written["canvas"], str)

    for role, spec in compiled["typography"].items():
        spacing = spec.get("letterSpacing")
        assert spacing not in ("normal", "none", ""), (role, spacing)

    allowed = {
        "backgroundColor",
        "textColor",
        "typography",
        "rounded",
        "padding",
        "size",
        "height",
        "width",
    }
    for name, spec in compiled["components"].items():
        assert spec, name
        for token, value in spec.items():
            assert token in allowed, (name, token)
            for group, key in re.findall(r"\{([a-z-]+)\.([a-z0-9-]+)\}", value):
                assert group in compiled, (name, token, group)
                assert key in compiled[group], (name, token, f"{{{group}.{key}}}")


def test_compiled_top_level_colors_are_the_default_mode(tmp_path) -> None:
    """Top level = default mode; the other mode is the override group.

    Regression for the dark-first failure: rebs kept the light derived ``fg``
    at the top while ``canvas`` was the approved dark paper (1.03:1). A
    dark-first brand must put its dark tokens at the top and ``colors.light``
    under the override key; Omnia is the inverse.
    """

    import migrate_brand_json as mig

    mod = builder()

    rebs = mig.migrate(REBS_BRAND_JSON, tmp_path / "rebs")
    compiled = mod.build_theme(rebs, force=True).compiled
    colors = compiled["colors"]
    assert "light" in colors and "dark" not in colors, sorted(colors)
    assert colors["canvas"] == "#182820", colors["canvas"]
    assert mod.contrast_ratio(colors["fg"], colors["canvas"]) >= 4.5
    assert all(isinstance(value, str) for value in colors["light"].values())
    assert len(colors["light"]) >= 40

    omnia = mig.migrate(OMNIA_BRAND_JSON, tmp_path / "omnia")
    compiled = mod.build_theme(omnia, force=True).compiled
    colors = compiled["colors"]
    assert "dark" in colors and "light" not in colors, sorted(colors)
    assert mod.contrast_ratio(colors["fg"], colors["canvas"]) >= 4.5
    assert all(isinstance(value, str) for value in colors["dark"].values())


def test_compiled_radius_scale_and_component_refs(tmp_path) -> None:
    """``rounded`` carries the real px scale the CSS uses, not the profile name."""

    mod = builder()
    design = _write_design(tmp_path / "brand")
    compiled = mod.build_theme(design, force=True).compiled

    assert compiled["rounded"] == {
        "xs": "4px",
        "sm": "8px",
        "md": "12px",
        "lg": "16px",
        "xl": "24px",
        "full": "9999px",
    }, compiled["rounded"]
    components = compiled["components"]
    assert components["chip"]["rounded"] == "{rounded.full}"
    assert components["button"]["rounded"] == "{rounded.sm}"
    assert components["input"]["rounded"] == "{rounded.sm}"
    assert components["card"]["rounded"] == "{rounded.md}"

    # The fixed scales are supported spacing tokens; the five side-maps are gone.
    for group in ("layout", "control", "icon", "tile", "stack"):
        assert group not in compiled, group
    for key in ("base", "control-sm", "control-md", "control-lg", "icon-20", "tile-40", "stack-compact"):
        assert key in compiled["spacing"], key


def test_compiled_round_radius_scale_survives_the_roundtrip(tmp_path) -> None:
    """A round profile compiles to its numeric steps and reloads unchanged."""

    mod = builder()
    data = brand_data()
    data["design"]["shape"]["radius"] = "round"
    design = tmp_path / "brand" / "DESIGN.md"
    design.parent.mkdir()
    dm.write_design(design, dm.new_design(data))
    compiled = mod.build_theme(design, force=True).compiled
    assert compiled["rounded"]["sm"] == "12px"
    assert compiled["rounded"]["xl"] == "9999px"
    reloaded = mod.load_brand(design)
    assert reloaded["design"]["shape"]["radius"]["sm"] == 12
    assert reloaded["design"]["shape"]["radius"]["full"] == 9999


def _resolve_token(compiled: dict[str, Any], reference: str) -> str:
    """Resolve one ``{group.key}`` reference against the compiled front matter."""

    match = re.fullmatch(r"\{([a-z-]+)\.([a-z0-9-]+)\}", reference)
    assert match is not None, f"not a token reference: {reference!r}"
    group, key = match.groups()
    return compiled[group][key]


def test_compiled_card_pair_clears_contrast_on_real_brands(tmp_path) -> None:
    """The card's text/background pair clears WCAG AA on real brands.

    Regression for Task 10b: ``card`` paired the derived light ``fg`` with the
    brand ``surface``. That reads 1.20:1 on dark-first rebs (light ``fg`` on the
    approved dark surface), while the linter requires palette/component
    warnings to be fixed. The card must pair the brand's mode-agnostic roles.
    """

    import migrate_brand_json as mig

    mod = builder()
    for source in (REBS_BRAND_JSON, OMNIA_BRAND_JSON):
        design = mig.migrate(source, tmp_path / source.stem, force=True)
        compiled = mod.build_theme(design, force=True).compiled
        card = compiled["components"]["card"]
        foreground = _resolve_token(compiled, card["textColor"])
        background = _resolve_token(compiled, card["backgroundColor"])
        ratio = mod.contrast_ratio(foreground, background)
        assert ratio >= 4.5, (
            f"{source.name}: card text {foreground} on {background} "
            f"is only {ratio:.2f}:1"
        )


def test_compiled_grouped_support_is_a_string_map(tmp_path) -> None:
    """A brand with 2+ support colours compiles to a ``support`` string map.

    The linter rejects a YAML list of colour objects; a family must be a
    ``slug: hex`` map. rebs is the natural fixture (Moss/Sage/Blush).
    """

    import migrate_brand_json as mig

    mod = builder()
    design = mig.migrate(REBS_BRAND_JSON, tmp_path)
    compiled = mod.build_theme(design, force=True).compiled

    support = compiled["colors"]["support"]
    assert isinstance(support, dict), support
    assert len(support) >= 2
    assert all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in support.items()
    ), support
    assert list(support) == ["moss", "sage", "blush"]

    # The written DESIGN.md reloads with the same grouped map (not a list).
    assert dm.load_design(design).tokens["colors"]["support"] == support
    # Normalization turns it back into colour objects for the generators.
    reloaded = mod.load_brand(design)
    colors = reloaded["design"]["colors"]["support"]
    assert {color["name"] for color in colors} == {"Moss", "Sage", "Blush"}


def test_built_design_md_keeps_per_format_geometry(tmp_path) -> None:
    """The documented build flow must not re-pin the brand-wide recipe.

    ``build_theme`` compiles the front matter; if it wrote the resolved recipe
    back, reloading the DESIGN.md would turn ``launch`` into an explicit
    ``composition.recipe`` and every format would render with launch geometry.
    """

    import new_page as npg

    mod = builder()
    design = _write_design(tmp_path / "brand")
    mod.build_theme(design, force=True)

    text = design.read_text(encoding="utf-8")
    _, rest = text.split("---", 1)
    front_matter = rest.split("---", 1)[0]
    assert "\nrecipe:" not in front_matter, "the compiled front matter re-pinned the recipe"

    reloaded = mod.load_brand(design)
    assert "recipe" not in reloaded["design"]["composition"]

    report = npg.render_page("report", reloaded, "Relatório")
    assert "--b-container: 896px;" in report
    assert "--b-chrome-h: 68px;" in report
    assert "--b-container: 1120px;" not in report

    app = npg.render_page("app", reloaded, "App")
    assert "--b-container: 1280px;" in app
    assert "--b-chrome-h: 64px;" in app

    deck = npg.render_page("deck", reloaded, "Deck")
    assert "--b-section-y: 48px;" in deck


def test_explicit_receita_override_survives_the_build(tmp_path) -> None:
    """A brand-wide override is allowed; only the implicit default pin is gone."""

    import new_page as npg

    mod = builder()
    data = brand_data()
    data["design"]["composition"]["recipe"] = "editorial"

    design = tmp_path / "brand" / "DESIGN.md"
    design.parent.mkdir(parents=True)
    design.write_text(dm.new_design(data), encoding="utf-8")
    assert "| Receita | editorial |" in design.read_text(encoding="utf-8")

    mod.build_theme(design, force=True)
    reloaded = mod.load_brand(design)
    assert reloaded["design"]["composition"]["recipe"] == "editorial"

    page = npg.render_page("onepage", reloaded, "Título")
    assert 'data-recipe="editorial"' in page
    assert "--b-container: 720px;" in page


def test_primitives_present_in_generated_page() -> None:
    import new_page as npg

    page = npg.render_page("onepage", brand_data(), "Título")
    assert ".be-btn" in page and ".be-input" in page and ".be-stack-compact" in page


def test_icon_size_rules_present_in_generated_page() -> None:
    """The checker accepts ``icon-NN`` and bare ``.be-icon``; both must size.

    Silencing the ``icon-size-class`` WARN with a class that has no CSS would
    let an unsized glyph pass, so the generated page must carry the rule.
    """

    import new_page as npg

    page = npg.render_page("onepage", brand_data(), "Título")
    for size in (16, 20, 24, 32):
        assert f".icon-{size} {{" in page, f"missing .icon-{size} sizing rule"
        assert f"font-size: var(--b-icon-{size})" in page, size

    default_rule = re.search(r"\.be-icon \{[^}]*\}", page)
    assert default_rule is not None, "missing .be-icon default rule"
    rule = default_rule.group(0)
    for declaration in (
        "width: var(--b-icon-20)",
        "height: var(--b-icon-20)",
        "font-size: var(--b-icon-20)",
    ):
        assert declaration in rule, rule

    # The bare .be-tile ancestor is also accepted, so it must size as well.
    tile_rule = re.search(r"\.be-tile \{[^}]*\}", page)
    assert tile_rule is not None, "missing .be-tile default rule"
    tile = tile_rule.group(0)
    for declaration in (
        "width: var(--b-tile-40)",
        "height: var(--b-tile-40)",
        "font-size: var(--b-icon-24)",
        "box-sizing: border-box",
    ):
        assert declaration in tile, tile


def test_sheet_has_component_markers(tmp_path) -> None:
    mod = builder()
    out = tmp_path / "brand"
    out.mkdir()
    design = out / "DESIGN.md"
    design.write_text(dm.new_design(brand_data()), encoding="utf-8")
    mod.build_theme(design, out, force=True)
    sheet = (out / "components" / "controls.html").read_text(encoding="utf-8")
    assert "<!-- COMPONENT: button-primary -->" in sheet
    assert "<!-- COMPONENT: input-default -->" in sheet
    # The inlined component CSS survives: the sheet cannot lose its primitives.
    assert ".be-btn {" in sheet
    # Standalone: the theme is inlined, never linked from a local file.
    assert "--b-canvas:" in sheet
    assert 'href="theme.css"' not in sheet
    assert 'href="tailwind-theme.css"' not in sheet


def test_component_sheet_is_in_the_force_check(tmp_path) -> None:
    mod = builder()
    out = tmp_path / "brand"
    out.mkdir()
    design = out / "DESIGN.md"
    design.write_text(dm.new_design(brand_data()), encoding="utf-8")
    mod.build_theme(design, out, force=True)

    # Remove the stylesheets: only components/controls.html still exists, and
    # it must be enough to refuse the rebuild.
    (out / "theme.css").unlink()
    (out / "tailwind-theme.css").unlink()
    try:
        mod.build_theme(design, out)
    except FileExistsError as exc:
        assert "controls.html" in str(exc)
    else:
        raise AssertionError("the component sheet must be part of the --force check")

    mod.build_theme(design, out, force=True)
    assert (out / "components" / "controls.html").is_file()


def test_theme_is_deterministic() -> None:
    _, _, first = render(name="luxury")
    _, _, second = render(name="luxury")
    assert first.theme_css == second.theme_css
    assert first.tailwind_theme_css == second.tailwind_theme_css


if __name__ == "__main__":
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

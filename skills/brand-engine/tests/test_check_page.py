"""Tests for the v2 brand checker.

Run with the stdlib runner (pytest is not required)::

    python3 skills/brand-engine/tests/test_check_page.py

The fixtures are minimal, hand-written v2 pages: the generated theme tokens,
the logo sprite, one <main> and one <h1>. Each test mutates one thing and
asserts the matching rule fires. The generator (``new_page.py``) is not used
here so the checker contract stays independent of the generator rewrite.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
BRAND = FIXTURES / "forno-e-brasa.design.md"

sys.path.insert(0, str(SCRIPTS))

try:  # RED phase: the v2 checker does not exist yet.
    import check_page as checking
except ImportError as exc:  # pragma: no cover - only on the first red run
    checking = None  # type: ignore[assignment]
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

# The twelve generated steps for base 16 / ratio 1.25 (build_theme.py).
TYPE_STEPS = (
    ("xs", 10),
    ("sm", 13),
    ("base", 16),
    ("lg", 20),
    ("xl", 25),
    ("2xl", 31),
    ("3xl", 39),
    ("4xl", 49),
    ("5xl", 61),
    ("6xl", 76),
    ("7xl", 95),
    ("8xl", 119),
)

SPRITE = (
    '<div hidden aria-hidden="true" data-logo-sprite>'
    '<svg><symbol id="be-mark" viewBox="0 0 32 32"><path d="M4 28V14h24v14H4Z"/></symbol></svg>'
    "</div>"
)
BREATHING = (
    "<!-- logo: breathing area / área de respiro = S (var(--b-space-1), 8px) "
    "em todos os lados. -->"
)
SKIP_LINK = '<a href="#conteudo" class="be-skip">Pular para o conteúdo</a>'
THEME_TOGGLE = (
    '<button type="button" data-theme-toggle aria-label="Alternar tema" '
    'aria-pressed="false" class="inline-flex size-6 items-center justify-center '
    'rounded-full border border-line-input bg-surface text-fg-muted '
    'hover:bg-surface-muted hover:text-fg">Tema</button>'
)


def checker():
    assert checking is not None, f"check_page not defined ({IMPORT_ERROR})"
    return checking


def tokens(
    *,
    unit: int = 8,
    dark_block: bool = True,
    gradient: bool = False,
    extra_type: tuple[tuple[str, int], ...] = (),
) -> str:
    lines = [":root {", f"  --b-unit: {unit}px;"]
    for name, size in TYPE_STEPS + extra_type:
        lines.append(f"  --b-text-{name}: {size}px;")
    for step in range(0, 17):
        lines.append(f"  --b-space-{step}: {step * unit}px;")
    lines.append("  --b-radius-md: 8px;")
    lines.append("  --b-shadow-1: 0 1px 2px rgba(0, 0, 0, 0.06);")
    if gradient:
        # Any angle and any stops: v2 has no 45deg / 50-50 requirement.
        lines.append(
            "  --b-gradient: linear-gradient(120deg, #123456 0%, #654321 100%);"
        )
    lines.append("}")
    if dark_block:
        lines.append(
            '[data-theme="dark"] { color-scheme: dark; --b-canvas: #101010; }'
        )
    return "\n".join(lines)


def build(
    content: str = '<p class="mt-4 text-base text-fg-muted">Texto de apoio.</p>',
    *,
    fmt: str = "blank",
    unit: int = 8,
    theme: str = "both",
    toggle: bool = True,
    locked: str = "",
    gradient: bool = False,
    extra_type: tuple[tuple[str, int], ...] = (),
    head_extra: str = "",
    sprite: bool = True,
    breathing: bool = True,
    mode: str = "real",
    demo_note: bool = False,
    lang: str = "pt-BR",
) -> str:
    """Build a clean v2 page around ``content`` inside <main>.

    ``mode`` defaults to ``real`` so the fixture declares its content contract
    (an absent ``data-content`` is now a warning). Pass ``mode=""`` to test the
    absent-attribute path.
    """

    assert theme in {"light", "dark", "both"}
    html_attrs = ' data-theme="dark"' if theme == "dark" else ""
    if locked:
        html_attrs += f' data-theme-lock="{locked}"'
    body_attrs = f' data-content="{mode}"' if mode else ""
    parts = [
        "<!doctype html>",
        f'<html lang="{lang}"{html_attrs}>',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Fixture v2</title>",
        "<style>",
        tokens(
            unit=unit,
            dark_block=theme == "both",
            gradient=gradient,
            extra_type=extra_type,
        ),
        "</style>",
        head_extra,
        "</head>",
        f'<body class="min-h-svh bg-canvas font-sans text-fg antialiased" data-format="{fmt}"{body_attrs}>',
    ]
    if sprite:
        parts.append(SPRITE)
    parts.append(SKIP_LINK)
    if toggle:
        parts.append(THEME_TOGGLE)
    if breathing:
        parts.append(BREATHING)
    if demo_note:
        parts.append(
            '<p data-demo-label="demo" data-demo-note class="text-xs text-fg-subtle">'
            "Demonstração · conteúdo fictício</p>"
        )
    parts.extend(
        [
            '<main id="conteudo" class="mx-auto max-w-3xl px-4 py-8">',
            '<h1 class="text-3xl font-semibold">Página</h1>',
            content,
            "</main>",
            "</body>",
            "</html>",
        ]
    )
    return "\n".join(parts)


def write(tmp: str | Path, name: str, html: str) -> str:
    path = Path(tmp) / name
    path.write_text(html, encoding="utf-8")
    return str(path)


def findings(html: str) -> list[str]:
    return checker().check_html(html)


def errors(html: str) -> list[str]:
    return [item for item in findings(html) if item.startswith("ERROR")]


def has(html: str, rule: str, severity: str = "ERROR") -> list[str]:
    return [
        item
        for item in findings(html)
        if item.startswith(severity) and f"[{rule}]" in item
    ]


def assert_rule(html: str, rule: str, severity: str = "ERROR") -> str:
    matches = has(html, rule, severity)
    assert matches, f"expected {severity} [{rule}], got {findings(html)}"
    return matches[0]


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------


def test_accepts_v2_page() -> None:
    clean = build(
        '<div class="rounded-md border border-line bg-surface p-4 text-fg">'
        "Cartão</div>"
    )
    assert findings(clean) == [], findings(clean)


def test_rejects_bare_hex() -> None:
    assert_rule(
        build('<div class="bg-[#A6402F]">x</div>'),
        "tokens",
    )
    assert_rule(build('<div style="color:#A6402F">x</div>'), "tokens")


def test_rejects_palette_utility() -> None:
    assert_rule(build('<div class="bg-blue-600 text-white">x</div>'), "tokens")


def test_rejects_arbitrary_color() -> None:
    assert_rule(build('<div class="bg-[rgb(10,10,10)]">x</div>'), "tokens")


def test_rejects_raw_color_in_style_block() -> None:
    assert_rule(
        build(
            "",
            head_extra="<style>.evil{color:#ff0000;background:rgb(0,255,0)}</style>",
        ),
        "tokens",
    )
    assert_rule(
        build("", head_extra="<style>.evil{background:red}</style>"),
        "tokens",
    )
    assert_rule(
        build("", head_extra="<style>:root{--evil:#ff0000}</style>"),
        "tokens",
    )
    assert_rule(
        build("", head_extra="<style>.button{@apply bg-blue-600 text-white}</style>"),
        "tokens",
    )


def test_generated_theme_style_blocks_are_ignored() -> None:
    # The token definitions themselves contain hex/rgba values.
    html = build(gradient=True)
    assert not has(html, "tokens"), findings(html)


def test_brand_token_block_does_not_hide_raw_color() -> None:
    html = build(
        "",
        head_extra="<style>:root{--b-color-x:#010101}.evil{color:#ff0000}</style>",
    )
    assert_rule(html, "tokens")


def test_style_scan_catches_colors_outside_color_properties() -> None:
    for declaration in (
        "background-image:linear-gradient(#ff0000,#00ff00)",
        "border-image:url(#ff0000)",
        "filter:drop-shadow(0 0 2px red)",
    ):
        html = build("", head_extra=f"<style>.x{{{declaration}}}</style>")
        assert_rule(html, "tokens", severity="ERROR")

    plain = build("", head_extra="<style>.x{position:absolute;display:flex}</style>")
    assert not has(plain, "tokens"), findings(plain)


def test_accepts_feedback_and_chart_tokens() -> None:
    content = (
        '<p class="mt-2 bg-success-soft p-2 text-success">Salvo</p>'
        '<p class="mt-2 bg-warning text-on-warning">Atenção</p>'
        '<div class="mt-2 h-4 bg-chart-1">Dado</div>'
        '<div class="mt-2 h-4 bg-chart-8">Dado</div>'
    )
    assert findings(build(content)) == [], findings(build(content))


# ---------------------------------------------------------------------------
# Type scale (inferred from --b-text-*)
# ---------------------------------------------------------------------------


def test_rejects_off_scale_text() -> None:
    assert_rule(build('<p class="text-9xl">Grande</p>'), "type-scale")


def test_accepts_embedded_type_steps() -> None:
    default = build('<p class="text-7xl">Grande</p>')
    assert not has(default, "type-scale"), findings(default)

    embedded = build(
        '<p class="text-9xl">Grande</p>',
        extra_type=(("9xl", 149),),
    )
    assert not has(embedded, "type-scale"), findings(embedded)


def test_rejects_arbitrary_type_size() -> None:
    assert_rule(build('<p class="text-[18px]">x</p>'), "type-scale")


# ---------------------------------------------------------------------------
# Spacing (unit 4/8, inferred from --b-unit)
# ---------------------------------------------------------------------------


def test_accepts_unit_4_spacing() -> None:
    content = '<div class="mt-9 gap-7 p-5">x</div>'
    assert findings(build(content, unit=4)) == [], findings(build(content, unit=4))


def test_rejects_off_unit_spacing() -> None:
    assert_rule(build('<div class="p-[6px]">x</div>', unit=4), "spacing")
    assert_rule(build('<div class="p-5">x</div>'), "spacing")
    assert_rule(build('<div class="p-[20px]">x</div>'), "spacing")

    for unit, length in ((8, "24px"), (4, "20px")):
        clean = build(f'<div class="p-[{length}]">x</div>', unit=unit)
        assert not has(clean, "spacing"), (unit, findings(clean))


# ---------------------------------------------------------------------------
# Gradient (optional, inferred from --b-gradient)
# ---------------------------------------------------------------------------


def test_optional_gradient_absent_ok() -> None:
    assert findings(build()) == [], findings(build())


def test_ad_hoc_gradient_rejected() -> None:
    assert_rule(
        build('<div class="bg-gradient-to-r from-primary to-accent">x</div>'),
        "gradient",
    )
    assert_rule(
        build(
            "",
            head_extra="<style>.x{background-image: linear-gradient(90deg, red, blue)}</style>",
        ),
        "gradient",
    )
    assert_rule(
        build('<div style="background: linear-gradient(90deg, red, blue)">x</div>'),
        "gradient",
    )
    assert_rule(build('<div class="bg-grad-brand">x</div>'), "gradient")


def test_brand_gradient_utility_allowed_when_defined() -> None:
    html = build('<div class="bg-grad-brand p-4">x</div>', gradient=True)
    assert not has(html, "gradient"), findings(html)


# ---------------------------------------------------------------------------
# Theme modes
# ---------------------------------------------------------------------------


def test_dark_only_no_toggle_required() -> None:
    html = build(theme="dark", toggle=False)
    assert not has(html, "structure"), findings(html)


def test_dark_both_requires_toggle() -> None:
    html = build(theme="both", toggle=False)
    assert_rule(html, "structure")

    clean = build(theme="both", toggle=True)
    assert not has(clean, "structure"), findings(clean)


def test_theme_lock_removes_toggle_requirement() -> None:
    html = build(theme="both", toggle=False, locked="light")
    assert not has(html, "structure"), findings(html)


def test_dark_presence_requires_a_token_block() -> None:
    """Base-shell selectors and the Tailwind custom variant are not dark mode."""

    base_shell = (
        "<style>"
        "@custom-variant dark (&:where([data-theme=dark], [data-theme=dark] *));"
        '[data-theme="dark"] [data-theme-toggle] { display: none; }'
        "</style>"
    )
    dark_only = build(theme="dark", toggle=False, head_extra=base_shell)
    assert not has(dark_only, "structure"), findings(dark_only)

    generated_block = (
        '<style>[data-theme="dark"] { color-scheme: dark; '
        "--b-canvas: #101010; --b-fg: #F5F5F5; }</style>"
    )
    both = build(theme="light", toggle=False, head_extra=generated_block)
    assert_rule(both, "structure")


# ---------------------------------------------------------------------------
# Icons and images
# ---------------------------------------------------------------------------


def test_iconify_icon_needs_label_or_hidden() -> None:
    bare = '<iconify-icon icon="fluent:check-24-regular"></iconify-icon>'
    assert_rule(build(bare), "icons")

    hidden = (
        '<iconify-icon icon="fluent:check-24-regular" aria-hidden="true">'
        "</iconify-icon>"
    )
    assert not has(build(hidden), "icons"), findings(build(hidden))

    labelled = (
        '<iconify-icon icon="fluent:check-24-regular" aria-label="Concluído">'
        "</iconify-icon>"
    )
    assert not has(build(labelled), "icons"), findings(build(labelled))


def test_checker_warns_raw_control_height() -> None:
    html = '<main><button class="h-6 px-3">Ok</button></main>'
    findings = checker().check_html(html)
    assert any("raw-control-height" in item for item in findings), findings


def test_checker_warns_icon_without_size() -> None:
    html = '<main><iconify-icon icon="lucide:x"></iconify-icon></main>'
    findings = checker().check_html(html)
    assert any("icon-size-class" in item for item in findings), findings


def test_raw_height_rule_only_targets_controls() -> None:
    # A raw height on a non-control element is a legitimate data mark.
    plain = build('<div class="h-4 bg-chart-1">Dado</div>')
    assert not has(plain, "raw-control-height", severity="WARN"), findings(plain)

    assert_rule(
        build('<input aria-label="Busca" class="min-h-6">'),
        "raw-control-height",
        severity="WARN",
    )
    assert_rule(
        build('<button type="button" class="btn h-6">Ok</button>'),
        "raw-control-height",
        severity="WARN",
    )


def test_raw_height_rule_targets_anchor_controls() -> None:
    """A CTA that is an ``<a>`` is checked too, not only form controls."""

    assert_rule(
        build('<a href="#contato" class="btn h-6 px-3">Contato</a>'),
        "raw-control-height",
        severity="WARN",
    )
    # The primitive-sized CTA (min-height from --b-control-sm) is exempt.
    assert not has(
        build(
            '<a href="#contato" class="be-btn be-btn--primary be-btn--sm no-underline">'
            "Contato</a>"
        ),
        "raw-control-height",
        severity="WARN",
    ), findings(
        build(
            '<a href="#contato" class="be-btn be-btn--primary be-btn--sm no-underline">'
            "Contato</a>"
        )
    )


def test_component_primitives_are_not_flagged() -> None:
    html = build(
        '<button type="button" class="be-btn be-btn--primary">Ok</button>'
        '<input aria-label="Busca" class="be-input">'
        '<iconify-icon icon="fluent:check-24-regular" aria-hidden="true" '
        'class="be-icon--20"></iconify-icon>'
        '<span class="be-tile--40">'
        '<iconify-icon icon="fluent:check-24-regular" aria-hidden="true">'
        "</iconify-icon></span>"
    )
    assert not has(html, "raw-control-height", severity="WARN"), findings(html)
    assert not has(html, "icon-size-class", severity="WARN"), findings(html)


def test_sized_icon_class_is_accepted() -> None:
    icon = (
        '<iconify-icon icon="fluent:check-24-regular" aria-hidden="true" '
        'class="icon-20"></iconify-icon>'
    )
    assert not has(build(icon), "icon-size-class", severity="WARN"), findings(build(icon))

    for size in (16, 20, 24, 32):
        sized = (
            f'<iconify-icon icon="fluent:check-24-regular" aria-hidden="true" '
            f'class="be-icon--{size}"></iconify-icon>'
        )
        page = build(sized)
        assert not has(page, "icon-size-class", severity="WARN"), (size, findings(page))


def test_image_alt_required() -> None:
    assert_rule(build('<img src="data:image/png;base64,AA">'), "images")

    decorative = build('<img src="data:image/png;base64,AA" alt="">')
    assert not has(decorative, "images"), findings(decorative)

    described = build('<img src="data:image/png;base64,AA" alt="Forno a lenha">')
    assert not has(described, "images"), findings(described)


# ---------------------------------------------------------------------------
# Artifacts (component sheet)
# ---------------------------------------------------------------------------


ARTIFACT_META = '<meta name="be-artifact" content="component-sheet">'


def test_artifact_declaration_skips_page_shell_rules() -> None:
    html = build(
        sprite=False,
        breathing=False,
        toggle=False,
        head_extra=ARTIFACT_META,
    ).replace(SKIP_LINK, "")
    assert findings(html) == [], findings(html)


def test_page_shell_rules_still_apply_without_the_artifact_meta() -> None:
    html = build(sprite=False, breathing=False, toggle=False)
    for rule in ("sprite", "logo-breathing", "structure"):
        assert_rule(html, rule)
    assert_rule(build().replace(SKIP_LINK, ""), "a11y", severity="WARN")


def test_artifact_keeps_a11y_checks_that_apply() -> None:
    broken = build(
        '<img src="data:image/png;base64,AA">',
        sprite=False,
        breathing=False,
        toggle=False,
        head_extra=ARTIFACT_META,
    )
    assert_rule(broken, "images")


def test_component_sheet_reports_zero_errors() -> None:
    import build_theme as bt
    import design_md

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "brand"
        out.mkdir()
        design = out / "DESIGN.md"
        design.write_text(
            design_md.new_design(design_md.load_design(BRAND).brand),
            encoding="utf-8",
        )
        bt.build_theme(design, out, force=True)

        sheet = out / "components" / "controls.html"
        markup = sheet.read_text(encoding="utf-8")
        assert 'name="be-artifact"' in markup, "the sheet must declare its artifact role"
        results = checker().check_page(sheet)
        errors = [item for item in results if item.startswith("ERROR")]
        assert not errors, errors


# ---------------------------------------------------------------------------
# Formats
# ---------------------------------------------------------------------------

APP_CONTENT = """
<div class="flex min-h-svh">
  <aside class="w-64 border-r border-line bg-surface p-4">
    <nav aria-label="Principal">
      <ul class="space-y-2">
        <li><a href="#conteudo" class="text-fg-muted">Visão geral</a></li>
        <li><a href="#conteudo" class="text-fg-muted">Pedidos</a></li>
      </ul>
    </nav>
  </aside>
  <div class="flex-1">
    <header class="border-b border-line bg-surface p-4">
      <h2 class="text-lg font-semibold">Operação</h2>
      <label for="busca" class="text-fg-muted">Buscar</label>
      <input id="busca" type="text" class="border border-line-input bg-surface p-2 text-fg">
    </header>
    <section class="p-6">
      <h2 class="text-xl font-semibold">Pedidos de hoje</h2>
      <table class="w-full text-left">
        <caption class="text-sm text-fg-muted">Pedidos do dia</caption>
        <thead>
          <tr>
            <th scope="col" class="border-b border-line p-2">Cliente</th>
            <th scope="col" class="border-b border-line p-2">Status</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td class="border-b border-line p-2">Ana</td>
            <td class="border-b border-line p-2">Pronto</td>
          </tr>
        </tbody>
      </table>
      <div class="mt-6 rounded-md border border-line bg-surface p-6 text-center">
        <p class="text-fg-muted">Nenhum pedido pendente.</p>
      </div>
      <img src="data:image/png;base64,AA" alt="" class="mt-4 size-8 rounded-full">
    </section>
  </div>
</div>
"""

BRAND_KIT_CONTENT = """
<section class="mt-8">
  <h2 class="text-2xl font-semibold">Paleta</h2>
  <ul class="mt-4 grid grid-cols-2 gap-4">
    <li class="rounded-md border border-line bg-surface p-4"><span class="text-fg">Primária</span></li>
    <li class="rounded-md border border-line bg-primary-soft p-4"><span class="text-on-primary-soft">Primária suave</span></li>
    <li class="rounded-md border border-line bg-success-soft p-4"><span class="text-success">Sucesso</span></li>
    <li class="rounded-md border border-line bg-info-soft p-4"><span class="text-info">Informação</span></li>
  </ul>
</section>
<section class="mt-8">
  <h2 class="text-2xl font-semibold">Dados</h2>
  <div class="mt-4 flex gap-2">
    <div class="h-4 w-16 bg-chart-1"></div>
    <div class="h-4 w-16 bg-chart-2"></div>
    <div class="h-4 w-16 bg-chart-3"></div>
  </div>
</section>
<section class="mt-8">
  <h2 class="text-2xl font-semibold">Tipografia</h2>
  <p class="mt-4 text-7xl font-semibold">Aa</p>
  <p class="mt-2 text-base text-fg-muted">Texto de leitura.</p>
</section>
<section class="mt-8">
  <h2 class="text-2xl font-semibold">Componentes</h2>
  <div class="mt-4 flex gap-2">
    <a href="#conteudo" class="rounded-md bg-primary px-4 py-2 text-on-primary hover:bg-primary-hover">Ação</a>
    <button type="button" class="rounded-md border border-line-input px-4 py-2 text-fg">Secundária</button>
  </div>
  <table class="mt-4 w-full text-left">
    <caption class="text-sm text-fg-muted">Amostra de tabela</caption>
    <thead><tr><th scope="col" class="border-b border-line p-2">Item</th><th scope="col" class="border-b border-line p-2">Valor</th></tr></thead>
    <tbody><tr><td class="border-b border-line p-2">Massa</td><td class="border-b border-line p-2">01</td></tr></tbody>
  </table>
  <div class="mt-4 rounded-md border border-line bg-surface p-6 text-center">
    <iconify-icon icon="fluent:folder-24-regular" aria-hidden="true" class="icon-24"></iconify-icon>
    <p class="mt-2 text-fg-muted">Nada por aqui ainda.</p>
  </div>
</section>
"""


def test_app_format_passes() -> None:
    html = build(APP_CONTENT, fmt="app", sprite=False, breathing=False)
    assert findings(html) == [], findings(html)


def test_brand_kit_format_passes() -> None:
    html = build(BRAND_KIT_CONTENT, fmt="brand-kit")
    assert findings(html) == [], findings(html)


# ---------------------------------------------------------------------------
# Content mode (demo label + no placeholders; real keeps placeholders)
# ---------------------------------------------------------------------------


def test_demo_page_requires_the_note() -> None:
    missing = build(mode="demo")
    assert_rule(missing, "content")

    clean = build(mode="demo", demo_note=True)
    assert not has(clean, "content"), findings(clean)


def test_demo_note_must_carry_visible_marker_text() -> None:
    unlabelled = build(
        '<p data-demo-note class="text-xs text-fg-subtle">Rótulo</p>',
        mode="demo",
    )
    finding = assert_rule(unlabelled, "content")
    assert "data-demo-label" in finding or "localized" in finding, finding

    labelled = build(
        '<p data-demo-note class="text-xs text-fg-subtle">conteúdo fictício</p>',
        mode="demo",
    )
    assert not has(labelled, "content"), findings(labelled)

    marked = build(
        '<p data-demo-label="demo" data-demo-note class="text-xs text-fg-subtle">'
        "Rótulo</p>",
        mode="demo",
    )
    assert not has(marked, "content"), findings(marked)

    english = build(
        '<p data-demo-label="demo" data-demo-note class="text-xs text-fg-subtle">'
        "Demo · fictional content</p>",
        mode="demo",
    )
    assert not has(english, "content"), findings(english)

    accented = build(
        '<p data-demo-label="demo" data-demo-note class="text-xs text-fg-subtle">'
        "Demostracion · contenido ficticio</p>",
        mode="demo",
    )
    assert not has(accented, "content"), findings(accented)


def test_demo_page_accepts_a_localized_note_without_portuguese() -> None:
    html = build(
        '<p data-demo-label="demo" data-demo-note class="text-xs text-fg-subtle">'
        "Demo · fictional content</p>"
        '<p class="mt-2 text-sm text-fg-muted">A fictional case.</p>',
        mode="demo",
        lang="en",
    )
    assert findings(html) == [], findings(html)


def test_demo_page_bans_placeholders() -> None:
    leaked = build(
        '<p class="mt-2 text-sm text-fg-muted">[placeholder — dado]</p>',
        mode="demo",
        demo_note=True,
    )
    assert_rule(leaked, "content")

    clean = build(
        '<p class="mt-2 text-sm text-fg-muted">Caso fictício de demonstração.</p>',
        mode="demo",
        demo_note=True,
    )
    assert not has(clean, "content"), findings(clean)


def test_real_page_allows_placeholders_and_bans_the_note() -> None:
    real = build(
        '<p class="mt-2 text-sm text-fg-muted">[placeholder — dado real]</p>',
        mode="real",
    )
    assert not has(real, "content"), findings(real)

    labelled = build(mode="real", demo_note=True)
    assert_rule(labelled, "content", severity="WARN")


def test_page_without_content_mode_warns_and_strict_errors() -> None:
    html = build(
        '<p class="mt-2 text-sm text-fg-muted">[placeholder — dado]</p>',
        mode="",
    )
    warning = assert_rule(html, "content", severity="WARN")
    assert "data-content" in warning

    strict = checker().check_html(html, strict=True)
    errors = [item for item in strict if item.startswith("ERROR") and "[content]" in item]
    assert errors, strict


def test_brand_content_mode_must_match_the_page() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        page = write(
            tmp,
            "page.html",
            build(
                '<p class="mt-2 text-sm text-fg-muted">[placeholder — dado]</p>',
                mode="real",
            ),
        )
        matches = [
            item
            for item in checker().check_page(page, BRAND)
            if "[content]" in item and item.startswith("ERROR")
        ]
        assert matches, "a real page under a demo brand must be flagged"
        assert "Conteúdo" in matches[0], matches

        matching = write(tmp, "matching.html", build(mode="demo", demo_note=True))
        assert not [
            item
            for item in checker().check_page(matching, BRAND)
            if "[content]" in item
        ]


def test_english_brand_and_note_pass_with_brand_flag() -> None:
    brand_text = BRAND.read_text(encoding="utf-8").replace(
        "| Idioma |  |", "| Idioma | en |"
    )
    with tempfile.TemporaryDirectory() as tmp:
        english_brand = Path(tmp) / "DESIGN.md"
        english_brand.write_text(brand_text, encoding="utf-8")
        page = write(
            tmp,
            "english.html",
            build(
                '<p data-demo-label="demo" data-demo-note '
                'class="text-xs text-fg-subtle">Demo · fictional content</p>'
                '<p class="mt-2 text-sm text-fg-muted">A fictional case.</p>',
                mode="demo",
                lang="en",
            ),
        )
        errors = [item for item in checker().check_page(page, english_brand) if item.startswith("ERROR")]
        assert not errors, errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "check_page.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_checker_cli_reports_and_exits() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        clean = write(tmp, "clean.html", build())
        result = run_cli(clean)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "ok:" in result.stdout
        assert "Traceback" not in result.stderr

        broken = write(tmp, "broken.html", build('<div class="p-5">x</div>'))
        failed = run_cli(broken)
        assert failed.returncode == 1
        assert "ERROR [spacing]" in failed.stdout
        assert "Traceback" not in failed.stderr

        missing = run_cli(str(Path(tmp) / "nope.html"))
        assert missing.returncode == 2
        assert "Traceback" not in missing.stderr
        assert "check_page:" in missing.stderr

        warns = write(
            tmp,
            "warns.html",
            build(
                '<table><caption>T</caption><thead><tr><th>H</th></tr></thead></table>',
                fmt="report",
            ),
        )
        lenient = run_cli(warns)
        assert lenient.returncode == 0, lenient.stdout + lenient.stderr
        assert "WARN [table]" in lenient.stdout

        strict = run_cli(warns, "--strict")
        assert strict.returncode == 1
        assert "WARN [table]" in strict.stdout

        undeclared = write(tmp, "undeclared.html", build(mode=""))
        relaxed = run_cli(undeclared)
        assert relaxed.returncode == 0, relaxed.stdout + relaxed.stderr
        assert "WARN [content]" in relaxed.stdout
        strict_content = run_cli(undeclared, "--strict")
        assert strict_content.returncode == 1
        assert "ERROR [content]" in strict_content.stdout


def test_cli_brand_flag_is_optional_and_validates() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        clean = write(tmp, "clean.html", build(mode="demo", demo_note=True))

        valid = run_cli(clean, "--brand", str(BRAND))
        assert valid.returncode == 0, valid.stdout + valid.stderr

        invalid = run_cli(clean, "--brand", str(Path(tmp) / "missing.json"))
        assert invalid.returncode == 1
        assert "ERROR [brand]" in invalid.stdout
        assert "Traceback" not in invalid.stderr

        api = checker().check_page(clean, BRAND)
        assert api == [], api


def test_brand_language_must_match_html_lang() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        mismatched = build(mode="demo", demo_note=True).replace('lang="pt-BR"', 'lang="en"')
        page = write(tmp, "lang.html", mismatched)
        matches = [item for item in checker().check_page(page, BRAND) if "[language]" in item]
        assert matches, "html lang disagreeing with brand language must be flagged"

        same = write(tmp, "same.html", build(mode="demo", demo_note=True))
        assert checker().check_page(same, BRAND) == []


def test_missing_html_lang_is_an_error() -> None:
    assert_rule(build().replace(' lang="pt-BR"', ""), "a11y")


def test_header_logo_below_the_legibility_floor_warns() -> None:
    small = (
        '<header><span class="be-brand" role="img" aria-label="Marca">'
        '<svg class="be-logo" style="height:24px"></svg></span></header>'
    )
    findings = checker().check_page(write("/tmp", "small-logo.html", build(small)))
    assert any("logo-size" in item for item in findings), findings

    good = small.replace("height:24px", "height:32px")
    findings = checker().check_page(write("/tmp", "good-logo.html", build(good)))
    assert not any("logo-size" in item for item in findings), findings


# ---------------------------------------------------------------------------
# Composition and applications (Task 9)
# ---------------------------------------------------------------------------


def page(attrs: str, content: str) -> str:
    """Minimal page carrying the given <body> attrs for composition tests."""

    return (
        "<!doctype html>"
        '<html lang="pt-BR"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Prumo</title>"
        "<style>:root{--b-unit:8px;--b-text-base:16px;}</style></head>"
        f"<body {attrs}>"
        '<div hidden aria-hidden="true" data-logo-sprite>'
        '<svg><symbol id="be-mark"></symbol></svg></div>'
        '<a href="#conteudo" class="be-skip">Pular para o conteúdo</a>'
        "<!-- logo: breathing area S (--b-space-1) -->"
        '<main id="conteudo"><h1>Prumo</h1>'
        f"{content}"
        "</main></body></html>"
    )


def write_brief(tmp: str | Path, text: str, name: str = "BRIEF.md") -> Path:
    path = Path(tmp) / name
    path.write_text(f"# BRIEF\n\n```yaml\n{text.strip()}\n```\n", encoding="utf-8")
    return path


def test_application_with_one_link_is_flagged() -> None:
    html = page('data-experience="application"', '<a href="#conteudo">Detalhe</a>')
    assert any("application" in item for item in checker().check_html(html, strict=True))


def test_application_with_two_page_links_is_ok() -> None:
    html = page('data-experience="application"',
                '<a href="ordem.html">Ordem</a><a href="equipe.html">Equipe</a>')
    assert not any("application" in item for item in checker().check_html(html))


def test_application_deduplicates_links_and_excludes_the_current_page() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "app").mkdir()
        current = root / "app" / "index.html"
        (root / "app" / "ordem.html").write_text(
            page('data-experience="formats"', "<p>Ordem</p>"), encoding="utf-8"
        )
        current.write_text(
            page(
                'data-experience="application"',
                '<a href="index.html">Self</a>'
                '<a href="./index.html#again">Self again</a>'
                '<a href="ordem.html">Ordem</a>'
                '<a href="./ordem.html?x=1">Ordem duplicate</a>',
            ),
            encoding="utf-8",
        )

        findings = checker().check_page(current, strict=True, root=root)

        assert any("[application]" in item for item in findings), findings


def test_application_with_two_distinct_nonempty_views_is_ok() -> None:
    html = page(
        'data-experience="application"',
        '<section data-view="board"><h2>Board</h2></section>'
        '<section data-view="detail"><h2>Detail</h2></section>',
    )
    assert not any("application" in item for item in checker().check_html(html, strict=True))


def test_application_rejects_empty_and_duplicate_views() -> None:
    html = page(
        'data-experience="application"',
        '<section data-view=""><h2>Empty</h2></section>'
        '<section data-view="board"><h2>Board</h2></section>'
        '<section data-view="board"><h2>Duplicate</h2></section>',
    )
    assert any("application" in item for item in checker().check_html(html, strict=True))


def test_application_does_not_sum_one_view_and_one_page_link() -> None:
    html = page(
        'data-experience="application"',
        '<section data-view="board"><h2>Board</h2></section>'
        '<a href="ordem.html">Ordem</a>',
    )
    assert any("application" in item for item in checker().check_html(html, strict=True))


def test_landing_with_one_app_link_is_not_application() -> None:
    html = page('data-experience="formats"', '<a href="app/index.html">Abrir app</a>')
    assert not any("application" in item for item in checker().check_html(html, strict=True))


def test_surface_single_page_is_ok() -> None:
    html = page('data-experience="surface"', "")
    assert not any("application" in item for item in checker().check_html(html, strict=True))


def test_starter_and_shell_warn() -> None:
    for marker in ("starter", "shell"):
        html = page(f'data-composition="{marker}"', "<h1>Prumo</h1>")
        assert any("composition" in item for item in checker().check_html(html))


def test_scaffold_is_error() -> None:
    html = '<main><span data-scaffold="body"></span></main>'
    assert any("scaffold" in item for item in checker().check_html(html, strict=True))


def test_broken_internal_link_is_error() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "index.html"
        target.write_text(
            page('data-experience="formats"', '<a href="ausente.html">Falta</a>'),
            encoding="utf-8",
        )
        results = checker().check_page(target)
        assert any(
            item.startswith("ERROR") and "internal-link" in item for item in results
        ), results


def test_existing_internal_link_is_ok() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "equipe.html").write_text(
            page('data-experience="formats"', "<p>Equipe</p>"), encoding="utf-8"
        )
        index = root / "index.html"
        index.write_text(
            page('data-experience="formats"', '<a href="equipe.html">Equipe</a>'),
            encoding="utf-8",
        )
        results = checker().check_page(index)
        assert not [
            item for item in results if "internal-link" in item
        ], results


def test_relative_link_does_not_fall_back_to_root_for_a_nested_page() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "app").mkdir()
        nested = root / "app" / "index.html"
        (root / "app" / "ordem.html").write_text(
            page('data-experience="formats"', "<p>Ordem</p>"), encoding="utf-8"
        )
        nested.write_text(
            page(
                'data-experience="formats"',
                '<a href="app/ordem.html">Browser looks in app/app</a>',
            ),
            encoding="utf-8",
        )

        findings = checker().check_page(nested, root=root)

        assert any("internal-link" in item for item in findings), findings


def test_root_relative_link_uses_the_explicit_root() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "app").mkdir()
        nested = root / "app" / "index.html"
        (root / "app" / "ordem.html").write_text(
            page('data-experience="formats"', "<p>Ordem</p>"), encoding="utf-8"
        )
        nested.write_text(
            page(
                'data-experience="formats"',
                '<a href="/app/ordem.html">Ordem</a>',
            ),
            encoding="utf-8",
        )

        findings = checker().check_page(nested, root=root)

        assert not any("internal-link" in item for item in findings), findings


def test_brief_absent_page_is_error() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        brief = write_brief(
            tmp,
            """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
""",
        )
        other = Path(tmp) / "outra.html"
        other.write_text(
            page('data-experience="formats"', "<p>Oi</p>"), encoding="utf-8"
        )
        results = checker().check_page(other, brief=brief)
        assert any(
            item.startswith("ERROR") and "brief" in item for item in results
        ), results


def test_brief_experience_mismatch_is_error() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        brief = write_brief(
            tmp,
            """
type: application
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
  - role: app
    format: app
    file: app/index.html
    title: Despacho
    nav: Despacho
""",
        )
        root = Path(tmp)
        (root / "app").mkdir()
        app_page = root / "app" / "index.html"
        # App role with formats experience disagrees with the BRIEF.
        app_page.write_text(
            page('data-experience="formats"', "<p>Despacho</p>"), encoding="utf-8"
        )
        results = checker().check_page(app_page, brief=brief, root=root)
        assert any(
            item.startswith("ERROR") and "brief" in item for item in results
        ), results

        # Formats landing carrying application experience also disagrees.
        formats_brief = write_brief(
            tmp,
            """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
""",
            name="FORMATS.md",
        )
        landing = root / "index.html"
        landing.write_text(
            page('data-experience="application"',
                 '<a href="ordem.html">Ordem</a><a href="equipe.html">Equipe</a>'),
            encoding="utf-8",
        )
        second = checker().check_page(landing, brief=formats_brief, root=root)
        assert any(
            item.startswith("ERROR") and "brief" in item for item in second
        ), second


def test_expected_experience_matches_every_brief_role() -> None:
    expected = checker().composition.expected_experience
    assert expected("application", "app") == "application"
    for role in ("landing", "deck", "report", "social", "surface"):
        assert expected("application", role) == "formats"
    assert expected("surface", "surface") == "surface"
    for role in ("landing", "app", "deck", "report", "social", "surface"):
        assert expected("formats", role) == "formats"


def test_brief_checks_correct_missing_and_wrong_experience_for_every_type() -> None:
    cases = (
        ("application", "app", "application"),
        ("application", "landing", "formats"),
        ("surface", "surface", "surface"),
        ("formats", "landing", "formats"),
        ("formats", "deck", "formats"),
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for index, (brief_type, role, expected) in enumerate(cases):
            page_file = f"case-{index}.html"
            extra_app = ""
            if brief_type == "application" and role != "app":
                extra_app = (
                    "  - role: app\n"
                    "    format: app\n"
                    "    file: app/index.html\n"
                    "    title: Despacho\n"
                    "    nav: Despacho\n"
                )
            brief = write_brief(
                root,
                f"""
type: {brief_type}
pages:
  - role: {role}
    format: {'app' if role in ('app', 'surface') else 'onepage'}
    file: {page_file}
    title: Prumo
    nav: Prumo
{extra_app}""",
                name=f"BRIEF-{index}.md",
            )
            target = root / page_file

            target.write_text(
                page(f'data-experience="{expected}"', "<p>Prumo</p>"),
                encoding="utf-8",
            )
            correct = checker().check_page(target, brief=brief, root=root)
            assert not any("[brief]" in item for item in correct), correct

            target.write_text(page("", "<p>Prumo</p>"), encoding="utf-8")
            missing = checker().check_page(target, brief=brief, root=root)
            assert any(
                item.startswith("ERROR") and "[brief]" in item
                and expected in item and "missing" in item
                for item in missing
            ), missing

            wrong = "application" if expected != "application" else "formats"
            target.write_text(
                page(f'data-experience="{wrong}"', "<p>Prumo</p>"),
                encoding="utf-8",
            )
            mismatch = checker().check_page(target, brief=brief, root=root)
            assert any(
                item.startswith("ERROR") and "[brief]" in item
                and expected in item and wrong in item
                for item in mismatch
            ), mismatch


def test_brief_suffix_match_prefers_longest_and_rejects_ambiguity() -> None:
    entries = (
        SimpleNamespace(file="index.html"),
        SimpleNamespace(file="app/index.html"),
    )
    nested = Path("/tmp/project/app/index.html")
    assert checker()._brief_key_for_page(nested, entries, None) is entries[1]

    ambiguous = (
        SimpleNamespace(file="a/index.html"),
        SimpleNamespace(file="a/index.html"),
    )
    ambiguous_page = Path("/tmp/project/a/index.html")
    assert checker()._brief_key_for_page(ambiguous_page, ambiguous, None) is None


def test_brief_ignores_manual_and_brand_kit_pages() -> None:
    """Brand artifacts are checked from DESIGN.md, not mapped by the BRIEF."""

    with tempfile.TemporaryDirectory() as tmp:
        brief = write_brief(
            tmp,
            """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
""",
        )
        root = Path(tmp)
        index = root / "index.html"
        index.write_text(
            page('data-experience="formats" data-format="onepage"', "<p>Prumo</p>"),
            encoding="utf-8",
        )
        manual = root / "manual.html"
        # A stray off-scale class proves the artifact still gets static checks.
        manual.write_text(
            page('data-format="manual"', '<div class="p-5">Manual</div>'),
            encoding="utf-8",
        )
        kit = root / "brand-kit.html"
        kit.write_text(
            page('data-format="brand-kit"', "<p>Kit</p>"), encoding="utf-8"
        )

        results = checker().check_page([index, manual, kit], brief=brief, root=root)

        brief_findings = [item for item in results if "[brief]" in item]
        assert not brief_findings, brief_findings
        assert not any("not listed in the BRIEF" in item for item in results), results
        assert any(
            "ERROR [spacing]" in item and "manual.html" in item for item in results
        ), results


def test_brief_still_rejects_unlisted_delivery_page() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        brief = write_brief(
            tmp,
            """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Prumo
    nav: Início
""",
        )
        other = Path(tmp) / "outra.html"
        other.write_text(
            page('data-experience="formats" data-format="onepage"', "<p>Oi</p>"),
            encoding="utf-8",
        )
        results = checker().check_page(other, brief=brief, root=tmp)
        matched = [
            item
            for item in results
            if item.startswith("ERROR") and "[brief]" in item
        ]
        assert matched, results
        assert "not listed in the BRIEF" in matched[0], matched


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

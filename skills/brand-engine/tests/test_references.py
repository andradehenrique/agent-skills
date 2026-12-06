"""Contract tests for the brand-engine v0.5 references.

The references are the executable documentation the skill points to: they must
resolve from ``SKILL.md``, stay lean, and describe the v0.5 contract that
``design_md.py``, ``build_theme.py``, ``new_page.py`` and ``check_page.py``
actually implement.
Run with the stdlib runner (``python3 skills/brand-engine/tests/test_references.py``).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "SKILL.md"
REFS = ROOT / "references"
REFERENCE_NAMES = ("discovery", "design-md", "tokens", "formats", "voice", "logo")
BRANDBOOK_REFERENCES = ("recipes", "grid", "iconography", "imagery")
RECIPES = ("launch", "showcase", "catalog", "app", "document", "editorial", "poster")
FORMAT_RECIPE = {
    "onepage": "launch",
    "report": "document",
    "manual": "document",
    "brand-kit": "showcase",
    "app": "app",
    "deck": "poster",
    "social": "poster",
    "blank": "poster",
}
APPLICATION_REFERENCES = (
    "components",
    "design-principles",
    "sections",
    "integrations",
)
COMPONENT_PATTERNS = (
    "primitives",
    "actions",
    "badges",
    "cards",
    "kpi",
    "callout",
    "table",
    "definition list",
    "tabs",
    "progress",
    "css bars",
    "donut",
    "chart.js",
    "timeline",
    "empty",
    "skeleton",
    "form",
    "avatar",
    "quote",
    "code",
    "frames",
    "icons",
)
SECTION_TERMS = (
    "hero",
    "proof",
    "features",
    "pricing",
    "menu",
    "gallery",
    "timeline",
    "faq",
    "team",
    "logos",
    "cta",
    "contact",
    "footer",
    "app shell",
    "stats",
    "table",
    "list",
    "filters",
    "states",
    "modal",
    "form",
)
ROUTE_FIELDS = (
    "Ideia",
    "Paleta",
    "Tipografia",
    "Forma",
    "Composição",
    "Ícones",
    "Imagem",
    "Por que",
    "Formatos",
    "Risco",
)
FORMATS = (
    "manual",
    "brand-kit",
    "onepage",
    "report",
    "deck",
    "social",
    "app",
    "blank",
)


def read_ref(name: str) -> str:
    path = REFS / f"{name}.md"
    assert path.is_file(), f"missing reference: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def has_toc(text: str) -> bool:
    heading = re.search(r"(?mi)^##\s+(Contents|Indice|Índice|Sumário)\b", text)
    return bool(heading) and len(re.findall(r"\]\(#", text)) >= 2


def test_all_skill_doc_links_resolve() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    for name in REFERENCE_NAMES + BRANDBOOK_REFERENCES:
        path = REFS / f"{name}.md"
        assert path.is_file(), f"missing reference: skills/brand-engine/references/{name}.md"
        assert f"references/{name}.md" in skill, (
            f"SKILL.md must point to references/{name}.md"
        )

    for document in [SKILL, *sorted(REFS.glob("*.md"))]:
        text = document.read_text(encoding="utf-8")
        for raw in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
            target = raw.strip().split()[0].strip("<>")
            if target.startswith(("http://", "https://", "mailto:", "tel:", "#")):
                continue
            target = target.split("#", 1)[0]
            if not target:
                continue
            resolved = (document.parent / target).resolve()
            assert resolved.exists(), f"{document.name} links to missing {target}"


def test_each_reference_is_under_300_lines_or_has_toc() -> None:
    for name in REFERENCE_NAMES + BRANDBOOK_REFERENCES:
        text = read_ref(name)
        lines = len(text.splitlines())
        assert lines < 300 or has_toc(text), (
            f"{name}.md has {lines} lines; keep it under 300 or add a TOC"
        )


def test_discovery_has_questions_and_routes() -> None:
    text = read_ref("discovery")
    lowered = text.lower()

    questions = re.findall(r"(?m)^### P\d+\b", text)
    routes = re.findall(r"(?m)^### Rota [A-Z]\b", text)
    assert 5 <= len(questions) <= 8, f"expected 5-8 questions, found {len(questions)}"
    assert 2 <= len(routes) <= 3, f"expected 2-3 routes, found {len(routes)}"

    for field in ROUTE_FIELDS:
        assert text.count(f"**{field}:**") == len(routes), (
            f"each route needs **{field}:** "
            f"({text.count(f'**{field}:**')} found for {len(routes)} routes)"
        )

    assert re.search(r"(?i)recomendad", text), "one route must be marked recommended"
    assert "granularidade sob demanda" in lowered, (
        "discovery.md must state the granularity-on-demand rule"
    )
    assert "proponha, não interrogue" in lowered, (
        "discovery.md must state the propose-don't-interrogate UX rule"
    )
    assert "text-first" in lowered or "texto primeiro" in lowered, (
        "discovery must stay text-first"
    )
    assert "workdir" in lowered or "working directory" in lowered, (
        "discovery must read optional images from the working directory"
    )
    assert "gate" in lowered and ("rota" in lowered), (
        "discovery must keep the route confirmation gate"
    )


def test_tokens_documents_the_normalized_model() -> None:
    text = read_ref("tokens")
    lowered = text.lower()

    for role in ("canvas", "surface", "ink", "primary", "accent", "support"):
        assert role in text, f"tokens.md must document the {role!r} colour role"
    assert "opcional" in lowered, "accent/support must be documented as optional"

    assert '"version": 2' in text, "the schema example must use version 2"
    assert '"design": {' in text, "the schema must nest colors/type/shape under design"
    assert "voice" in lowered and "opcional" in lowered, (
        "voice must be documented as an optional top-level block"
    )

    for token in ("--b-fg", "--b-primary", "--b-chart-1", "--b-chart-8"):
        assert token in text, f"tokens.md must document {token}"
    for role in ("success", "warning", "danger", "info"):
        assert f"--b-{role}" in text, f"tokens.md must document --b-{role}"
    for token in ("--b-success-soft", "--b-success-solid", "--b-on-success",
                  "--b-on-success-soft", "--b-<role>-soft", "--b-<role>-solid",
                  "--b-on-<role>"):
        assert token in text, f"tokens.md must document {token}"

    assert '"feedback": "auto"' in text and '"charts": "auto"' in text, (
        "feedback and charts must default to auto"
    )
    for profile in ("sharp", "soft", "round"):
        assert profile in text, f"radius profile {profile!r} must be documented"
    for values in ("0/0/2/4/4", "4/8/12/16/24", "8/12/16/24/9999"):
        assert values in text, f"radius profile values {values} must be documented"
    assert "4 ou 8" in text or ("unit" in lowered and "4" in text and "8" in text), (
        "unit must accept 4 or 8"
    )
    assert "--b-unit" in text and "--b-space-16" in text, (
        "spacing tokens must follow the unit"
    )
    assert '"gradient": null' in text and "opcional" in lowered, (
        "gradient must be documented as optional"
    )
    assert '[data-theme="dark"]' in text, "dark mode must be documented as optional"

    for fragment in (
        "@theme",
        "@custom-variant dark",
        "--spacing",
        "bg-grad-brand",
        "bg-surface",
        "text-fg",
        "Tailwind v4",
    ):
        assert fragment in text, f"tokens.md must document the Tailwind mapping {fragment!r}"

    for fragment in (
        "build_theme(brand_path, out_dir, force=False)",
        "ThemeBuild(theme_css, tailwind_theme_css, compiled)",
        "load_brand(brand_path)",
        "render_theme(brand, recipe=None)",
        "resolve_brand_path(brand_flag=None, cwd=None)",
        "contrast_ratio(foreground, background)",
        "BrandError",
        "--b-color-<slug>",
        "primary-hover",
        "line-input",
    ):
        assert fragment in text, f"tokens.md must document {fragment!r}"

    assert "3:1" in text and "4.5:1" in text and "7:1" in text, (
        "the contrast guarantees must be stated"
    )
    assert "slug" in lowered and ("case-insensitive" in lowered or "casefold" in lowered), (
        "colour references must accept the case-insensitive slug"
    )


def test_design_md_documents_the_state_contract() -> None:
    text = read_ref("design-md")
    lowered = text.lower()

    # Two layers: normative YAML front matter + markdown prose.
    assert "front matter" in lowered and "yaml" in lowered, (
        "design-md.md must document the YAML front matter"
    )
    assert "| Campo | Valor |" in text, (
        "design-md.md must spell out the Overview metadata table header"
    )
    for key in (
        "Propósito",
        "Persona",
        "Território",
        "Arquétipo",
        "Atributos",
        "Idioma",
        "Conteúdo",
        "Tema",
        "Feedback",
        "Charts",
        "Ícones",
        "Imagem",
        "Logo",
        "Receitas",
        "Aceite",
    ):
        assert re.search(rf"(?m)^\| {re.escape(key)} \|", text), (
            f"design-md.md must document the {key!r} metadata row"
        )

    for section in (
        "Overview",
        "Colors",
        "Typography",
        "Layout",
        "Elevation & Depth",
        "Shapes",
        "Motion & Micro-interaction",
        "Voice & Content Strategy",
        "Components",
        "Do's and Don'ts",
    ):
        assert section in text, f"design-md.md must list the {section!r} section"
    for extension in ("Iconography", "Imagery", "Logo", "Recipes"):
        assert extension in text, f"design-md.md must list the {extension!r} extension"

    # Compiled block and its ownership.
    for token_group in ("spacing", "components"):
        assert token_group in lowered, (
            f"design-md.md must document the compiled {token_group!r} block"
        )
    for retired in ("layout:", "control:", "tile:", "stack:"):
        assert retired not in lowered, (
            f"design-md.md still documents the retired {retired.strip(':')} side-map"
        )
    assert "apply_compiled" in text, (
        "design-md.md must name the compiled-front-matter writer"
    )
    assert re.search(r"(?i)(do not edit|não edite|sobrescrit)", text), (
        "design-md.md must say the compiled block is regenerated"
    )
    assert "colors.dark" in text, "design-md.md must document the dark overrides"
    assert "light" in lowered and re.search(r"(?i)override", text), (
        "design-md.md must document light/dark override semantics"
    )

    # Lint gate, diff and the export fallback.
    assert "npx -y @google/design.md@0.4.0 lint" in text, (
        "design-md.md must pin the lint command"
    )
    assert "@google/design.md@0.4.0 diff" in text, "design-md.md must document diff"
    assert "export --format dtcg" in text, (
        "design-md.md must document the dtcg export fallback"
    )
    assert re.search(r"(?i)0\s*erros?|zero error", text), (
        "design-md.md must set the 0-error lint gate"
    )

    # Resolution and one-way migration.
    assert "brand/DESIGN.md" in text, "design-md.md must state the default path"
    assert "--brand" in text, "design-md.md must document the --brand override"
    assert "migrate_brand_json.py" in text, (
        "design-md.md must point at the one-way migration"
    )
    assert "legacy_brand_path" in text or "brand.json" in text, (
        "design-md.md must say a legacy brand.json stops"
    )


def test_design_md_compiled_example_matches_the_linter_vocabulary() -> None:
    """The documented example must be the compiled shape, not the retired one."""

    text = (REFS / "design-md.md").read_text(encoding="utf-8")
    blocks = [
        block
        for block in re.findall(r"```yaml\n(.*?)```", text, re.DOTALL)
        if "components:" in block
    ]
    assert blocks, "design-md.md has no compiled components example"
    example = blocks[-1]
    assert "min-height" not in example.lower(), (
        "the components example must use the linter's height/rounded/color tokens"
    )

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
    # Parse the example loosely: component name at two spaces, tokens below.
    component = None
    groups: dict[str, set[str]] = {}
    in_components = False
    for raw in example.splitlines():
        if not raw.strip():
            continue
        line = raw.rstrip()
        if line.strip() == "components:":
            in_components = True
            continue
        if not in_components:
            continue
        if line.startswith("  ") and not line.startswith("    ") and line.endswith(":"):
            component = line.strip().rstrip(":")
            continue
        if component and line.startswith("    ") and ":" in line:
            key, value = line.strip().split(":", 1)
            assert key in allowed, f"unexpected component token {key!r}"
            for group, token in re.findall(r"\{([a-z-]+)\.([a-z0-9-]+)\}", value):
                groups.setdefault(group, set()).add(token)
    assert component is not None
    for group, tokens in groups.items():
        assert group in example, group
        for token in tokens:
            assert re.search(rf"(?m)^\s*{re.escape(token)}:", example), (
                f"component reference {{{group}.{token}}} is undefined in the example"
            )


def test_design_md_documents_demo_content() -> None:
    text = read_ref("design-md")
    lowered = text.lower()

    assert re.search(r"(?m)^\| Conteúdo \|", text), (
        "design-md.md must document the Conteúdo metadata row"
    )
    assert "## Demo" in text, "design-md.md must document the ## Demo section"
    demo_block = re.split(r"(?m)^## Demo\b", text, maxsplit=1)[1].split("\n## ", 1)[0]
    demo_fields = (
        "Empresa",
        "Oferta",
        "Pessoa 1",
        "Pessoa 2",
        "Métrica 1",
        "Métrica 2",
        "Métrica 3",
        "Métrica 4",
        "Depoimento",
        "Autor",
        "Contato",
        "Legal",
        "Imagem 1",
        "Imagem 2",
        "Case",
    )
    for field in demo_fields:
        assert re.search(rf"(?m)^\| {re.escape(field)} \|", demo_block), (
            f"the documented ## Demo table is missing {field!r}"
        )

    for fragment in ("default_demo", "merge_demo", "example.com", "00.000.000/0001-00"):
        assert fragment in demo_block, (
            f"design-md.md must document the demo default/merge contract ({fragment!r})"
        )
    assert "demo" in lowered and "real" in lowered, (
        "design-md.md must contrast demo and real modes"
    )
    assert "[placeholder" in text, "real mode keeps [placeholder]"
    assert "--content" in text and "default" in lowered, (
        "the migration must document --content and its real default"
    )
    assert "data-content=" in text, "the rendered content marker must be documented"


def test_references_document_demo_and_real_copy() -> None:
    for name in ("formats", "sections", "components", "voice", "imagery"):
        text = read_ref(name)
        lowered = text.lower()
        assert "demo" in lowered and "real" in lowered, (
            f"{name}.md must document both content modes"
        )
        assert "## demo" in lowered or "`## demo`" in lowered, (
            f"{name}.md must point at the ## Demo block"
        )
        assert "placeholder" in lowered, (
            f"{name}.md must keep the real-mode placeholder rule"
        )
        assert "fict" in lowered, (
            f"{name}.md must say demo content is fictional"
        )

    imagery = read_ref("imagery")
    assert "inline SVG" in imagery and "placehold.co" in imagery, (
        "imagery.md must document the demo SVG/placehold image paths"
    )
    assert "demonstração" in imagery.lower(), (
        "imagery.md must document the demonstration image caption"
    )


def test_grid_catalog_uses_the_catalog_container() -> None:
    text = read_ref("grid")
    row = next(
        line for line in text.splitlines() if line.startswith("| `catalog` |")
    )
    assert "wide" not in row.lower(), (
        "grid.md must not call the catalog container 'wide'"
    )
    assert "catalog 1360px" in row, "grid.md must name the catalog container"


def test_discovery_container_list_matches_recipes() -> None:
    text = read_ref("discovery")
    row = next(
        line for line in text.splitlines() if line.startswith("| **Container** |")
    )
    assert "catalog" in row.lower(), "discovery.md must list the catalog container"
    assert "wide" not in row.lower(), "discovery.md must not list a 'wide' container"
    assert "frame" not in row.lower(), "discovery.md must not list a 'frame' container"


def test_formats_has_all_formats() -> None:
    text = read_ref("formats")
    lowered = text.lower()

    for fmt in FORMATS:
        assert re.search(rf"(?m)^## {re.escape(fmt)}\b", text), (
            f"formats.md needs a ## {fmt} section"
        )

    assert "ponto de partida" in lowered, "the skeleton must be a starting point"
    assert "starter page" in lowered, "the generator output must be named a starter page"
    assert "molde" in lowered, "formats.md must say the skeleton is not a mold"
    assert re.search(r"(?i)sem\s+n[úu]mero\s+fixo\s+de\s+slides", text), (
        "deck must not impose a fixed slide count"
    )
    assert not re.search(r"(?i)\b(seis|six|6)\s+slides?\b", text), (
        "formats.md must not keep the fixed six-slide rule"
    )

    for direction in ("editorial", "structured", "poster", "minimal"):
        assert direction in lowered, f"composition direction {direction!r} must appear"
    assert "composition" in lowered and "direção" in lowered, (
        "composition.direction must guide section, grid and rhythm choices"
    )

    for term in ("topbar", "sidebar", "dialog", "skip link"):
        assert term in lowered, f"app details must include {term}"
    for term in ("logo", "cores", "mini cases", "prova"):
        assert term in lowered, f"brand-kit details must include {term}"
    for term in ("cartaz", "convite", "menu"):
        assert term in lowered, f"blank details must include {term}"

    for term in ("1280", "1080", "375"):
        assert term in text, f"formats.md must state the {term} stage/viewport"
    for job in ("vende", "explica", "apresenta", "interrompe", "opera"):
        assert job in lowered, f"the format map must state that the format {job}"
    assert "mockup" in lowered, "social must be described as a mockup, not an export"
    assert "[placeholder" in text and "Nota" in text, (
        "unresolved copy must stay a placeholder and be listed in the Nota"
    )


def test_brandbook_references_exist_and_stay_lean() -> None:
    for name in BRANDBOOK_REFERENCES:
        text = read_ref(name)
        assert text.startswith("# "), f"{name}.md must start with an h1"
        assert len(text) > 800, f"{name}.md is too thin to be a reference"
        lines = len(text.splitlines())
        assert lines < 300 or has_toc(text), f"{name}.md has {lines} lines without a TOC"


def test_recipes_documents_the_seven_recipes_and_the_map() -> None:
    text = read_ref("recipes")
    lowered = text.lower()

    for recipe in RECIPES:
        assert re.search(rf"(?m)^### {recipe}\b", text), (
            f"recipes.md needs a ### {recipe} section"
        )
    for label in (
        "Job",
        "Container",
        "Chrome",
        "Density",
        "Grid",
        "Imagery",
        "Example",
        "Avoid",
    ):
        assert text.count(f"**{label}:**") == len(RECIPES), (
            f"every recipe needs a **{label}:** line "
            f"({text.count(f'**{label}:**')} found for {len(RECIPES)} recipes)"
        )

    for fmt, default in FORMAT_RECIPE.items():
        assert f"`{fmt}` | `{default}`" in text, (
            f"recipes.md must map {fmt} to its default recipe {default}"
        )
    assert "recipe_for" in text and "data-recipe" in text, (
        "recipes.md must document the selection API and the body marker"
    )
    assert "deviation" in lowered or "desvio" in lowered, (
        "recipes.md must allow named deviations from a recipe"
    )


def test_grid_covers_structure_and_logo_derivation() -> None:
    text = read_ref("grid")
    lowered = text.lower()

    for term in ("columns", "gutters", "margins", "baseline", "breakpoints", "bleed"):
        assert term in lowered, f"grid.md must cover {term}"
    assert "logo" in lowered and re.search(
        r"(?i)(derive|deriva|nasce).{0,60}(logo|geometr)", text
    ), "grid.md must derive the grid from the logo geometry"
    assert re.search(r"(?i)grid (first|primeiro)|grid.{0,20}primeiro elemento", text), (
        "grid.md must state that the grid comes first, not decoration"
    )
    assert "65ch" in text or "measure" in lowered, (
        "grid.md must connect the grid to the reading measure"
    )
    assert "--b-gutter" in text, "grid.md must name the gutter token"


def test_iconography_is_support_not_protagonist() -> None:
    text = read_ref("iconography")
    lowered = text.lower()

    for term in ("family", "stroke", "modular grid", "sizes", "tiles", "support", "app"):
        assert term in lowered, f"iconography.md must cover {term}"
    assert "design.icons.family" in text, (
        "iconography.md must point at the brand's icon family field"
    )
    assert "assets/icons.json" in text, (
        "iconography.md must point at the semantic icon map"
    )
    assert "aria-hidden" in lowered and "aria-label" in lowered, (
        "iconography.md must document the accessible name rules"
    )
    assert "never" in lowered or "nunca" in lowered, (
        "iconography.md must state the icon's support role"
    )


def test_imagery_covers_modes_treatment_and_avoid_list() -> None:
    text = read_ref("imagery")
    lowered = text.lower()

    for mode in ("photo", "illustration", "abstract", "none"):
        assert f"`{mode}`" in text, f"imagery.md must document the {mode} mode"
    for term in ("treatment", "subject", "avoid", "ratio", "placeholder"):
        assert term in lowered, f"imagery.md must cover {term}"
    assert "placehold.co" in text, "imagery.md must document the placeholder path"
    assert "random stock" in lowered and "undraw" in lowered, (
        "imagery.md must rule out random stock and unDraw"
    )
    assert "images.json" in text, "imagery.md must document the licensed image manifest"
    assert "alt" in text, "imagery.md must document the alt text rule"


def test_routes_propose_a_recipe_chrome_and_container() -> None:
    text = read_ref("discovery")
    routes = len(re.findall(r"(?m)^### Rota [A-Z]\b", text))
    for field in ("Receita", "Chrome", "Container"):
        assert text.count(f"**{field}:**") == routes, (
            f"each route needs **{field}:** "
            f"({text.count(f'**{field}:**')} found for {routes} routes)"
        )
    assert re.search(r"(?i)proponha|propose", text), (
        "recipe, chrome and container must be proposals, not questions"
    )


def test_formats_maps_each_format_to_its_recipe() -> None:
    text = read_ref("formats")
    for fmt, default in FORMAT_RECIPE.items():
        assert f"`{fmt}` | `{default}`" in text, (
            f"formats.md must map {fmt} to its default recipe {default}"
        )
    for recipe in RECIPES:
        assert f"`{recipe}`" in text, f"formats.md must name the {recipe} recipe"
    assert "customize" in text.lower() or "sobrescrev" in text.lower(), (
        "formats.md must state that the format recipe can be overridden per format"
    )


def test_brandbook_rules_are_appended_to_application_references() -> None:
    for name in ("components", "design-principles"):
        text = read_ref(name)
        lowered = text.lower()
        for term in ("grid", "iconograph", "baseline", "imagery"):
            assert term in lowered, f"{name}.md must carry the brandbook rule for {term}"
        assert "brandbook" in lowered, f"{name}.md must mark the appended brandbook rules"


def test_voice_is_brand_agnostic() -> None:
    text = read_ref("voice")
    lowered = text.lower()

    assert re.search(r"(?i)agn[óo]stic", text), (
        "voice.md must present a brand-agnostic tone framework"
    )
    assert re.search(r"(?i)derivad\w*\s+dos\s+atributos", text), (
        "tones must be derived from the approved attributes"
    )

    tones = re.findall(r"(?m)^### Tom \d+\b", text)
    assert 3 <= len(tones) <= 4, f"expected 3-4 tones, found {len(tones)}"
    for token in ("SOMOS", "NÃO SOMOS", "Certo", "Errado"):
        assert token in text, f"voice.md must use the label {token}"
    assert text.count("**Direcionamento:**") == len(tones), (
        "each tone needs a Direcionamento line"
    )

    contexts = ("consultoria", "app de saúde", "museu", "perfum", "pizzaria")
    found = [context for context in contexts if context in lowered]
    assert len(found) >= 4, (
        "examples must span different contexts, "
        f"found {len(found)} of {len(contexts)}"
    )
    assert lowered.count("forno & brasa") <= 1, (
        "voice.md cannot depend on a single brand for every example"
    )

    for token in ("emoji", "inclusiv", "estrangeir", "2ª pessoa"):
        assert token in lowered, f"voice.md must state the {token} rule"
    assert re.search(r"(?m)^\|.*Canal.*Tom", text), (
        "voice.md needs a channel -> tone table"
    )

    assert "[placeholder" in text, "missing copy must stay a [placeholder]"
    assert re.search(r"(?i)\b(nota|note)\b", text), (
        "unresolved copy must be listed in the delivery note"
    )
    assert re.search(r"(?i)(invent|fabrica)", text), (
        "voice.md must forbid invented facts"
    )


def test_logo_keeps_cascade() -> None:
    text = read_ref("logo")
    lowered = text.lower()

    positions = {}
    for variant in ("C", "B", "A"):
        match = re.search(rf"(?m)^### {variant}\b", text)
        assert match, f"logo.md needs a ### {variant} section"
        positions[variant] = match.start()
    assert positions["C"] < positions["B"] < positions["A"], (
        "the cascade must be documented C -> B -> A"
    )

    assert "16px" in text, "logo.md must keep the 16px test"
    assert "currentColor" in text, "the symbol must use currentColor"
    assert "--b-space-1" in text, "the breathing area must use --b-space-1"
    assert re.search(r"\bS\b", text), "logo.md must name the breathing unit S"
    assert re.search(r"(?i)(unidade de espa[çc]amento|spacing unit)", text), (
        "breathing area S must follow the configured unit (4 or 8)"
    )
    assert re.search(r"(?i)light.*dark|claro.*escuro", text), (
        "the logo must be tested on light and dark"
    )
    assert "monogram" in lowered and "wordmark" in lowered
    assert re.search(r"degrade|degrada", lowered), (
        "a detailed idea must explicitly degrade"
    )
    assert "bg-primary" in text and "text-on-primary" in text, (
        "a monogram tile must use bg-primary + text-on-primary"
    )
    assert "detailed" in lowered or "illustrativ" in lowered or "ilustrad" in lowered, (
        "logo.md must cover the detailed illustrative idea"
    )


def test_components_has_required_patterns() -> None:
    text = read_ref("components")
    lowered = text.lower()

    headings = [
        heading
        for heading in re.findall(r"(?m)^## (.+)$", text)
        if heading.casefold() != "brandbook"
    ]
    expected = len(COMPONENT_PATTERNS)
    assert len(headings) == expected, (
        f"components.md must document exactly {expected} patterns; "
        f"found {len(headings)}: {headings}"
    )
    for pattern in COMPONENT_PATTERNS:
        assert pattern in lowered, f"components.md is missing the {pattern!r} pattern"

    for token in (
        "bg-surface",
        "text-fg-muted",
        "border-line",
        "border-line-input",
        "bg-success-soft",
        "text-success",
        "bg-chart-1",
        "text-on-band",
    ):
        assert token in text, f"components.md must use the v2 token {token!r}"
    assert "tokens only" in lowered or "semantic tokens" in lowered, (
        "components.md must state the tokens-only rule"
    )
    assert "dark" in lowered, "every component must be documented in light and dark"
    assert "aria" in lowered, "components.md must document accessible names/roles"
    assert "wcag" in lowered, "components.md must reference WCAG 2.2 AA"


def test_components_document_the_primitives() -> None:
    text = read_ref("components")
    lowered = text.lower()

    for primitive in (
        "`.be-btn`",
        "`.be-btn--primary`",
        "`.be-btn--secondary`",
        "`.be-btn--ghost`",
        "`.be-btn--danger`",
        "`.be-btn--sm`",
        "`.be-input`",
        "`.be-select`",
        "`.be-textarea`",
        "`.be-chip`",
        "`.be-badge`",
        "`.be-icon`",
        "`.be-tile`",
        "`.be-stack-compact`",
        "`.be-card`",
    ):
        assert primitive in text, f"components.md must document the {primitive} primitive"

    for token in (
        "--b-control-sm",
        "--b-control-md",
        "--b-control-lg",
        "--b-icon-16",
        "--b-icon-32",
        "--b-tile-32",
        "--b-tile-48",
        "--b-stack-tight",
    ):
        assert token in text, f"components.md must document the {token} token"

    assert "components/controls.html" in text, (
        "components.md must point at the generated component sheet"
    )
    assert "<!-- COMPONENT:" in text, (
        "components.md must document the sheet's COMPONENT markers"
    )
    for rule in ("min-height", "60–68ch", "min-width: 0", "nowrap"):
        assert rule in text, f"components.md must state the {rule!r} rule"
    assert "optical" in lowered, "components.md must ban optical padding"


def test_components_use_icons_charts_placehold() -> None:
    text = read_ref("components")
    for fragment in (
        "<iconify-icon",
        "currentColor",
        "BrandCharts",
        "Chart.js",
        "placehold.co",
        "--b-chart-1",
        "data-theme",
    ):
        assert fragment in text, f"components.md must document {fragment!r}"


def test_components_document_section_blocks() -> None:
    text = read_ref("components")
    lowered = text.lower()

    assert "section blocks" in lowered, (
        "components.md must document the section blocks"
    )
    for marker in ("data-block", "data-scaffold", "data-view"):
        assert marker in text, f"components.md must document {marker}"
    assert "primitives" in lowered, (
        "section blocks must be documented as composing the primitives"
    )
    assert "optional" in lowered, (
        "the block catalog must be documented as optional vocabulary"
    )


def test_design_principles_has_composition_directions() -> None:
    text = read_ref("design-principles")
    lowered = text.lower()

    for principle in (
        "message",
        "space",
        "surfaces",
        "hierarchy",
        "mobile-first",
        "data",
        "accessib",
        "dark",
        "avoid",
    ):
        assert principle in lowered, (
            f"design-principles.md must cover {principle!r}"
        )

    for direction in ("editorial", "structured", "poster", "minimal"):
        assert direction in lowered, (
            f"design-principles.md must define the {direction!r} direction"
        )
    assert "starting point" in lowered and "mold" in lowered, (
        "design-principles.md must say the skeleton is a starting point, not a mold"
    )
    assert "one accent" in lowered or "um destaque" in lowered, (
        "design-principles.md must limit the accent to one per screen"
    )
    assert "random stock" in lowered and "undraw" in lowered, (
        "design-principles.md must rule out random stock and unDraw"
    )

    for rule in ("min-height", "optical", "60–68ch", "min-width: 0", "nowrap"):
        assert rule in text, f"design-principles.md must state the {rule!r} rule"
    assert "stack" in lowered, "design-principles.md must state the pair-stack rule"


def test_sections_catalog_has_required_sections() -> None:
    text = read_ref("sections")
    lowered = text.lower()

    headings = re.findall(r"(?m)^## (.+)$", text)
    assert len(headings) == 20, (
        "sections.md must catalog 20 sections; "
        f"found {len(headings)}: {headings}"
    )
    for term in SECTION_TERMS:
        assert term in lowered, f"sections.md is missing the {term!r} section"

    for variant in ("split", "centered", "editorial", "product"):
        assert variant in lowered, f"hero must document the {variant!r} variant"

    for label in ("**When:**", "**Structure:**", "**Classes/tokens:**", "**Copy job:**"):
        assert text.count(label) == len(headings), (
            f"every section needs a {label} line "
            f"({text.count(label)} found for {len(headings)} sections)"
        )
    assert "not a renderer" in lowered, (
        "sections.md must stay a catalog, not a renderer"
    )


def test_sections_map_the_catalog_to_blocks() -> None:
    text = read_ref("sections")
    lowered = text.lower()

    assert "block" in lowered, "sections.md must mention the blocks"
    for block in (
        "hero-split",
        "proof",
        "steps",
        "cta",
        "report-table",
        "app-board",
        "app-states",
        "app-form",
    ):
        assert f"`{block}`" in text, f"sections.md must map the catalog to {block}"
    assert "optional" in lowered, "sections.md must call the blocks optional"


def test_integrations_validation_may_use_a_local_server() -> None:
    text = read_ref("integrations")
    lowered = text.lower()

    assert "self-contained" in lowered, (
        "integrations.md must describe the output as self-contained"
    )
    assert "local server" in lowered, (
        "integrations.md must allow a local server for validation"
    )
    assert "no local server" not in lowered, (
        "integrations.md must not claim a local server is never needed"
    )
    assert "file://" in text, "integrations.md must keep the file:// check"
    assert "portability" in lowered, (
        "integrations.md must call file:// a portability check"
    )


def test_brand_readme_template_documents_delivery_and_app_pages() -> None:
    path = ROOT / "assets" / "brand-readme-template.md"
    assert path.is_file(), "missing assets/brand-readme-template.md"
    text = path.read_text(encoding="utf-8")
    lowered = text.lower()

    assert "BRIEF.md" in text, "the README template must point at BRIEF.md"
    assert "app/" in text, "the README template must mention app pages"
    assert "self-contained" in lowered, (
        "the README template must describe self-contained output"
    )
    assert "local server" in lowered, (
        "the README template must allow a local server for validation"
    )
    assert "file://" in text, "the README template must keep the file:// check"
    assert "portability" in lowered, (
        "the README template must call file:// a portability check"
    )
    assert "not the only" in lowered, (
        "file:// must not be presented as the only validation"
    )


def test_integrations_documents_dependencies() -> None:
    text = read_ref("integrations")
    lowered = text.lower()

    for fragment in (
        "Tailwind v4",
        "@tailwindcss/browser",
        "4.3.3",
        "@theme",
        "@theme inline",
        "@custom-variant dark",
    ):
        assert fragment in text, f"integrations.md must document {fragment!r}"

    for fragment in (
        "<iconify-icon",
        "iconify-icon@3.0.0",
        "currentColor",
        "design.icons.family",
        "assets/icons.json",
        "fluent",
        "lucide",
        "phosphor",
        "tabler",
    ):
        assert fragment in text, f"integrations.md must document {fragment!r}"

    for fragment in (
        "BrandCharts",
        "colors",
        "create",
        "refresh",
        "Chart.js",
        "chart.js@4.4.7",
        "--b-chart-1",
        "--b-chart-8",
        "--b-fg-subtle",
        "--b-line",
        "--b-surface",
        "data-theme",
    ):
        assert fragment in text, f"integrations.md must document {fragment!r}"

    assert "https://placehold.co/{w}x{h}/{bg}/{fg}?text=" in text, (
        "integrations.md must spell out the placehold.co URL pattern"
    )
    for fragment in ("data-placehold-dark", "hex without", "alt"):
        assert fragment in text, f"integrations.md must document {fragment!r}"

    for fragment in (".axe.html", "axe-core", "wcag22aa", "#axe-out", "WCAG 2.2"):
        assert fragment in text, f"integrations.md must document {fragment!r}"

    assert "internet" in lowered, "integrations.md must state the internet requirement"
    assert "offline" in lowered, "integrations.md must state the offline caveat"
    assert "random stock" in lowered and "unDraw" in text, (
        "integrations.md must rule out random stock and unDraw by name"
    )
    assert "images.json" in text, (
        "integrations.md must document the licensed image manifest"
    )
    assert "not used" in lowered or "never" in lowered, (
        "integrations.md must state that random stock/unDraw are not used"
    )


def test_references_have_no_v1_or_product_flavor() -> None:
    for name in REFERENCE_NAMES + APPLICATION_REFERENCES + BRANDBOOK_REFERENCES:
        text = read_ref(name)
        lowered = text.lower()
        for banned in ("--flavor", "data-flavor", "gc-", "gupy"):
            assert banned not in lowered, f"{name}.md still mentions {banned!r}"
        assert not re.search(r'(?i)"version"\s*:\s*1\b', text), (
            f"{name}.md still documents the v1 version value"
        )
        assert not re.search(r"(?i)version:\s*1\b", text), (
            f"{name}.md still documents the v1 version value"
        )
        assert "allowed_pairs" not in lowered, f"{name}.md still documents allowed_pairs"
        assert "colors.secondary" not in lowered, f"{name}.md still has v1 colour keys"
        assert not re.search(r"colors\.primary(?!\})", lowered), (
            f"{name}.md still has v1 colour keys"
        )

    assert '"version": 2' in read_ref("tokens"), "tokens.md must pin the v2 contract"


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

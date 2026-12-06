---
name: brand-engine
description: Use when someone has a vague brand idea, a loose color, a missing logo, or reference screenshots and needs a defensible, flexible identity turned into a valid DESIGN.md, an approved HTML brand manual, a brand-kit, and 2–3 HTML formats (landing, deck, report, social, app) built with Tailwind v4, Iconify, Chart.js and placehold.co. Also use when asked to "create a brand", "build a brand guide", "make a one-pager with my brand", "turn this into slides", or to restyle a page for a new brand. Not for .pptx, PDF, Word or e-mail export, social image export, production React/Vue components, or a complete e-commerce build.
metadata:
  version: "0.5.0"
---

# Brand Engine

**CRITICAL LANGUAGE RULE:** All copy, labels, questions and deliverables must be in the language the user speaks to you in. Portuguese in, Portuguese out; English in, English out. The default when the user has not written in a language yet is pt-BR. The generator's starter copy is pt-BR: when the user's language differs, translate the manual and every format before delivery and set `Idioma` in the `## Overview` metadata table of `DESIGN.md` (BCP-47, default `pt-BR`); it is emitted as `<html lang>`. Code, CLI flags and file names stay in English.

## Overview

Brand Engine takes the material a small team actually has — a loose color, a logo that does not exist yet, a few inspiration screenshots, one sentence about the business — and produces a brand system that can survive a real client review.

The state is `brand/DESIGN.md`: normative tokens in YAML front matter, the discovery decisions in a readable metadata table, and the brandbook in prose. It is a valid `@google/design.md` document, so `npx lint` can check it and an agent can read it without a parser. The other artifacts are projections of that document: `theme.css`, `tailwind-theme.css`, the component sheet, the manual and the brand-kit.

The manual is the source of truth for approval. The brand-kit is the proof of the system. Delivery is planned in `BRIEF.md` and composed page by page: a shell (head, theme, logo, chrome, scripts) plus section blocks, following the route's anatomy. The format names the job; the experience type — `formats`, `surface` or `application` — decides whether the delivery is independent pieces, one product screen, or a navigable multi-page/multi-view product. `--starter` keeps the old full-page demo renderer for quick prototypes. Every HTML file is single-file, mobile-first (375px), light/dark with a switch, and styled only through semantic tokens. Internal `.html` navigation links between sibling pages are allowed; runtime assets (CSS, JS, images, fonts) stay inline or remote. The target is WCAG 2.2 AA.

The skill is flexible by design: the route carries the visual system (color roles, type, shape, composition, icons, imagery), the experience, per-page anatomy and interactions, and proposes a **composition recipe** per delivered format. A recipe decides chrome, container and density; the composition comes from the BRIEF's page map and blocks. The skill is self-contained and vendored: scripts, assets and references live here, and generated brand artifacts live in the user's working directory, never inside this skill.

## Hard Gates

<HARD-GATE>
**No unlabeled fabrication.** Demo content is the default: every material is filled from the `## Demo` block with an invented, niche-specific case, and every generated page carries the visible localized demo label (English “Demo · fictional content”, Portuguese “Demonstração · conteúdo fictício”, Spanish “Demostración · contenido ficticio”) with `data-demo-label="demo"` and `data-content="demo"`. Never present fiction as fact: no real client, person, award or trademark, and no number presented as real proof. With `Conteúdo | real`, the v0.3 contract applies: user-supplied facts enter, if a needed fact is missing ask once, every missing fact becomes `[placeholder — what is needed]`, the demo label is absent (`data-content="real"`) and every gap is listed in the delivery note. Derived values such as Pantone approximations must be labeled as approximations.
</HARD-GATE>

<HARD-GATE>
**DESIGN.md is the canonical state.** The brand system lives in `brand/DESIGN.md`; the CSS, logo, manual, kit and component sheet are compiled from it. Never create a second source of truth: no `brand.json` is read or written in the normal flow. A legacy `brand.json` stops the flow and points to the one-way migration.
</HARD-GATE>

<HARD-GATE>
**Pages are single-file.** Every delivered page inlines its CSS and scripts and loads no local runtime asset; it never references `brand/theme.css` at runtime. Internal `.html` navigation links to sibling pages are allowed: an application is a set of self-contained pages, not a runtime bundle. Runtime assets (CSS, JS, images, fonts) are inline or remote; `brand/theme.css` is a portable artifact for a real Tailwind project, not a page dependency.
</HARD-GATE>

<HARD-GATE>
**Manual approval is mandatory.** Do not generate the brand-kit or any format before the user explicitly approves the manual. The gate is prompt-only: it lives in this wording, not in a script. No script reads the acceptance flag or blocks `new_page.py`; you are the enforcement.
</HARD-GATE>

<HARD-GATE>
**Never overwrite without `--force`.** Every generator accepts `--force`, but generated files never replace an existing file without it. If a target exists, stop and ask; only pass `--force` when the user explicitly asks to replace it.
</HARD-GATE>

<HARD-GATE>
**Brand artifacts stay outside the skill.** Never write `DESIGN.md`, `theme.css`, `tailwind-theme.css`, `logo.svg`, the manual, the brand-kit, the component sheet or any format inside `skills/brand-engine/`. The skill directory is code and documentation only.
</HARD-GATE>

<HARD-GATE>
**Only semantic tokens in HTML.** Content uses classes and variables such as `bg-surface`, `text-fg-muted`, `border-line` or `var(--b-primary)`. Never a bare hex in a class or `style`, and never a palette utility such as `bg-blue-600`. The theme must switch to dark without editing content.
</HARD-GATE>

<HARD-GATE>
**The lint gate is 0 errors.** `npx -y @google/design.md@0.4.0 lint brand/DESIGN.md` must report **0 errors** before delivery. Warnings are triaged: fix the palette and component warnings, and justify the tolerated derived-token warnings in one line of the delivery note. Never silence `orphaned-tokens` with a synthetic component.
</HARD-GATE>

<HARD-GATE>
**Online dependencies are part of the contract.** Tailwind, fonts, icons, charts and placeholders load from CDNs. Never promise that a delivered page works offline. Say that it needs internet, and keep textual labels next to every icon.
</HARD-GATE>

## Working with the user

**Propose, don't interrogate.** The skill returns a system the user can react to; it does not collect decisions. Ask only the unanswered discovery questions, then propose the visual system with the route. The user accepts, swaps the route or adjusts one point.

- **Recommended first.** Propose 2–3 routes and mark exactly one as recommended, with the "why" in one line. The same applies to formats: propose the 2–3 that fit the context, and name the experience (`formats`, `surface` or `application`) with one line of why.
- **Granularity on demand.** The default flow does not ask about radius, spacing, scale, icon family, recipe, chrome, blocks or chart colors. If the user asks ("quero ajustar o radius"), open the control and record the choice in `DESIGN.md`.
- **Post-delivery adjustments.** `DESIGN.md` is the state. Token changes (color, type, radius, spacing, shadow, dark) recompile `DESIGN.md` + `theme.css` and restyle each page in place, preserving the composed copy. Recipe, chrome, container or anatomy changes are a recomposition: they need an explicit update of the BRIEF, the manual and the affected pages with `--force` and a copy diff, not a silent swap of header, footer or sections.
- **A new piece on an existing brand** resolves `brand/DESIGN.md`, picks a recipe (`poster` or `blank`), and composes from the primitives without restarting discovery; an application page also follows the existing `BRIEF.md`.
- **The delivery note lists assumptions, content mode and experience.** The user sees what the skill decided for them, which demo content is fictional, which facts are still missing, and what was starter versus composed.

## Execution Flow

### Phase 0: Resolve the brand source

Look for an existing brand in this order and stop at the first hit:

1. `--brand <path>` passed by the user, pointing at a `DESIGN.md`.
2. `./brand/DESIGN.md` in the working directory.
3. If neither exists, ask one short question and run discovery.

A path the user gives always wins. There is no automatic read of `./DESIGN.md`: a single-file project passes `--brand ./DESIGN.md` and accepts that the brand folder is the working directory. If a found document is malformed, say what is wrong and ask for a corrected path; never generate HTML with empty tokens.

A legacy `./brand.json` or `./brand/brand.json` is **not** parsed. Stop and offer the one-way migration:

```bash
python3 <skill>/scripts/migrate_brand_json.py --brand brand.json --out brand [--content real|demo]
```

The script writes `brand/DESIGN.md`, seeds the format → recipe map from the discovery direction and keeps the JSON untouched; ask the user to delete it after validating. `--content` defaults to `real` for an existing brand: supplied facts enter, missing facts stay `[placeholder]`, and no demo label appears. Pass `--content demo` only when the user wants labeled fictional demo content. There is no dual parser and no reverse export.

### Phase 1: Discovery — propose routes

Ask 5–8 short questions, only the ones the user has not already answered. Cover purpose in one sentence, persona, visual territory, archetype, two visual references, productive vs. expressive register, and where the brand will live first (landing, deck, report, social, app). Text is enough; images in the working directory are optional input. A corrupt or unreadable image is ignored with one line of explanation — never a crash, never a retry loop.

Propose 2–3 routes. Mark exactly one as recommended and say why in one line. Each route carries the visual system: named palette roles (`canvas`, `surface`, `ink`, `primary`, optional `accent`/`support[]`), display and body type direction, shape (radius profile, unit 4/8, shadows), icon family, imagery treatment and the 2–3 formats that fit. It also carries the **experience** — `formats` (2–3 independent pieces), `surface` (one operational screen) or `application` (a product with flows and multiple pages/views) — with one line of why, the **anatomy** of each page and, for an application, its **interactions**.

The route also proposes, **per delivered format**, a composition recipe plus the chrome and container it implies: "landing `launch`, header bar, conteúdo 1120; report `document`, banda, 896; app `app`, shell". Show that in the summary. The recipe is chrome, container and density; the BRIEF written after approval carries the page map and blocks. Use `references/discovery.md` for the closed question list and the route template; the recipes are in `references/recipes.md`.

#### Gate 1 — Route confirmation

**Prompt-only.** Generate nothing — no `DESIGN.md`, no `BRIEF.md`, no theme, no logo, no HTML — until the user confirms one route. If the user rejects every route, ask one discriminating question and propose a new set. If the user does not answer, stop and wait; do not guess a route.

### Phase 2: Write DESIGN.md, the BRIEF and build the theme

Create the brand folder and write `brand/DESIGN.md` from the approved route, starting from `<skill>/assets/design-md-template.md`:

- **YAML front matter** with the normative tokens: `colors` (the six roles; `colors.dark.*` holds only the dark overrides, and a dark-first brand puts its values at the top with `colors.light.*` holding the light overrides), `typography` for display and body, `rounded` and `spacing`.
- **`## Overview`** with the `| Campo | Valor |` metadata table: content mode, purpose, persona, territory, archetype, attributes, language, theme, scale, unit, shadows, gradient, feedback, charts, icons, imagery, logo, tone, measure, grid, recipes and the acceptance flag. The table is prose, not YAML; record the route's choices and the format → recipe map here.
- **`## Demo`** with a `| Campo | Valor |` table when `Conteúdo | demo` (the default): `Empresa`, `Oferta`, `Pessoa 1/2`, `Métrica 1/2/3/4`, `Depoimento`, `Autor`, `Contato`, `Legal`, `Imagem 1/2` and `Case`. Write a plausible case for the niche and refine the generator's defaults; the contact uses `example.com`, the legal line uses `00.000.000/0001-00`, and nothing may be a real client, person, award or trademark. With `Conteúdo | real`, omit the section: supplied facts enter and every gap stays `[placeholder]`.
- **A DESIGN.md without the `Conteúdo` row** (for example a returning v0.3 file) still defaults to demo, so `build_theme.py` and `new_page.py` print the actionable line `no Conteúdo row; assuming demo; set | Conteúdo | real | to keep placeholders`. Ask the user before accepting that default on an existing brand.
- **Canonical sections** (Colors, Typography, Layout, Elevation & Depth, Shapes, Motion & Micro-interaction, Voice & Content Strategy, Components, Do's and Don'ts) and the brand extensions (Iconography, Imagery, Logo, Recipes). Write real prose, not only placeholders.

Then compile it:

```bash
python3 <skill>/scripts/build_theme.py --brand brand/DESIGN.md [--out brand] [--force]
```

This emits `brand/theme.css` with `--b-*` variables and `brand/tailwind-theme.css` with the semantic utility mapping (`@theme`, `@theme inline`, `@custom-variant dark`, `--spacing`), writes `brand/components/controls.html` and the portable `brand/README.md`, and replaces only the generated front matter of `brand/DESIGN.md` with the derived semantic, spacing and component tokens. Feedback and chart colors default to `auto`; dark and gradient are optional. Full contract in `references/design-md.md`.

Resolve the logo in cascade order C → B → A and write `brand/logo.svg`:

- **C:** simple symbol (2–3 geometric shapes) plus wordmark.
- **B:** monogram when the C symbol breaks at small sizes or the lockup is too wide.
- **A:** wordmark alone when the symbol idea is too detailed.

All variants share one grid and angle, stay legible at 16px on light and dark, and keep a breathing area equal to the spacing unit `S` (`--b-space-1`, 4px or 8px). The symbol uses `currentColor`; a monogram tile uses `bg-primary` + `text-on-primary`. A detailed illustrative idea is degraded to B or A with a written reason, never traced. Use `references/logo.md`.

`new_page.py` reads `brand/logo.svg` next to `DESIGN.md` and inlines the real logo into the header, manual, brand-kit and sprite; an optional `brand/logo-mark.svg` supplies a symbol-only crop for deck/social. Do not ship a page whose sprite is still the placeholder arch when a logo file exists.

The header and footer logo height comes from `--b-logo-header` (32px default); the symbol crop uses `--b-logo-mark` (28px default). Both are legibility floors, not a header recipe: keep the header compact with padding, but never shrink the wordmark below the token or make the header logo smaller than the footer. A brand may override the token, not add an inline `height:24px` to one placement.

**Write the experience brief.** Before the manual, write `BRIEF.md` beside `brand/`, starting from `<skill>/assets/brief-template.md`. It records the experience type (`formats`, `surface` or `application`), audience, jobs, proposition, signature, flows, content mode and acceptance criteria, plus a machine-readable ````yaml` block with `type`, optional top-level `signature` prose and the page map: `role` (`landing`, `app`, `deck`, `report`, `social`, `surface`), `format`, `file`, `title`, `nav`, `blocks`, `interactions`, optional `recipe` and `content`. `role` chooses the shell, chrome, container and scripts; `format` chooses the base grammar; an optional page `recipe` overrides the format default for that page (page `recipe` > per-format map > brand-wide recipe > default) and the generator applies it to the shell; the manual still summarizes the effective recipe per format (per-page display is pending). `content` is a block → slot map; without it a block renders as a scaffold for you to fill. A block name outside the catalog fails with the list; duplicate names fail because block IDs must stay unique. The `custom` sentinel is the temporary handwritten-HTML route and keeps `data-scaffold="custom"` until its wrapper is replaced. The BRIEF is required for an application, recommended for formats and surface, and never carries tokens: `DESIGN.md` remains the only source of them. The manual renders a summary of this plan.

### No third gate

The approved route already carries the proposed visual system and recipes. There is no third gate between the route and the manual: show a short summary (palette, type, shape, composition, recipe per format), let the user adjust a point there or at the manual gate, and keep moving. The manual gate is the only mandatory gate.

### Phase 3: Manual — the mandatory gate

Generate the manual inside the brand folder:

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --format manual [--brief BRIEF.md] --title "Manual de Marca" --out brand/manual.html
```

The manual contains: purpose and positioning; voice with SOMOS / NÃO SOMOS and right/wrong examples; colors with roles, hex/RGB, feedback, charts, pairs and the optional gradient; display and body type with the scale equation and line-heights; logo construction, approved variant, breathing area and misuses; grid and spacing; icon family and usage; imagery treatment; a short components section that links to the canonical sheet and the brand-kit; composition and application — the BRIEF's experience type, page map, signature and interactions, plus the effective recipe per format; applications as a link to the kit; and signature. It reads the brand's own Grid, Iconography, Imagery, Logo, Recipes and composition prose from `DESIGN.md`. "NÃO SOMOS" is proposed from the route and attributes and confirmed at the gate. Use `references/formats.md`.

#### Gate 2 — Manual approval (mandatory, prompt-only)

**Prompt-only.** Present the manual path and a short checklist, then ask for an explicit `ok`. The manual gate approves the brandbook and the experience plan together. The gate is wording, not enforcement: no script reads the acceptance flag or blocks the next phase. Do not generate any template — not the brand-kit, not a landing — until the user says ok. If the user requests changes, revise the manual and repeat this gate. If the user does not answer, stop; the job stays at the manual. Record the approval as `| Aceite | true |` in the `DESIGN.md` metadata table only after the explicit ok.

### Phase 4: Brand-kit and formats

After approval, generate the brand-kit by default:

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --format brand-kit --title "Brand Kit" --out brand/brand-kit.html
```

The brand-kit is the living proof of the system and the menu of formats: logo, colors, feedback, charts, type, icons, imagery, components and mini cases. It uses the `showcase` recipe by default, so it does not share the manual's reading chrome; the manual keeps `document`. It is not one of the 2–3 delivery formats. If the user asked for a single artifact ("só o relatório", "sem kit"), skip the brand-kit and say so in the delivery note.

Then confirm the 2–3 delivery formats (a lightweight choice, not a gate) and compose each page from the approved BRIEF. The default CLI path is composition: the shell supplies the head, theme, logo, chrome and scripts, and the page map supplies the blocks. Use `--page` whenever the BRIEF has more than one page:

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --brief BRIEF.md --page <page-file> --out <dir> [--theme light|dark|system|light-only|dark-only] [--force]
```

With `--brief`, an explicit `.html` `--out` must match the selected BRIEF `page.file` suffix; passing a directory preserves the full mapped path and relative nav automatically.

Without `--brief`, a delivery format renders the empty shell with an empty `<main>`; an `app` shell is marked `surface`, while the other formats stay `formats`. Compose it by hand from the catalog:

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --format <fmt> --title "..." --out <name>.html [--theme light|dark|system|light-only|dark-only] [--force]
```

`--starter` is the explicit opt-in to the old full-page renderer, which in demo mode fills every default slot from `## Demo`. It is for quick prototypes, not the delivery default, and cannot be combined with `--brief`; `manual` and `brand-kit` are always complete and ignore `--starter`.

Each page uses the recipe the route proposed in the `Receitas` row of `DESIGN.md`; the generator renders `data-recipe` on `<body>`, chooses the header/footer/toggle variant and gives `<main>` the container class of that recipe. A per-format entry overrides the brand-wide recipe, and a named deviation is recorded in the manual. Recipes, chrome and container policy are in `references/recipes.md`; primitives and component patterns are in `references/components.md`.

Build the experience the BRIEF declares:

- `formats`: the 2–3 independent pieces, each from its page entry; no app is forced.
- `surface`: one `app` screen — a dashboard or operational panel is a valid delivery, not a failed application.
- `application`: a navigable product; the BRIEF needs at least one `app` role. Compose the pages/views and the flows it describes. The checker requires either at least two distinct non-empty `[data-view]` IDs or at least two distinct sibling `.html` targets (duplicates and the current page do not count, and categories are not summed); the quality bar is 3+ pages/views and 2 real flows with navigation, state changes and reachable empty/loading/error states. The app shell builds its topbar and sidebar links from the BRIEF's `app` pages. Every page stays single-file.

An application requires a complete BRIEF: if the user asks for one, write the map or downgrade the delivery to `surface`; never invent an application silently. If the context only needs a landing, report or deck, skip the app and say so. The manual governs, the brand-kit proves the components, and the application proves the brand in its own category.

To adjust a delivered page after approval (palette, type, spacing, radius, shadow, gradient) without losing composed copy, restyle only its generated theme blocks:

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --restyle --out <page>.html
```

Use `--force` for a full regeneration only when the user explicitly asks to replace the page, and for any recipe or chrome change.

| Format | Job |
|---|---|
| `manual` | Governs: the approval artifact and source of truth. |
| `brand-kit` | Proves: the living proof and format menu. |
| `onepage` | Sells: one promise, one action. |
| `report` | Explains: conclusion first, evidence next. |
| `deck` | Presents: one idea per slide, at 1280×720. |
| `social` | Interrupts: 1080×1080, 1080×1920 and 1080×1350 mockups. |
| `app` | Operates: the product surface, as a single `surface` or as an application page. |
| `blank` | Hosts: cartaz, convite, menu, cheatsheet or any custom page. |

Every delivery page is a starting point, not a mold: the shell, the catalog blocks and the starter copy are vocabulary; keep, cut, merge or add sections until the argument is right, guided by the recipe and `composition.direction`. Compose from `references/components.md`, `references/sections.md` and `references/grid.md`; use `references/formats.md` for each format's job, the block names and the BRIEF contract; use `references/voice.md` for tone. Copy inherits the manual's voice but is never pasted unchanged across formats.

The manual, the brand-kit and the `--starter` path take their demo copy from the `## Demo` block. In demo mode (the default) the generator fills those materials; a composed block without `content` stays a scaffold for you to fill from the same `## Demo` values. Every delivered demo page carries `data-content="demo"`, the stable `data-demo-label="demo"` marker and the visible demo note in the brand language (images are the inline SVG or themed `placehold.co` demo asset, captioned in the same language), and no `[placeholder]` remains. In `Conteúdo | real`, missing numbers, dates, names, claims and quotes stay `[placeholder]`, the demo note is absent, and every gap is listed in the delivery note.

### Phase 5: Validate and deliver

Run the checker on every generated HTML file:

```bash
python3 <skill>/scripts/check_page.py <file> [<file> ...] [--strict] [--brand brand/DESIGN.md] [--brief BRIEF.md] [--root .]
```

Fix every **ERROR**. Fix **WARN** unless there is a written reason not to; the consistency warnings (raw control height, icon without a size class) are usually real. The composition rules: `[data-scaffold]` is an ERROR (a block still lacks content); `data-composition="starter"` or `"shell"` is a WARN (an unfinished delivery); `data-experience="application"` without either two distinct non-empty `[data-view]` IDs or two distinct sibling `.html` targets is a WARN (ERROR under `--strict`); a broken internal `.html` link is an ERROR. `--brief` checks that every passed delivery page is in the page map and carries its expected experience: `application` only for an application BRIEF's `app` role, `formats` for its other roles and every formats page, or `surface` for a surface page; `manual` and `brand-kit` are brand artifacts checked from `DESIGN.md` and do not need a BRIEF entry. Relative hrefs resolve only from the containing page; `--root` resolves root-relative `/...` hrefs (or bare HTML strings with no page directory). The content rule follows the mode the page declares: a demo page (`data-content="demo"`) must carry the stable `[data-demo-label="demo"]` marker (also `[data-demo-note]`) with non-empty text in the brand language and must not contain `[placeholder`; a real page (`data-content="real"`) must not carry the demo note and may keep placeholders. A page without `data-content` gets a WARN (ERROR under `--strict`), and `--brand` rejects a page whose declared mode disagrees with the brand `Conteúdo`. Then lint the state:

```bash
npx -y @google/design.md@0.4.0 lint brand/DESIGN.md
```

**0 errors** is hard. Fix warnings in the palette and components; justify tolerated derived-token warnings (charts, feedback, unreferenced dark variants) in one line of the delivery note. On a post-delivery brand adjustment, use the diff instead of eyeballing:

```bash
npx -y @google/design.md@0.4.0 diff brand/DESIGN.md brand/DESIGN-anterior.md
```

Then check at 375px width, in light and dark, with keyboard navigation. For `deck`, confirm no slide overflows 1280×720; for `social`, respect the safe zones.

For a `surface` or `application`, exercise the flows from the BRIEF in a browser: navigation and `aria-current`, filters, dialogs (focus trap, Esc, focus return), forms (validation and confirmation), state changes, and reachable empty/loading/error states. Serve the folder with `python3 -m http.server` (or Playwright `webServer`); a local server is allowed and recommended for flows, internal links and dialogs. `file://` is the final portability check: every page must also open directly without a server. CDNs still need internet.

If a browser is available, run the optional rendered audit and inspect the pages:

```bash
python3 <skill>/scripts/axe_copy.py <file>
```

Open the `.axe.html` copy in the browser (local server or `file://`), read `#axe-out`, then delete the copy. If no browser is available, say the behavioral and visual checks were not performed.

Deliver with the path and a 1–2 line note: what is inside, how to use it (deck keys, theme switch), the experience type, the recipe and chrome chosen per format, which pages are starter versus composed, the flows tested, what was assumed, the lint result, the content mode, which demo content is fictional (“substitua antes de publicar”) and which placeholders remain in real mode. Do not paste the full content of the files into chat.

## Dependencies

All pages need internet for CDN assets (Tailwind, fonts, icons, charts). Every page is self-contained: runtime assets are inline or remote, and internal `.html` links connect sibling pages. Validation may use a local server (`python3 -m http.server`) for flows, links and dialogs; `file://` is the final portability check, not the only method. Offline they lose styling, icons and charts even though the HTML is local; there is no offline mode and no service worker.

- **PyYAML.** `scripts/design_md.py` reads the `DESIGN.md` front matter with PyYAML. If it is missing, the CLI stops with one actionable line (`python3 -m pip install pyyaml`) or falls back to `npx export --format dtcg`; it never generates HTML with empty tokens.
- **Node / npx.** The `@google/design.md@0.4.0` CLI is the lint gate and the `diff` tool for post-delivery adjustments. The build itself stays offline and does not need Node.
- **Tailwind v4.** The preview pins the browser build, `@tailwindcss/browser@4.3.3`; it compiles in the browser and is a preview convenience, not a production dependency. `tailwind-theme.css` is the portable contract: a real project installs Tailwind v4 and imports `theme.css` + `tailwind-theme.css`, keeping the semantic classes.
- **Google Fonts.** Display and body families load from the Google Fonts CDN; the fallback stack recorded in `DESIGN.md` keeps the page readable if they fail.
- **Iconify.** `iconify-icon@3.0.0` (~24KB); the family comes from the `Ícones` metadata row (`fluent` default, `lucide`, `phosphor`, `tabler`). SVG inherits `currentColor`; decorative icons are `aria-hidden`, meaningful icons have a label.
- **Chart.js.** `chart.js@4.4.7` loads only on `report`, `app` and `brand-kit`. The generated `BrandCharts` helper reads `--b-chart-1`…`--b-chart-8`, `--b-fg-subtle`, `--b-line` and `--b-surface`, and rebuilds on theme change.
- **placehold.co.** Images use `https://placehold.co/{w}x{h}/{bg}/{fg}?text=...` with brand hex without `#`; a dark variant is provided per image and swapped by the theme script. `alt` describes the intention.
- **`axe_copy.py`.** Optional rendered contrast/a11y audit; needs a browser and internet.
- **Not used:** no random stock photography, no unDraw; no offline promise. A licensed photo may be supplied through `brand/assets/images.json` with a demo caption and credit.

See `references/integrations.md` for the pinned URLs and limits.

## Output Contract

The brand system lives in one folder; the site deliverables stay outside it. All paths are relative to the user's working directory, and nothing is written inside the skill.

```text
BRIEF.md                 # experience plan: type, page map, blocks, interactions, acceptance
brand/
  DESIGN.md              # canonical state: YAML tokens, metadata table, ## Demo, prose
  theme.css              # compiled --b-* tokens (light/dark)
  tailwind-theme.css     # Tailwind v4 semantic map
  logo.svg               # approved logo, inlined by the generator
  logo-mark.svg          # optional symbol-only crop for deck/social
  manual.html            # approval artifact, generated from DESIGN.md
  brand-kit.html         # living proof and format menu
  components/
    controls.html        # canonical component sheet
  README.md              # portable usage and React/Vue handoff guide
  assets/
    images.json          # optional remote demo photography (image-1/image-2)
index.html               # delivered formats, at the root or in --out
report.html
app/
  index.html             # application pages, each single-file
  ordem.html
```

| File | Contents |
|---|---|
| `BRIEF.md` | The experience plan: type (`formats`, `surface` or `application`), audience, jobs, proposition, signature, flows, content and acceptance, plus the machine-readable page map (`role`, `format`, `file`, `title`, `nav`, `blocks`, `interactions`, optional `recipe`/`content`). It references `DESIGN.md` and duplicates no tokens. |
| `brand/DESIGN.md` | The approved state: normative YAML tokens (palette, dark overrides, type, shape, spacing), the `## Overview` metadata table (content mode, purpose, persona, territory, archetype, attributes, language, theme, scale, unit, shadows, gradient, feedback, charts, icons, imagery, logo, tone, measure, grid, recipes, `Aceite`), the demo-mode `## Demo` table (fictional company, offer, people, metrics, quote, contact, legal data, images and case), the compiled semantic/spacing/components block and the brandbook prose. |
| `brand/theme.css` | `--b-*` custom properties for colors, surfaces, text, feedback, charts, focus, type, spacing, layout, controls, icons, tiles, stacks, radius, shadows, optional gradient, light and optional dark. |
| `brand/tailwind-theme.css` | Maps the `--b-*` variables to Tailwind v4 semantic utilities such as `bg-surface`, `text-fg-muted`, `border-line`. |
| `brand/components/controls.html` | The canonical sheet: real markup for each primitive, with `<!-- COMPONENT: name -->` markers, referenced from `## Components`. |
| `brand/README.md` | Portable package guide: files, how to generate a new piece, and how to port the tokens/components to React or Vue. Generated from a template, not a second source of truth. |
| `brand/assets/images.json` | Optional remote demo photography for the manual/kit: `image-1`/`image-2` with `src`, `alt`, `caption` and `credit`. Remote URLs/data URIs only. |
| `brand/logo.svg` | The chosen logo variant: symbol in one color via `currentColor`, a monogram tile as a single solid brand fill, with viewBox and accessible title. |
| `brand/manual.html` | The single-file manual; the approval artifact and source of truth. |
| `brand/brand-kit.html` | The living proof of the system and the format menu; generated by default. |
| Format HTML files | One file per confirmed format (`onepage`, `report`, `deck`, `social`, `app`, `blank`), composed from the BRIEF or the shell + block catalog, single-file, mobile-first, light/dark, tokens only and semantic. |
| `app/*.html` | Application pages, one single-file page per BRIEF entry; the shared shell builds topbar and sidebar navigation from the `app` page roles. |

File names for templates are chosen with the user in kebab-case. Every generated page embeds the logo sprite at the top of `<body>` (`app` uses an inline topbar lockup) and keeps the theme toggle when the brand has both modes. Pages inline their CSS and runtime assets; internal `.html` links between sibling pages are navigation, not a dependency on a local runtime.

## Validation

Before delivering, confirm:

- [ ] `BRIEF.md` exists and matches the delivered files: experience type, and one page entry per page (`role`, `format`, `file`, `title`, `nav`); an `application` has at least two views/internal links and the planned flows were exercised.
- [ ] `brand/DESIGN.md` parses, its metadata table is complete, and `Aceite` is `true` only after the explicit ok.
- [ ] `npx -y @google/design.md@0.4.0 lint brand/DESIGN.md` reports 0 errors; warnings are triaged and the tolerated ones are named in the note.
- [ ] `check_page.py` reports zero ERROR on every generated HTML file; run it with `--brief BRIEF.md --root <dir>` for composed pages.
- [ ] Every delivery page is composed: no `[data-scaffold]`, `data-composition` is not `starter`/`shell`, and `data-experience` matches the BRIEF role (`formats`, `surface`, `application`).
- [ ] Internal `.html` links resolve to files that exist; an application has persistent navigation and `aria-current`; `[data-view]` switchers change content without reloading.
- [ ] Demo materials (the default) carry `data-content="demo"`, the stable `data-demo-label="demo"` marker, the visible demo label in the brand language, and no `[placeholder]`; real materials carry `data-content="real"`, no demo label, and every missing fact stays `[placeholder]` in the note.
- [ ] One `<main>`, one `h1`, heading order intact, accessible names on controls, tables with `caption` and scoped `th`.
- [ ] Only semantic tokens: no bare hex, no palette utilities, no product flavor.
- [ ] Contrast meets WCAG 2.2 AA in light and dark, including feedback and chart tokens; the logo is legible at 16px.
- [ ] Header/footer logo height follows `--b-logo-header` (32px default), the symbol crop follows `--b-logo-mark` (28px), and no placement uses a smaller inline height.
- [ ] Type sizes belong to the generated scale; spacing is a multiple of the brand unit (4 or 8).
- [ ] The recipe per format is the proposed one (or a named deviation); header, footer, toggle and container follow it.
- [ ] Icons are decorative or labeled; demo images are the inline SVG/illustration or themed `placehold.co` demo asset with its demonstration caption, real images use the supplied asset or `placehold.co` with a meaningful `alt` and the dark variant when needed.
- [ ] The `## Demo` table is complete in demo mode (the default), every value is fiction with `example.com` contact and the reserved CNPJ, and `Conteúdo | real` omits the section.
- [ ] Language matches the user; `Idioma` is set (default pt-BR) and matches `<html lang>`; the starter copy was translated when needed.
- [ ] 375px has no horizontal scroll; keyboard reaches all controls; the theme switch works; deck overflow and social safe zones were checked.
- [ ] For `surface`/`application`, the flows were tested over a local server (navigation, filters, dialogs, forms, state changes, empty/loading/error); every page also opens via `file://`.
- [ ] The delivery note says the page needs internet and whether the browser check was performed.

## Boundaries

Do not use this skill for:

- **`brand.json` as state.** The v0.5 contract reads and writes `DESIGN.md` only. A v2 JSON is converted once by `scripts/migrate_brand_json.py`, never parsed at runtime.
- **Product flavor.** No flavor flag, no flavor attribute, no fixed palette or tokens borrowed from another product.
- **Stock imagery.** No random stock and no unDraw. Licensed photography is allowed only through `brand/assets/images.json`, labeled as demonstration with a credit.
- **`.pptx`, Google Slides, PDF, Word or e-mail HTML export.** This skill produces **HTML** only.
- **Social image export (PNG/JPG).** Social formats are HTML mockups at 1080×1080, 1080×1920 and 1080×1350 for reference.
- **Production React/Vue/Next components.** Templates are meant to be componentized later, not shipped as a design system.
- **A complete e-commerce, checkout, payment flow, backend or platform build.** At most, a template that a storefront team can adapt.
- **Self-service onboarding, billing or support products.**

Other limits: Tailwind loads from a pinned CDN and every page needs internet. The manual gate is prompt-only and depends on you actually asking. If the user asks for any out-of-scope deliverable, say what this skill produces and stop.

## References

| Reference | Use it for |
|---|---|
| [design-md.md](references/design-md.md) | The `DESIGN.md` state contract: YAML tokens, metadata and `## Demo` tables, sections, compiled block, lint, diff and the demo/real migration. |
| [discovery.md](references/discovery.md) | The 5–8 questions, route template with experience/anatomy/interactions, optional images and Gate 1. |
| [tokens.md](references/tokens.md) | The normalized token model, `theme.css`, `tailwind-theme.css`, layout tokens and contrast. |
| [formats.md](references/formats.md) | The eight formats, the experience types, the `BRIEF.md` contract, shell/blocks/`--starter`, recipes and copy rules. |
| [brief-template.md](assets/brief-template.md) | The `BRIEF.md` template: experience type, page map YAML, signature, flows and acceptance. |
| [voice.md](references/voice.md) | Brand-agnostic tone derived from attributes, SOMOS / NÃO SOMOS, examples. |
| [logo.md](references/logo.md) | The C → B → A cascade, the 16px test, breathing area and misuses. |
| [recipes.md](references/recipes.md) | The seven composition recipes, their chrome/container/density and the format → recipe map. |
| [grid.md](references/grid.md) | Columns, gutters, margins, baseline, breakpoints, bleed and the logo-derived grid. |
| [iconography.md](references/iconography.md) | Family, stroke, modular grid, sizes/tiles and the support role of icons. |
| [imagery.md](references/imagery.md) | Modes, treatment, subjects, demo vs. real images, the avoid list, ratios and placeholders. |
| [components.md](references/components.md) | 21 component patterns with primitives, semantic classes, light/dark and a11y. |
| [design-principles.md](references/design-principles.md) | Message, space, hierarchy, composition directions and what to avoid. |
| [sections.md](references/sections.md) | The section catalog (hero, proof, app shell, states, forms) — not a renderer. |
| [integrations.md](references/integrations.md) | Tailwind v4, Iconify, Chart.js, `placehold.co`, `axe_copy.py` and the React/Vue handoff contract. |

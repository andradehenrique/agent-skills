# Recipes — the frame grammar

A recipe is not a format, a new skeleton or a composition plan. It is the
grammar of the frame: which header and footer chrome, which theme toggle, which
main container and which density the page uses. The composition comes from the
BRIEF and blocks; the recipe supplies only chrome, container and density around
it. The format decides the content job; the recipe decides the frame.

`scripts/recipes.py` owns the binding tables (`HEADER`, `FOOTER`, `TOGGLE`,
`CONTAINER`, `DENSITY`) and the layout widths in `build_theme.LAYOUT_RECIPES`.
`new_page.render_page` marks the choice on `<body data-recipe="...">` and gives
`<main>` the class from `container_class(recipe)`. The manual renders the same
table, so the documentation and the output cannot drift.

## Why a recipe is not a format

Formats (`onepage`, `report`, `deck`, `social`, `app`, `manual`, `brand-kit`,
`blank`) are jobs. Recipes (`launch`, `showcase`, `catalog`, `app`, `document`,
`editorial`, `poster`) are page grammars. `catalog` and `editorial` prove variety
inside `onepage` and `blank`; the skill never creates a `store` or `article`
skeleton. The route proposes a recipe per delivered format with one line of
"why"; the user reacts to it instead of answering a questionnaire. A recipe
never chooses the page anatomy: the BRIEF's page map and blocks do.

Selection precedence (page `recipe` first, then `recipe_for(fmt, design)`):

0. the BRIEF page `recipe` — the per-page override, applied to the shell;
1. `design.composition.recipes[fmt]` — the explicit per-format override;
2. `design.composition.recipe` — the brand-wide default;
3. `DEFAULT_RECIPE[fmt]` — the starter for that format.

An unknown recipe name fails loudly. Never guess or silently fall back.

## Recipe vs composition

| Layer | Decides | Does not decide |
|---|---|---|
| `BRIEF.md` | Experience type, page map, roles, blocks, interactions, signature, acceptance. | Tokens, chrome or container width (except a page `recipe`, which frames the shell). |
| Blocks | The sections inside `<main>` and their internal hierarchy. | Header, footer, toggle or page count. |
| Recipe | Header/footer/toggle variant, container width and density. | Page anatomy, block list or number of pages. |
| `--starter` | The full demo copy and default sections of the old renderer. | The composition of a delivery page. |

A recipe change is a frame change, not a recomposition: it swaps chrome,
container and density while the blocks and copy stay. Point the `Receitas` row
at the new name and regenerate explicitly with `--force`; `--restyle` keeps the
current `data-recipe` on purpose. A page-level `recipe` in the BRIEF overrides
the format default for that page and the generator applies it to the shell
(`data-recipe`, container, header/footer/toggle, density), so changing the
`Receitas` map changes the brand-wide default for the format but not a page
with its own `recipe`. Changing the page map, the block order
or the flows is recomposition and updates the BRIEF, the manual and the affected
pages.

## The seven recipes

| Recipe | Job | Container | Chrome | Density |
|---|---|---|---|---|
| `launch` | Sell one offer. | contained, 1120px | bar + CTA, footer columns | regular |
| `showcase` | Present a product or experience. | full-bleed alternating with contained content | minimal header, columns footer | airy |
| `catalog` | Discover and compare many items. | catalog, 1360px | bar with search, footer columns | compact |
| `app` | Operate a product surface. | shell, 1280px | shell topbar + sidebar, utility footer | compact |
| `document` | Explain and decide. | reading, 896px | band header, minimal footer | regular |
| `editorial` | Read a story. | reading, 720px | minimal header, minimal footer | airy |
| `poster` | Interrupt with one idea. | full (fixed frame, 100%) | no chrome | variable |

### launch

**Job:** sell one offer with a single action. The reader must understand the
promise and the next step without scrolling twice.
**Container:** `contained` — `--b-container: 1120px`, `--b-container-wide:
1280px`; the hero may bleed while the body stays contained.
**Chrome:** header `bar` (logo + nav + CTA + toggle), footer `columns`, toggle
`icon`; section rhythm `--b-section-y: 64px`.
**Density:** `regular` — comfortable padding, one idea per section.
**Grid:** the brand's columns (usually 12) inside a contained measure; the hero
may span full width with the content aligned to the grid.
**Imagery:** one decisive image or none; a second image competes with the CTA.
**Example:** a landing for a consultancy: headline, proof, mechanism, CTA.
**Avoid:** stacking three CTAs, a carousel of promises, or a full-bleed body
that loses the reading column.

### showcase

**Job:** present a product or experience so the work speaks before the copy.
**Container:** `full` — `--b-container: 1280px`, `--b-container-wide: 1440px`;
full-bleed blocks alternate with contained text.
**Chrome:** header `minimal` (logo + action + toggle), footer `columns`,
toggle `icon`; section rhythm `--b-section-y: 96px`.
**Density:** `airy` — large type, generous space, few elements per block.
**Grid:** wide columns for the visual blocks, the reading measure for the prose;
a bleed image still aligns its caption to the grid.
**Imagery:** the product or place in real use; screenshots framed and captioned.
**Example:** an Apple-style landing where each scroll step shows one capability.
**Avoid:** decoration-only motion, a hero video that hides the promise, or an
airy layout that pushes the CTA below three screens.

### catalog

**Job:** help someone discover, filter and compare many items.
**Container:** `catalog` — `--b-container: 1360px`; `<main>` is bounded to that
width (not the wider `--b-container-wide` bleed); filters may stick while the
list scrolls.
**Chrome:** header `bar` with search, footer `columns`, toggle `icon`; section
rhythm `--b-section-y: 48px`.
**Density:** `compact` — dense cards, short labels, data-first hierarchy.
**Grid:** 12 or 16 columns with a repeatable card grid; every card shares the
same slots (image, name, price/fact, action).
**Imagery:** consistent crops and backgrounds across the whole catalog; no
mixed lighting.
**Example:** a one-page storefront with filters, a product grid and a comparison
row.
**Avoid:** ragged card heights, filters that reset on scroll, or marketing prose
between the items.

### app

**Job:** operate the product: topbar, sidebar, list, states and a form.
**Container:** `shell` — `--b-container: 1280px`, `--b-container-wide: 1440px`;
the sidebar owns its own column.
**Chrome:** header `shell` (topbar with the mobile disclosure), footer
`utility`, toggle `icon`; section rhythm `--b-section-y: 48px`.
**Density:** `compact` — 32/40/48px controls, visible focus, no dead space.
**Grid:** a fixed sidebar column plus a fluid content column; tables and lists
use the full content width with `min-width: 0` on flex/grid children.
**Imagery:** avatars, thumbnails and chart states only; no hero photography.
**Example:** a dashboard with stats, a filterable table, a chart and a dialog
form.
**Avoid:** a product flavor, a fake product name, or decorative charts with no
decision behind them.

### document

**Job:** explain and decide: conclusion first, evidence next.
**Container:** `reading` — `--b-container: 896px`, `--b-container-wide:
1056px`; wide tables may use the wide container.
**Chrome:** header `band` (brand band, light nav), footer `minimal`, toggle
`icon`; section rhythm `--b-section-y: 64px`, `--b-chrome-h: 68px`.
**Density:** `regular` — medium measure and spacing; tables breathe.
**Grid:** one reading column with a full-width table band; the measure stays
65–72ch even when the page is wide.
**Imagery:** evidence only: charts, tables, diagrams, a captioned photo.
**Example:** a report or the manual itself: summary, data, findings,
recommendations.
**Avoid:** a centered poster headline, full-bleed imagery in the argument, or a
number without a base and a date.

### editorial

**Job:** let someone read a story or an essay without product pressure.
**Container:** `reading` — `--b-container: 720px`, `--b-container-wide: 880px`;
images can breathe outside the column.
**Chrome:** header `minimal`, footer `minimal`, toggle `icon`; section rhythm
`--b-section-y: 96px`.
**Density:** `airy` — long measure, large leading, quiet rules.
**Grid:** a single reading column; pull quotes and images align to the same
left edge as the text.
**Imagery:** one lead image and then only images that carry the narrative.
**Example:** a personal site or a brand essay where the voice leads.
**Avoid:** card grids in the middle of an argument, a sticky CTA, or a measure
wider than 72ch.

### poster

**Job:** interrupt with one idea: deck slides, social frames, a poster.
**Container:** `full` — the frame itself (1280×720, 1080×1080/1920/1350); no
page container. The `social` board is the exception: its `<main>` uses
`be-container--board` (max 1280px) so the 1080px mockups are framed rather than
edge-to-edge; `deck` and `blank` keep the full-bleed frame.
**Chrome:** none — no header and no footer; the theme toggle floats when the
brand has both modes.
**Density:** `variable` — type size is the composition; space is deliberate.
**Grid:** the frame's own modular grid (for example 12 columns or a 4×8
poster grid); one alignment per frame.
**Imagery:** one image, full-bleed or none; text sits on a solid band when the
contrast is not guaranteed.
**Example:** a deck cover or a social statement.
**Avoid:** a paragraph, more than one CTA, or a second type hierarchy.

## Format → recipe map

| Format | Default | Alternatives |
|---|---|---|
| `onepage` | `launch` | `showcase` (visual product), `catalog` (one-page store), `editorial` (essay) |
| `report` | `document` | `editorial` |
| `manual` | `document` | `showcase` for the cover and applications |
| `brand-kit` | `showcase` | `document` when the kit should read like a book |
| `app` | `app` | — |
| `deck` | `poster` | `document` for a dense readout |
| `social` | `poster` | — |
| `blank` | `poster` | `catalog` (vitrine), `editorial` (article) |

Overrides go in the `Receitas` row of the `## Overview` metadata table
(`report=document, onepage=editorial`) and are read back as
`design.composition.recipes`. A brand-wide `Receita` sets
`design.composition.recipe`; `recipe_for` still gives the per-format entry
priority.

## Selection and deviations

- Propose a recipe per delivered format in the route, with one line of why.
  Never ask the user to choose a container or a chrome variant.
- The recipe is a starting point with **named deviations**. A `launch` may use
  a `document` section for a proof block; a `showcase` may contain a `catalog`
  strip. The manual records the deviation.
- Changing the recipe is a frame change, not a restyle of the palette and not a
  recomposition of the page. `--restyle` keeps the page's `data-recipe` on
  purpose; pass a new recipe only with an explicit regeneration.
- A recipe that repeats the same container for every section is being used as a
  template, not as grammar. Vary the width by section: bleed, contained, then
  reading.

## Binding tables

| Layer | Where it lives | Consumer |
|---|---|---|
| Header, footer, toggle variants | `scripts/recipes.py` (`HEADER`, `FOOTER`, `TOGGLE`) | chrome partials |
| Container class | `scripts/recipes.py` (`CONTAINER`, `container_class`) | `<main>` |
| Density | `scripts/recipes.py` (`DENSITY`) | manual and copy rhythm |
| Widths and rhythm | `scripts/build_theme.py` (`LAYOUT_RECIPES`) | `theme.css` |
| Selection | `scripts/recipes.py` (`recipe_for`) | `new_page`, manual |

## Checklist

- [ ] Every delivered format has a proposed recipe and a one-line why.
- [ ] The BRIEF and blocks define the composition; the recipe only frames it.
- [ ] The recipe names come from the seven; an unknown name was rejected.
- [ ] The shell/page uses the recipe's container and chrome, not a global width.
- [ ] `--starter` was not used for a delivery unless the user asked to prototype.
- [ ] Wide blocks bleed while the reading column stays at the measure.
- [ ] Any deviation from the recipe is named in the manual.
- [ ] The manual's Receitas table shows the effective recipe per format.

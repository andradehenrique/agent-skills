# Brand Engine v0.3 — real-world acceptance (Omnia + rebs)

Date: 2026-11-24 (re-run after Task 10b)
Skill under test: `skills/brand-engine` → `/tmp/opencode/brand-accept/brand-engine`
Scratch root: `/tmp/opencode/brand-accept`
Sources: `~/work/temp/brands-example/omnialabs-v2` (→ `omnialabs`), `~/work/temp/brands-example/rebs` (→ `rebs`)
Verification only: `skills/` and the approved project pages were not modified.

**Status: PASS on the v0.3 lint contract — 0 errors on both brands.**
Page check: 0 ERROR on all five pages. Warnings are derived-token/orphan and
schema-key classes, listed in §2.4; no shape errors remain. No browser run
(see §4).

> History: the first Task 10 run failed lint with 13 errors (Omnia) and 11
> (rebs) because the compiled front matter wrote colour objects, a `support`
> list, `letterSpacing: normal` and unknown component sub-tokens. Task 10b fixed
> the merge in `build_theme._compiled_front_matter` (start from
> `design_md._design_front_matter`, add derived light tokens only when absent,
> dark as a map of strings), omitted non-dimension `letterSpacing`, and moved
> components to the linter's sub-token vocabulary. This note records the
> post-fix run.

## 1. Copy and migrate

```bash
rm -rf /tmp/opencode/brand-accept && mkdir -p /tmp/opencode/brand-accept
cp -R skills/brand-engine /tmp/opencode/brand-accept/brand-engine
cp -R ~/work/temp/brands-example/omnialabs-v2 /tmp/opencode/brand-accept/omnialabs
cp -R ~/work/temp/brands-example/rebs /tmp/opencode/brand-accept/rebs
python3 brand-engine/scripts/migrate_brand_json.py --brand omnialabs/brand.json --out omnialabs/brand
python3 brand-engine/scripts/migrate_brand_json.py --brand rebs/brand.json --out rebs/brand
```

Output:

```
wrote omnialabs/brand/DESIGN.md; kept source omnialabs/brand.json
wrote rebs/brand/DESIGN.md; kept source rebs/brand.json
```

- `brand.json` unchanged (md5 equal to source for both brands: `4a840c3a…`, `efc56aef…`).
- `brand/DESIGN.md` created for both. One-way migration behaved as specified.

## 2. Build and lint

```bash
python3 brand-engine/scripts/build_theme.py --brand omnialabs/brand/DESIGN.md --out omnialabs/brand --force
python3 brand-engine/scripts/build_theme.py --brand rebs/brand/DESIGN.md --out rebs/brand --force
npx -y @google/design.md@0.4.0 lint omnialabs/brand/DESIGN.md
npx -y @google/design.md@0.4.0 lint rebs/brand/DESIGN.md
```

Build: both exit 0.

```
wrote omnialabs/brand/theme.css, omnialabs/brand/tailwind-theme.css and omnialabs/brand/components/controls.html; compiled .../omnialabs/brand/DESIGN.md
wrote rebs/brand/theme.css, rebs/brand/tailwind-theme.css and rebs/brand/components/controls.html; compiled .../rebs/brand/DESIGN.md
```

Lint: **both exit 0.**

| brand | errors | warnings | infos |
|---|---|---|---|
| Omnia Labs | **0** | 113 | 2 |
| rebs. | **0** | 116 | 2 |

### 2.1 Compiled colour shape

- Every top-level `colors` value is a CSS hex string; `colors.dark` is a map of
  hex strings. No `{name, hex, note}` objects anywhere in `colors`.
- `support` is not a list: Omnia emits the scalar `support: "#0E7A4E"`; rebs
  emits the grouped map `moss` / `sage` / `blush`. Both accepted by the linter.
- Approved roles survive untouched: Omnia `canvas #F5F5F2`, `surface #FFFFFF`,
  `ink #0E1110`, `primary #1D3FFF`, `accent #FF6B3D`; rebs `canvas #182820`,
  `surface #0B1210`, `ink #EEE8DE`, `primary #81C8A6`, `accent #8C455B`.
- Derived light tokens are merged only when the key is absent (they never
  overwrite a brand role); `colors.dark` carries the full derived dark set.

### 2.2 Typography shape

`typography.display`/`.body` carry `fontFamily` and `fontWeight` only.
`letterSpacing` is written only for real dimensions (px/em/rem/numeric); the
compiled documents contain no `letterSpacing: normal` (the tracking text still
lives in the Typography table, so the round-trip is lossless).

### 2.3 Components shape

Six components (`button`, `input`, `chip`, `icon`, `tile`, `card`), using only
`backgroundColor`, `textColor`, `rounded`, `size` and `height`; every
`{colors.*}`/`{rounded.*}` reference resolves in the compiled map. Example
(Omnia):

```yaml
components:
  button: {height: "40px", rounded: "{rounded.soft}", backgroundColor: "{colors.primary}", textColor: "{colors.on-primary}"}
  input: {height: "48px", rounded: "{rounded.soft}"}
  chip: {height: "32px", rounded: "{rounded.soft}"}
  icon: {size: "20px"}
  tile: {size: "40px"}
  card: {rounded: "{rounded.soft}", backgroundColor: "{colors.surface}", textColor: "{colors.fg}"}
```

`rounded` references the active profile (`soft` for both brands); the linter
accepts it, and `min-height`/`border-color`/`background`/`radius`/`gap`/
`max-width` are gone.

### 2.4 Remaining warnings (triaged, not hidden)

| category | Omnia | rebs | cause | verdict |
|---|---|---|---|---|
| `orphaned-tokens` | 108 | 110 | every derived semantic colour and chart token is defined but no component references it | expected: the compile emits the full token set for the CSS layer, not only linter-referenced ones |
| `token-like-ignored` | 5 | 5 | `layout`, `control`, `icon`, `tile`, `stack` are engine side-maps, outside the linter's `colors/typography/spacing/rounded/components` schema | expected: these blocks are part of the compiled contract consumed by `new_page.py` |
| `contrast-ratio` | 0 | 1 | `components.card`: `textColor {colors.fg}` (`#252220`) on `backgroundColor {colors.surface}` (`#0B1210`) = 1.20:1 | see note below |
| info `token-summary` | 1 | 1 | 113/114 colours, 2 typography scales, 1 rounding level, 6 components | informational |
| info `missing-sections` | 1 | 1 | no `spacing` section in the front matter | informational |

rebs contrast note: rebs is a dark-first brand (default mode `dark`: canvas
`#182820`, surface `#0B1210`), while the top-level derived tokens are the
*light* set (`fg #252220`) next to the approved dark surfaces — so the card
pairing reads as dark-on-dark to the linter. This is a derived-token pairing
warning, not a shape error. A follow-up could derive the top-level tokens from
`theme.default` instead of always light (out of Task 10b's scope, which keeps
the documented "light at the top, dark under `colors.dark`" contract).

## 3. Generated formats

```bash
python3 brand-engine/scripts/new_page.py --brand omnialabs/brand/DESIGN.md --format onepage --title "Omnia"     --out omnialabs/index.html     --force
python3 brand-engine/scripts/new_page.py --brand omnialabs/brand/DESIGN.md --format report  --title "Relatório" --out omnialabs/report.html    --force
python3 brand-engine/scripts/new_page.py --brand omnialabs/brand/DESIGN.md --format app     --title "Gabinete"  --out omnialabs/app/index.html --force
python3 brand-engine/scripts/new_page.py --brand rebs/brand/DESIGN.md      --format onepage --title "rebs."     --out rebs/onepage-v3.html      --force
python3 brand-engine/scripts/new_page.py --brand rebs/brand/DESIGN.md      --format report  --title "Relatório" --out rebs/report-v3.html      --force
```

All exit 0, e.g. `ok: omnialabs/index.html (onepage, tema padrão da marca)`.

### Per-format recipe / chrome / container

| page | `data-recipe` | `data-chrome` | `--b-container` | `--b-chrome-h` | `--b-section-y` |
|---|---|---|---|---|---|
| Omnia `index.html` (onepage) | `launch` | `bar` | `1120px` | `72px` | `64px` |
| Omnia `report.html` (report) | `document` | `band` | `896px` | `68px` | `64px` |
| Omnia `app/index.html` (app) | `app` | `shell` | `1280px` | `64px` | `48px` |
| rebs `onepage-v3.html` (onepage) | `editorial` | `minimal` | `720px` | `72px` | `96px` |
| rebs `report-v3.html` (report) | `document` | `band` | `896px` | `68px` | `64px` |

- `be-container--*` per page: onepage also exposes `be-container--contained`, report/app expose
  `be-container--full`, all three expose `be-container--reading` and `be-container--wide`
  (utility set, not the page container).
- Brand distinction holds where brand metadata drives the recipe: Omnia onepage = `launch`/`bar`/1120px,
  rebs onepage = `editorial`/`minimal`/720px/96px. Both brands declare the same `layout.container`
  (1120px) and `layout.chrome-h` (72px), so the onepage difference comes from brand metadata
  (`default_recipe` / recipe), not from layout tokens.
- `report` is recipe-defined for both brands: identical `document`/`band`/896px/68px/64px. Only
  colors and type differ. Not a bug, but it means "distinct brands ⇒ distinct chrome/container" only
  holds for formats whose recipe is brand-selected.

### Single-file / no legacy artifacts

- `theme.css` occurrences in every generated page: **0** (no `<link … theme.css>`).
- `brand.json` occurrences in every generated page: **0**.
- No local `*.css` `<link>` at all. External refs are CDN only: Google Fonts, `iconify-icon@3.0.0`,
  `@tailwindcss/browser@4.3.3` (+ `chart.js@4.4.7` on the app page).
- Theme bootstrapping is inline (`localStorage.getItem(KEY)`, `prefers-color-scheme`,
  `[data-theme]` blocks); toggle is `aria-label="Alternar tema claro/escuro"` with sun/moon icons.
- Theme default follows the brand: Omnia pages `data-theme-default="light"`,
  rebs pages `data-theme-default="dark"`.
- Brand color applied: Omnia `--b-primary: #1D3FFF`; rebs `--b-primary: #61967C` (brand.json primary
  `#81C8A6`, light-mode value derived for contrast). Fonts resolve via
  `--font-sans: var(--b-body)` / `--font-display: var(--b-display)`.

## 4. Page check

```bash
python3 brand-engine/scripts/check_page.py omnialabs/index.html omnialabs/report.html omnialabs/app/index.html --brand omnialabs/brand/DESIGN.md
python3 brand-engine/scripts/check_page.py rebs/onepage-v3.html rebs/report-v3.html --brand rebs/brand/DESIGN.md
```

Both exit 0. **0 ERROR on all five pages.**

| page | ERROR | WARN |
|---|---|---|
| Omnia onepage | 0 | 5 |
| Omnia report | 0 | 4 |
| Omnia app | 0 | 31 |
| rebs onepage | 0 | 5 |
| rebs report | 0 | 4 |

Warnings, by kind:

- `icon-size-class` — scaffold icons (`lucide:menu`, `lucide:moon`, `lucide:sun`, `lucide:arrow-right`,
  `lucide:info`, `lucide:circle-check`, …) have no `icon-16/20/24/32` class. Omnia onepage 5, report 4;
  rebs onepage 5, report 4.
- `raw-control-height` (app only, 14) — scaffold `<button>/<input>/<select>` use `h-6` instead of
  `.be-btn` / `.be-input` min-height. Omnia app also carries the icon warnings for its nav and table
  (31 total).
- rebs scaffold uses Phosphor (`ph:*`) icons instead of Lucide — a per-brand icon-set difference that
  does reach the generated page.

These are all template/scaffold warnings, not brand-token violations. **No browser
check was performed**: 1440/375 widths, dark/light toggle, keyboard focus and
horizontal scroll were not exercised visually. Static evidence only: no
`min-width` above 375px in the page CSS, `viewport-fit=cover` meta present,
inline dark/light token blocks and the toggle script present.

## 5. Placeholders

Counted `[placeholder` occurrences (unfilled copy slots are intentional per the engine):

| page | placeholders |
|---|---|
| Omnia onepage | 26 |
| Omnia report | 34 |
| Omnia app | 48 |
| rebs onepage | 22 |
| rebs report | 34 |

Examples: `[placeholder — duas linhas de sustentação.]`, `[placeholder — indicador A]`,
`[placeholder — ação 01 · dono · prazo]`, `[placeholder — substitua por números verificados. Nada aqui foi inventado.]`.
No placeholder leakage outside the copy slots.

## 6. Comparison with the approved pages

Approved pages inspected read-only (`omnialabs-v2/index.html`, `rebs/onepage.html`):

- Approved pages carry **no** `data-recipe` / `data-chrome` markers — they predate the v0.3 markers.
- rebs `onepage.html` still links `theme.css` (1 occurrence); the v0.3 equivalents are single-file with
  inline tokens. This is the intended change, not a regression.
- Approved Omnia `index.html` uses no external theme link, so the visible delta for Omnia is the marker
  + container/chrome tokens rather than file structure.
- Generated pages are scaffold/composition skeletons: recipes, chrome, container and brand tokens are
  correct, but the actual approved copy (headline, numbers, testimonials) is not present — re-composition
  from `copy-*.md` is still required before these could replace the approved pages. That matches the
  brief ("any copy that needs re-composition").
- No approved page or asset was overwritten (generated files went to new paths; `app/` was a new dir).

## 7. Follow-ups (non-blocking)

1. rebs' single `contrast-ratio` warning: derive the top-level colours from
   `theme.default` instead of always the light set, so a dark-first brand's
   compiled `colors.fg` pairs with its approved dark surfaces. That changes the
   documented front-matter contract, so it was left for a dedicated task.
2. Scaffold quality: the app template ships `h-6` raw control heights (14
   `raw-control-height` warnings) and size-less `<iconify-icon>` elements across
   all formats; scaffolding could adopt `.be-btn`/`.be-input` and
   `icon-20`/`be-icon` to make checker output clean.

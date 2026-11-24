# Brand Engine v0.3 — real-world acceptance (Omnia + rebs)

Date: 2026-11-24 (final fix wave after the whole-branch review)
Skill under test: `skills/brand-engine` → `/tmp/opencode/brand-accept/brand-engine`
Scratch root: `/tmp/opencode/brand-accept`
Sources: `~/work/temp/brands-example/omnialabs-v2` (→ `omnialabs`), `~/work/temp/brands-example/rebs` (→ `rebs`)
Verification only: `skills/` and the approved project pages were not modified.

**Status: PASS on the v0.3 lint contract — 0 errors on both brands and only
`orphaned-tokens` warnings (108 Omnia, 110 rebs).** Page check: 0 ERROR on all
six pages; onepage and report are 0 WARN, the two app pages keep 14
`raw-control-height` template warnings (§4). Browser and axe checks ran
(§4 and §4.1).

> History: the first Task 10 run failed lint with 13 errors (Omnia) and 11
> (rebs) because the compiled front matter wrote colour objects, a `support`
> list, `letterSpacing: normal` and unknown component sub-tokens. Task 10b fixed
> the merge in `build_theme._compiled_front_matter`, omitted non-dimension
> `letterSpacing`, and moved components to the linter's sub-token vocabulary.
> The final fix wave made the top level the **default mode** (rebs is
> dark-first), moved the fixed control/icon/tile/stack scales into `spacing`,
> emitted the real `rounded` px scale, and aligned the app/catalog containers
> with the documented widths.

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
| Omnia Labs | **0** | 108 | 1 |
| rebs. | **0** | 110 | 1 |

### 2.1 Compiled colour shape

- Every top-level `colors` value is a CSS hex string; the non-default mode is a
  map of hex strings. No `{name, hex, note}` objects anywhere in `colors`.
- **Top level = the default mode.** Omnia (light default) writes the light
  tokens at the top and `colors.dark`; rebs (dark default) writes the dark
  tokens at the top and `colors.light`. Top-level `fg`/`canvas` read
  **17.38:1** on Omnia and **12.64:1** on rebs — the regression that started
  this pass was rebs' light `fg` `#252220` on the dark `canvas` `#182820`
  (1.03:1).
- `support` is not a list: Omnia emits the scalar `support: "#0E7A4E"`; rebs
  emits the grouped map `moss` / `sage` / `blush`. Both accepted by the linter.
- Approved roles survive untouched: Omnia `canvas #F5F5F2`, `surface #FFFFFF`,
  `ink #0E1110`, `primary #1D3FFF`, `accent #FF6B3D`; rebs `canvas #182820`,
  `surface #0B1210`, `ink #EEE8DE`, `primary #81C8A6`, `accent #8C455B`.
- Derived default-mode tokens are merged only when the key is absent (they never
  overwrite a brand role).

### 2.2 Typography shape

`typography.display`/`.body` carry `fontFamily` and `fontWeight` only.
`letterSpacing` is written only for valid lengths (px/em/rem or bare zero); the
compiled documents contain no `letterSpacing: normal` (the tracking text still
lives in the Typography table, so the round-trip is lossless).

### 2.3 Components shape

Six components (`button`, `input`, `chip`, `icon`, `tile`, `card`), using only
`backgroundColor`, `textColor`, `rounded`, `size` and `height`; every
`{colors.*}`/`{rounded.*}` reference resolves in the compiled map. Example
(Omnia):

```yaml
components:
  button: {height: "40px", rounded: "{rounded.sm}", backgroundColor: "{colors.primary}", textColor: "{colors.on-primary}"}
  input: {height: "48px", rounded: "{rounded.sm}"}
  chip: {height: "32px", rounded: "{rounded.full}"}
  icon: {size: "20px"}
  tile: {size: "40px"}
  card: {rounded: "{rounded.md}", backgroundColor: "{colors.surface}", textColor: "{colors.ink}"}
```

`rounded` now references the real six-step scale (`xs 4`, `sm 8`, `md 12`,
`lg 16`, `xl 24`, `full 9999` for both brands) instead of the profile name; the
linter resolves every reference and `min-height`/`border-color`/`background`/
`radius`/`gap`/`max-width` are gone. The card deliberately pairs the two brand
roles (`ink` on `surface`) instead of the derived light `fg`, so a dark-first
brand keeps a readable card: Omnia 18.98:1, rebs 15.55:1.

### 2.4 Remaining warnings (triaged, not hidden)

| category | Omnia | rebs | cause | verdict |
|---|---|---|---|---|
| `orphaned-tokens` | 108 | 110 | every derived semantic colour and chart token is defined but no component references it | expected: the compile emits the full token set for the CSS layer, not only linter-referenced ones |
| `token-like-ignored` | 0 | 0 | the former `layout`/`control`/`icon`/`tile`/`stack` side-maps | fixed: the fixed scales moved into the supported `spacing` map; the per-recipe geometry stays in `theme.css` |
| info `token-summary` | 1 | 1 | 108/110 colours, 2 typography scales, 6 rounding levels, 15 spacing tokens, 6 components | informational |

There are no palette, component or schema warnings left. The only remaining
warning class is the tolerated derived-token `orphaned-tokens`; the single info
is the token summary.

## 3. Generated formats

```bash
python3 brand-engine/scripts/new_page.py --brand omnialabs/brand/DESIGN.md --format onepage --title "Omnia"     --out omnialabs/index.html     --force
python3 brand-engine/scripts/new_page.py --brand omnialabs/brand/DESIGN.md --format report  --title "Relatório" --out omnialabs/report.html    --force
python3 brand-engine/scripts/new_page.py --brand omnialabs/brand/DESIGN.md --format app     --title "Gabinete"  --out omnialabs/app/index.html --force
python3 brand-engine/scripts/new_page.py --brand rebs/brand/DESIGN.md      --format onepage --title "rebs."     --out rebs/onepage-v3.html      --force
python3 brand-engine/scripts/new_page.py --brand rebs/brand/DESIGN.md      --format report  --title "Relatório" --out rebs/report-v3.html      --force
python3 brand-engine/scripts/new_page.py --brand rebs/brand/DESIGN.md      --format app     --title "Gabinete"  --out rebs/app/index.html       --force
```

All exit 0, e.g. `ok: omnialabs/index.html (onepage, tema padrão da marca)`.
Both brands now cover onepage, report and app (six pages).

### Per-format recipe / chrome / container

| page | `data-recipe` | `data-chrome` | `--b-container` | `--b-chrome-h` | `--b-section-y` | `<main>` class |
|---|---|---|---|---|---|---|
| Omnia `index.html` (onepage) | `launch` | `bar` | `1120px` | `72px` | `64px` | `be-container--contained` |
| Omnia `report.html` (report) | `document` | `band` | `896px` | `68px` | `64px` | `be-container--reading` |
| Omnia `app/index.html` (app) | `app` | `shell` | `1280px` | `64px` | `48px` | `be-container--shell` |
| rebs `onepage-v3.html` (onepage) | `editorial` | `minimal` | `720px` | `72px` | `96px` | `be-container--reading` |
| rebs `report-v3.html` (report) | `document` | `band` | `896px` | `68px` | `64px` | `be-container--reading` |
| rebs `app/index.html` (app) | `app` | `shell` | `1280px` | `64px` | `48px` | `be-container--shell` |

- The applied main classes are bounded, not decorative: `contained`, `reading`,
  `catalog` and `shell` all resolve to `max-width: var(--b-container)`; `full`
  is reserved for `showcase`/`poster`. The app page no longer gets
  `be-container--full`, so `--b-container: 1280px` is live again.
- Brand distinction holds where brand metadata drives the recipe: Omnia onepage = `launch`/`bar`/1120px,
  rebs onepage = `editorial`/`minimal`/720px/96px. Both brands declare the same
  per-recipe container and chrome height, so the onepage difference comes from
  brand metadata (`default_recipe` / recipe), not from a global layout token.
- `report` and `app` are recipe-defined for both brands: identical
  `document`/896px and `app`/1280px geometry. Only colors and type differ. Not a
  bug, but it means "distinct brands ⇒ distinct chrome/container" only holds for
  formats whose recipe is brand-selected.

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
python3 brand-engine/scripts/check_page.py rebs/onepage-v3.html rebs/report-v3.html rebs/app/index.html --brand rebs/brand/DESIGN.md
```

Both exit 0. **0 ERROR on all six pages.**

| page | ERROR | WARN |
|---|---|---|
| Omnia onepage | 0 | 0 |
| Omnia report | 0 | 0 |
| Omnia app | 0 | 14 |
| rebs onepage | 0 | 0 |
| rebs report | 0 | 0 |
| rebs app | 0 | 14 |

Warnings, by kind:

- `raw-control-height` (app only, 14 per app) — the app scaffold still writes
  `h-6` on `<button>/<input>/<select>` instead of `.be-btn` / `.be-input`
  min-height. This is a template-quality warning, not a brand-token violation;
  both app pages carry the same 14 because the skeleton is brand-agnostic.
- No `icon-size-class` warnings remain: the toggle, disclosure, onepage/report
  and app scaffold glyphs now carry `be-icon--20`/`be-icon--24`.

Browser and accessibility checks are recorded in §4.1 and §4.2.

## 4.1 Browser check

Served `/tmp/opencode/brand-accept` on `localhost:8801` and measured the
generated pages at 1440 and 375 in Playwright.

| Page | Recipe / chrome / container | 1440 | 375 | h1 | Toggle |
|---|---|---|---|---|---|
| Omnia onepage | launch / bar + columns / 1120px | no h-scroll; main 1120; header 73 | no h-scroll; main 360; header 73 | 1 (76px → 39px) | icon + soft; light ↔ dark works |
| Omnia report | document / band + minimal / 896px | no h-scroll; main 896; header 68 | no h-scroll; main 360; header 68 | 1 (61px → 39px) | label + soft |
| Omnia app | app / shell + utility / 1280px | no h-scroll; main ≤1280 (sidebar 256); header 65 | no h-scroll; main 360; header 65 | 1 (39px → 31px) | icon; nav disclosure |
| rebs onepage | editorial / minimal + minimal / 720px | no h-scroll; main 720; header 73; dark default | no h-scroll; main 360; header 73 | 1 (61px → 35px) | label + soft; dark ↔ light works |
| rebs report | document / band + minimal / 896px | no h-scroll; main 896; header 68 | no h-scroll; main 360; header 68 | 1 (51px → 35px) | label + soft |
| rebs app | app / shell + utility / 1280px | no h-scroll; main ≤1280 (sidebar 256); header 65 | no h-scroll; main 360; header 65 | 1 | icon; nav disclosure |

Theme toggle: Omnia light `rgb(245,245,242)` ↔ dark `rgb(15,20,30)`; rebs dark
`rgb(24,40,32)` ↔ light `rgb(254,254,254)`. One toggle per page, visible; no
horizontal scroll at 375.

Screenshots (local, git-ignored): `.playwright-mcp/omnia-launch-1440.png`,
`.playwright-mcp/omnia-launch-375.png`, `.playwright-mcp/rebs-launch-1440.png`,
`.playwright-mcp/omnia-app-1440.png`.

No horizontal scroll, one `h1`, one visible toggle, and the recipe geometry
matches the declared per-format values in both brands. The app page now measures
at most `--b-container` (1280) instead of growing to 1664 from the retired
`be-container--full`.

## 4.2 Accessibility (axe)

Generated the audit copy with `axe_copy.py` and ran it in headless Chrome
(`--virtual-time-budget=15000`):

```bash
python3 brand-engine/scripts/axe_copy.py omnialabs/index.html --out omnialabs/index.axe.html
google-chrome --headless=new --no-sandbox --disable-gpu \
  --virtual-time-budget=15000 --dump-dom http://localhost:8807/omnialabs/index.axe.html
```

Result: `AXE ok [light, dark]` — zero WCAG 2.2 A/AA (plus best-practice)
violations in both themes on the Omnia onepage. The copy was deleted after the
run; no delivered page was modified.

## 5. Placeholders

Counted `[placeholder` occurrences (unfilled copy slots are intentional per the engine):

| page | placeholders |
|---|---|
| Omnia onepage | 26 |
| Omnia report | 34 |
| Omnia app | 50 |
| rebs onepage | 22 |
| rebs report | 34 |
| rebs app | 50 |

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

1. Scaffold quality: the app template still ships `h-6` raw control heights (14
   `raw-control-height` warnings per app). The checker now also flags an
   anchor styled as a control, so adopting `.be-btn`/`.be-input` across the app
   skeleton is the remaining cleanup; it does not affect the brand contract.
2. The two app pages are recipe-identical (`app`/`shell`/1280px) by design;
   brand distinction on those pages comes from color, type and copy, not
   chrome. That is the recipe contract, not a defect.

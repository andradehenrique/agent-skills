# brand-engine demo content — acceptance

Date: 2026-11-24
Scope: Task 3 of the demo-content increment. Both content modes on the two real
brands (Omnia Labs and rebs), against scratch copies only. No approved example
page was modified.

Environment: repository worktree `feat-brand-engine-v3`; Python 3 stdlib;
`npx -y @google/design.md@0.4.0`; Google Chrome 1440×900 and 375×812 via
Playwright.

Sources: `~/work/temp/brands-example/omnialabs-v2/brand.json` (not the older
`omnialabs` v1 project) and `~/work/temp/brands-example/rebs/brand.json`.
Scratch root: `/tmp/opencode/be-accept-v2/` (`src/`, `demo/`, `real/`,
screenshots, `spotcheck.json`, `contrast-open.json`). Everything below was
generated there.

## 1. Demo mode (the default)

```bash
mkdir -p /tmp/opencode/be-accept-v2/src
cp ~/work/temp/brands-example/omnialabs-v2/brand.json /tmp/opencode/be-accept-v2/src/omnia.brand.json
cp ~/work/temp/brands-example/rebs/brand.json /tmp/opencode/be-accept-v2/src/rebs.brand.json
cd skills/brand-engine
for b in omnia rebs; do
  python3 scripts/migrate_brand_json.py \
    --brand /tmp/opencode/be-accept-v2/src/$b.brand.json \
    --out /tmp/opencode/be-accept-v2/demo/$b --content demo
  python3 scripts/build_theme.py --brand /tmp/opencode/be-accept-v2/demo/$b/DESIGN.md
  for fmt in onepage report app manual brand-kit; do
    python3 scripts/new_page.py \
      --brand /tmp/opencode/be-accept-v2/demo/$b/DESIGN.md \
      --format $fmt --title "$b $fmt" \
      --out /tmp/opencode/be-accept-v2/demo/$b/$fmt.html
  done
done
```

`onepage`, `report` and `app` are the required formats; `manual` and `brand-kit`
were generated as well because they are where the demo image and the default
brand-kit proof actually render. The migration wrote `| Conteúdo | demo |` and a
complete `## Demo` table in both `DESIGN.md` files.

### Generated state

| Brand | Recipe (onepage / report / app) | Chrome (header / footer) | Container |
|---|---|---|---|
| Omnia | `launch` / `document` / `app` | bar + columns / band + minimal / shell + utility | contained 1120 / reading 896 / shell 1280 |
| rebs | `editorial` / `document` / `app` | minimal + minimal / band + minimal / shell + utility | reading 720 / reading 896 / shell 1280 |

`manual` and `brand-kit` both use `document`: band header, minimal footer and
the reading container (896px). The brand-kit is a proof document, not a
full-bleed showcase.

### Assertions (all passed)

- Every page has `<body data-content="demo">` and the visible
  `[data-demo-note]` **“Demonstração · conteúdo fictício”**.
- `grep -c '[placeholder'` = 0 on all five generated pages per brand (`onepage`,
  `report`, `app`, `manual`, `brand-kit`).
- `check_page.py` on the five pages: **0 ERROR** per brand (41 WARN: 14/14/13 on
  app/manual/brand-kit, the existing raw-control-height and icon-size-class
  warnings; no content-rule finding).
- `npx -y @google/design.md@0.4.0 lint DESIGN.md`: **0 errors** for both brands
  (108 WARN Omnia, 110 WARN rebs; the tolerated derived-token/orphaned-token
  warnings).
- Toggle: every generated page renders the icon-only control
  (`be-toggle--icon`, `data-theme-toggle`) with the brand's own moon/sun icon
  family; no `Tema` label and no `be-toggle__label` in the markup.
- Images:
  - Omnia (`Imagem | abstract`): one inline demo SVG with
    `role="img"`, `aria-label="… — ilustração de demonstração"` and the caption
    “Ilustração de demonstração” in `manual`/`brand-kit`; no photo file and no
    base64.
  - rebs (`Imagem | photo`): themed `placehold.co` images with the demo subject,
    light/dark variant and the caption “Imagem de demonstração” (one `<img>` in
    the manual and one in the brand-kit).
- The `## Demo` block reaches the content: the demo company/offer/people/
  metrics/quote appear in the generated pages; `Métrica 4` is present in the
  table and in the KPI grids.
- No chart or image request leaves the single-file contract: only CDN
  `placehold.co` and inline SVG.

## 2. Real mode

```bash
for b in omnia rebs; do
  python3 scripts/migrate_brand_json.py \
    --brand /tmp/opencode/be-accept-v2/src/$b.brand.json \
    --out /tmp/opencode/be-accept-v2/real/$b   # default --content real
  python3 scripts/build_theme.py --brand /tmp/opencode/be-accept-v2/real/$b/DESIGN.md
  for fmt in onepage report; do
    python3 scripts/new_page.py \
      --brand /tmp/opencode/be-accept-v2/real/$b/DESIGN.md \
      --format $fmt --title "$b $fmt" \
      --out /tmp/opencode/be-accept-v2/real/$b/$fmt.html
  done
done
```

The default was used deliberately: an existing v0.3 brand must not become
fiction by surprise.

### Assertions (all passed)

- `DESIGN.md` has `| Conteúdo | real |` and no `## Demo` section.
- Every page has `<body data-content="real">`.
- No `[data-demo-note]` and no “Demonstração · conteúdo fictício” text.
- Placeholders remain: 25 in Omnia / 21 in rebs `onepage`; 36 in each `report`.
- `check_page.py`: **0 ERROR** per brand; `design.md lint`: **0 errors**.

## 3. Browser spot-check

`spotcheck.cjs` loaded all eight demo formats (`onepage`, `report`, `app`,
`manual`, `brand-kit`, `deck`, `social`, `blank`) and every real
`onepage`/`report` at 1440×900 and 375×812 in headless Chrome and read the
rendered document:

| Check | Result |
|---|---|
| 40 loads (32 demo + 8 real) | all rendered |
| Horizontal overflow (`scrollWidth − clientWidth`) | 0 on all 40 at both widths |
| `body[data-content]` | `demo` / `real` matches the generated file |
| Demo note in the rendered DOM | present on all 32 demo loads, absent on all 8 real loads |
| `[placeholder` in rendered DOM | absent on every demo load, present on every real load |
| Recipe and `<main>` container | match the table above |

Screenshots inspected: `shot-omnia-report-1440-light.png`,
`shot-omnia-report-375-light.png`, `shot-rebs-report-1440-light.png`,
`shot-omnia-manual-1440-light.png`, `shot-omnia-brand-kit-1440-light.png`,
`shot-rebs-brand-kit-1440-light.png`, `shot-omnia-onepage-375-light.png` under
the scratch root. The report band header now shows the nav link in the on-band
tone, the icon-only toggle is legible in both brands, and the brand-kit main
container matches the manual. The label sits in the footer (and the proof band
labels the demo data), so it is visible when the page is read to the end;
`check_page` enforces its presence on every page.

## 4. Notes / skipped

- No lint configuration or pytest exists in the repo; the assigned validation is
  the stdlib test suite, the pinned `design.md` lint and `check_page.py`, all run
  above.
- Playwright's npm package in the cache expected Chromium 1255, which was not
  installed; the same Playwright API was driven with the installed
  `/usr/bin/google-chrome`, so the browser check ran.
- Warnings were not silenced: they are the pre-existing control-height and
  icon-size warnings plus the tolerated derived-token warnings.
- Acceptance used scratch copies only; the committed example pages were not
  edited. (The final-fix wave updated the `luxury` fixture for niche coherence;
  see section 5.)

## 5. Final-fix re-run (localized labels, missing `Conteúdo`, KPI cells)

Re-ran the demo/real generation on Omnia and rebs from scratch
(`/tmp/opencode/be-final-fix/`) after the final fix wave.

- **Localized demo labels.** `demo.demo_labels(brand)` now ships pt-BR, en and
  es notes and image captions. An English Omnia `DESIGN.md` (`| Idioma | en |`)
  generated `onepage.html` with `Demo · fictional content`,
  `data-demo-label="demo"` and English image captions; `check_page.py --brand`
  reported 0 ERROR. The checker accepts the full notes and their `·` fragments
  accent-insensitively, so Portuguese is no longer the only valid text.
- **Missing `Conteúdo` row.** A copy of the real Omnia `DESIGN.md` with the
  `| Conteúdo | real |` row removed still generated demo content (the intended
  default), and both CLIs printed the actionable line:
  "no `Conteúdo` row; assuming demo; set `| Conteúdo | real |` to keep
  placeholders".
  The generated page declared `data-content="demo"`. This is the returning v0.3
  case: demo remains the default, but the transition is no longer silent.
- **Checker content mode.** A page without `data-content` now produces WARN
  `no data-content; content rules not enforced; add demo|real` (ERROR under
  `--strict`); `--brand` produces ERROR when the declared mode disagrees with
  the brand `Conteúdo`.
- **Single-cell metrics.** A one-cell metric (for example `99,9% de
  disponibilidade no trimestre`) now gets localized neutral base/period
  fallbacks, so onepage, report and app render no empty `<dt>`, `<p>` or
  `<td>`. `Métrica 4` is also in the report data table.
- **Real-mode KPI parity.** Metric 2 keeps `[00%]`, and the onepage labels keep
  `[placeholder — rótulo]`; report/app keep `[placeholder — indicador]` and
  `[placeholder — base e período]`. The brand-kit two-cell KPI keeps the same
  per-metric value placeholders as the other formats, a deliberate small drift
  from the old per-position `[00%]`/`[00]` pair.
- **Footer.** The demo footer uses `Cidade de demonstração` instead of a real
  city, and the app utility footer no longer repeats “Demonstração” next to the
  demo note.
- **Footer and fixture coherence.** `luxury.design.md` now uses a
  fashion/perfume-consistent case (the fashion variant with neutral atelier
  subjects), and `forno-e-brasa.design.md` stays food-consistent.

Re-run assertions (all passed):

| Check | Result |
|---|---|
| Demo Omnia/rebs: `check_page.py --brand` across onepage/report/app/manual/brand-kit | 0 ERROR per page |
| Real Omnia/rebs: `check_page.py --brand` across onepage/report | 0 ERROR per page |
| Demo `[placeholder` count | 0 in all generated pages |
| Real placeholders | 57 across each brand's onepage + report (unchanged contract) |
| `design.md lint` (demo and real, both brands) | 0 errors (108/110 tolerated warnings) |
| English localized-label page, `--brand` | 0 ERROR |
| Missing `Conteúdo` CLI run | warning printed; `data-content="demo"` |

## 6. Post-review corrections (v2 source, header contrast, icon-only toggle, brand-kit container)

The first demo run migrated `tests/fixtures/omnia.brand.json`, which still
carried the older Omnia v1 copy. This run uses the requested
`~/work/temp/brands-example/omnialabs-v2/brand.json` (and the matching `rebs`
source) and records the corrections made after the user review.

Corrected behavior:

- **Band header nav contrast.** The `{{NAV}}` markup is shared by the desktop
  band nav and the mobile disclosure, which sits on a light surface. Nav links
  now use `.be-nav-link` (muted foreground by default); only the desktop band
  nav (`.be-nav--band`) opts into `--b-on-band-muted`/`--b-on-band`. The report
  and manual band headers no longer render `#605E58` on the dark band (2.04:1).
- **Icon-only toggle.** `document` and `editorial` now use `toggle icon`; the
  generated control is `be-toggle--icon` with the brand's own moon/sun icons.
  The visible `Tema` label is gone from every generated page.
- **Brand-kit container.** `DEFAULT_RECIPE["brand-kit"]` is `document`, so the
  proof uses the manual's band chrome, minimal footer and reading container
  (896px) instead of the full-bleed showcase. The mini-case grid items are
  `min-w-0` so their tables scroll inside the card at 375px.
- **Social board.** The social format keeps the poster recipe but its `<main>`
  now uses `be-container--board` (max 1280px) instead of the full-bleed frame;
  the header is aligned to the same width. The 1080px mockups stay inside a
  reference sheet while `deck` and `blank` keep the full-bleed container.
- **Manual feedback labels.** The token line on each soft feedback card uses
  `text-on-{role}-soft` instead of `text-fg-subtle`; the 10–12px code labels no
  longer sit at 3.6–4.2:1 on the pastel background.
- **Mobile menus.** Every header disclosure menu is bounded by
  `max-w-[calc(100vw-1.5rem)]`.

Evidence:

| Check | Result |
|---|---|
| Full stdlib suite | 15 files, **358 PASS, 0 FAIL** |
| `check_page.py --brand` (all 8 demo formats + real 2 pages, both brands) | **0 ERROR** per page (41 demo WARN total/brand) |
| `design.md lint` (demo and real, both brands) | **0 errors** (108 Omnia / 110 rebs tolerated warnings) |
| Demo `[placeholder` count | 0 in all 10 pages |
| Real placeholders | Omnia 25/36, rebs 21/36 (onepage/report) |
| Toggle markup | `be-toggle--icon`; no `Tema`, no `be-toggle__label` |
| Brand-kit `<main>` class | `be-container--reading`, same as manual |
| Social `<main>` class | `be-container--board` (max 1280px), header aligned |
| Browser spot-check | 40 loads (all 8 demo formats + real onepage/report, both brands, 1440/375): 0 horizontal overflow; demo note 32/32; real note 0/8; no demo placeholders; real placeholders present |
| Contrast audit | 80 loads (20 pages × light/dark × 1440/375, disclosures open): **0 AA failures** (4.5:1 normal, 3:1 large) |

The section 5 real-placeholder counts were measured before the v2 source
correction and are superseded by this table.

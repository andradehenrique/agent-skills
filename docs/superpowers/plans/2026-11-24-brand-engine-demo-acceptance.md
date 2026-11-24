# brand-engine demo content — acceptance

Date: 2026-11-24
Scope: Task 3 of the demo-content increment. Both content modes on the two real
brands (Omnia Labs and rebs), against scratch copies only. No approved example
page was modified.

Environment: repository worktree `feat-brand-engine-v3` at the Task 2 commit;
Python 3 stdlib; `npx -y @google/design.md@0.4.0`; Google Chrome 1440×900 and
375×812 via Playwright.

Scratch root: `/tmp/opencode/be-accept/` (demo/, real/, screenshots,
`spotcheck.json`). Everything below was generated there.

## 1. Demo mode (the default)

```bash
cd skills/brand-engine
for b in omnia rebs; do
  python3 scripts/migrate_brand_json.py \
    --brand tests/fixtures/$b.brand.json \
    --out /tmp/opencode/be-accept/demo/$b --content demo
  python3 scripts/build_theme.py --brand /tmp/opencode/be-accept/demo/$b/DESIGN.md
  for fmt in onepage report app manual brand-kit; do
    python3 scripts/new_page.py \
      --brand /tmp/opencode/be-accept/demo/$b/DESIGN.md \
      --format $fmt --title "$b $fmt" \
      --out /tmp/opencode/be-accept/demo/$b/$fmt.html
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
| Omnia | `editorial` / `document` / `app` | minimal + minimal / band + minimal / shell + utility | reading 720 / reading 896 / shell 1280 |
| rebs | `editorial` / `document` / `app` | minimal + minimal / band + minimal / shell + utility | reading 720 / reading 896 / shell 1280 |

`onepage` uses the fixture's `editorial` direction; `report` and `app` keep the
seeded `document` and `app` recipes.

### Assertions (all passed)

- Every page has `<body data-content="demo">` and the visible
  `[data-demo-note]` **“Demonstração · conteúdo fictício”**.
- `grep -c '[placeholder'` = 0 on all five generated pages per brand (`onepage`,
  `report`, `app`, `manual`, `brand-kit`).
- `check_page.py` on the five pages: **0 ERROR** per brand (41 WARN, the existing
  raw-control-height and icon-size-class warnings; no content-rule finding).
- `npx -y @google/design.md@0.4.0 lint DESIGN.md`: **0 errors** for both brands
  (108 WARN Omnia, 110 WARN rebs; the tolerated derived-token/orphaned-token
  warnings).
- Images:
  - Omnia (`Imagem | abstract`): one inline demo SVG with
    `role="img"`, `aria-label="… — ilustração de demonstração"` and the caption
    “Ilustração de demonstração” in `manual`/`brand-kit`; no photo file and no
    base64.
  - rebs (`Imagem | photo`): themed `placehold.co` images (3 in the manual, 2 in
    the brand-kit) with the demo subject, light/dark variant and the caption
    “Imagem de demonstração”.
- The `## Demo` block reaches the content: the demo company/offer/people/
  metrics/quote appear in the generated pages; `Métrica 4` is present in the
  table and in the KPI grids.
- No chart or image request leaves the single-file contract: only CDN
  `placehold.co` and inline SVG.

## 2. Real mode

```bash
for b in omnia rebs; do
  python3 scripts/migrate_brand_json.py \
    --brand tests/fixtures/$b.brand.json \
    --out /tmp/opencode/be-accept/real/$b   # default --content real
  python3 scripts/build_theme.py --brand /tmp/opencode/be-accept/real/$b/DESIGN.md
  for fmt in onepage report; do
    python3 scripts/new_page.py \
      --brand /tmp/opencode/be-accept/real/$b/DESIGN.md \
      --format $fmt --title "$b $fmt" \
      --out /tmp/opencode/be-accept/real/$b/$fmt.html
  done
done
```

The default was used deliberately: an existing v0.3 brand must not become
fiction by surprise.

### Assertions (all passed)

- `DESIGN.md` has `| Conteúdo | real |` and no `## Demo` section.
- Every page has `<body data-content="real">`.
- No `[data-demo-note]` and no “Demonstração · conteúdo fictício” text.
- Placeholders remain: 21 in each `onepage`, 34 in each `report`.
- `check_page.py`: **0 ERROR** per brand; `design.md lint`: **0 errors**.

## 3. Browser spot-check

`spotcheck.js` loaded every demo `onepage`/`report`/`app` and every real
`onepage`/`report` at 1440×900 and 375×812 in headless Chrome and read the
rendered document:

| Check | Result |
|---|---|
| 20 loads (12 demo + 8 real) | all rendered |
| Horizontal overflow (`scrollWidth − clientWidth`) | 0 on all 20 at both widths |
| `body[data-content]` | `demo` / `real` matches the generated file |
| Demo note in the rendered DOM | present on all 12 demo loads, absent on all 8 real loads |
| `[placeholder` in rendered DOM | absent on every demo load, present on every real load |
| Recipe and `<main>` container | match the table above |

Screenshots inspected: `shot-omnia-onepage-1440.png`,
`shot-omnia-onepage-375.png`, `shot-rebs-onepage-1440.png`,
`shot-rebs-onepage-375.png` under the scratch root. The 375px shots show no
horizontal scroll, the header toggle readable, and the demo proof copy in place;
the rebs 1440 shot shows the dark default mode. The label sits in the footer
(and the proof band labels the demo data), so it is visible when the page is
read to the end; `check_page` enforces its presence on every page.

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

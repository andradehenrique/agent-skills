# Formats — eight formats, eight jobs, one system

`scripts/new_page.py` turns an approved `DESIGN.md` into a self-contained HTML
**starter page** per format. Delivery defaults to a shell + blocks composition
planned by `BRIEF.md`; `--starter` explicitly renders the full starter with its
default sections and demo copy slots. Either way it is a ponto de partida, not
a finished page and not a mold (não é molde). Compose from `components.md` and
`sections.md`, guided by `design.composition.direction` and the BRIEF's page
map.

## Sumário

- [Starter vs shell vs blocks](#starter-vs-shell-vs-blocks)
- [The BRIEF — the experience plan](#the-brief--the-experience-plan)
- [Format vs experience](#format-vs-experience)
- [Format map](#format-map)
- [Format → recipe map](#format--recipe-map)
- [Manual and brand-kit](#manual--the-approval-artifact)

```bash
# composed page: shell + the blocks named in the BRIEF
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --brief BRIEF.md \
  --page <page-file> --out <dir> [--theme light|dark|system|light-only|dark-only] [--force]

# empty delivery shell; add --starter for the full starter page
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --format <fmt> \
  --title "..." --out <name>.html [--starter] [--theme ...] [--force]
```

| Call | Contract |
|---|---|
| `new_page(fmt, brand_path, title, out, theme=None, force=False)` | -> `Path` of the written full starter; `brand_path` is a `DESIGN.md`. |
| `render_page(fmt, brand, title, theme=None, sections=None)` | -> HTML string, no I/O; `brand` is the parsed dict. `sections` is either an anchor-id → label nav map (every key must be a lowercase slug and every label 1–40 single-line characters, else `ValueError`) or the DESIGN.md heading → prose map used by `manual`; a manual heading or a multi-line value marks the whole dict as prose. |
| `new_shell(fmt, brand_path, title, out, theme=None, force=False)` | -> `Path` of an empty delivery shell with the head, theme, logo, chrome, empty `<main>` and scripts. |
| `new_composition(brief_path, page_file, brand_path, out, theme=None, force=False)` | -> `Path` of one BRIEF page assembled from its blocks. |
| `--out` | An `.html`/`.htm` file, or a directory where `<fmt>.html` is written; with `--brief`, a directory where the page's `file` path is written. |
| `--brief` / `--page` | `--brief` loads the page map; `--page` selects a page file and is required when the map has more than one page. `--format`/`--title` are optional and, if passed, must match the page. `--format brand-kit` rejects `--brief`; `--format manual --brief` summarizes the whole map and takes no `--page`. |
| `--starter` | Renders the full starter page, with demo copy in demo mode (old behavior). It is opt-in, incompatible with `--brief`, and ignored by `manual`/`brand-kit`. |
| `--theme` | `light`, `dark`, `system`, `light-only` or `dark-only`; `None` follows `design.theme.default`. Single-mode brands are locked and render no toggle. |
| `--force` | Required to replace an existing file; nothing is overwritten silently. |

`fmt` is exactly `manual`, `brand-kit`, `onepage`, `report`, `deck`, `social`,
`app` or `blank`. Every page embeds the pinned Tailwind browser CDN, the Google
Fonts link, the generated `theme.css` + `tailwind-theme.css`, the no-flash theme
script, the logo lockup and the theme toggle (when the brand has both modes).
Iconify loads only on `manual`, `onepage`, `report`, `app` and `brand-kit`;
Chart.js only on `report`, `app` and `brand-kit`; `placehold.co` appears only
where the composition needs an image. Every finished page has one `<main>`, one
`<h1>`, semantic tokens only, and must pass `check_page.py` with zero ERROR
before delivery. An empty shell is unfinished and is expected to report the
missing `<h1>` until it is composed.

## Starter vs shell vs blocks

| Layer | What it is | Marker |
|---|---|---|
| **Shell** | `<head>`, theme, Tailwind, fonts, logo, sprite, header/footer/toggle, empty `<main>` and scripts. It guarantees tokens, a11y and CDNs but contains no page argument. | `data-composition="shell"` |
| **Blocks** | Reusable section fragments in `assets/blocks/*.html`, named in the BRIEF. Each uses semantic tokens and primitives, carries `data-block`, and gets `data-scaffold="<slots>"` while a content slot is missing. | `data-block`, `data-scaffold` |
| **Composed page** | Shell + the blocks the BRIEF selected, with `content[block][slot]` copy and the format's recipe. The default delivery. | `data-composition="composed"` |
| **Starter page** | The old full-page renderer: a skeleton with every default section and, in demo mode, demo copy from `## Demo`. It is opt-in through `--starter`. | `data-composition="starter"` |

`manual` and `brand-kit` are system artifacts, not delivery compositions: they
stay full pages and ignore `--starter`. A composed page without blocks leaves
`<!-- compose: ... -->` and `data-scaffold="blocks"` in `<main>`, which the
checker fails. A block name outside the catalog fails with the list of available
blocks. Duplicate block names are rejected because their IDs and content slots
must stay unique. The `custom` sentinel is the temporary route for handwritten
HTML: it leaves `<!-- compose: custom section -->` inside a wrapper with
`data-scaffold="custom"`, which the checker fails until replaced. The catalog is
vocabulary, not a checklist: a page may replace a block with its own section as
long as it keeps the anatomy and the signature.

## The BRIEF — the experience plan

`BRIEF.md` is Markdown with the human plan (audience, jobs, proposition,
signature, flows, content, acceptance) plus a fenced ````yaml` block that the
generator reads. The first YAML block is the contract:

```yaml
type: application          # formats | surface | application
signature: "Board de quadras com conflito visível"  # optional real prose for the manual
pages:
  - role: landing          # landing | app | deck | report | social | surface
    format: onepage        # onepage | app | deck | report | social | blank
    file: index.html       # normalized relative path, no `..`
    title: "Despacho sem planilha"
    nav: Início
    blocks: [hero-split, proof, steps, cta]
    interactions: []       # optional; the page's flows/actions
    content:               # optional: content[block][slot] strings
      hero-split:
        eyebrow: "Operação de campo"
        body: "A operação inteira em uma tela."
        primary: "Abrir o app"
        primary_href: "app/index.html"
        secondary: "Ver o método"
        secondary_href: "#como-funciona"
  - role: app
    format: app
    file: app/index.html
    title: "Despacho do dia"
    nav: Despacho
    blocks: [app-board, app-states]
    interactions: [assign-crew, change-status, filter-turn]
```

- `role` is required on every page and chooses the shell, chrome, container and
  scripts. `format` chooses the base grammar. An optional page `recipe` is
  applied to the shell and overrides the format default for that page, so a
  page keeps its own frame even when the format default changes. To change the
  brand-wide default for a delivered format, change the `Receitas` map in
  `DESIGN.md`.
- `file` is unique, relative and normalized; `title` is the `<title>`, and
  `nav` is the short link label in shared chrome.
- `blocks` is the ordered section list. Empty or absent means the shell with a
  composition comment plus a scaffold marker. Each name may occur only once;
  use `custom` for a handwritten variation.
- `content` is a nested block → slot map. A flat map is rejected instead of
  silently degrading into a scaffold; missing or whitespace-only slots become
  empty and mark the block with `data-scaffold`. Hero actions take both labels
  and `primary_href`/`secondary_href` from this map. Without content, the agent
  writes the copy; the generator does not invent it.
- `surface` has exactly one page with role `surface`. `application` has at least
  one page with role `app`, and every application page is still self-contained.
- The BRIEF maps delivery pages only. `manual` and `brand-kit` are brand
  artifacts checked from `DESIGN.md` and do not need a BRIEF entry.
- The BRIEF never duplicates tokens: `DESIGN.md` remains the brand state. Start
  from [brief-template.md](../assets/brief-template.md).

## Starter page, not mold

- The shell and the selected blocks are ponto de partida: keep, cut, merge or
  add sections until the argument is right. A page that only fills the default
  slots usually looks like every other page.
- Sections give the vocabulary; `components.md` gives the markup; this file
  gives the format's job. The composition direction (direção de composição)
  gives the hierarchy: `editorial` (large headline, reading column, images with
  air), `structured` (explicit grid, aligned blocks, medium density), `poster`
  (large type, high contrast, few elements) and `minimal` (space, hierarchy by
  weight and position).
- `design.composition.direction` guides section order, grid, measure and rhythm.
  It does **not** generate a 4×8 matrix of skeleton files. Variety comes from
  composition plus the catalog, not from 32 files.
- Default sections are a suggestion, not a checklist. Format-specific rules
  below are jobs; obey the job, not the count.

## Format map

| Format | Job | Default sections |
|---|---|---|
| `manual` | Governs: approval artifact and source of truth. | Purpose, voice, colors, type, logo, grid, icons, imagery, components, composition, applications, signature. |
| `brand-kit` | Proves: the living proof and format menu. | Logo, colors, feedback, charts, type, icons, imagery, components, mini cases. |
| `onepage` | **Vende**: one promise, one action. | Hero, proof, how it works, testimonial, CTA. |
| `report` | **Explica**: conclusion first, evidence next. | Cover, executive summary, data, trend, findings, recommendations. |
| `deck` | **Apresenta**: one idea per slide. | Cover, divider, assertion, big number, quote, closing. |
| `social` | **Interrompe**: one idea per frame. | 1080×1080 feed, 1080×1920 story, 1080×1350 image mockups. |
| `app` | **Opera**: one `surface` screen or one page of an application. | Topbar, sidebar, page header, stats, list, states, chart, dialog form. |
| `blank` | Hosts: cartaz, convite, menu, cheatsheet or any custom page. | Logo, `h1`, purpose, attribute chips, theme toggle. |

In one line: **onepage vende, report explica, deck apresenta, social interrompe,
app opera, brand-kit prova; manual governa.** The manual sets the rules; the
brand-kit is the proof; the other formats apply them. The delivery is 2–3
formats chosen for the context, not every file. The format map describes the
job, not a fixed anatomy: the BRIEF and blocks decide the sections.

## Format vs experience

Three terms stop being confused:

| Term | What it is | Example |
|---|---|---|
| **Format** | One page with one job. | `onepage`, `deck`, `report`, `social`, `blank`, `app` |
| **Surface** | One product screen: a dashboard or operational panel. | Queue, trend, exceptions, states |
| **Application** | A product experience with flows and multiple pages/views. | An ATS with jobs, candidate, schedule and first day |

- `formats`: the delivery is 2–3 independent pieces; no app is forced.
- `surface`: one `app` screen is a complete delivery, not a failed application.
- `application`: the brand lives in a product flow (create, triage, schedule,
  track); it is multi-page (`app/index.html`, `app/ordem.html`, …) or
  single-file multi-view (`[data-view]` + switcher).

Do not assume every brand ends in a product or dashboard. Propose the
experience from P1/P2/P7 and the job, with one line of “why”; the user reacts
to it. It is not a mandatory gate, but an application requires a complete
`BRIEF.md` and never proceeds without one:

1. Write the `BRIEF.md` page map for the chosen experience: audience, jobs,
   pages, blocks, interactions, signature, content and acceptance.
2. Generate each page with `new_page.py --brief BRIEF.md --page <file>` (`app`
   or `blank`); the app shell builds topbar/sidebar links from the `app` pages.
3. Compose the blocks with the brand tokens/components; the script assembles
   the head, theme, logo and validation but does not invent copy.
4. Run `check_page.py --brief BRIEF.md --root <dir>` on every delivery page,
   resolve internal links, and exercise the flows over a local server; then
   confirm each page also opens via `file://`.

Application quality bar: at least 3 views/pages and 2 real flows; the checker
warns unless there are either two distinct non-empty views or two distinct
sibling `.html` targets (never a sum of categories). Actions change content (assign,
move, create, schedule, filter), states empty/loading/error are reachable, and a
dialog open is not a flow by itself. If the context only needs a landing,
report or deck, choose `formats` and say so. The manual governs, the brand-kit
proves the components, and the application proves the brand in its own
category.

## Format → recipe map

Every format runs on a composition recipe: the grammar of container, chrome,
density and rhythm around the skeleton. The default is a starting point; the
route proposes one recipe per delivered format with a line of why. See
[recipes.md](recipes.md) for the seven recipes and what each avoids.

| Format | Default recipe | Alternatives |
|---|---|---|
| `onepage` | `launch` | `showcase`, `catalog`, `editorial` |
| `report` | `document` | `editorial` |
| `manual` | `document` | `showcase` for the cover and applications |
| `brand-kit` | `showcase` | `document` when the kit should read like a book |
| `app` | `app` | — |
| `deck` | `poster` | `document` for a dense readout |
| `social` | `poster` | — |
| `blank` | `poster` | `catalog`, `editorial` |

To customize a format's recipe, sobrescreva o mapa no `DESIGN.md` (metadata row
`Receitas`, as `onepage=showcase`) or set `design.composition.recipes[fmt]`.
`recipe_for` prefers the per-format entry, then the brand-wide `receita`, then
the default above. The recipe changes the chrome, the container and the density,
not the composition: the BRIEF and blocks keep choosing the sections for the
argument.

## Copy that inherits the voice

Read `voice.md` before drafting. The rules that apply to every format:

- Use the manual's voice and the approved attributes; adapt angle and length to
  the format. Never paste the same paragraph into a landing, a deck and a report.
- One idea per section, slide or frame.
- Lead with the promise for `onepage`, the conclusion for `report`/`deck`, the
  interruption for `social`, the task for `app`.
- **No unlabeled fabrication.** In demo mode (the default) every material is
  filled from the `## Demo` block: names, offer, metrics, quote, contact, legal
  data and image subjects are fiction, the page carries `data-content="demo"`,
  the stable `data-demo-label="demo"` marker and the visible demo note in the
  brand language (pt-BR “Demonstração · conteúdo fictício”, en “Demo · fictional
  content”, es “Demostración · contenido ficticio”), and no `[placeholder]`
  remains. In `Conteúdo | real`, numbers, dates, names, clients, awards,
  addresses, hours, prices and testimonials the user did not supply stay
  `[placeholder — what is needed]`, the demo note is absent, and every gap
  appears in the delivery note (**Nota**). Never dress fiction as a real client,
  person, award or trademark.
- Keep the user's language. pt-BR is the default; the generated starter copy is
  pt-BR, so translate the manual and every format when the user's language
  differs and set the `Idioma` row in the `DESIGN.md` `## Overview` metadata
  table (it becomes `<html lang>`). Code, flags and file names stay English.

Examples below use real-mode `[placeholder]` copy; in demo mode the generator
fills the same slots from `## Demo` and the label replaces the gap.

## manual — the approval artifact

Generate after the route is approved, before any template. Default sections:
purpose and positioning; voice with **SOMOS / NÃO SOMOS** and **Certo / Errado**;
colors with roles, hex/RGB, feedback, charts, pairs and the optional gradient;
display and body type with the scale equation and line-heights; logo
construction, approved variant, breathing area and misuses; grid and spacing; icon
family and usage; imagery treatment; components; composition rules; applications; signature.

- “NÃO SOMOS” is proposed from the route and attributes; the generator seeds it
  from a fixed attribute→antonym map and leaves unknown attributes as
  `[placeholder — oposto de …]`; edit after generation. The user confirms it at
  the gate.
- The gradient section exists only when the brand defines a gradient.
- The manual fills the Grid, Iconografia, Imagem, Logo and Receitas sections
  from the brand's own `## Layout` (or `## Grid`) / `## Iconography` /
  `## Imagery` / `## Logo` / `## Recipes` prose in `DESIGN.md`. That prose is
  rendered as paragraphs and lists only: tables and markdown links are not
  rendered. In demo mode, when a section is still a `[placeholder]` stub, the
  generator renders a brand-derived default instead (columns, icon family,
  imagery treatment, recipe table); the logo section keeps the skeleton's
  approved variant, breathing area and misuses. Applications and mini cases are
  demo artifacts: fiction, visibly labeled, never a real client.
- The Receitas section shows the effective recipe per format and the chrome,
  container and density it implies; deviations are named, not hidden.
- The checker requires the misuse terms recolor/rotate/stretch/replace and a
  breathing-area comment.

Pass `--brief BRIEF.md` to render the **Composição e aplicação** summary: the
experience type, page map, per-page signature and interactions. The manual is
the mandatory approval gate and approves the brandbook and the experience plan
together. Present its path and a short checklist, ask for an explicit `ok`, and
only then set `| Aceite | true |` in the `DESIGN.md` `## Overview` metadata
table. No script blocks the next phase, so you are the enforcement.

## brand-kit — the proof

Generated **by default** after the manual. It is a live, responsive, light/dark
page with Logo, Cores, Feedback, Gráficos, Tipografia, Ícones, Imagem,
Componentes and Aplicações. The applications are mini cases: landing, report,
deck, app and social, each rendered with the same components.

- It runs on the `showcase` recipe by default (`minimal` header, `columns`
  footer, full-width proof), so it does not share the manual's reading chrome.
- It is the proof of the system and the menu of formats, not one of the 2–3
  formats proposed for delivery.
- If the user asks for a single artifact ("só o relatório", "sem kit"), skip the
  brand-kit and say so in the Nota.
- Keep it alive: no static screenshot, no invented metrics in real mode. In demo
  mode the `## Demo` values, labels, tokens and components are the demonstration.

## onepage — vende

Default starter: hero, proof, how it works, testimonial, CTA.

1. **Hero** — outcome headline (`TITLE`), mechanism subhead (purpose), one
   primary action, at most one secondary.
2. **Proof** — three or four numbers, each with label, base and date; never
   invent a metric in real mode. Demo uses the labeled `## Demo` numbers.
3. **How it works** — one mechanism per step or card, two lines of support.
4. **Testimonial** — only with a real quote, name, role and permission; in demo
   mode only the labeled fictional `## Demo` quote (real proof stays absolute).
5. **CTA** — one action, one owner, one deadline.

Variations: editorial hero with a full-width image; product hero with a framed
screenshot; proof-led hero when the number is the argument. Copy formula:
headline = the result the customer wants; subhead = how; CTA = imperative verb.
Keep the hero under ~12 words.

Example (consultoria B2B): **“A decisão certa sobre IA começa com um diagnóstico
curto.”** · *Plano de [placeholder] semanas, com dono e prazo.* · **Agendar
diagnóstico** · Prova: [placeholder — número verificado, base e data].

## report — explica

Default starter: cover with subject + conclusion; executive summary with 3–4
indicators, each with **base and period**; data table with `<caption>` describing
the cut and `<th scope="col">`; trend chart with one highlighted series; findings
with an explicit evidence pointer; recommendations with owner and deadline.

Variations: memo (no cover), board pack (two-column summary), research note
(method section before findings). Copy formula: conclusion first, then evidence,
then action. Every number carries a comparison base. A number without a base is
decoration, not a report. The chart always has a table fallback.

Example: **Resumo:** no período [placeholder], o indicador foi [placeholder],
variação de [placeholder] sobre a base [placeholder]. **Recomendação:**
[placeholder] · dono [placeholder] · prazo [placeholder].

## deck — apresenta

Default starter: cover, divider, assertion slide, big number (with base), quote
(real and authorized), closing (next step with owner and deadline). This is a
default, **sem número fixo de slides**: add a slide when the argument needs one,
cut when it repeats. Split a slide that carries two ideas.

The present stage is 1280×720 with container queries; phones get scroll mode.
Keys: `←`/`→`, `PageUp`/`PageDown`, `Space`, `Home`, `End`, `t` for theme, `f`
for fullscreen. `#3` deep-links to slide 3. Slides that overflow 1280×720 are
flagged in the console.

Variations: pitch (problem/insight/proof/ask), class (one concept per slide),
readout (data first). Copy formula: an assertion as the title, at most two lines
of support, no paragraph. One idea per slide.

Example: Slide 1 **“O método importa mais que a ferramenta.”** Slide 4
**+[placeholder]%** no período [placeholder] · base [placeholder].

## social — interrompe

Three real-size mockups: 1080×1080 feed, 1080×1920 story and 1080×1350 image.
They are **mockups, not PNG/JPG export**; the user composes or captures them in
the destination app. Keep the logo legible, the headline short and the CTA in the
lower third (feed) or above the story UI safe zone. The page uses the bounded
`be-container--board` (max 1280px), not the poster's full-bleed frame, so the
1080px mockups sit inside a reference sheet.

Variations: single statement, carousel cover, quote card, date/event card. Copy
formula: one idea per frame; at most one CTA; no paragraph. A square post has one
headline and one support line; a story is a 1–3 screen sequence, one idea per
screen.

Example: **“A mostra fecha domingo.”** · [placeholder — horário] · [placeholder
— @perfil]. Story 1/3 **“Uma sala, seis décadas.”** Story 2/3 **“Entrada
[placeholder].”** Story 3/3 **“Últimos dias.”**

## app — opera

Default shell: topbar with mobile disclosure, sidebar on desktop, page header,
stats, table/list with filters, empty/loading/error states, a chart with a table
fallback, a native `<dialog>` modal and a form. Same tokens, more compact rhythm
for the context; **no product flavor** and no fake product name. The default
delivery is this shell composed with blocks (`app-board`, `app-detail`,
`app-schedule`, `app-form`, `app-states`) or with your own markup; `--starter`
renders the full single-screen dashboard.

- `surface`: one screen is the whole delivery. Its default section nav is
  acceptable; `data-experience="surface"` and a single `h1` keep it honest.
- `application`: the BRIEF's `app` pages, or one page holding several
  `[data-view]` views. The shell builds the topbar and sidebar links from the
  page map and marks the current page with `aria-current`; every page carries
  `data-experience="application"`. Multi-page and single-file multi-view are
  both valid; navigation changes the page or `[data-view]`, not just a fragment.
- Application actions change content: assign, move, create, schedule, filter.
  Empty/loading/error states are reachable; forms validate and confirm; a dialog
  opening is not a flow. The checker warns unless an application has either two
  distinct non-empty views or two distinct sibling `.html` targets; duplicate
  and current-page links do not count, and one view plus one link is not enough.
- A11y: landmarks, a skip link, keyboard access, visible focus, `<dialog>` for
  modal focus trapping, labels on every control.
- The layout is a starting point: a settings page may drop stats and the chart;
  a dashboard may promote the trend. Keep the operational job and the states.
- `app` is exempt from the sprite/breathing-area checker rule; the generated page
  still injects the sprite, and its visible lockup is inline in the topbar.

## blank — the shell

Use `blank` for a cartaz, convite, menu, cheatsheet, certificate or any page that
is not one of the application formats. It carries the logo, `h1`, purpose,
attribute chips and theme toggle, with no invented sections. Build the rest with
semantic tokens, compose from the section catalog and run the checker.

## Cross-format checklist

- [ ] The format job is respected: vende / explica / apresenta / interrompe /
      opera / prova / governa.
- [ ] The skeleton, shell or blocks were treated as a starting point, not a
      mold; sections were composed for this argument.
- [ ] The BRIEF page map matches the delivered files; every page has `role`,
      `format`, `file`, `title` and `nav`, with `blocks`/`interactions` where
      the plan needs them; an application has 3+ views/pages and 2 real flows.
- [ ] Composition direction, measure and grid guided the layout.
- [ ] No delivery page is left as `data-composition="starter"` or `"shell"`;
      no `[data-scaffold]` remains.
- [ ] `data-experience` matches the role (`formats`, `surface`,
      `application`); internal `.html` links resolve and `aria-current` marks
      the current application page.
- [ ] Copy is not duplicated across formats; the angle changes with the job.
- [ ] In demo mode the page carries `data-content="demo"`, `data-demo-label="demo"`
      and the visible localized demo note, has no `[placeholder]`, and every
      demo number keeps a base and period. In real mode it carries
      `data-content="real"`, no demo note, and every missing number keeps a
      base/date `[placeholder]`.
- [ ] Every real-mode placeholder is listed in the delivery **Nota**; demo
      content is listed as fiction with “substitua antes de publicar”.
- [ ] `check_page.py` reports zero ERROR on the file; composed pages were
      checked with `--brief BRIEF.md --root <dir>`.
- [ ] 375px has no horizontal scroll; light/dark and keyboard were checked.
- [ ] Surface/application flows were exercised over a local server and every
      page also opens via `file://`.
- [ ] Deck overflow and social safe zones were checked; social is described as a
      mockup, not an export.

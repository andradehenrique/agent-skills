# Formats — eight formats, eight jobs, one system

`scripts/new_page.py` turns an approved `DESIGN.md` into one self-contained
HTML **starter page** per format. The starter has default sections and copy
slots; it is a ponto de partida, not a finished page and not a mold (não é
molde). Compose from
`components.md` and `sections.md`, guided by `design.composition.direction`.

## Sumário

- [Format vs application](#format-vs-application)
- [Format map](#format-map)
- [Format → recipe map](#format--recipe-map)
- [Manual and brand-kit](#manual--the-approval-artifact)

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md --format <fmt> \
  --title "..." --out <name>.html [--theme light|dark|system|light-only|dark-only] [--force]
```

| Call | Contract |
|---|---|
| `new_page(fmt, brand_path, title, out, theme=None, force=False)` | -> `Path` of the written file; `brand_path` is a `DESIGN.md`. |
| `render_page(fmt, brand, title, theme=None, sections=None)` | -> HTML string, no I/O; `brand` is the parsed dict. `sections` is either an anchor-id → label nav map (every key must be a lowercase slug and every label 1–40 single-line characters, else `ValueError`) or the DESIGN.md heading → prose map used by `manual`; a manual heading or a multi-line value marks the whole dict as prose. |
| `--out` | An `.html`/`.htm` file, or a directory where `<fmt>.html` is written. |
| `--theme` | `light`, `dark`, `system`, `light-only` or `dark-only`; `None` follows `design.theme.default`. Single-mode brands are locked and render no toggle. |
| `--force` | Required to replace an existing file; nothing is overwritten silently. |

`fmt` is exactly `manual`, `brand-kit`, `onepage`, `report`, `deck`, `social`,
`app` or `blank`. Every page embeds the pinned Tailwind browser CDN, the Google
Fonts link, the generated `theme.css` + `tailwind-theme.css`, the no-flash theme
script, the logo lockup and the theme toggle (when the brand has both modes).
Iconify loads only on `manual`, `onepage`, `report`, `app` and `brand-kit`;
Chart.js only on `report`, `app` and `brand-kit`; `placehold.co` appears only
where the composition needs an image. Every page has one `<main>`, one `<h1>`,
semantic tokens only, and must pass `check_page.py` with zero ERROR before
delivery.

## Starter page, not mold

- The skeleton is ponto de partida: keep, cut, merge or add sections until the
  argument is right. A page that only fills the default slots usually looks like
  every other page.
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

| Format | Job | Default starter |
|---|---|---|
| `manual` | Governs: approval artifact and source of truth. | Purpose, voice, colors, type, logo, grid, icons, imagery, components, composition, applications, signature. |
| `brand-kit` | Proves: the living proof and format menu. | Logo, colors, feedback, charts, type, icons, imagery, components, mini cases. |
| `onepage` | **Vende**: one promise, one action. | Hero, proof, how it works, testimonial, CTA. |
| `report` | **Explica**: conclusion first, evidence next. | Cover, executive summary, data, trend, findings, recommendations. |
| `deck` | **Apresenta**: one idea per slide. | Cover, divider, assertion, big number, quote, closing. |
| `social` | **Interrompe**: one idea per frame. | 1080×1080 feed, 1080×1920 story, 1080×1350 image mockups. |
| `app` | **Opera**: the product surface. | Topbar, sidebar, page header, stats, list, states, chart, dialog form. |
| `blank` | Hosts: cartaz, convite, menu, cheatsheet or any custom page. | Logo, `h1`, purpose, attribute chips, theme toggle. |

In one line: **onepage vende, report explica, deck apresenta, social interrompe,
app opera, brand-kit prova; manual governa.** The manual sets the rules; the
brand-kit is the proof; the other formats apply them. The delivery is 2–3
formats chosen for the context, not every file.

## Format vs application

A **format** is one page with one job. An **application** is a multi-page
presence that proves the brand in the category it actually lives in: a
developer's personal site with notes, projects and mini apps; a photographer's
portfolio by series; a marketplace brand's institutional page, catalog and
product detail; a restaurant's menu, story and reservations; a museum's
exhibitions and visit page; or a product's navigable app.

Do not assume every brand ends in a product or dashboard. After the route and
the manual, when the niche calls for a multi-page presence, propose **one**
application with 2–3 candidates and a one-line “why”; the user reacts to it. It
is not a mandatory gate and not a new script:

1. The agent writes a short `BRIEF.md` for the chosen application: audience,
   jobs, page map, fictional data, interactions and acceptance.
2. It generates each page with the existing `new_page.py` (`app` or `blank`).
3. It composes the shell and pages with the brand tokens/components; the script
   only assembles the head, theme, logo and validation.
4. It runs `check_page.py` on every page and checks internal links, demo labels
   and consistency across the set.

If the context only needs a landing, report or deck, skip the application and
say so. The manual governs, the brand-kit proves the components, and the
application proves the brand in its own category.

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
the default above. The recipe changes the chrome and the container, not the
skeleton: keep composing the sections for the argument.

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

The manual is the mandatory approval gate. Present its path and a short
checklist, ask for an explicit `ok`, and only then set `| Aceite | true |` in the
`DESIGN.md` `## Overview` metadata table. No script blocks the next phase, so you
are the enforcement.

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
for the context; **no product flavor** and no fake product name.

- A11y: landmarks, a skip link, keyboard access, visible focus, `<dialog>` for
  modal focus trapping, labels on every control.
- The layout is a starter: a settings page may drop stats and the chart; a
  dashboard may promote the trend. Keep the operational job and the states.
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
- [ ] The skeleton was treated as a starting point, not a mold; sections were
      composed for this argument.
- [ ] Composition direction, measure and grid guided the layout.
- [ ] Copy is not duplicated across formats; the angle changes with the job.
- [ ] In demo mode the page carries `data-content="demo"`, `data-demo-label="demo"`
      and the visible localized demo note, has no `[placeholder]`, and every
      demo number keeps a base and period. In real mode it carries
      `data-content="real"`, no demo note, and every missing number keeps a
      base/date `[placeholder]`.
- [ ] Every real-mode placeholder is listed in the delivery **Nota**; demo
      content is listed as fiction with “substitua antes de publicar”.
- [ ] `check_page.py` reports zero ERROR on the file.
- [ ] 375px has no horizontal scroll; light/dark and keyboard were checked.
- [ ] Deck overflow and social safe zones were checked; social is described as a
      mockup, not an export.

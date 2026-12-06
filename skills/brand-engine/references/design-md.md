# DESIGN.md — the canonical brand state

`brand/DESIGN.md` is the only source of truth in the v0.4 contract. It is a
valid `@google/design.md` document, readable by a person and by an agent without
a private parser, and it is the file `build_theme.py` compiles and `new_page.py`
consumes. `brand.json` is retired: it is never read or written in the normal
flow (see [Migration](#migration)).

The document also records the **content mode**. `Conteúdo | demo` (the default)
adds a `## Demo` table with fictional company, offer, people, metrics, quote,
contact, legal data, image subjects and case; every generated material fills
from it and is visibly labeled. `Conteúdo | real` omits the section: supplied
facts enter and every missing fact stays `[placeholder]`.

The document has two layers:

1. **YAML front matter** with the normative tokens: brand palette, dark
   overrides, display/body type, radius profile and spacing unit. `build_theme.py`
   replaces this block with the **compiled** version (inputs + derived tokens).
2. **Markdown prose** with the canonical sections, the `## Overview` metadata
   table and the brand extensions. Prose is yours; the compiler never rewrites it.

## Sumário

- [Resolution](#resolution)
- [Front matter](#front-matter)
- [The Overview metadata table](#the-overview-metadata-table)
- [Demo content](#demo-content)
- [Sections](#sections)
- [Lossless prose tables](#lossless-prose-tables)
- [The compiled block](#the-compiled-block)
- [Parser and API](#parser-and-api)
- [Lint and diff](#lint-and-diff)
- [Migration](#migration)
- [Checklist](#checklist)

## Resolution

`design_md.resolve_design_path` and `build_theme.resolve_brand_path` follow the
same order:

1. `--brand <path>` (a `DESIGN.md`, relative to the working directory or absolute).
2. `./brand/DESIGN.md`.
3. Nothing found: ask for the path or run discovery.

There is deliberately **no automatic read of `./DESIGN.md`**. A single-file
project that wants the brand next to the page passes `--brand ./DESIGN.md`; the
`brand/` convention belongs to real projects. A legacy `./brand.json` or
`./brand/brand.json` is detected by `legacy_brand_path` but not parsed: the CLI
stops with the migration line instead of guessing. See
[Migration](#migration).

```bash
python3 scripts/build_theme.py --brand brand/DESIGN.md
python3 scripts/new_page.py --brand brand/DESIGN.md --format onepage --title "…" --out index.html
```

`--brand-dir <dir>` is an alias for `--brand <dir>/DESIGN.md` where a script
offers it.

## Front matter

The authored input is small: the approved palette, the two type roles, the
radius profile and the spacing unit. Everything else is compiled.

```yaml
---
version: alpha
name: Forno & Brasa
description: Levar pizza de fermentação longa para a mesa de bairro, sem cerimônia.
colors:
  canvas: "#F4E9D8"
  surface: "#FFFBF4"
  ink: "#241A14"
  primary: "#A6402F"
  accent: "#C97B4A"
  support: "#5F6B45"
typography:
  display:
    fontFamily: Fraunces
    fontWeight: 600
  body:
    fontFamily: Source Sans 3
    fontWeight: 400
rounded:
  soft: 8px
spacing:
  base: 8
---
```

| Key | Shape |
|---|---|
| `version` | `alpha`; the format is pinned to the `@google/design.md@0.4.0` CLI. |
| `name` | The brand name. |
| `description` | One sentence; seeded from the approved purpose. |
| `colors` | Six roles: `canvas`, `surface`, `ink`, `primary` (required) and `accent`/`support` (optional). |
| `typography` | `display` and `body`, each with `fontFamily` and optional `fontWeight`/`letterSpacing`. |
| `rounded` | One radius profile (`sharp`, `soft`, `round`) mapped to a length, plus optional `xs`/`sm`/`md`/`lg`/`xl`/`full` step overrides. |
| `spacing` | Authored `base`: the unit, `4` or `8`. The compiler adds the fixed `control-*`/`icon-*`/`tile-*`/`stack-*` scale. |

Role semantics: `canvas` is the page ground, `surface` is cards and raised
content, `ink` is text and strong lines, `primary` is action and signature,
`accent` is the single highlight, `support` is a secondary family. Use
`support` as a scalar when it is one color and as a grouped `slug: hex` map when
it is a family; the linter rejects a YAML list there.

**Dark overrides live here too.** The colors at the top are the default mode;
`colors.dark.*` carries only the overrides for the other mode, exactly like
`theme.css` (`:root` + `[data-theme=dark]`). A dark-first brand puts the dark
values at the top and `colors.light.*` carries the overrides. This is what lets
an agent create a light and a dark piece from the document alone. The
`components` block references the top-level tokens; `build_theme.py` validates
the dark pairs.

Never hand-write derived tokens (`fg`, `line`, `chart-1`, `components`, or the
compiled `spacing` scale): they belong to the compiled block. Adjust color
through the route and this front matter, not through a stray hex in prose.

## The Overview metadata table

The discovery decisions live in a `| Campo | Valor |` table inside
`## Overview`. The linter treats it as prose (no warning); the skill parser reads
it by key, accent- and case-insensitively. Lists use `;` (or `·`) and a
backslash escapes a literal separator; pipes are written as `·` so the row
never breaks.

| Campo | Valor |
|---|---|
| Propósito | uma frase |
| Persona | uma frase |
| Território | uma frase |
| Arquétipo | um |
| Atributos | lista curta |
| Idioma | `pt-BR` |
| Conteúdo | `demo` (default) or `real` |
| Tema | `light, dark`; default `light` |
| Escala | `base 16; ratio 1.25` |
| Unidade | `4` or `8` |
| Sombras | `none`, `soft`, `strong` |
| Gradiente | `none` or `from …; to …; angle 45` |
| Feedback | `auto` or `success=#…, danger=#…` |
| Charts | `auto` or a hex list |
| Ícones | família + tamanho, e.g. `fluent 20` |
| Imagem | modo + tratamento, e.g. `photo; grão leve` |
| Logo | variante + nome + notas: `C; Colchete; dois colchetes` |
| Tom | `editorial`, `structured`, `poster`, `minimal` |
| Medida | `65ch` |
| Grid | `12` |
| Receita | brand-wide override, usually empty |
| Receitas | `onepage=launch, report=document, app=app` |
| Aceite | `false` until the explicit ok |

`Idioma` is the BCP-47 tag emitted as `<html lang>`; `Receitas` is the
format → recipe map that `recipes.recipe_for` reads; `Aceite` is a record, not
an enforcement (Gate 2 is prompt-only). `Conteúdo` selects the content mode:
blank/absent defaults to `demo`, and any value other than `demo`/`real` is an
error instead of a silent fallback. The brand-wide `Receita` is the fallback
when a format has no entry, and it is the one recipe setting `apply_compiled`
preserves because it never touches prose.

## Demo content

Demo is the default because a field of `[placeholder]` does not show tone,
density, proof or image. The `## Demo` section sits between `## Overview` and
`## Colors` and uses the same `| Campo | Valor |` shape, but here the second
column carries the fictional content itself — do not copy the descriptions
below into the document.

| Campo | Valor |
|---|---|
| Empresa | cliente ou caso fictício |
| Oferta | produto/serviço fictício em uma linha |
| Pessoa 1 | nome · papel |
| Pessoa 2 | nome · papel |
| Métrica 1 | valor · base · período |
| Métrica 2 | valor · base · período |
| Métrica 3 | valor · base · período |
| Métrica 4 | valor · base · período |
| Depoimento | citação fictícia |
| Autor | nome · papel · empresa |
| Contato | e-mail/telefone fictícios (`example.com`) |
| Legal | razão social/CNPJ fictícios (`00.000.000/0001-00`) |
| Imagem 1 | assunto/alt da imagem demo |
| Imagem 2 | assunto/alt da imagem demo |
| Case | uma linha de contexto do caso |

`scripts/demo.py` exposes `demo.default_demo(brand)` (a plausible case derived
from `name`, `purpose`, `persona`, `territory`, `attributes` and the niche, with
a generic fallback), `demo.DEMO_FIELDS` (the exact keys above, in write order)
and `demo.merge_demo(brand, rows)` (defaults completed by the table overrides).
The parser returns a complete block in `brand["demo"]`; row values win, blank
rows fall back to the default, and an overridden `Empresa` re-derives `Contato`,
`Legal` and `Case` when those rows are still the default. `Empresa` or an
overridden `Pessoa 1` re-derives `Autor` from the final company and person, so
one fictional company never carries another company's contact, attribution or
case.

Rules for the block:

- All of it is fiction. No real client, person, award or trademark; contact is
  always on `example.com` and legal data always uses `00.000.000/0001-00`.
- Every field is a short single line; metrics keep `valor · base · período` so a
  format can split them.
- The agent refines the block in phase 2; the generator only fills it.
- In real mode the whole section is omitted, `brand["demo"]` is `{}`, supplied
  facts stay as written and missing facts stay `[placeholder]`.
- Use the `## Demo` values and keep the label on every artifact; in real mode use
  `[placeholder]` and invent no facts.

Rendering follows the mode: demo pages get `data-content="demo"`, the stable
`data-demo-label="demo"` marker, the visible demo note in the brand language
(pt-BR “Demonstração · conteúdo fictício”, en “Demo · fictional content”, es
“Demostración · contenido ficticio”) and no `[placeholder]`; real pages get
`data-content="real"`, no demo note and keep placeholders. The note, image
captions and alt text use `demo.demo_labels(brand)`, so a translated brand stays
translated. Demo images are an inline SVG in brand tokens for
`abstract`/`illustration` and a themed `placehold.co` for `photo`, always with a
demonstration caption and never a base64 photo.

A DESIGN.md with no `Conteúdo` row still defaults to demo; `build_theme.py` and
`new_page.py` print `no Conteúdo row; assuming demo; set | Conteúdo | real | to
keep placeholders` so an older v0.3 file is not silently turned into fiction.
A page with no `data-content` gets a checker WARN (ERROR under `--strict`), and
`--brand` rejects a mode that disagrees with the brand `Conteúdo`.

## Sections

Canonical sections, in this order (the linter checks order and known headings):

| Section | Carries |
|---|---|
| `## Overview` | The pitch, the metadata table and the why of the route. |
| `## Demo` | Demo-mode only: the fictional case table (see above). Real mode omits it. |
| `## Colors` | Palette rationale and the lossless colors table. |
| `## Typography` | Display/body roles, scale equation and the lossless type table. |
| `## Layout` | Unit, grid, measure and the per-section container policy. |
| `## Elevation & Depth` | When shadow communicates a layer, never decoration. |
| `## Shapes` | The radius profile and why it follows the brand. |
| `## Motion & Micro-interaction` | Duration, easing, `prefers-reduced-motion`. |
| `## Voice & Content Strategy` | Person, tense, emoji policy, avoid list and the voice table. |
| `## Components` | The primitives and the link to the component sheet. |
| `## Do's and Don'ts` | One good practice and one antipattern, token-anchored. |

Extensions are headings the linter preserves and the manual renders:

- `## Iconography` — family, stroke, modular grid, sizes, support role.
- `## Imagery` — mode, treatment, subjects, avoid list, ratios.
- `## Logo` — variant, construction, breathing area, minimum size, misuses.
- `## Recipes` — the intent of each recipe; the map itself lives in the metadata.

The `## Components` section references the sheet with anchors, e.g.
`@components/controls.html#button-primary`; the sheet is generated at build
time and proves the markup the prose describes.

## Lossless prose tables

YAML cannot carry everything the manual needs losslessly, so three prose tables
are part of the state and are parsed by `design_md.py`:

| Table | Location | Columns |
|---|---|---|
| Colors | `## Colors` | `Papel \| Token \| Hex \| Nota` |
| Typography | `## Typography` | `Papel \| Peso \| Tracking \| Caixa \| Fallback` |
| Voice | `## Voice & Content Strategy` | `Campo \| Valor` with `Resumo`, `Princípios`, `Evitar`, `Pessoa`, `Emoji` |

The colors table keeps the human name and note for each role (and `support-2`,
`support-3`… for the family); the type table keeps weight, tracking, case and
fallback per role; the voice table keeps the block that has no YAML home. Keep
them aligned with the front matter — a name in prose and a hex in YAML are the
same color.

## The compiled block

`python3 scripts/build_theme.py --brand brand/DESIGN.md` reads the document,
derives the semantic tokens and calls `design_md.apply_compiled`, which replaces
**only** the front matter and leaves every prose line and the metadata table
verbatim. The compiled block adds:

- `colors`: the approved roles plus the derived semantic tokens of the
  **default mode** (`fg`, `fg-muted`, `line`, `line-input`, `band`,
  `primary-hover`, feedback, charts…). The other enabled mode is a single map of
  strings under `colors.dark` (light-default brand) or `colors.light`
  (dark-first brand) — the same shape as `theme.css`.
- `typography`: the two families with weight and letter-spacing.
- `rounded`: the six-step scale the CSS uses (`xs`, `sm`, `md`, `lg`, `xl`,
  `full`) in px, so component references resolve to real values.
- `spacing`: `base` plus the fixed control/icon/tile/stack scale
  (`control-sm`…`control-lg`, `icon-16`…`icon-32`, `tile-32`…`tile-48`,
  `stack-tight`…`stack-section`). There is no `layout` mirror: container,
  rhythm and chrome height differ per format and live in `theme.css`.
- `components`: each primitive bound to its tokens with the linter's vocabulary
  (`height`, `rounded`, `backgroundColor`, `textColor`).

```yaml
colors:
  canvas: "#F4E9D8"
  surface: "#FFFBF4"
  ink: "#241A14"
  primary: "#A6402F"
  on-primary: "#FFFFFF"
  dark:
    fg: "#F2EDE4"
rounded:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
spacing:
  base: 8
  control-sm: 32px
  control-md: 40px
  control-lg: 48px
  icon-16: 16px
  icon-20: 20px
  icon-24: 24px
  icon-32: 32px
  tile-32: 32px
  tile-36: 36px
  tile-40: 40px
  tile-48: 48px
  stack-tight: 0px
  stack-compact: 8px
  stack-block: 16px
  stack-section: 24px
components:
  button:
    height: 40px
    rounded: "{rounded.sm}"
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
  chip:
    height: 32px
    rounded: "{rounded.full}"
```

Do not edit the compiled block: the next build overwrites it. A token change
goes through the route or the authored front matter; a recipe, chrome or
container change goes through the metadata table and a recomposition with
`--force`. The compiled block intentionally does **not** record the resolved
recipe — writing it back would re-pin one recipe for every format.

`build_theme.py` also writes `theme.css`, `tailwind-theme.css`,
`components/controls.html` and `README.md` next to the document (or into
`--out`), and refuses
to overwrite an existing file without `--force`.

## Parser and API

`scripts/design_md.py` is the single reader/writer for the state:

| Call | Contract |
|---|---|
| `load_design(path)` | -> `DesignDoc(path, meta, sections, brand, tokens)`. Raises `DesignError` for an unreadable file, absent front matter, unusable YAML or missing metadata table. |
| `load_brand(path)` | -> `doc.brand`, the v2-shaped normalized dict the theme and the generator consume. |
| `new_design(brand)` | -> `str`; renders a fresh document from `assets/design-md-template.md` from a v2-shaped dict. |
| `apply_compiled(doc, compiled)` | -> `str`; swaps the front matter and preserves the prose. |
| `write_design(path, text, force=False)` | Writes the document; refuses to overwrite without `force`. |
| `resolve_design_path(flag=None, cwd=None)` | `--brand` > `./brand/DESIGN.md` > `None`. |
| `legacy_brand_path(cwd=None)` | Detects `./brand.json` / `./brand/brand.json` for the migration stop. |

PyYAML is the primary parser. Without it, the module asks the pinned Node CLI
for `export --format dtcg`; if both are unavailable it raises one actionable
line (`python3 -m pip install pyyaml`). The build never generates HTML with
empty tokens.

## Lint and diff

```bash
npx -y @google/design.md@0.4.0 lint brand/DESIGN.md
npx -y @google/design.md@0.4.0 diff brand/DESIGN.md anterior/DESIGN.md
npx -y @google/design.md@0.4.0 export --format dtcg brand/DESIGN.md
```

- **Zero errors** is the gate. The linter validates token references, component
  contrast pairs, section order and orphaned tokens.
- Warnings in the palette and components must be fixed. Warnings about derived
  tokens (charts, feedback, dark variants that no component references) are
  accepted with one line of justification in the delivery note. Do not add a
  synthetic component just to silence `orphaned-tokens`: `## Components` is read
  by agents, not a swatch dump.
- `diff` is the post-delivery check for a brand adjustment: it shows the token
  change without a full regeneration.
- `export --format dtcg` is a bridge to other tools and the no-PyYAML fallback,
  not the build parser.

## Migration

A legacy `brand.json` (schema v2) is converted once, in one direction:

```bash
python3 scripts/migrate_brand_json.py --brand brand.json --out brand [--content real|demo]
```

The script reads the JSON, seeds the per-format `Receitas` map from the
discovery direction, renders `brand/DESIGN.md` and keeps the JSON untouched; ask
the user to delete it after validating. `--content` defaults to **`real`**: an
existing v0.3 brand never becomes fiction by surprise, so supplied facts stay
and missing facts remain `[placeholder]` with no `## Demo` section. Pass
`--content demo` only when the user explicitly wants the labeled fictional
case. There is no reverse export and no dual parser. If `brand/DESIGN.md`
already exists the script stops unless `--force`. Existing pages and apps are
not rewritten by the migration: it converts the brand, not the site.

## Checklist

- [ ] The document is at `brand/DESIGN.md` (or the explicit `--brand` path).
- [ ] Front matter parses and holds the six roles, the two type families, the
      radius profile and the unit; no derived token is hand-written.
- [ ] `colors.dark` (or `colors.light` for a dark-first brand) carries only the
      overrides of the non-default mode.
- [ ] The `| Campo | Valor |` table is complete, including `Idioma`, `Conteúdo`,
      `Receitas` and `Aceite`.
- [ ] In demo mode the `## Demo` table has all fifteen fields and is all fiction
      (`example.com`, reserved CNPJ); in real mode the section is absent.
- [ ] Canonical sections are in order; Iconography, Imagery, Logo and Recipes
      have real prose.
- [ ] The colors, typography and voice tables match the tokens.
- [ ] `build_theme.py` ran and the compiled block is current.
- [ ] `npx -y @google/design.md@0.4.0 lint brand/DESIGN.md` reports zero errors;
      tolerated warnings are justified in the note.

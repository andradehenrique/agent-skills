# Grid — the first element of the layout

The grid comes before color, before imagery and before decoration. It is the
structure that makes a page look like this brand on any screen.
Derive the grid from the logo geometry and the reading measure, then compose:
sections, cards and images snap to it instead of floating in ad-hoc padding.

Grid first, never decoration. If a layout only works because of an arbitrary
gap, the grid is missing.

## Columns

- The brand records its desktop column count in `design.composition.grid`
  (`12` by default, `16` for dense or data-heavy brands). The generator reads
  the same value into the manual's grid section.
- Use **4 columns on mobile, 8 on tablet (12 for a 16-column brand) and the
  brand's count on desktop**. The tablet count never exceeds the desktop count.
- A block spans whole columns. Never place content at a half-column offset and
  never let a card straddle a gutter.
- Text columns are not grid columns: the reading measure (`--b-measure`, default
  `65ch`, 65–72ch at most) can span fewer columns than the section.
- The container is not the grid. `--b-container` bounds the content; the columns
  subdivide it.

## Gutters and margins

- The gutter is fixed: `--b-gutter: 24px`. It does **not** grow with the
  viewport; a wider screen adds columns, not breathing room between them.
- Side margins equal the gutter at every breakpoint. The container centers the
  content: `max-width: var(--b-container); margin-inline: auto; padding-inline:
  var(--b-gutter)`.
- Narrow screens keep at least 16px of margin so text never touches the edge.
- Vertical spacing is separate from the grid: use `--b-space-*` and
  `--b-section-y`, never a magic number.

## Baseline

- The baseline is the spacing unit `S` (`--b-unit`, 4 or 8px). Every vertical
  distance is a multiple of it: line height, card padding, section rhythm.
- Type sizes come from the generated scale; their line-heights are already
  baseline-aligned. Do not nudge a single paragraph with `margin-top`.
- Pair spacing belongs to the stack on the parent (`.be-stack-compact`,
  `gap-3`), never to the child.
- When two elements share a row, align icons `center()` and text/number
  `baseline()`; optical padding of 1–4px is a grid error, not a fix.

## Breakpoints

| Width | Stage | Grid | Notes |
|---|---|---|---|
| 375px | validation floor | 4 columns | no horizontal scroll; the base layout |
| 640px | `sm` | 4–8 columns | one card per row still reads well |
| 768px | `md` | 8 columns | two-column cards, sidebar still hidden |
| 1024px | `lg` | brand columns | app sidebar appears |
| 1280px | `xl` | brand columns | deck stage is 1280×720 |
| 1536px | `2xl` | brand columns | content stays centered, columns do not stretch |

Mobile-first: write the 375px layout first and add columns as the width grows.
A layout that is designed at 1440px and squeezed down is not responsive.

## Bleed

- Bleed is a decision **per section**, not a global width. A hero may span the
  viewport while its content aligns to the container; a proof band may bleed
  while the reading column stays at 896px.
- Use `.be-container--full` for the band and wrap the inner content in
  `.be-container` so the alignment survives.
- Full-bleed images keep the caption on the grid. Text over a bleeding image
  gets a solid band when contrast is not guaranteed.
- Never combine two bleeds back to back: the eye loses the column.

## Deriving the grid from the logo

When the brand asks for it, the grid is not a default — it is a consequence of
the logo geometry:

1. Start from the symbol's own construction grid: the square, circle or arc
   module the mark was drawn on. Its ratio often suggests the column module
   (for example a 4×4 mark on a 12-column page).
2. Take the mark's stroke or corner radius as the smallest spacing step and
   confirm it is a multiple of the unit (4 or 8). Round the logo module to the
   unit; never bend the spacing scale to the drawing.
3. Set the gutter to the logo's clear-space unit (S, `--b-space-1`) or to the
   fixed 24px when S is smaller. The clear space and the gutter should feel like
   the same system.
4. Choose the container from the measure: 12 columns for reading pages, 16 for
   catalogs, 896px for `document`, 720px for `editorial`.
5. Record the result in `DESIGN.md` (`Grid`, `Medida`, `Unidade`) so the manual,
   the theme and the recipes consume the same numbers.

If the logo geometry cannot produce a clean multiple, say so and fall back to
the default 12-column grid. A grid that fights the logo is worse than a
neutral one.

## The grid inside a recipe

The recipe sets the container and the rhythm; the grid fills it.

| Recipe | Container | Grid behavior |
|---|---|---|
| `launch` | contained 1120px | 12 columns; the hero can bleed with content aligned |
| `showcase` | full 1280px | wide visual blocks alternate with contained prose |
| `catalog` | catalog 1360px | repeated card slots; filters may stick |
| `app` | shell 1280px | fixed sidebar column plus fluid content |
| `document` | reading 896px | one reading column; wide tables use 1056px |
| `editorial` | reading 720px | single column; images may breathe outside |
| `poster` | fixed frame | the frame's own modular grid, one alignment |

## Checklist

- [ ] Desktop column count comes from `design.composition.grid`.
- [ ] Mobile has 4 columns; tablet 8 or 12 by brand density.
- [ ] Gutter is 24px (`--b-gutter`) at every breakpoint.
- [ ] Side margins equal the gutter and never drop below 16px.
- [ ] Vertical spacing is a multiple of the unit; the baseline is intact.
- [ ] 375px has no horizontal scroll; breakpoints were checked in between.
- [ ] Bleed is per section and the caption stays on the grid.
- [ ] A logo-derived grid was rounded to the unit, not the reverse.

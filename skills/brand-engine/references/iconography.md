# Iconography — support, never the protagonist

Icons help someone scan, recognize and act. They do not carry the brand on
their own and they never replace a label that the copy could state. The family
comes from `design.icons.family` (`fluent` by default; `lucide`, `phosphor` and
`tabler` are supported) and the semantic name from `assets/icons.json`, so the
same idea maps to the same glyph across every format.

## One family, one stroke

- One family per delivery. Do not mix Fluent with Lucide because one glyph
  happens to be missing; use the semantic fallback or a plain text label.
- One stroke weight per family. Filled and outlined styles are different
  families for this purpose — pick one and keep it inside a page.
- The generator translates the skeleton's Fluent names through
  `assets/icons.json`; an unknown name is left untouched instead of guessed.
- Raw Iconify names (`phosphor:house`) are allowed only when the meaning is not
  in the map, and they still follow the stroke, size and color rules.
- The glyph inherits `currentColor`. Color comes from a semantic token class
  (`text-fg-muted`, `text-success`), never from a hard-coded fill.

## Modular grid

- Each family is drawn on its own modular grid (usually 24×24, with 16 and 20
  designed on the same skeleton). Choose the family that keeps the same
  proportions at 16, 20, 24 and 32px.
- The icon grid aligns to the component grid: a glyph inside a control is
  centered, a glyph beside text sits on the text's optical center, and a glyph
  in a tile is centered in the tile — no per-icon nudging.
- A custom icon is redrawn on the same modular grid as the family, with the
  family's cap height and stroke. A one-off drawing that ignores the grid is
  not part of the system.
- Corners, terminals and optical corrections belong to the family; the brand
  changes the family, not the individual glyphs.

## Sizes and tiles

| Token | Size | Use |
|---|---|---|
| `--b-icon-16` | 16px | inline with small text, dense tables, chips |
| `--b-icon-20` | 20px | default: buttons, nav, form labels |
| `--b-icon-24` | 24px | section markers, emphasis in a card |
| `--b-icon-32` | 32px | empty state, feature card, standalone |

- Size comes from `be-icon--16/20/24/32` (or the `.icon-*` utilities on a bare
  glyph), never from a raw `text-*` guess. 16px is the minimum; below that the
  mark stops being an icon.
- Tiles (`be-tile--32/36/40/48`) center the glyph and set its size. A tile holds
  one icon; two icons in a tile are a composition error.
- The brand's base size (`design.icons.size`) is the default for the manual and
  the starter examples; the scale still owns the other steps.
- Icon-only buttons keep a 44×44px target even when the glyph is 20px.

## Icons are support

- An icon accompanies a label, a state or a familiar action. It never carries
  the only copy of the meaning.
- Decorative icons are `aria-hidden="true"` and add no name to the screen
  reader. Meaningful icons get `role="img"` plus a short `aria-label`, or a
  visible label that already names them.
- An icon-only control needs an accessible name and a tooltip/title only as a
  supplement, never as its only label.
- The icon supports hierarchy: one icon per idea, one style per page, no emoji
  as a substitute for a glyph.
- Offline, CDN icons do not render. The text label next to the icon must keep
  the sentence readable on its own.

## The app exception

Product and app surfaces (`app`, and the compact controls of a dashboard) are
the one place where an icon may be the primary affordance of a control: a
close, a menu, a filter, a back arrow. The exception still requires:

- a target of at least 44×44px;
- an `aria-label` (or visible label) naming the action;
- visible focus, and no icon-only control for a destructive action without
  confirmation;
- the same family, stroke and token sizing as the rest of the delivery.

Everything else — marketing pages, reports, decks, social — keeps icons in
support. If removing the icon does not change the meaning, it was decoration;
keep it only if it earns the space.

## Checklist

- [ ] One family and one stroke weight across the delivery.
- [ ] Family read from `design.icons.family`; names from `assets/icons.json`.
- [ ] Sizes from `be-icon--16/20/24/32`; nothing below 16px.
- [ ] Tiles hold one icon and center it.
- [ ] Decorative icons `aria-hidden`; meaningful icons labelled.
- [ ] No meaning depends on the icon alone; labels survive offline.
- [ ] App controls meet the 44px target and the exception is documented.

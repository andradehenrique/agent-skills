# {{BRAND_NAME}} — brand system

This folder is the portable brand package. `DESIGN.md` is the source of truth;
the CSS, logo, manual and brand-kit are projections of it. Do not hand-edit the
generated tokens in `theme.css` or `tailwind-theme.css`; change `DESIGN.md` and
rebuild.

## Files

| File | Use |
|---|---|
| `DESIGN.md` | Canonical state: tokens, voice, composition and the brand rules. |
| `theme.css` | `--b-*` CSS variables. Import this in any HTML or app. |
| `tailwind-theme.css` | Tailwind v4 semantic map (`bg-surface`, `text-fg-muted`, `border-line`). |
| `logo.svg` | Approved logo; the generator inlines it. `logo-mark.svg` is an optional symbol-only crop. |
| `assets/images.json` | Optional remote demo photography (`image-1`, `image-2`) for the manual/kit specimen. |
| `components/controls.html` | Canonical component markup and the stable `<!-- COMPONENT: ... -->` ids. |
| `manual.html` | Approval artifact and the rules. |
| `brand-kit.html` | Living proof: components, states, light/dark and mini applications. |

## Generate a new piece

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md \
  --format onepage --title "…" --out new-page.html
```

Formats: `manual`, `brand-kit`, `onepage`, `report`, `deck`, `social`, `app`,
`blank`. Use `blank` as the starting point for a slide, poster, invitation or
any page outside the named formats. For a multi-page application, generate each
page with `new_page.py` and compose the shell in each single-file page.

Open the result directly in a browser (`file://` is fine). CDN assets need
internet; a local server is never required for delivery or validation.

## Port to React or Vue

Read, in order:

1. `DESIGN.md` — tokens, type, shape, composition and voice.
2. `theme.css` — import it as the global stylesheet.
3. `tailwind-theme.css` — import it into the real Tailwind v4 build.
4. `components/controls.html` — canonical markup for each primitive.

Map the semantic classes, not the HTML: `be-btn be-btn--primary` becomes a
`Button` with `variant="primary"`; `be-input` becomes an `Input`;
`be-icon--20` becomes the icon size prop. Keep the same tokens, variants, states
and accessible names. Reuse the page composition and section order as the
contract; do not copy placeholder copy. No registry or build step is required.

## Rules

- Semantic tokens only: no bare hex, palette utilities or ad-hoc gradients.
- One `h1` per page, landmarks, visible focus, WCAG 2.2 AA in light and dark.
- Demo material comes from `## Demo`, carries the visible demo label and contains
  no `[placeholder]`; real material keeps supplied facts and lists every gap.
- The logo is inlined from `logo.svg`; do not replace it with a raster image or
  a generic icon.

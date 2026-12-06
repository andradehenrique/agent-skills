# {{BRAND_NAME}} — brand system

This folder is the portable brand package. `DESIGN.md` is the source of truth;
the CSS, logo, manual and brand-kit are projections of it. Do not hand-edit the
generated tokens in `theme.css` or `tailwind-theme.css`; change `DESIGN.md` and
rebuild.

`BRIEF.md`, beside this folder, is the experience plan: `formats` (2–3
independent pieces), `surface` (one product screen) or `application` (a
navigable product). It maps every page to its role, format, file, title, nav,
blocks and interactions. In an application the pages live under `app/`, each
one single-file and connected by internal `.html` links.

## Files

| File | Use |
|---|---|
| `../BRIEF.md` | Experience plan: type, page map, blocks and flows. |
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
any page outside the named formats.

For a multi-page or multi-view application, write `BRIEF.md` beside `brand/`
and generate each page from its plan; every page under `app/` stays single-file
and the shared shell builds the topbar and sidebar navigation:

```bash
python3 <skill>/scripts/new_page.py --brand brand/DESIGN.md \
  --brief BRIEF.md --page app/index.html --out .
```

Open the result in a browser. The output is self-contained: runtime assets are
inline or remote, and validation may use a local server
(`python3 -m http.server`) for links, dialogs and flows; `file://` is a
portability check, not the only validation. CDN assets need internet.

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

# Imagery — modes, treatment and what not to do

Imagery is a brand decision, not a sourcing accident. The brand records its mode
and treatment in `DESIGN.md` (`design.imagery`: `mode` + `treatment`) and every
format applies the same decision. The manual's Imagem section renders that
choice; this file explains it.

## The four modes

| Mode | What it means | When it fits |
|---|---|---|
| `photo` | Real photography of people, product or place. | Food, retail, services, culture — anything whose proof is the object or the person. |
| `illustration` | Drawn or rendered figures with a consistent hand. | Explaining an abstract method, a friendly product, a story. |
| `abstract` | Geometric, material or typographic texture; no figures. | Technical, editorial or minimal brands without photo rights. |
| `none` | No photography and no illustration: CSS texture and components. | Type-led or utility brands; the page must stand without images. |

`mode: none` is a legitimate, complete choice. Do not force a placeholder photo
into a brand that decided against imagery; use the generated "sem imagem de
banco" note and build texture from the surface, the band and the type.

## Treatment

Treatment is the constant that makes separate photos look like one brand. State
it once and keep it:

- Light: natural or one directional source; no mixed warm/cool setups.
- Contrast: consistent range; enough separation for text overlays.
- Grade: one restrained grade; never a filter that changes skin tone.
- Crop: the same crop logic across the delivery; the subject keeps distance from
  the edge.
- Frame: none, a 1px line, or a single radius — not all three.

`design.imagery.treatment` is free prose in `DESIGN.md` ("luz quente, madeira e
massa em close, grão leve"). The manual renders it verbatim; new assets follow
it.

## Subjects

- Prefer the real: the actual product, the actual place, the actual team. A
  precise real image beats a beautiful generic one.
- Show the moment of use, not the catalog pose: the pizza leaving the oven, the
  tool in the hand, the room with people in it.
- People are subjects, not props: varied ages, bodies and contexts, with
  permission and without a stock-photo smile.
- Detail earns trust: texture, material, process, the thing only this brand has.
- One subject per image. If the frame needs a caption to explain what is shown,
  the image is doing too much.

## The avoid list

- **No random stock photography.** No unDraw or generic stock search. A licensed
  photo may enter only through `assets/images.json`, with a clear demo caption
  and credit; a random photo still undermines the brand more than an honest
  placeholder.
- No image without a usage right and a credit when the license asks for one.
- No heavy filter, no color-inverted skin, no collage, no watermark.
- No decoration: if the image does not show product, place, person or evidence,
  cut it.
- No mixed lighting or mixed crop logic across one delivery.
- No text baked into a photo; text lives in HTML, selectable and translatable.
- No logo inside a photo unless it is the physical product's own mark.
- No image that needs a paragraph of explanation before it makes sense.

## Ratios and crops

| Ratio | Typical use |
|---|---|
| 1:1 | social feed, avatar, product tile |
| 4:5 | portrait social, card with a person |
| 3:2 | editorial lead, product in context |
| 16:9 | hero, video poster, wide band |
| 21:9 | full-bleed band, deck background |

- Declare `width` and `height` on every `<img>` so the layout does not jump.
- The same source may be cropped per ratio, but the subject stays in the safe
  area and the grade stays identical.
- Square crops for cards; never letterbox a photo to fake a ratio.
- Deck and social safe zones are part of the crop: keep the subject out of the
  UI overlay area.

## Demo vs. real images

Content mode decides what an image is before it decides where it comes from.
Demo images are fiction tied to the niche, never a real client's asset.

- **Demo (default):** `abstract` and `illustration` render a small **inline SVG**
  in the brand's tokens (canvas, primary, accent, ink) with `role="img"`, a
  `<title>`, an `aria-label` and the localized caption (“Ilustração de
  demonstração”, “Demo illustration”, “Ilustración de demostración”).
  `photo` renders a themed `placehold.co` with the demo subject from `## Demo`
  (Imagem 1/2), the usual light/dark swap and the localized caption (“Imagem de
  demonstração”, “Demo image”, “Imagen de demostración”). Alt text carries the
  same demo suffix from `demo.demo_labels(brand)`. No base64 and no local photo
  file. A licensed stock image may be supplied through the optional manifest
  below; it stays labeled demonstration.

### Supplied photo manifest

A brand that needs real photography in the manual/kit can add
`brand/assets/images.json`:

```json
{
  "image-1": {
    "src": "https://images.example.com/session-01.jpg",
    "alt": "Mãos segurando os pés de um recém-nascido, luz de janela.",
    "caption": "Sessão newborn em casa.",
    "credit": "Foto de banco (Pexels), demonstração.",
    "width": 1600,
    "height": 1067
  },
  "image-2": { "src": "https://images.example.com/family-01.jpg" }
}
```

`src` must be a remote URL or `data:image/…`; a local path is rejected so the
single-file contract holds. `new_page.py` uses `image-1`/`image-2` in the
manual/kit imagery specimen (and the social mockup uses image 2). `alt` is
required; `caption` and `credit` are shown with the figure. The image remains
demo material: never present a stock family as the client's real session.
- **Real:** use the asset the user supplied; while it is missing, keep the
  `placehold.co` placeholder with the intended subject and no demo caption. The
  alt describes the intention and the gap is listed in the delivery note.
- **`mode: none`:** both modes show the same “Sem imagem de banco” texture note;
  no image is forced into the page.

## Placeholders and alt

In real mode, while the real asset is missing, use `placehold.co` with the
brand's colors:

```
https://placehold.co/{w}x{h}/{bg}/{fg}?text=...
```

- Hex without `#` (`F4E9D8/A6402F`); the generator already builds the URL from
  `canvas` and `primary` and adds a `data-placehold-dark` variant when the brand
  has both modes.
- State the intended subject in `text`, not "imagem": `forno-a-lenha`, not
  `placeholder`.
- List every remaining placeholder in the delivery note (**Nota**).
- `alt` describes the intention of the image ("pizza saindo do forno a lenha"),
  not the file name or "imagem". Decorative images get `alt=""`.
- Offline, `placehold.co` does not load: the `alt` and the caption must still
  make the page readable.

## Checklist

- [ ] Mode is one of `photo` / `illustration` / `abstract` / `none` and matches
      `design.imagery.mode`.
- [ ] Treatment is stated and followed by every asset.
- [ ] In real mode subjects are real, permissioned and specific to this brand;
      demo subjects come from `## Demo` and stay labeled.
- [ ] The avoid list was respected: no random stock, no heavy filter, no
      decoration; licensed stock only via `assets/images.json`, labeled demo.
- [ ] Ratios are explicit; `width`/`height` are set; crops keep the subject.
- [ ] Placeholders use `placehold.co`, the brand colors and an intention text.
- [ ] Demo images are inline SVG (`abstract`/`illustration`), themed
      `placehold.co` (`photo`) or a licensed stock URL from
      `assets/images.json`, always captioned and credited as demonstration.
- [ ] `images.json` uses remote URLs/data URIs only, never local asset paths.
- [ ] `alt` describes the intention; every real-mode placeholder is in the Nota.

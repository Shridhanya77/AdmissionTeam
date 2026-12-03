# AdmissionTeam design system

Royal Heritage is the visual identity for AdmissionTeam.com. The homepage reference in `documentation/design-references/homepage-reference.png` sets composition. These colours replace that reference's blue and orange.

## Colour

| Token | Hex | Use |
| --- | --- | --- |
| Forest green | `#174C3C` | Buttons, navigation, headings, links |
| Antique gold | `#C2A15A` | Logo accent, rules, badges, active indicator |
| Warm ivory | `#FBF8F0` | Page background and search surface |
| Terracotta | `#A65B45` | Occasional error or supporting accent |
| Soft sage | `#E5EDE5` | Alternate panels |
| Charcoal | `#26332D` | Body text |
| White | `#FFFFFF` | Cards |

Tokens live in `frontend/app/globals.css` as `--forest`, `--gold`, `--ivory`, `--terracotta`, `--sage`, and `--charcoal`. Existing `--primary` and `--brand` now point at forest green.

## Type

- Playfair Display for headings (`--font-display`)
- Manrope for navigation, body, forms, and cards (`--font-sans`)

## Logo

Concept 2: a letter A, graduation cap, open book, and gold admission path.

| File | Use |
| --- | --- |
| `frontend/public/branding/admissionteam-logo.svg` | Horizontal logo on light backgrounds |
| `frontend/public/branding/admissionteam-logo-light.svg` | Same light-background lockup |
| `frontend/public/branding/admissionteam-logo-dark.svg` | Forest-green surfaces |
| `frontend/public/branding/admissionteam-logo-compact.svg` | Emblem plus wordmark |
| `frontend/public/branding/admissionteam-icon.svg` | Icon on ivory |
| `frontend/public/branding/admissionteam-icon-dark.svg` | Icon on forest green |
| `frontend/public/branding/favicon.svg` and `frontend/app/icon.svg` | Browser icon |

The header uses the icon with an HTML wordmark so Playfair Display and Manrope stay sharp. Tagline: Discover • Compare • Get Admitted.

## Homepage composition

Header, full-width campus hero, search tabs and field over the hero, three category cards, trust row, featured or published institutions, states, cities, counselling, and a forest-green footer.

Campus photographs on the homepage are category illustrations. They are not photographs of listed institutions. Institution cards use each record's own image, or a monogram when none is published.

## Responsive

- Below 980px the header keeps the compact wordmark and opens a drawer.
- Search, categories, trust items, and place grids stack to one column.
- Featured institutions scroll horizontally.
- `prefers-reduced-motion` disables homepage motion.

# Alliance Altyn — Website UI Kit

A click-through recreation of the Alliance Altyn corporate marketing site. Single-file `index.html` with embedded styles + components; all tokens pulled from `../../colors_and_type.css`.

## Covered patterns
- **Blur-pill header** over hero imagery (sticky, fake lang toggle RU/KZ, active nav state).
- **Full-bleed hero** with overlaid Russian display type + two KPI stats.
- **Dark KPI grid** (production block) — 4 tiles with Lato numerals in yellow.
- **Bento project cards** (mix of tan/dark/yellow, hover lift + rotating arrow).
- **Fund band** on cream background — mixed CTAs and stat cards.
- **Job list** with status badges (`Прием заявок`, `Рассмотрение`) — click to expand.
- **Dark rounded footer** with column nav.

## Interactive
- Nav links swap active state.
- RU/KZ language toggle.
- Job rows expand on click.
- CTA in header scrolls to careers.

## Caveats
- No second/third page (About, Fund detail) — this is the home view only.
- Icons drawn as inline SVG monoline at 24px, matching the Figma stroke style. Swap for Lucide if broader coverage needed.
- Brand photography limited to the single `hero-bg.jpg` + two textures in `/assets`.

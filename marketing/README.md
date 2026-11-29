# Marketing files

- Website: `../website/` (published by Netlify, see `../netlify.toml`). Plain HTML pages that
  share `styles.css`. Header and footer are repeated in each page: edit all of them.
- Logos: `../website/images/mark.svg` (icon), `logo-horizontal.png` (icon + name, transparent),
  `badge.svg` / `badge.png` (round badge, used on the PDF).
- One-page PDF: `onepager.html` -> `../website/ace-home-outdoors-overview.pdf`. To rebuild it:
  open `onepager.html` in Chromium (Playwright) and print to PDF, Letter, no margins,
  background graphics on.
- Colors: forest #1F4D3A, pine #2F6B4A, leaf #3F7D58, sage #9CBF8A, cream #F7F4EC, sun #D4A72C.
  Fonts: Montserrat (headings/logo), Inter (text), Playfair Display italic (accents).

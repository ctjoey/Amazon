# Marketing files

- Website: `../website/` (published by Netlify, see `../netlify.toml`). Plain HTML pages that
  share `styles.css`. Header and footer are repeated in each page: edit all of them.
- Logo: the owner's own logo (chosen 2026-11-29; original 1024px JPEG on white). Cleaned copies in
  `../website/images/`: `logo.png` (full stacked logo, transparent background), `logo-horizontal.png`
  (house icon left, ACE text right), `icon.png` (house icon only), `favicon-48.png`,
  `apple-touch-icon.png`, `og-image.png` (link preview). The site header uses `icon.png` plus
  "ACE / HOME AND OUTDOORS" as text so it stays readable when small.
- One-page PDF: `onepager.html` -> `../website/ace-home-outdoors-overview.pdf`. To rebuild it:
  open `onepager.html` in Chromium (Playwright) and print to PDF, Letter, no margins,
  background graphics on.
- Colors (from the logo): forest green #1E422A, pine #2C5A39, leaf #3D6B45, earth brown #8B5A2B,
  black #1A1B1D, sage #9CBF8A, cream #F7F4EC.
  Fonts: Montserrat (headings/logo), Inter (text), Playfair Display italic (accents).

# Cupertino Design System

An Apple-**inspired** design system built from a single provided brand spec: `uploads/DESIGN.md`. This is not Apple's design system — no Apple assets, logos, or product imagery are included. It captures the *language*: cinematic black/gray section rhythm, one blue accent, tight optical typography, glass navigation, and product-as-sculpture layout.

**Sources provided:** `uploads/DESIGN.md` only. No codebase, Figma, fonts, or image assets were given.

## Content fundamentals

- **Tone:** confident, declarative, reverent toward the product. Short sentences. No exclamation points needed — the restraint IS the excitement.
- **Headlines:** product name or a 2–5 word claim. "Pro power. Personal scale." Sentence case with terminal periods on fragments.
- **Body copy:** second person sparingly; the product is the subject, not the reader. Left-aligned always; only headlines center.
- **CTAs:** verb-first, one or two words: "Learn more", "Buy", "Shop". Always the pair pattern — an outline pill + a filled CTA.
- **No emoji.** No slang. Fine print in 10–12px legal style.

## Visual foundations

- **Color:** binary rhythm — pure black `#000000` sections alternate with light gray `#f5f5f7`. Text is `#1d1d1f` / `rgba(0,0,0,.8)` on light, white on dark. The ONLY chromatic color is blue: `#0071e3` (CTA/focus), `#0066cc` (links on light), `#2997ff` (links on dark). No other accents, ever.
- **Type:** SF Pro Display ≥20px, SF Pro Text <20px (see Font note). Negative letter-spacing at every size (-0.28px hero → -0.08px nano). Headlines compress (lh 1.07–1.14); body opens (1.47). Weights live at 400/600; 300 for large decorative, 700 rare.
- **Backgrounds:** solid colors only. No gradients, textures, or patterns. Full-width color blocks create the "scene change" rhythm.
- **Imagery:** products on solid-color fields, high-res, centered. Lifestyle images in ≥12px rounded containers. Silhouette never crops.
- **Shadows:** one soft diffused shadow `rgba(0,0,0,.22) 3px 5px 30px` or nothing. Elevation mostly via background contrast.
- **Borders:** almost never on cards. Exceptions: pill link outline (1px), filter button (3px solid rgba(0,0,0,.04)).
- **Radii:** 5 / 8 / 11 / 12px; 980px for pills; 50% for circular media controls. Never >12px on rectangles.
- **Glass:** sticky nav is `rgba(0,0,0,.8)` + `backdrop-filter: saturate(180%) blur(20px)` — non-negotiable.
- **Motion:** restrained. Media controls press with `scale(0.9)`. Hover = underline on links, slight brighten on blue CTAs. No bounces.
- **Focus:** `2px solid #0071e3` outline on all interactive elements.
- **Layout:** ~980px max content width, full-bleed section backgrounds, near-viewport-height hero scenes, generous space between sections, tight text within.

## Iconography

- No icon assets were provided. **No logo exists** — wherever a mark would go, the brand name is set in plain type (Display, 600). Do not draw or approximate one.
- Chevrons in "Learn more ›" links use the unicode `›` character.
- For UI glyphs (search, bag, menu), use SF Symbols on Apple platforms; in web mocks here, thin-stroke placeholders are avoided — kits use text labels or unicode where possible. If a real icon set is needed, the closest CDN match in spirit is **SF-Symbols-like thin-stroke sets**; flag any substitution.
- No emoji anywhere.

## Font note (substitution flag)

SF Pro is not redistributable, so **no font files ship with this system**. Tokens use the system stack `-apple-system, BlinkMacSystemFont, …`, which renders genuine SF on Apple devices and falls back to Segoe UI / Roboto elsewhere. Nearest Google Fonts match if a webfont is required: **Inter** (with `letter-spacing` kept per tokens). If you have licensed SF Pro woff2 files, add them and `@font-face` rules under `tokens/` — please provide them.

## Index

- `styles.css` — global entry; imports all token files.
- `tokens/` — `colors.css`, `typography.css`, `spacing.css`, `radius.css`, `depth.css`.
- `guidelines/` — foundation specimen cards (Design System tab).
- `components/`
  - `buttons/` — `Button` (blue / dark), `PillLink` (outline pill "Learn more"), `MediaControl` (circular play/arrow).
  - `forms/` — `SearchInput` (filter/search field).
  - `surfaces/` — `Card` (light & dark surface card).
  - `navigation/` — `GlassNav` (translucent blurred sticky nav).
  - `marketing/` — `ProductHero` (full-bleed scene), `ProductTile` (grid tile).
- `ui_kits/marketing/` — full marketing-page recreation (`index.html`).
- `SKILL.md` — agent skill entry point.

## Intentional additions

None beyond the spec — component inventory maps 1:1 to the modules defined in `uploads/DESIGN.md` (buttons, pill link, media control, search/filter, card, navigation, product hero, product grid tile).

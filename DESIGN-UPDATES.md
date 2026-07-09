# Recall — Design System Updates & Extensions

> Feed this to the Cupertino design system as an update prompt. It captures every
> decision, pattern, and deliberate divergence made while building the **Recall**
> student exam-prep product on top of the base Cupertino language.

---

## 0. Product context (so the system knows what it's dressing)

**Recall** is a university exam-prep web app for medical/health students. Core objects:
- **Subjects** (e.g. Cardiovascular System) — the unit of purchase.
- **Topics** inside each subject.
- **Questions** (exam-matched, university- & major-specific).
- **Lectures** (protected video, organised by subject → topic).
- **Tests / Practice sessions** (built from subject → topics → question type).

The app is **registration-gated**: a student only sees full content for subjects they
own; everything else routes to a paywall. Voice is a study *tool to score A+*, not a
generic quiz bank.

---

## 1. What we KEPT from Cupertino (unchanged, still binding)

- Black `#000` ↔ light gray `#f5f5f7` section rhythm ("scene changes").
- Single blue accent: `#0071e3` (CTA/focus), `#0066cc` (links on light), `#2997ff` (links on dark). **No other chromatic color.**
- SF system font stack, negative letter-spacing at every size, headline compression / body openness.
- Verb-first CTAs, sentence case with terminal periods on fragments, no emoji.
- ~980–1200px max content width, generous section spacing, tight text within.
- Glass sticky nav concept (`rgba(0,0,0,.8)` + `saturate(180%) blur(20px)`).

---

## 2. NEW: Frosted-glass surface treatment (the biggest addition)

Cupertino's base says "solid backgrounds only, no textures." We deliberately extend
this for **premium moments** (marketing/home, headers, promo panels). Two variants:

**Dark glass** (over dark/textured backdrops):
```
background: rgba(255,255,255,.06);
backdrop-filter: blur(22px) saturate(160%);
border: 1px solid rgba(255,255,255,.14);
box-shadow: inset 0 1px 0 rgba(255,255,255,.14), 0 20px 50px rgba(0,0,0,.4);
```

**White glass** (over light/textured backdrops):
```
background: rgba(255,255,255,.5);
backdrop-filter: blur(20px) saturate(160%);
border: 1px solid rgba(255,255,255,.8);
box-shadow: inset 0 1px 0 rgba(255,255,255,.95), 0 18px 44px rgba(20,20,50,.10);
```

Rules:
- Glass only reads over **texture** — never flat color. Pair it with the smoke backdrop (§3) or an image.
- Always include the **top inset highlight** (`inset 0 1px 0 …`) — that's what sells the "pane of glass" edge.
- Keep the hairline border; it defines the panel against busy backdrops.

## 3. NEW: Smoke / atmosphere backdrop

Behind glass panels we layer an SVG fractal-noise "smoke" texture + soft blue glows,
masked to the center and vignetted top/bottom so headlines stay crisp:
- `feTurbulence type="fractalNoise"` (two layers, low baseFrequency ~0.01–0.024, 3–4 octaves), pushed to near-white via `feColorMatrix`, blurred.
- Opacity ~0.34, radial mask so it fades at edges.
- 1–2 blurred blue radial glows (`rgba(41,151,255,.14–.26)`).
- A top+bottom black vignette gradient overlay.

This is the "premium texture" pattern — reusable behind any glass section.

---

## 4. NEW: Radius scale bump on large surfaces

Base Cupertino caps rectangles at 12px. For big cards, glass panels, players and
mega-menus we go **14 / 16 / 18 / 20px** to feel softer and more modern. Small chips,
buttons and inputs stay on the base 5–12px scale. Pills remain 980px.

**Please update the radius token doc:** add `--radius-lg: 16px` and `--radius-xl: 20px`
for hero/glass surfaces, while keeping `≤12px` as the default for dense UI.

---

## 5. NEW: Global app header (`AppHeader`)

Replaces the marketing `GlassNav` on all in-app pages. Sticky, `z-index:200`.
- **Bar:** `rgba(0,0,0,.72)` + `saturate(180%) blur(20px)`, 52px tall, hairline bottom border. Logo mark (blue rounded square "R") + wordmark, a row of quick links, a "Menu" button, search glyph, **"Unlock a subject"** blue pill, and a circular account avatar.
- **Mega-menu:** frosted glass panel (§2 dark) dropping under the bar, grouped into **Study / Progress / Account** columns of icon+title+description links, plus a featured **"Unlock your course"** promo tile with the grid-line texture. Dismisses on Esc, backdrop click, or link.
- Thin-stroke inline SVG icons (no icon font), consistent with Cupertino's "thin-stroke, no logo" guidance.

**Add to system as a `navigation/AppHeader` component.**

---

## 6. NEW: Interaction & monetization patterns

- **Registered vs locked gating:** any subject the student doesn't own renders as a locked chip/card with a **Buy** affordance → `Payment`. Applied on Create Test, Lectures library, Browse, Search, Dashboard.
- **Paywall interstitial** (`Paywall` component) for gated content.
- **Per-course subscription** pricing model (monthly/weekly by course nature) — pricing cards should use the glass treatment.
- **PillCTA** — animated pill button that expands from a circle to a labelled pill; now **auto-opens when scrolled into view** (so it's never stuck collapsed on touch) while keeping hover behavior. Reusable primary marketing CTA.
- **Apple Pay** as a payment option (planned).

---

## 7. NEW: Multi-stage flows (structure, not just styling)

- **Lectures = library → subject → player.** Landing lists subject cards (registered only, locked ones gated) → entering a subject lists its videos grouped by topic → clicking a video opens the protected player.
- **Protected video player:** kept intentionally simple — video + drifting **watermark** (student ID), "Protected" badge, play/seek/prev/next/speed, **fullscreen** (expands the player element so watermark & badge stay overlaid), clickable chapter markers, quick "Ask tutor / Practice" links, and a one-line protection note. Protection story = dynamic watermark, expiring stream links, 2-device limit, stream-only (no downloads).
- **Create Test = builder:** full page, subject (single-select, registered) → topics (multi-select, per-topic counts) → question type (Unused / Incorrect / Flagged / All) → mode (Tutor/Exam) → count. Summary rail + Start.
- **Question Bank = runtime:** the full-screen test-taking UI (answer, flag, highlight, explanation, End test → Results).
- **Results:** animated score ring, per-topic breakdown, item map grid, next-step actions.

---

## 8. Layout conventions we standardized

- **Bento grids** on marketing/home: asymmetric mosaic on desktop; on mobile the large feature cards + banner stay full-width while the small feature cards collapse to **2×2** (`grid-auto-rows:auto` to kill equal-height gaps).
- Card content groups use **flex/grid with `gap`**, not inline flow.
- Progress shown via SVG stroke-dashoffset rings and thin bars in the blue accent.

---

## 9. Copy / positioning notes

- Emphasize questions are **university- & major-specific** and a **tool to score A+**, not just self-testing.
- "Try before buying": offer ~30 free questions behind sign-in.
- Keep Cupertino restraint — confident, declarative, no hype punctuation.

---

## 10. TL;DR for the system prompt

> Recall extends Cupertino with a **frosted-glass surface language** (dark & white
> variants, always over smoke/texture, always with a top inset highlight), a softer
> **14–20px radius scale** on large surfaces, a **sticky glass AppHeader with a grouped
> mega-menu**, and a **registration/paywall monetization layer**. It keeps Cupertino's
> black/gray rhythm, single-blue accent, SF type, and CTA discipline intact. New
> reusable components: `AppHeader`, `Paywall`, `PillCTA`, glass `Card` variants,
> protected `VideoPlayer`, and the smoke backdrop utility.

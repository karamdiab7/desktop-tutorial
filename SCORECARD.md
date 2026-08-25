# Phase 5 scorecard — student-facing pages

The `prompts/student-experience-plan.md` Phase 5 deliverable (5a), plus what 5b
could and could not be measured.

**Re-measured 2026-08-25 from the code**, not carried forward. The version this
replaces was dated 2026-07-24 and predated the whole of August — the Part C
layout, the runner Phase 2 work, block naming, mistake history and the cache
fix all landed after it, and a scorecard that describes a build nobody is
running is worse than no scorecard.

`Y` = present · `–` = absent · `n/a` = not applicable to that page

## Criteria
- **shell** — loads `shell.js`, so it gets preconnect, cross-document View
  Transitions, hover/touch prefetch, `prefers-reduced-motion`, the focus ring,
  the offline banner and `RecallCache`.
- **SWR** — uses `RecallCache` so a repeat visit renders last-known data
  instantly, then revalidates.
- **retry** — a failed load offers an explicit retry.
- **error≠empty** — a load failure is visibly different from "there is no
  content" (the failure mode that reads as lost data).
- **skeleton** — first paint is content-shaped, not blank.

## Results

| Page | shell | SWR | retry | error≠empty | skeleton |
|---|---|---|---|---|---|
| Dashboard | Y | Y | Y | Y | Y |
| Practice | Y | Y | Y | Y | Y |
| Question Bank | Y | – *(deliberate)* | Y | Y | – |
| Browse | Y | Y | Y | Y | Y |
| Payment | Y | – | Y | – | – |
| Performance | Y | Y | Y | Y | – |
| Saved | Y | Y | Y | Y | – |
| Create Test | Y | Y | Y | Y | – |
| **Search** | Y | **Y** *(new)* | Y | Y | – |
| **Results** | Y | **Y** *(new)* | – | – | – |
| **Account** | Y | **Y** *(new)* | – | Y | – |
| Paywall | Y | – *(deliberate)* | – | – | – |
| Auth | Y | – | – | – | n/a |
| Lectures | Y | – | n/a | n/a | n/a |
| Home | Y | – | n/a | n/a | n/a |
| Creator Studio | Y | – | – | – | – |
| Question Import | Y | n/a | – | – | n/a |

## What changed in this pass

**SWR 6 pages → 9.** Search, Account and Results were wired, each with a
different boundary, and the boundaries are the part worth remembering:

- **Search caches the frame, never the query.** The course list, the major and
  which courses are held are what results are drawn against. The query itself
  always goes to the server — a cached result set answers a question the student
  has not asked, and Search's worst defect on record was showing an answer it
  had not got.
- **Account caches the rows, never the countdown.** "Expires in 3 days" written
  to localStorage five days ago is a lie with a number in it, so rows become
  words against the current clock on both paths.
- **Results caches per attempt id.** A finished attempt is written once and
  never updated, so it cannot go stale by definition.

**Two pages are deliberately not cached**, and that is a result, not a gap:

- **Question Bank** — caching a question pool is caching progress.
- **Paywall** — it shows a price. A stale price is the one number on that page a
  student could act on, and the page already refuses to invent one.

**`RecallCache` now versions its keys.** A slice written by an older build is
not read, not migrated and not trusted; the page cold-loads instead. Without
this, adding a field to a cached slice reads as a *wrong number* rather than an
error on every existing student's next visit.

**Corrections to the previous scorecard.** Browse has a skeleton and was marked
`–`. Account's "error≠empty" was already `Y` and is unchanged. Practice's
skeleton survived the Part C layout rewrite (it renders through `skCls`, not a
class called `skeleton`, which is why a search for the obvious word misses it).

## 5b — measured, and honestly labelled

**No Lighthouse score is reported here, because no Lighthouse run happened.**
The previous version said the sandbox had no browser; this session had one, and
the numbers below are real measurements taken through it from
`tools/serve.py` on localhost. They are not a score and must not be quoted as
one.

| Page | requests | decoded | DOMContentLoaded | load |
|---|---|---|---|---|
| Question Bank | 37 | 886 KB | 1.06 s | 1.67 s |
| Practice | 29 | 395 KB | 0.93 s | 1.29 s |
| Browse | 31 | 327 KB | 0.92 s | 1.30 s |
| Home | 28 | 191 KB | 2.43 s | 2.81 s |

`decodedBodySize` is reported rather than transfer size because it does not move
with cache state; transfer figures taken in the same session varied by 4× purely
on what was already cached, which is exactly why they would have been misleading.

Heaviest resources on a typical page: `react-dom.production.min.js` 129 KB,
`support.js` 60 KB, `shell.js` 60 KB, the page itself 55 KB.

**One correction that matters.** The previous 5b note said to check whether
"runtime Babel compilation dominates" and to treat a precompile step as a
separate decision. `window.Babel` is **not present** on these pages — there is
no runtime Babel to remove, so that decision does not need taking.

## 5b (cont.) — the three vitals, measured on the live site

Taken 25 August against **https://777uni-app.pages.dev/Home.dc**, in Chrome,
through the Performance API. **This is still not a Lighthouse score** and must
not be quoted as one: there is no CPU or network throttling, no mobile
emulation, and the viewport is desktop 1920x855.

| | value | runs |
|---|---|---|
| TTFB | **45.9 – 50.6 ms** | 3 |
| FCP | **444 ms** | 1 (see caveat) |
| LCP | **444 ms** | 1 (see caveat) |
| CLS | **0** | 3 |
| DOMContentLoaded | 398 ms | 1 |
| load | 477 ms (cold) | 1 |
| requests / bytes | 31 / 82.5 KB cold, 30 / 60.3 KB warm | 3 |

**Why FCP and LCP have one run and not three.** Chrome does not record paint
timing for a hidden tab, and the automation harness leaves the tab
`visibilityState: "hidden"` unless something forces it visible. Runs 2 and 3
returned an empty `paint` entry list -- not a fast page, *no measurement at
all*. Confirmed directly rather than assumed: `document.hidden === true` and
`performance.getEntriesByType('paint').length === 0` in the same breath. Only
run 1, taken while the tab was foregrounded for a screenshot, produced valid
paint entries. Two nulls were discarded rather than averaged in as zeros, which
would have reported a perfect FCP for a page nobody watched paint.

CLS of 0 and TTFB are trustworthy across all three, because layout-shift and
navigation timing are recorded regardless of visibility.

**A caveat on LCP specifically.** WebGL fails in this Chrome (no GPU), so the
3D showcase on Home never rendered. A visitor with working WebGL has a heavier
element competing to be the largest contentful paint, so 444 ms is a floor for
that page, not a promise.

### Still owed

1. **A throttled Lighthouse score.** The three vitals are now measured (above),
   which is what the Phase 3 item was for, but a real Lighthouse run is still
   absent: PageSpeed Insights returned HTTP 429 on its shared anonymous quota,
   and there is no Node on this machine for the Lighthouse CLI. It needs either
   a PSI API key or `npx lighthouse` somewhere with Node.
2. **Every number here was taken signed out.** The Supabase project is back, so
   this is now fixable, but these figures still describe the shell, the scripts
   and the page payload -- they say nothing about a page rendering real data for
   a signed-in student.
3. **Skeletons on 3 pages** (Dashboard, Practice, Browse). Performance, Saved
   and Create Test still show a spinner or a text line on a cold first visit;
   repeat visits skip it via the SWR cache.
4. **retry missing** on Results, Account, Paywall — but none of them lie:
   Results falls back to a local set, Paywall shows "Subscribe" rather than
   inventing a price, and Account reports a failed save.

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

### Still owed

1. **FCP / LCP / CLS.** The Performance API returned no paint entries through
   this harness, so those three are absent rather than estimated. They need a
   DevTools or Lighthouse run against a deployed URL.
2. **Every number above was taken signed out**, because the Supabase project is
   unreachable and nothing could sign in. They are honest for the shell, the
   scripts and the page payload; they say nothing about a page rendering real
   data.
3. **Skeletons on 3 pages** (Dashboard, Practice, Browse). Performance, Saved
   and Create Test still show a spinner or a text line on a cold first visit;
   repeat visits skip it via the SWR cache.
4. **retry missing** on Results, Account, Paywall — but none of them lie:
   Results falls back to a local set, Paywall shows "Subscribe" rather than
   inventing a price, and Account reports a failed save.

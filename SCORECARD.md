# Phase 5 scorecard — student-facing pages

The `prompts/student-experience-plan.md` Phase 5 deliverable (5a). Measured from
the code on 2026-07-24, not from commit claims. "Before" is the state at the
start of this audit; "after" is the state now.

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
| **Practice** | Y | Y | Y | Y | **Y** *(new)* |
| **Question Bank** | Y | – | **Y** *(new)* | **Y** *(new)* | – |
| Browse | Y | Y | Y | Y | – |
| Payment | Y | – | Y | – | – |
| **Performance** | Y | **Y** *(new)* | Y | Y | – |
| **Saved** | Y | **Y** *(new)* | Y | Y | – |
| **Create Test** | Y | **Y** *(new)* | Y | Y | – |
| ~~My Courses~~ | — | — | — | — | — | *(retired → redirects to Dashboard)*
| **Search** | Y | – | **Y** *(new)* | **Y** *(new)* | – |
| Results | Y | – | – | – | – |
| **Account** | Y | – | – | **Y** *(new)* | – |
| Paywall | Y | – | – | – | – |
| Auth | Y | – | – | – | n/a |
| **Lectures** | **Y** *(new)* | – | n/a | n/a | n/a |
| Home | Y | – | n/a | n/a | n/a |
| **Creator Studio** | **Y** *(new)* | – | – | – | – |
| **Question Import** | **Y** *(new)* | n/a | – | – | n/a |

## What changed in this pass
- **`shell.js` coverage 15 → 18 pages** (added Lectures, Creator Studio,
  Question Import). Admin Console is deliberately excluded: it defines its own
  conflicting `.sidenav`, and the result can't be render-tested from here.
- **Question Bank — the worst defect on the board, now fixed.** A failed
  question fetch was caught and rendered as *"No published questions for X
  yet"*, so a dropped connection told a paying student the course was **empty**.
  It now distinguishes failure from emptiness, states the offline case
  separately, and offers a retry.
- **Search had the same defect, arguably worse.** A failed search rendered as
  *"No matches for X"* — an answer the student believes. Failure now says so and
  offers a retry; "no matches" is reserved for a search that actually ran.

## Still open (honest)
1. **SWR on 7 of 18 pages** (Dashboard, Practice, Browse, Performance, Saved,
   Create Test + the shared nav rail). Still unwired: Search, Results, Account,
   Payment, Paywall, Question Bank. Note the deliberate boundary — Create Test
   caches only the *catalogue*, never the pool counts, which must stay live
   because allocating a block changes them.
2. **retry missing** on Results, Account, Paywall — but none of them now lie:
   Results falls back to a local set, Paywall shows "Subscribe" rather than
   inventing a price, and Account reports a failed save. Search and Question
   Bank, the two that actively misled, are fixed.
2b. **Silent write failures — fixed.** Every POST/PATCH/DELETE was audited for a
   swallowed `.catch`. Three lost real work and now report: Account's name save,
   Saved's note PATCH (a note used to vanish on reload), and Saved's remove
   (which hid a row that quietly came back). Remaining swallowed catches are
   background reads or admin-side refreshes, where a silent retry is correct.
3. **Skeletons on 2 pages** (Dashboard, Practice). Browse, Performance, Saved and
   Create Test still show a spinner or a text line on a cold first visit; repeat
   visits skip it via the SWR cache.
4. **5b Lighthouse — not run, and I cannot run it here.** This sandbox has no
   browser rendering, so any score I reported would be invented. It needs a real
   Chrome run on Dashboard, Question Bank, Practice, Browse and Payment against
   the 90+ performance / 95+ accessibility target. If runtime Babel compilation
   dominates, report the numbers and treat a precompile build step as a separate
   decision — do not rearchitect the `.dc.html` runtime as part of a polish pass.

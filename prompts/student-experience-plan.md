# Plan: funnel-linked courses, subscription access, and a correct/clear student experience

Deep-research findings + phased plan. Every finding below was verified in the
actual code/schema (file:line cited). Three problem areas from live testing:
(A) admin Courses page isn't connected to the funnel (uni → major → year),
(B) student access should follow the subscription (weekly / monthly / custom),
(C) Practice + student Dashboard show wrong numbers and need a clearer layout.

---

## Research findings (what's actually true today)

### A. Courses ↔ funnel
- `subjects` carries only `year`, `discipline`, `description`, `sort_order`,
  prices, `active` (0001 + 0022). **No `major_id` / `university_id`** — the
  known §8.1 decision that was deferred.
- **There is no admin CRUD for `universities` or `majors` at all** — they are
  managed only by SQL migrations (0016). The Admin Console never mentions them.
- Consequence: the funnel's "major" step is cosmetic (every major shows the
  same year's subjects), and the owner cannot add a university/major or decide
  which program a course belongs to without a migration.

### B. Subscription / access
- The expiry machinery **already exists and is enforced everywhere**:
  `enrollments.expires_at` (0001:123) is checked server-side in RLS
  (0004:105, 0007:101, 0008:73/159, 0010:32) and client-side by every page
  (Payment 215, Practice 318, Search 111, ProgramFunnel 126, Dashboard 164).
- `subjects` already has `price_cents_monthly` and `price_cents_weekly`.
- **But the admin grant RPC always writes `expires_at = null`** (0021:33) —
  every manual grant is a lifetime grant. The Manage-access panel has no
  duration picker, no expiry display, no extend/renew.
- So weekly/monthly/custom access = a small precise change, not a rebuild.

### C. Practice / Dashboard correctness
Confirmed bugs, at the source:
1. **Test status never updates.** `custom_tests.done` is written once as 0
   (Create Test 365) and **nothing ever updates it**. Question Bank receives
   `recall-test-id` (QB 345) but never writes progress back. Every custom test
   shows "Not started / Start" forever — exactly the reported bug.
2. **Per-topic progress is computed from only the last 50 attempts**
   (Practice 309: `attempts?limit=50`). Once a student has more history, the
   window slides and "X / Y", "topics started", and Completed badges silently
   understate / drift.
3. **Double counting.** `doneByTopic` counts `attempt_items` rows per topic
   (Practice 329 fetches only `topic,status` — no `question_id`), so
   re-answering the same questions inflates "done" and can mark a topic
   "Completed" without covering all its questions. Correct measure = DISTINCT
   question_id per (user, topic).
4. **Resume banner sees only the newest session** (`session_progress?limit=1`,
   Practice 311) and string-parses the subject from `set_key`; a second
   in-progress subject is invisible.
5. **Dashboard inherits the same basis**: streak, accuracy, weak topics, and
   recent blocks all derive from the same limited attempts fetch → wrong as
   soon as a student is genuinely active.
Layout: both pages are information-dense cards with unclear hierarchy; the ask
is Facebook/YouTube-level clarity (one obvious primary action, honest simple
progress, no ambiguous numbers).

---

## The plan — 4 phases, in this order

### Phase 1 — Progress data correctness (fix the numbers first)
Redesigning a page around wrong numbers is wasted work, so this goes first.
1. New SQL views (user-scoped, RLS `user_id = auth.uid()`):
   - `user_topic_progress`: per (user, subject, topic) — DISTINCT questions
     answered, correct count, last activity. Replaces the client-side
     limit-50 join for Practice topic blocks and "topics started".
   - `user_subject_stats`: per (user, subject) — distinct answered, accuracy,
     sets finished, total time. Powers Dashboard stat cards + Performance.
   - `user_daily_activity`: per (user, day) — answered count. Powers a correct
     streak (no 50-attempt window).
2. **Wire test progress**: Question Bank, when launched with a
   `recall-test-id`, updates that `custom_tests` row as answers are submitted
   (`done` count; add `completed_at timestamptz` column) and marks completion
   on finish. Practice then shows real Not started / In progress (n/N) /
   Completed statuses and Resume/Review actions that are true.
3. Practice resume: list ALL in-progress sessions (drop `limit=1`), store
   subject_id alongside set_key in the snapshot instead of string-parsing.
4. Dashboard/Practice/Performance switch to the new views; delete the
   client-side attempt-window math.

### Phase 2 — Subscription-driven access (weekly / monthly / custom)
Builds directly on the Manage-access panel (admin-dashboard work).
1. Migration 0023: `admin_set_enrollment` gains `p_expires_at timestamptz`
   (null = lifetime). Grant sets it; extend = same upsert with a later date.
2. Manage-access panel: duration picker — **1 week · 1 month · custom date ·
   lifetime** — plus per-enrollment display of time remaining, an Extend
   button, and a visually distinct **Expired** state (expired ≠ revoked; the
   row stays as history and renews with one click).
3. Student side: My Courses + Account show "expires in N days" (and a renew
   CTA into Payment when ≤7 days or expired). Gating needs no work — RLS
   already enforces expiry everywhere.
4. Admin Overview gets an "expiring this week" list so manual renewals are
   easy to run.

### Phase 3 — Programs: funnel-linked course management (admin)
Resolves §8.1 properly, since course↔program linkage is now explicitly wanted.
1. Migration: `subjects.major_id uuid references majors(id)` — **nullable;
   null = shared across all majors** (today's global-by-year behavior stays
   the default, so nothing breaks; Medicine keeps working untouched).
2. New admin **Programs** section (fits the new sidebar): CRUD universities,
   CRUD majors per university, and per-subject program assignment (dropdown on
   the Courses editor: "All majors (shared)" or a specific major). Admin
   writes via a SECURITY DEFINER RPC (0015 pattern) since these tables have no
   admin write policies.
3. ProgramFunnel + Browse + Payment + Create Test: subject queries add
   `and (major_id is null or major_id = <student's major>)` — the funnel's
   major step becomes real the moment a subject is assigned to a major.

### Phase 4 — Practice + student Dashboard redesign (clarity pass)
Same design language as the admin rebuild (clean, one hierarchy, honest data):
- **Practice**: top = one big "Continue studying" card (real resume, real %);
  middle = subject cards with a single progress bar (distinct-question based)
  and one action; bottom = My tests with true status chips
  (Not started / n of N / Completed) and Start/Resume/Review buttons that
  match reality. Reset flows kept, with confirms.
- **Dashboard**: greeting + streak (correct), 4 stat cards (from
  `user_subject_stats`), one "Jump back in" action, weak-topics list
  (distinct-question accuracy, min-attempt threshold), recent activity.
  Empty states that tell a new student exactly what to do first.
- Every number on both pages must trace to a Phase-1 view — no client-side
  re-derivation, no windows, no double counting.

### Phase 5 — Site-wide "big-company" experience & smoothness pass
Goal: the whole site (every student-facing page) feels like a product from a
major company — instant, smooth, consistent, and impossible to break casually.
This phase is an AUDIT → FIX loop, not a rewrite.

**5a. Evaluate first — page-by-page scorecard.** Audit every student-facing
page (Home, Auth, Browse, Search, ProgramFunnel, Payment, Paywall, Question
Bank, Practice, Create Test, Results, Performance, Saved, My Courses,
Dashboard, Account) against the rubric below. Produce a table: page × criterion
× pass/fail with a one-line note. Fix the worst pages first. Re-run the audit
at the end and include the before/after table in the commit.

**The rubric (what "big-company" concretely means here):**
1. **No blank moments.** Every page renders a meaningful skeleton (shaped like
   the real content — cards, bars, rows) within the first paint. No spinners on
   a white page, no content popping in from nothing.
2. **Instant on repeat visits.** Cache the last-known data per user in
   localStorage and render it immediately, then revalidate against Supabase and
   patch in changes (stale-while-revalidate). A returning student should see
   their dashboard in ~0ms perceived, not wait on the network every time.
3. **Zero layout shift.** Images get width/height or aspect-ratio reserved
   space + lazy loading; skeletons match final dimensions; fonts preloaded so
   text doesn't reflow. Nothing on the page jumps after load.
4. **Smooth page-to-page.** These are separate .dc.html pages (full reloads),
   so: keep the header visually identical across pages so it reads as a fixed
   shell; adopt the View Transitions API for cross-fade between pages
   (progressive enhancement — a few lines, Chrome gets smooth, others get
   normal); `<link rel="prefetch">` likely-next pages on hover/idle;
   `<link rel="preconnect">` to the Supabase origin in every page head.
5. **Optimistic, responsive interactions.** Saves/flags/notes/answer-picks
   update the UI instantly and reconcile with the server after (rollback +
   toast on failure). Every button has hover/active/disabled/loading states —
   a click always visibly does something within 100ms.
6. **Motion with restraint.** 150–250ms ease-out transitions on
   appear/expand/press; one consistent easing everywhere; honor
   `prefers-reduced-motion`. No bouncy gimmicks.
7. **Never a dead end.** Every error state has a retry button; offline shows a
   friendly banner, not a broken page; empty states say exactly what to do
   next; failed writes never silently lose data (queue or prompt).
8. **Mobile feels native.** 44px+ touch targets, no horizontal scroll, sticky
   primary actions within thumb reach, safe-area insets, inputs that don't
   zoom-jump the viewport.
9. **Accessible by default.** Visible focus rings (:focus-visible), full
   keyboard paths through every flow, aria labels on icon buttons, WCAG AA
   contrast. Test the whole answer-a-question flow keyboard-only.
10. **Consistent vocabulary.** One shared set of buttons, cards, chips, toasts,
    skeletons, empty/error blocks across all pages (extract into shared CSS /
    support.js helpers rather than per-page copies that drift).

**5b. Performance floor.** Run Lighthouse on the 5 most-used pages (Dashboard,
Question Bank, Practice, Browse, Payment): target 90+ performance and 95+
accessibility on desktop, and report the scores. Cheap wins that likely matter
in this stack: preconnect, font-display swap + preload, image lazy-loading,
deferring non-critical scripts, and trimming any render-blocking work in
support.js. Do NOT rearchitect the .dc.html/Babel runtime in this phase — if
runtime compilation shows up as the dominant cost, report the numbers and
propose a precompile build step as a separate decision, don't just do it.

---

## Sequencing & coordination
- **Run after the current admin-dashboard build finishes** (Phase 2 extends its
  Students & Access panel; Phase 3 adds a sidebar section to its new shell).
- Order: 1 → 2 → 3 → 4 → 5. Each phase = migrations + wiring + verify on
  localhost + commit/push before the next. Phase 5's scorecard tells us
  honestly how far from "big-company" each page is before and after.
- Decisions already embedded (defaults chosen, change if wanted):
  (a) subjects link to majors via nullable `major_id`, shared-by-default;
  (b) duration presets = 1 week / 1 month / custom date / lifetime;
  (c) redesign keeps the current visual style, upgraded hierarchy — not a
  literal Facebook/YouTube skin;
  (d) smoothness is achieved within the current .dc.html architecture
  (skeletons, SWR caching, View Transitions, prefetch) — a precompile build
  step is proposed separately only if measurements prove it's needed.

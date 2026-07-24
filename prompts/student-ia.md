# Student information-architecture rebuild — production spec

Give every student-facing page one clear purpose (no overlap, no "fill the
gaps"), connected into one professional flow (UWorld / AMBOSS mental model).
This is a production build for a paid product — hold the engineering standard
below on EVERY phase. Build phase by phase; commit + push + verify on localhost
before the next. Use the graphify graph to understand existing code first.

## Locked product decisions
1. **Hub model** — MERGE `My Courses` and `Saved` into the Dashboard as
   sections; retire them as destinations (redirect old URLs + all link/nav refs).
2. **Course scope — each university is INDEPENDENT** (its own catalogue; a
   course belongs to one university).
3. **Only two ways into the runner** — Create-a-Test and topic/subject practice.
   Remove every other launch into the Question Bank.

---

## ENGINEERING STANDARD — non-negotiable, applies to every phase
Treat each as a gate; a phase is not "done" until all hold.

**1. Security & data protection**
- Never expose content-protected columns (`correct`, `explanation_blocks`,
  `wrong_why`) except through a gated RPC that verifies the caller earned it.
  The new `get_saved_question_full` MUST return nothing for a question the
  caller hasn't saved or attempted — write it so a crafted question_id can't
  leak answers.
- All admin writes stay admin-only (reuse existing RLS / `current_app_role()`).
  Logos are public-READ only; only admins write them.
- No service key, secret, or `sb_secret_` value ever appears in client code.

**2. Data integrity (migrations)**
- Every migration is IDEMPOTENT (`if not exists` / guarded) and re-runnable.
- Before the JUST backfill: COUNT the rows you will touch and report before/
  after; the totals must reconcile (no rows created or dropped, only linked).
- The unique-constraint change must not fail on existing data — check for
  duplicate names first and report if any block it, don't force it.
- Enrollments/questions follow `subject_id` — confirm none are orphaned after
  the change. If anything is destructive, stop and report instead of guessing.

**3. Every state handled (no blank/dead screens)**
Each page must correctly render: loading (skeleton shaped like content),
signed-out, signed-in-no-program, empty (no courses/questions/saved yet),
error (with a Retry), and the happy path. Plus the domain states in the matrix
below. A screen must never show a spinner on white, a raw error, "undefined",
or $0.00 where a real value belongs.

**4. Performance & smoothness (the paid-product feel)**
- Reuse the shipped SWR/`shell.js` caching: render last-known data instantly,
  revalidate in the background. No full-network wait on repeat visits.
- No layout shift (reserve image dimensions; skeletons match final size).
- Optimistic UI on saves/flags/notes with rollback + toast on failure.
- One consistent motion language (150–250ms ease-out; honor reduced-motion).

**5. No regressions**
- Do not recompute progress or restyle what Phase 4 already shipped — reuse the
  `user_topic_progress` / `user_subject_stats` / `user_daily_activity` views and
  the existing clarity layout. Only ADD the new structure.
- After each phase, click the full journey (below) and confirm nothing that
  worked before is broken.

**6. Consistency & accessibility**
- Reuse shared components (buttons, cards, chips, toasts, skeletons, empty/
  error blocks) — don't fork per-page variants that drift.
- Keyboard-navigable, visible focus rings, aria labels on icon buttons, WCAG AA
  contrast, 44px+ touch targets, no horizontal scroll on mobile.

**7. Verification is part of the work**
- End each phase with a short QA log: what you changed, the states you exercised
  from the matrix, before/after data counts for any migration, and the security
  check for any new RPC. "Done when" criteria per phase must all be checked.

## Build on what already shipped (read first — don't redo or fight it)
- **Migration 0028** already added `subjects.major_id` (nullable) AND admin RLS
  **write policies** on `universities`/`majors` — Programs CRUD works over plain
  REST, **no new RPC**. `subject_stats` already exposes `major_id`.
- **`shell.js`** is the shared nav rail on all student pages. It currently holds
  three things that violate the locked decisions and get pruned in Phase E: a
  direct **"Question bank"** launch button, a **"Saved & flagged"** item, a
  **"My courses"** item. Its per-subject `goPractise` launch is sanctioned —
  keep it.
- **Phase 4** shipped the Practice/Dashboard clarity pass + the `user_*` views.

## Domain edge-case matrix (verify these, per relevant page)
- Access: not-enrolled (locked), active, **expiring ≤7d**, **expired** (keep
  progress, offer Renew), lifetime, trial user (30-question gate).
- Catalogue: university with **no courses yet** ("coming soon"), course with
  **0 published questions**, topic with 0 questions, year with no courses.
- Saved: a saved question later **unpublished or deleted** (don't crash — show a
  tidy "no longer available"); saved question the user hasn't attempted.
- Auth: signed-out on every page; admin viewing student pages.

---

## Phase A — Schema: per-university courses + logos (extends 0028)
1. Migration (idempotent, on top of 0028), per the data-integrity gate:
   - `universities.logo_url text` (public-read Storage; admin write).
   - `subjects.university_id uuid references universities(id)`.
   - Replace global `unique(name)` on subjects with `unique(university_id,name)`
     — check for blocking duplicates first. Keep `major_id` as optional scope.
   - **Backfill** `university_id` on all existing subjects → **JUST** (owner-
     confirmed); match by name; if JUST not found, STOP and report. Report row
     counts before/after; the 404 questions + all enrollments follow
     `subject_id` and must reconcile.
   - Append `university_id` to `subject_stats`.
2. Admin **Programs** section (operator dashboard sidebar): CRUD universities
   incl. **logo upload → Storage**, CRUD majors, assign each course a
   `university_id`. Reuse 0028 write policies over REST.
- **Done when:** migration is idempotent + reversible-safe; before/after counts
  reconcile; JUST owns all current content; Programs section creates a
  university with a logo and reassigns a course, admin-gated; no orphaned rows.

## Phase B — Browse = the store (absorb ProgramFunnel)
Rebuild `Browse.dc.html`: universities grid **with logos** (unseeded → "coming
soon") → pick uni → **year tabs (1–6)** → that uni's courses from `subject_stats`
filtered by `university_id`+`year` (unlocked "Open", locked price + "Unlock" →
Payment). First run writes `profile.university_id`+`year`; keep a quiet "change
program". Retire `ProgramFunnel.dc.html` as a modal (callers open Browse).
- **Done when:** a signed-out visitor sees the uni grid; picking JUST → a year
  shows real JUST courses with correct lock/price/counts; an empty university
  shows "coming soon"; program persists to the profile; all six states from the
  standard render; no ProgramFunnel modal remains reachable.

## Phase C — Dashboard = the hub (merge My Courses + Saved; keep Phase-4 work)
Extend `Dashboard.dc.html` (reuse Phase-4 layout + `user_*` views), add sections:
- **My subscriptions** (from `My Courses`) — progress rings, expiry countdown,
  Renew; show expired-but-kept and expiring-≤7d states.
- **Saved & flagged** (from `Saved`) — **full preview fixed** (RPC below), filter
  chips, per-course grouping, inline note, optimistic remove.
- **Notes** — searchable `saved_questions.note`, jump to question.
- **Performance snapshot** — from `user_subject_stats`/streak; resume card.
- Retire `My Courses.dc.html` + `Saved.dc.html`: redirect to Dashboard anchors,
  repoint every reference (Phase E).
- **Saved full-preview fix:** add read-only SECURITY DEFINER
  `get_saved_question_full(p_question_id)` returning full question + choices +
  correct + explanation_blocks + wrong_why ONLY when the caller has it saved or
  has an `attempt_items` row for it; grant execute to authenticated.
- **Done when:** a saved question renders its full explanation inline; a saved-
  but-unattempted or unpublished question is handled gracefully; the RPC returns
  empty for a question the caller never saved/attempted (security-checked);
  My-Courses/Saved pages no longer exist as separate destinations; empty states
  for a brand-new student are friendly and actionable.

## Phase D — Create a Test + Practice = the two entries (extend Phase-4 pass)
- **Create a Test**: owned course → topics → pool (Unused/Incorrect/Flagged/All
  from `user_*`) → tutor/exam → write `custom_tests` with a **full human label**
  ("Cardiology · IHD + Valvular · 20 Q · tutor · <date>") → runner. Tidy tabs.
- **Practice**: three sections — Resume in-progress; Practice a topic inside a
  course (entry #2, distinct-question progress); My saved blocks (labeled,
  Resume/Review/Delete). Phase 4 touched this — add only what's missing (esp. the
  labeled block library); don't restyle.
- **Done when:** starting a test creates a correctly-labeled block that appears
  in Practice; a topic practice launches with the right pool; resume/review/
  delete all work; pool sizes match reality; empty/locked/trial states handled.

## Phase E — Enforce the two paths + prune navigation (shell.js is the lever)
- `shell.js`: remove the direct **"Question bank"** launcher; remove **"Saved &
  flagged"** + **"My courses"** items (repoint to Dashboard anchors); keep
  Practice, Create a test, Lectures, per-subject practice, Dashboard,
  Performance, Results, Account.
- Remove direct runner launches from `Home.dc.html` and `Lectures.dc.html`; make
  `Search.dc.html` results deep-link to the **course/topic**, not a raw session.
- Runner is entered ONLY via Create-a-Test start, topic/subject practice start,
  or Resume/Review. Repoint every stale link map (Payment, Results, Dashboard,
  Lectures, Search reference My Courses/Saved).
- **Done when:** there is provably no path into the Question Bank except the two
  sanctioned ones (grep for `Question Bank.dc.html` and confirm each remaining
  reference is a block start/resume/review); every My-Courses/Saved link resolves
  to the Dashboard; the full journey passes end-to-end.

---

## FINAL ACCEPTANCE GATE (run after Phase E)
1. **Journey**: signed-out → Browse (JUST → year → unlock) → Dashboard
   (subscription + saved w/ full preview + notes) → Create-a-Test AND topic
   practice → runner → Results → back to Dashboard. Every hop works.
2. **Two-paths proof**: no runner entry exists outside the two sanctioned ones.
3. **States**: spot-check the edge-case matrix on Browse, Dashboard, Practice,
   Create-a-Test.
4. **Security**: `get_saved_question_full` and all admin writes verified gated.
5. **Data**: migration counts reconciled; JUST owns current content; no orphans.
6. **Smoothness**: repeat-visit is instant (SWR); no layout shift; optimistic
   saves; reduced-motion respected.
7. Post a final QA log summarizing 1–6. Only then is the rebuild complete.

## Sequencing
A → B → C → D → E, each: migration (if any) + wiring + localhost verify against
its "Done when" + commit/push. Flag any new view/RPC or blocking data issue
before finalizing a phase.

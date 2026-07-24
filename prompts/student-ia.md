# Student information-architecture rebuild — one job per page, connected into a flow

Goal: give every student-facing page a single clear purpose (no overlap, no
"fill the gaps"), and connect them into one professional flow modelled on
UWorld / AMBOSS. Decisions are locked (below). Build PHASE BY PHASE, commit +
push after each, verify on localhost before the next. Keep the current visual
language; use the graphify graph to see what exists before changing it.

## Locked decisions
1. **Hub model** — MERGE `My Courses` and `Saved` into the Dashboard as
   sections. Retire them as separate destinations (redirect old URLs to the
   Dashboard section).
2. **Course scope — each university is INDEPENDENT.** A course belongs to one
   university; every university has its own catalogue. (This overrides the old
   §8.1 "global-by-year" default.)
3. **Only two ways to start questions** — Create-a-Test and topic-practice.
   Remove every other launch into the Question Bank runner.

## The model (target purposes)
- **Browse = the store**: Jordan → universities (with logos) → pick one → year
  tabs → that university's courses (locked = price + Unlock, unlocked = Open).
  Absorbs ProgramFunnel entirely.
- **Dashboard = the hub**: my subscriptions, saved & flagged (with full
  preview), notes, performance snapshot, streak. Interactive, sectioned.
- **Create a Test / Practice = the workspace**: the only two entries to the
  runner. Every started block is saved to Practice with a full label.
- **Question Bank = the engine**, reachable only through a block.
- Supporting (kept narrow): Performance (analytics), Results (one test),
  Search (utility that deep-links to a course/topic), Lectures (coming soon),
  Payment/Account.

---

## Phase A — Schema: per-university courses + logos
Verified today: `universities(id,name,city,country)` has NO logo column;
`majors(id,university_id,name)`; `subjects(name UNIQUE, discipline, year,
prices, active, sort_order, description)` is GLOBAL (name globally unique, no
university link); `enrollments` key on `subject_id`.

1. Migration:
   - `universities.logo_url text` (Storage URL; public-read bucket, admin write
     — reuse the question-images bucket pattern or a new `brand` bucket).
   - `subjects.university_id uuid references universities(id)`.
   - Replace the global `unique(name)` with `unique(university_id, name)` so two
     universities can both have "Internal Medicine".
   - **Backfill**: attach ALL existing subjects (and therefore the 404
     questions + all enrollments, which follow `subject_id`) to **Jordan
     University of Science and Technology (JUST)** — the owner confirmed the
     current content belongs to JUST. Match the university by name; if the JUST
     row isn't found, stop and report rather than guessing.
   - Update `subject_stats` / `topic_stats` views to carry `university_id`.
2. Admin **Programs** section (new sidebar item in the operator dashboard):
   CRUD universities (name, city, **logo upload** → Storage), CRUD majors per
   university, and per-course university assignment on the Courses editor.
   Admin writes via a SECURITY DEFINER RPC (migration-0015 pattern) since these
   tables have no admin write policies.
3. Note: majors stay in the schema but the student funnel is uni → year →
   course (major is captured on the profile, not a filter) unless the owner
   later wants a major step.

## Phase B — Browse = the store (absorb ProgramFunnel)
Rebuild `Browse.dc.html`:
- Step 1: grid of Jordanian **universities with logos** (from `universities`).
  Empty/未seeded ones show a subtle "coming soon".
- Step 2: after picking a university, **year tabs** across the top (1–6).
- Step 3: that university's **courses for the year** — unlocked show "Open",
  locked show price + "Unlock" (→ Payment). Live counts from `subject_stats`
  filtered by `university_id` + `year`.
- First-run: picking a university/year writes it to the student's profile
  (`university_id`, `year`) so Dashboard/Practice default correctly. Keep a
  quiet "change program" affordance.
- Delete `ProgramFunnel.dc.html`'s role as a separate modal; any caller opens
  Browse instead. Loading / empty / error states throughout.

## Phase C — Dashboard = the hub (merge My Courses + Saved)
Rebuild `Dashboard.dc.html` into a sectioned hub (UWorld/AMBOSS feel):
- **My subscriptions** — active courses with progress rings + expiry countdown
  + Renew (this is the old My Courses content, now here).
- **Saved & flagged** — the saved questions WITH FULL PREVIEW fixed (see below);
  filter chips (all / flagged), per-course grouping, inline note.
- **Notes** — the student's `saved_questions.note` entries, searchable, jump to
  the question.
- **Performance snapshot** — accuracy, streak (from the Phase-1 `user_*` views),
  a "jump back in" resume card.
- Clean section headers/tabs, honest empty states, loading skeletons.
- Retire `My Courses.dc.html` + `Saved.dc.html` as separate pages: redirect
  them (and their nav/link references across all pages) to the Dashboard
  section anchors.

**Saved full-preview fix (the bug you flagged):** explanations are
content-protected columns a student can't SELECT. Add a read-only
`get_saved_question_full(p_question_id)` SECURITY DEFINER RPC that returns the
full question + choices + correct + explanation_blocks + wrong_why ONLY when
the caller has that question in their `saved_questions` (or has an
`attempt_items` row for it). Dashboard/Saved render the complete question and
explanation inline via that RPC.

## Phase D — Create a Test + Practice = the two entries
- **Create a Test** (`Create Test.dc.html`): pick a course you own → topics →
  pool (Unused / Incorrect / Flagged / All, from the Phase-1 views) →
  tutor/exam. On start, insert the `custom_tests` row with a **full human
  label** (e.g. "Cardiology · IHD + Valvular · 20 Q · tutor · <date>") and hand
  off to the runner. Fix the tabs/sections for clear visibility.
- **Practice** (`Practice.dc.html`): three clean sections —
  (1) **Resume** the in-progress block(s);
  (2) **Practice a topic** independently inside a course (entry #2) — topic
      blocks with real distinct-question progress;
  (3) **My saved blocks** — every Create-a-Test block, labeled, with
      Resume / Review / Delete (UWorld "Previous Tests").
- Both entries produce a labeled block that lives in Practice.

## Phase E — Enforce the two paths + clean navigation
- Remove the direct Question Bank launches from `Home.dc.html`
  ("Try a question / Explore the question bank / Browse questions"),
  `Lectures.dc.html` ("Go to the question bank"), and make `Search.dc.html`
  results deep-link to the **course/topic** (which routes into Create-a-Test or
  topic practice), NOT a raw runner session.
- The Question Bank runner is entered ONLY from: Create-a-Test start, topic
  practice start, or Resume/Review of an existing block.
- Update the shared header/nav to the final set: **Dashboard · Browse ·
  Practice · Performance · Lectures** (+ Search icon, Account, Unlock). Remove
  My Courses / Saved / stray links everywhere they appear (Payment, Results,
  Dashboard, Lectures, Search all carry a nav map to prune).
- Verify a full journey on localhost: Browse (pick uni → year → unlock) →
  Dashboard (subscription shows) → Create a Test / topic practice → runner →
  Results → back to Dashboard, with Saved/Notes populated and full preview
  working.

---

## Sequencing
A (schema) → B (Browse) → C (Dashboard) → D (Create Test + Practice) →
E (enforce + nav). Each phase: migration (if any) + wiring + localhost verify +
commit/push. Flag any new view/RPC and the one open item — confirming which
university owns the existing 404 questions — before finalizing Phase A's
backfill.

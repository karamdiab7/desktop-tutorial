# Student information-architecture rebuild — one job per page, connected into a flow

Goal: give every student-facing page a single clear purpose (no overlap, no
"fill the gaps"), connected into one professional flow (UWorld / AMBOSS mental
model). Build PHASE BY PHASE, commit + push after each, verify on localhost
before the next. Keep the current visual language. Use the graphify graph to
see what exists before changing it.

## Locked decisions
1. **Hub model** — MERGE `My Courses` and `Saved` into the Dashboard as
   sections; retire them as separate destinations (redirect old URLs +
   nav/link references to the Dashboard section).
2. **Course scope — each university is INDEPENDENT**. A course belongs to one
   university; every university has its own catalogue.
3. **Only two ways to start questions** — Create-a-Test and topic/subject
   practice. Remove every other launch into the Question Bank runner.

## IMPORTANT — build on what already shipped (don't redo or fight it)
The earlier `student-experience-plan.md` (Phases 1–5) is DONE and pushed. Before
writing anything, read these so this rebuild extends them:
- **Migration 0028** already added `subjects.major_id` (nullable, shared-by-
  default) AND admin RLS **write policies** on `universities` / `majors`
  ("universities admin manage", "majors admin manage") — so Programs CRUD works
  over plain REST, NO new RPC needed. `subject_stats` already exposes `major_id`.
- **`shell.js`** is the shared left nav rail on all student pages. It currently
  contains three things that violate the locked decisions and must be pruned in
  Phase E: (a) a direct **"Question bank"** launch button, (b) a **"Saved &
  flagged"** nav item, (c) a **"My courses"** nav item.
- **Phase 4** already did a Practice + Dashboard *clarity* pass and the
  `user_topic_progress` / `user_subject_stats` / `user_daily_activity` views
  exist (distinct-question based). Reuse these — do NOT recompute progress or
  redo the clarity styling; only add the new structure below.
- Per-subject "practice this subject" launch (`goPractise` in shell.js) is a
  sanctioned entry — keep it.

## Target purposes (one job each)
- **Browse = the store** (uni logos → year tabs → that uni's courses; absorbs ProgramFunnel).
- **Dashboard = the hub** (subscriptions + saved & flagged w/ full preview + notes + performance snapshot).
- **Create a Test / Practice = the workspace** (the only two runner entries; every block saved to Practice with a full label).
- **Question Bank = the engine** (reached only through a block).
- Supporting: Performance (analytics), Results (one test), Search (deep-links to a course/topic), Lectures (coming soon), Payment/Account.

---

## Phase A — Schema: per-university courses + logos (extends 0028)
1. Migration (new, on top of 0028):
   - `universities.logo_url text` (public-read Storage URL; reuse the
     `question-images` bucket or add a `brand` bucket; admin write policy).
   - `subjects.university_id uuid references universities(id)`.
   - Replace the global `unique(name)` on subjects with
     `unique(university_id, name)` so two universities can each have "Internal
     Medicine". (Keep `major_id` from 0028 as an optional finer scope.)
   - **Backfill**: set `university_id` on ALL existing subjects (→ the 404
     questions + all enrollments follow `subject_id`) to **Jordan University of
     Science and Technology (JUST)** — owner-confirmed. Match JUST by name; if
     not found, STOP and report, don't guess.
   - Refresh `subject_stats` to append `university_id` (CREATE OR REPLACE VIEW
     can only append, per the 0028 note).
2. Admin **Programs** section in the operator dashboard (new sidebar item):
   CRUD universities incl. **logo upload → Storage**, CRUD majors per
   university, assign each course a `university_id` on the Courses editor. Use
   the EXISTING 0028 write policies over REST — no new RPC.

## Phase B — Browse = the store (absorb ProgramFunnel)
Rebuild `Browse.dc.html`:
- Universities grid **with logos**; unseeded ones show a subtle "coming soon".
- Pick a university → **year tabs (1–6)** → that university's courses
  (`subject_stats` filtered by `university_id` + `year`): unlocked = "Open",
  locked = price + "Unlock" (→ Payment).
- First run: picking uni/year writes `profile.university_id` + `year` so
  Dashboard/Practice/shell default correctly; keep a quiet "change program".
- Retire `ProgramFunnel.dc.html` as a separate modal; callers open Browse.
  Loading / empty / error states throughout.

## Phase C — Dashboard = the hub (merge My Courses + Saved; keep Phase-4 work)
Extend `Dashboard.dc.html` into the sectioned hub — reuse the Phase-4 layout
and `user_*` views, add the merged sections:
- **My subscriptions** — active courses, progress rings, expiry countdown +
  Renew (move in the `My Courses.dc.html` content).
- **Saved & flagged** — saved questions **WITH FULL PREVIEW fixed** (below);
  filter chips (all / flagged), per-course grouping, inline note (move in the
  `Saved.dc.html` content).
- **Notes** — `saved_questions.note` entries, searchable, jump to the question.
- **Performance snapshot** — from `user_subject_stats` / streak; a resume card.
- Retire `My Courses.dc.html` + `Saved.dc.html` as pages: redirect them to the
  Dashboard section anchors and repoint every link/nav reference (see Phase E).

**Saved full-preview fix (the flagged bug):** explanations are content-protected
columns a student can't SELECT. Add a read-only
`get_saved_question_full(p_question_id)` SECURITY DEFINER function that returns
full question + choices + correct + explanation_blocks + wrong_why ONLY when the
caller has that question in `saved_questions` (or an `attempt_items` row for it);
grant execute to authenticated. Render the complete question + explanation
inline via that RPC.

## Phase D — Create a Test + Practice = the two entries (extend Phase-4 pass)
- **Create a Test** (`Create Test.dc.html`): course you own → topics → pool
  (Unused / Incorrect / Flagged / All, from the `user_*` views) → tutor/exam.
  On start, write the `custom_tests` row with a **full human label** ("Cardiology
  · IHD + Valvular · 20 Q · tutor · <date>") and hand to the runner. Tidy the
  tabs/sections.
- **Practice** (`Practice.dc.html`): confirm/finish three clean sections —
  (1) Resume in-progress block(s); (2) Practice a topic independently inside a
  course (entry #2, real distinct-question progress); (3) My saved blocks (every
  Create-a-Test block, labeled, Resume / Review / Delete). Phase 4 already
  touched this — only add what's missing (esp. the labeled block library), don't
  restyle.

## Phase E — Enforce the two paths + prune navigation (shell.js is the key)
- **`shell.js`**: remove the direct **"Question bank"** launch button; remove the
  **"Saved & flagged"** and **"My courses"** nav items (now Dashboard sections —
  point them at Dashboard anchors instead). Keep Practice, Create a test,
  Lectures, per-subject practice, Dashboard, Performance, Results, Account.
- Remove direct runner launches from `Home.dc.html` ("Try a question / Explore
  the question bank / Browse questions") and `Lectures.dc.html` ("Go to the
  question bank"). Make `Search.dc.html` results deep-link to the **course/
  topic** (→ Create-a-Test or topic practice), not a raw session.
- The Question Bank runner is entered ONLY from: Create-a-Test start, topic/
  subject practice start, or Resume/Review of an existing block.
- Repoint every stale link map (Payment, Results, Dashboard, Lectures, Search
  each carry a nav map that references My Courses / Saved).
- Verify the full journey on localhost: Browse (uni → year → unlock) → Dashboard
  (subscription + saved + notes) → Create a Test / topic practice → runner →
  Results → back to Dashboard, with full preview working and NO other way into
  the runner.

---

## Sequencing
A (schema, extends 0028) → B (Browse store) → C (Dashboard hub) → D (Create Test
+ Practice) → E (enforce + prune shell.js/nav). Each phase: migration (if any) +
wiring + localhost verify + commit/push. Flag any new view/RPC before finalizing.

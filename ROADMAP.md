# 777Uni — Roadmap & status (milestones)

Big → small. Each milestone (M-number) is a major deliverable; the checkboxes
are its subtasks. `✅ done` · `🟡 in progress` · `🔴 not started`.
Last updated 2026-07-18 after the second real-data push (Account, My Courses,
Dashboard, Practice, Payment, Creator Studio all wired) + question-figure
Storage work.

---

## M1 — Question bank foundation ✅ (done)
The answer bank + the tools to fill and manage it.
- ✅ Schema: questions / subjects / topics (+ RLS, anti-cheat column lockdown)
- ✅ Admin read/write RPCs: `admin_list_questions`, `admin_upsert_questions`
- ✅ Load all questions — 404 across 7 topics (GI 87, Cardio 92, Resp 73, Rheum
  57, Neph 49, Infect 26, Others 20), verified live 2026-07-18. Cardiology's
  last 12 (built into the SQL but never landed) were backfilled as migration
  0020; 6 of them reference `assets/imported/cardiology/*` figures still pending
  the Storage upload pass (REALDATA-PLAN §9)
- ✅ Question images hosted at their referenced path (figures now render)
- ✅ Admin Console question CRUD: create/edit/delete, bulk status/move/delete
- ✅ Explanation blocks: text + image + **table** (inline table editor)
- ✅ Difficulty field, unsaved-changes guard, confirm dialogs, toasts
- ✅ Bulk import page (file → validate → map → publish) wired to DB
- ✅ Reusable importers: `load_questions.py`, `Upload questions.bat`, `Question Import` page

## M2 — Admin dashboard reliability & UX 🟡 (operator-grade rebuild landed 2026-07-19)
Make the owner console solid and organized, not "hazardous".
The 5-phase plan in `prompts/admin-dashboard.md` shipped end-to-end
(commits 6daa40b → 08098eb); needs your visual pass on localhost.
- ✅ Fix Questions tab horizontal overflow (grid column `min-width:0`)
- ✅ Harden question editor/preview against null-choice-text crash
- ✅ Subject manager upgraded: Pricing tab now edits name/year/price/active,
  sorted by year — catalogue no longer needs a migration to add a subject
- ✅ **Shell**: left sidebar (9 sections, icons, mobile scroll strip), shared
  page header (title/subtitle/actions) on every section — no more header tabs
- ✅ **Overview = real home dashboard**: 6 live metric cards (students,
  enrollments, attempts today, trial→paid, content gaps via
  `admin_dashboard_stats` RPC, migration 0023), quick actions, attempts-30d
  chart, accuracy-by-subject bars, most-missed list, merged activity feed
  (edits + signups + enrollments)
- ✅ **Publish workflow**: Draft → In review → Published — editor + bulk bar +
  toolbar filter chips with live per-status counts
- ✅ **Topics manager**: create/rename/merge/delete per subject with question
  counts; renames/merges update every question (topic_id + legacy text rows);
  "unlisted" question-only topics surfaced and registrable. Cross-subject
  moves stay via the Questions tab's bulk Move
- ✅ **Analytics section**: date-range control (7/30/90d), signups/day +
  attempts/day charts, per-subject and per-topic tables, hardest questions by
  miss rate (`admin_analytics` RPC, migration 0024)
- ✅ **Monetization + Settings**: honest enrollment/list-price summary
  (`admin_enrollment_summary`, migration 0025), "no revenue until checkout"
  framing, payouts placeholder; Settings holds the owner profile card and the
  bundle discount (moved out of Courses)
- ✅ Students & Access: search, role/pending/suspended filter chips, honest
  empty states (on top of the existing manage-access panel)
- ✅ Lectures: honest "no lectures yet (M6)" empty state
- 🟡 **Fix the question Preview** — crash guarded; needs your visual confirmation
  it now renders correctly (I can't render React in this sandbox)
- ✅ Questions list pagination: first 60 rows + "Show more" (2026-07-18);
  search + sort/status/filter toolbar now sticky under the header while the
  list scrolls (2026-07-19, static on mobile to avoid stacking under the nav
  strip); virtualization not needed at this scale

## M3 — Real data across the whole site ✅ (essentially done — big PC-session push)
Every page reads the DB, no demo arrays.
- ✅ Browse (profile-driven, real subjects + counts)
- ✅ Search (real subjects + live question search)
- ✅ Lectures (honest "coming soon", deferred)
- ✅ `subject_stats` / `topic_stats` views (real counts)
- ✅ Seed real universities + majors (migration 0016: University of Jordan +
  JUST, each with Medicine) — confirmed applied to the live DB
- ✅ Seed real subjects, years 2–4 (migration 0017) — confirmed applied
- ✅ ProgramFunnel wired to live universities/majors/subject_stats/enrollments
- ✅ Create Test wired to live subjects/topics/custom_tests + real pool sizes
- ✅ Paywall wired to live subject prices (subject_stats)
- ✅ Account page wired to live profile + real access list (commit e50f62d)
- ✅ My Courses wired to live enrollments (commit af715fc)
- ✅ Dashboard wired to live attempts/session_progress (commit af715fc)
- ✅ Payment wired to the live catalogue — honest checkout, no fake success
  (commit 0b89dc9); the actual payment→enrollment write remains M5
- ✅ Creator Studio wired to live role/subjects/lectures, fake controls
  removed (commit 7657916); payouts still blocked on M5
- 🟡 Open schema decision (REALDATA-PLAN §8.1): subjects have no `major_id`,
  so ProgramFunnel's "major" step doesn't actually filter the subject list yet
  (global-by-year only). Deferred until a second major's catalogue diverges.

## M4 — Student experience & progress 🟡 (started — bigger jump than planned)
The core study loop that produces the "numbers".
- ✅ **Student-experience plan Phase 1 — progress data correctness** (2026-07-19,
  `prompts/student-experience-plan.md`): migration 0026 adds user-scoped
  `user_topic_progress` / `user_subject_stats` / `user_daily_activity` views
  (DISTINCT-question based, all history) + `custom_tests.completed_at`.
  Question Bank now writes custom-test progress back (`done` per answer,
  `completed_at` + `custom_test_id` on Finish) and keys test autosaves
  separately (`qbank:test:<id>`), snapshot v3 carries subject/subjectId/testId.
  Practice/Dashboard/Performance read the views — the last-50-attempts window,
  topic double-counting, and cross-subject topic-name bleed are gone; Practice
  lists ALL in-progress sessions (tests included), Dashboard's streak uses
  full history and its resume card can relaunch a test.
  **Bug found & fixed**: finished sets containing a wrong answer were NEVER
  persisted — Question Bank wrote `status:'wrong'` but the attempt_items CHECK
  constraint only allows 'incorrect', so the whole insert silently failed
  (Results/Create Test readers normalized too; skipped questions no longer
  count as attempted/incorrect in Create Test pools).
- ✅ **Student-experience plan Phase 2 — subscription-driven access**
  (2026-07-19): migration 0027 gives `admin_set_enrollment` an optional
  `p_expires_at` (null = lifetime; old calls unchanged) + a new
  `admin_expiring_enrollments` RPC. Admin Manage-access panel: grant-length
  picker (1 week / 1 month / custom date / lifetime), per-subject state chips
  (Locked / Lifetime / "Nd left · date", amber ≤7d / Expired in red), Extend
  stacks on remaining time, expired rows stay as history with one-click
  Renew. Overview gains an "Access expiring soon" radar (±7 days, click-through
  to the student's panel). Students: My Courses shows countdowns, flips the
  card CTA to "Renew access" at ≤7 days, and keeps expired subjects visible
  as red Expired cards ("progress is saved") routing to Payment; Account's
  access list shows Until/Expires-in/Expired per subject. Gating needed no
  work — RLS has enforced `expires_at` everywhere since 0004.
- ✅ Question Bank wired to live `questions` + `submit_answer` RPC (grading,
  explanation blocks, wrong-why are now server-authoritative, not a local key)
- ✅ Trial gate (30 questions/subject) enforced server-side via `submit_answer`
  + `trial_usage`, surfaced by the Question Bank/Paywall
- ✅ Attempts + attempt_items written on Finish
- ✅ Results wired to live attempts/attempt_items (persisted-attempt lookup)
- ✅ Performance wired to live attempts (accuracy, sets finished, per-topic) —
  honest zero-state when no attempts exist yet; "peer percentile" replaced
  with "Your average" (no cohort RPC exists)
- ✅ Saved wired to live `saved_questions` (notes, remove, grouped by subject)
- ✅ Create Test pools (Unused/Incorrect/Flagged/All) computed for real from
  attempts/attempt_items/saved_questions
- ✅ Resume in-progress Question Bank sessions (`session_progress` autosave)
- ✅ Dashboard (streaks, recent activity) wired to live data (commit af715fc)
- ✅ My Courses wired to live enrollments (commit af715fc)
- ✅ Practice wired to live data — off demo data + dead localStorage
  (commit 6c9ba55)

## M5 — Monetization 🔴 (needs your decisions)
- ✅ Paywall now shows the real subscription price (subject_stats), no more
  fabricated "one-time / 1 year" pricing model
- 🔴 Choose payment provider (Stripe? manual/bank transfer for Jordan?)
- 🔴 `payments` table + real checkout flow
- 🔴 Enrollment on successful payment (enrollments) — enrollments table exists
  and is read everywhere already; only the payment→enrollment write is missing
- 🔴 Creator `payouts` table + Creator Studio payouts

## M6 — Video lectures 🔴 (deferred until content exists)
- 🔴 Pick video host (Mux / Cloudflare Stream)
- 🔴 Protected streaming + signed URLs, watermarking
- 🔴 Lecture library + player wired to real lectures + progress
  (`get_lecture_playback` RPC already exists server-side, unwired)

## M7 — Launch readiness 🔴
- 🔴 Security review (RLS coverage, key handling, anti-cheat holes)
- 🔴 Performance (image CDN/Storage, pagination, query tuning)
- 🔴 Deploy to a real host + domain (move off localhost)
- 🔴 Backups, monitoring, error reporting

---

## Tooling note
A Graphify knowledge graph of the codebase is committed at `graphify-out/`
(374 nodes, 662 edges, 59 labeled communities) — query it instead of grepping
for "what connects to what" questions. See `GRAPH_REPORT.md` for the summary.
- 🔴 **Add question figures to the graph** — the build skipped the ~230 medical
  images in `assets/imported/` (they need a vision-model semantic pass = credits
  + parallel agents). Standalone task: extract just the images, merge into the
  existing graph (`merge-graphs`), re-cluster, regenerate. Do a 3-image cost
  test first. Low priority vs. the demo-data and image→Storage fixes.

## Where we are right now
**M1, M2, M3 and M4 are done.** Every feature page reads the live DB, the admin
console is operator-grade, and the study loop is correct end to end (Lectures is
an honest "coming soon" by design; Home stays marketing). M5/M6 remain blocked on
your business/infra decisions (payment provider, video host). **M7 (launch
readiness) is the next milestone**, though four security items already landed:
0018 (suspended flag not self-editable), 0019 (storage policies), 0021
(admin-only enrolment writes) and 0032 (earned-only question review).

### Study-model rebuild — done 2026-07-24 (`prompts/study-blocks-fix.md`)
The five issues found in live testing, all fixed and pushed:
- ✅ **Course-wide "mega-blocks" killed.** `shell.js goPractise(sub)` with no
  topic opened every published question in a course as one endless session (the
  "Item 6 of 404" bars). A topic is now required; without one you get the course
  page (`goSubject`). The sidebar's "Question bank" became **Continue**
  (resume → Practice), subject items open the course, Dashboard/Practice no
  longer resume legacy subject-wide sessions, and the runner caps any unscoped
  fallback at 20 questions.
- ✅ **"Unused" pool no longer repeats questions.** It was `!attempted` from
  answered `attempt_items` only, so a question already handed to a block came
  back. Now `!attempted && !allocated`, where allocated = the union of the
  student's `custom_tests` pools — **allocation**, not answering, marks a
  question used. `attempted` also reads `question_responses` (authoritative
  since 0030). Honest exhaustion copy; deleting a block frees its questions.
- ✅ **Dashboard refocused on courses + topics** — each course is a full card
  (coverage, accuracy, Build a test / Open) with every topic listed underneath,
  each with its own progress and a one-click Practise.
- ✅ **Saved & flagged kept as its own page with full review.** Migration 0032
  adds `get_saved_question_full`, returning the answer + explanation **only**
  for a question the caller saved or answered (verified live: unearned → NULL,
  earned → full content). "Practise these" builds a block from the flagged set.
  *(This reverses the earlier "merge Saved into Dashboard" decision; My Courses
  stays merged.)*
- ✅ **Performance rebuilt to be actionable** — every weak-topic row has a
  Practise button, plus a "Review my mistakes" card that builds a block from
  every question never got right.

### Also landed 2026-07-24
- ✅ **student-ia Phase E — only two ways into the runner.** Seven direct
  launches removed (Home ×4, Lectures, Search, Browse "Open") and ten stale nav
  maps repointed. Proof: every remaining `Question Bank.dc.html` reference is a
  block start, resume or review. The one exception is Browse's "Preview free" on
  a **locked** course — an acquisition taster, already capped at 20 questions.
- ✅ **Admin: Topics folded into Courses as a subtab** (sidebar 10 → 9). The
  topic manager moved intact — add/rename/merge/delete, counts, "unlisted"
  badges (`prompts/admin-course-control.md`).

### Explanation tables — 36 of 198 are misaligned (found 2026-07-30)
Checking the tables for emphasis turned up something worse. The importer ignored
`rowspan`, so **every row underneath a spanning cell shifted one column left**.
In the HIV table (`mcq-6429`) that puts "EBV" under *CD4+ Cell Count* instead of
*Pathogen*; in `mcq-6520` a drug regimen reads as a regimen *category*. The
table looks authoritative and states a fact the source never made.

- ✅ **Cause fixed** — `ExplParser._emit_row` now expands `rowspan`, repeating a
  spanning cell down its rows at the correct column. Verified against the exact
  shape stored today.
- ✅ **Repair path** — `restore_bold.py --fix-tables`. It permits a shape change
  only when the new table holds *exactly the same distinct cell values*, so a
  rowspan repair goes through and nothing else can.
- 🔴 **Needs you:** same as below — it can only run against the original source.
- 🟡 **Until then the 36 stay wrong in the live bank.** The affected question ids
  are listed per subject in `data/imports/misaligned-tables.md`, with the manual
  fallback if the source export is gone (35 questions, admin table editor).

### Explanation bold + highlight — capability built 2026-07-30
MCQology bolds the key term of every explanation; that emphasis never reached
us. Cause found: `mcqology_json_to_admin.py` walked the explanation HTML and
`<strong>`/`<b>` matched none of its cases, so the tag was dropped and only its
text survived. The PDF path had the same hole (plain `get_text()` discards the
font).

- ✅ **Both importers now capture it** — HTML tags on the JSON path, span font
  flags on the PDF path — stored as `**bold**` and `==highlight==` markers in
  the text. Table cells included: `<mark>`, `bgcolor` and `background-color`
  become highlights, while white/transparent (which MCQology sets on plain cells
  too) correctly does not.
- ✅ **Three renderers show it** — Question Bank, the Saved reader and the Admin
  student-preview split text *and table cells* into runs (`RecallText.runs` in
  `shell.js`, a toggle scan so `==**both**==` nests); DCLogic renders text,
  never HTML, so no question body is ever parsed as markup.
- ✅ **Section labels bold immediately** — a short line ending in `:`
  ("Correct Answer:") renders bold with no re-import, so the 404 existing
  explanations stop reading as run-on prose today.
- ✅ **`data/imports/restore_bold.py`** — re-parses your original source and
  patches emphasis into questions already in the database. It writes only when
  the text is identical once markers are stripped, so it *cannot* change
  content, ids, answers, images or student progress.
- 🔴 **Needs you:** the inline bold inside the 404 stored explanations can only
  come back from the **original MCQology session JSON** (or the PDFs). It is not
  reconstructable from the stored text — that would mean guessing which words
  were bold, and a wrong guess teaches the wrong emphasis. If you still have
  those exports, run `restore_bold.py` (dry run first).

**Immediate open items (all need YOU — I can't render React here):**
1. **Verify the headline fix on localhost:** build a 50 Q **Unused** block,
   finish it, build another — the two must share **zero** questions.
2. Click through Dashboard (course/topic hero), Saved (full review), Performance
   (Practise + Review my mistakes), and the Admin Courses › Topics subtab.
3. Confirm the question Preview renders correctly.
4. **Rotate the Supabase service_role key** — it was shown on screen earlier.
5. Decide the `major_id` question (REALDATA-PLAN §8.1) once a second major exists.

## Home page 3D models — rescue status (2026-07-19)
The Higgsfield 3D CDN (`d3u0tzju9qaucj.cloudfront.net`) now returns 403 for
every GLB (images from the same day still serve; even Higgsfield's own
`media_import_url` backend gets 403 — bucket lockdown or lifecycle deletion).
Per file:
- **brain (`b1dccf1c…`) — LOST locally, recoverable only via your Higgsfield
  account.** It is the ONLY model the page actually loads (both hero and
  showcase). Direct download 403; Chrome/Edge/Opera HTTP+SW caches scanned —
  no GLB payloads (caches predate July or evicted); whole-disk `.glb` sweep
  (C:, E:) empty; no alternative URL in git history. **To restore: log into
  higgsfield.ai → your 3D generations (job `aa6079df-67d9-4a49-b44f-68657833cba4`,
  "Image to 3D", 2026-07-03) → download the GLB → save as `assets/3d/brain.glb`.**
  The page already tries that path first and falls back to the original CDN URL.
- dna (`06fca826…`), hero (`cbc70580…`), anatomy (`238c19b3…`) — referenced in
  code but **never loaded** (DNA is built procedurally; the other two are dead
  constants), so nothing visible was lost with them. Their Higgsfield job ids:
  dna `9a2c5688…`, hero `7b429e58…`, anatomy `15a08abf…`.
- three.js 0.160 + all used addons are now vendored at `assets/vendor/three/`
  (importmap rewritten; all 13 files verified serving on localhost) — the page
  has zero external JS dependencies.
- Loader fallback added: if WebGL/three/model init fails, the hero spinner
  fades out after 8s instead of spinning forever.

## Reported issues to fix (surfaced 2026-07-18, from live testing)
A batch found by clicking through localhost — see the consolidated fix prompt.
- ✅ **Admin: manage student course access** — Accounts (already on real
  profiles) now has a per-student "Manage access" panel that grants/revokes a
  subject via the `admin_set_enrollment` SECURITY DEFINER RPC (migration 0021),
  optimistic with rollback (2026-07-19). (M5 interim until real checkout.)
- ✅ **Question Bank — resume shows Incorrect/blank/hidden** — `buildSnapshot`
  now persists `submittedInfo` (snapshot v2) and `loadProgress` restores it, so
  a resumed answered question keeps its correct answer + explanation (2026-07-18).
- ✅ **Question Bank — "Save to my list" doesn't save** — now a real
  `saved_questions` toggle (POST merge-duplicates / DELETE by user+question),
  optimistic with rollback, existing saves loaded on entry (2026-07-18).
- ✅ **Admin: full Course/Subject manager** — the tab is now "Courses": edits
  name/year/discipline/price/active + a new description, reorders via manual
  `sort_order` (migration 0022, honored by Browse/Payment/Create Test/
  ProgramFunnel), and shows live question/topic/lecture counts from
  `subject_stats` (2026-07-19).
- ✅ **Images one-step** — `mcqology_json_to_admin.py` now uploads figures to
  the question-images bucket and writes Storage URLs at convert time (default;
  `--local` for offline), so convert→import carries photos in one step
  (2026-07-19). NOTE: the PDF extractors (`extract_mcq.py`/`split_extract.py`)
  still write local `assets/imported/` paths + need the `upload_images.py` pass.
- ✅ **Legacy external figures** (2026-07-19): all 7 resolved. The 5 osmosis
  ones went to Storage via `upload_images.py` (unwraps the `_next/image` proxy
  → CloudFront); the last 2 got human-sourced replacements — `mcq-53232`
  (Child-Pugh table) via the admin console (`admin/98e37a270e9d36d8.png`) and
  `mcq-8013` (SVT algorithm) as `cardiology/8013-mcq-fig.jpeg`, uploaded and
  serving (HTTP 200). Live image srcs: 208 Storage, 0 external, 0 relative;
  every referenced object verified present in the bucket.
  (`upload_images.py` now also reads the key from `data/imports/keyfile.txt`,
  like the .bat uploader.)

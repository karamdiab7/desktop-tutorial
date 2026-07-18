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

## M2 — Admin dashboard reliability & UX 🟡 (current focus, this session)
Make the owner console solid and organized, not "hazardous".
- ✅ Fix Questions tab horizontal overflow (grid column `min-width:0`)
- ✅ Harden question editor/preview against null-choice-text crash
- ✅ Subject manager upgraded: Pricing tab now edits name/year/price/active,
  sorted by year — catalogue no longer needs a migration to add a subject
  (landed as part of migration 0017's commit, folded in here)
- 🟡 **Fix the question Preview** — crash guarded; needs your visual confirmation
  it now renders correctly (I can't render React in this sandbox)
- 🔴 **"Publish & manage a subject/course" flow** — one place to create a
  subject, set year/discipline/price/active, see its topics + question counts,
  and publish (partially subsumed by the Pricing-tab upgrade above — reassess
  what's left once you've used it)
- 🔴 Create/rename/delete **topics** from the console (not only implicitly on save)
- 🔴 Dashboard information architecture: clearer tabs, consistent headers,
  loading/empty/error states everywhere, no dead demo controls
- 🟡 Questions list: paginated — first 60 rows mount, "Show more" reveals the
  next 60, page window resets on any filter/search/sort/rail change (2026-07-18).
  Sticky filters still to do; virtualization not needed at this scale
- 🔴 Publish workflow: Draft → In review → Published visible & filterable per subject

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
**M1 done. M3 done. M4 essentially done** — every feature page now reads the
live DB (Lectures is an honest "coming soon" by design; Home stays marketing).
**M2 is the active milestone** for admin-console reliability. M5/M6 remain
blocked on your business/infra decisions (payment provider, video host). M7 not
started, though two security fixes already landed: migration 0018 (suspended
flag no longer self-editable) and 0019 (storage policies for question-images).

**Immediate open items:**
1. Re-host the last 9 question figures: `python data/imports/upload_images.py`
   with `SUPABASE_SERVICE_KEY` set (REALDATA-PLAN §9) — the Facebook-CDN URL
   has an expiry token, so soonest is best.
2. Confirm the question Preview renders correctly now (visual check on your end).
3. M2 dashboard work: topics CRUD, questions-list pagination, publish-status
   workflow, IA cleanup.
4. Decide the `major_id` question (REALDATA-PLAN §8.1) once a second major exists.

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
- 🟡 **Legacy external figures** (live DB, 2026-07-19): were 7; the 5 osmosis
  ones are now on Storage (`upload_images.py` unwraps the `_next/image` proxy →
  CloudFront). The last 2 got human-sourced replacements: `mcq-53232`
  (Child-Pugh table) was re-uploaded via the admin console
  (`admin/98e37a270e9d36d8.png`, live) and `mcq-8013` (SVT algorithm) now
  points at `cardiology/8013-mcq-fig.jpeg` — the file is committed under
  `assets/imported/` but **not yet uploaded: run
  `python data/imports/upload_images.py` once (needs service key)** to make it
  load. Live image srcs now: 208 Storage, 0 external, 0 relative; only that
  one object missing from the bucket.

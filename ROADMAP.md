# 777Uni — Roadmap & status (milestones)

Big → small. Each milestone (M-number) is a major deliverable; the checkboxes
are its subtasks. `✅ done` · `🟡 in progress` · `🔴 not started`.
Last updated during the admin-dashboard reliability pass.

---

## M1 — Question bank foundation ✅ (essentially done)
The answer bank + the tools to fill and manage it.
- ✅ Schema: questions / subjects / topics (+ RLS, anti-cheat column lockdown)
- ✅ Admin read/write RPCs: `admin_list_questions`, `admin_upsert_questions`
- ✅ Load all questions — 404 across 7 topics (Rheum 57, Neph 49, Infect 26, GI 87, Cardio 92, Resp 73, Others 20) — *verify Cardiology reached 92*
- ✅ Question images hosted at their referenced path (figures now render)
- ✅ Admin Console question CRUD: create/edit/delete, bulk status/move/delete
- ✅ Explanation blocks: text + image + **table** (inline table editor)
- ✅ Difficulty field, unsaved-changes guard, confirm dialogs, toasts
- ✅ Bulk import page (file → validate → map → publish) wired to DB
- ✅ Reusable importers: `load_questions.py`, `Upload questions.bat`, `Question Import` page

## M2 — Admin dashboard reliability & UX 🟡 (current focus)
Make the owner console solid and organized, not "hazardous".
- ✅ Fix Questions tab horizontal overflow (grid column `min-width:0`)
- 🔴 **Fix the question Preview** (student-preview mode currently broken)
- 🔴 **"Publish & manage a subject/course" flow** — one place to create a
  subject, set year/discipline/price/active, see its topics + question counts,
  and publish. Today subjects are only half-managed via the Pricing tab.
- 🔴 Create/rename/delete **topics** from the console (not only implicitly on save)
- 🔴 Dashboard information architecture: clearer tabs, consistent headers,
  loading/empty/error states everywhere, no dead demo controls
- 🔴 Questions list: pagination or virtualization (400+ rows), sticky filters
- 🔴 Publish workflow: Draft → In review → Published visible & filterable per subject

## M3 — Real data across the whole site 🟡 (started)
Every page reads the DB, no demo arrays.
- ✅ Browse (profile-driven, real subjects + counts)
- ✅ Search (real subjects + live question search)
- ✅ Lectures (honest "coming soon", deferred)
- ✅ `subject_stats` / `topic_stats` views (real counts)
- 🔴 Create Test (needs the attempts model — moves with M4)
- 🔴 Dashboard / Performance / Results / Practice / Saved / My Courses
- 🔴 Seed real universities + majors (Jordanian medical schools)
- 🔴 Auth signup collects university / major / year into the profile

## M4 — Student experience & progress 🔴
The core study loop that produces the "numbers".
- 🔴 Answer submission + attempt tracking (attempts / attempt_items)
- 🔴 Real streaks, accuracy %, per-topic mastery
- 🔴 Saved / flagged questions (saved_questions)
- 🔴 Create Test pools (Unused / Incorrect / Flagged) computed from attempts
- 🔴 Resume in-progress tests (custom_tests)

## M5 — Monetization 🔴 (needs your decisions)
- 🔴 Choose payment provider (Stripe? manual/bank transfer for Jordan?)
- 🔴 `payments` table + checkout (Payment / Paywall pages)
- 🔴 Enrollment on successful payment (enrollments)
- 🔴 Creator `payouts` table + Creator Studio payouts

## M6 — Video lectures 🔴 (deferred until content exists)
- 🔴 Pick video host (Mux / Cloudflare Stream)
- 🔴 Protected streaming + signed URLs, watermarking
- 🔴 Lecture library + player wired to real lectures + progress

## M7 — Launch readiness 🔴
- 🔴 Security review (RLS coverage, key handling, anti-cheat holes)
- 🔴 Performance (image CDN/Storage, pagination, query tuning)
- 🔴 Deploy to a real host + domain (move off localhost)
- 🔴 Backups, monitoring, error reporting

---

## Where we are right now
**M1 done. M2 is the active milestone** (this is the "fix the dashboard" work you
just asked for). M3 is ~40% done. M4–M7 not started; M5/M6 are blocked on your
business/infra decisions (payment provider, video host).

**Immediate next steps (M2):** fix the preview, then build the
"manage a subject/course" view, then the publish workflow + list pagination.

# 777Uni — Demo → Real Data conversion plan

Goal: turn every page from showing hard-coded "design" data into a real,
database-backed, functional site. This doc is the map: what's fake where, which
database table it should come from, whether that table exists yet, and the order
to fix it in.

---

## The headline finding (good news)

**The database is ~80% already designed.** Migrations 0001–0013 already define:
`subjects, topics, questions, lectures, profiles, universities, majors,
enrollments, custom_tests, attempts, attempt_items, saved_questions,
session_progress, trial_usage, trial_seen`.

So most pages don't need new tables — they need **wiring** (read from the table
instead of a hard-coded array) and, in a few cases, **seed data** (the table
exists but is empty).

Only a couple of things are genuinely missing (payments/payouts). See §4.

Three states you'll see flagged per page:
- 🟢 **Real** — already reads/writes Supabase.
- 🟡 **Wire** — the table exists; the page just needs connecting to it.
- 🔴 **Build** — needs a new table (or seed data) *and* wiring.

---

## 1. Page-by-page audit

| Page | State | Fake data shown now | Real source |
|------|-------|---------------------|-------------|
| Admin Console | 🟢 Real | — | questions/subjects/topics/lectures/profiles |
| Question Bank | 🟢 Real | — | questions |
| Question Import | 🟢 Real | — | questions |
| Account | 🟢 mostly | some counters | profiles / attempts |
| Auth | 🟢 Real | — | auth + profiles |
| **Browse** | 🟡 Wire | subject cards, "2,480 live", prices | subjects (+ counts from questions) |
| **Lectures** | 🟡 Wire | lecture list, durations | lectures |
| **Practice** | 🟡 Wire | question sets, progress | questions + attempts + session_progress |
| **Create Test** | 🟡 Wire | subject/topic pickers, sizes | subjects/topics/questions |
| **Results** | 🟡 Wire | score numbers | attempts / attempt_items |
| **Performance** | 🟡 Wire | charts, accuracy % | attempts (aggregated) |
| **Saved** | 🟡 Wire | saved questions | saved_questions |
| **My Courses** | 🟡 Wire | enrolled subjects | enrollments |
| **Dashboard** | 🟡 Wire | streaks, "numbers", recent | attempts / session_progress |
| **Search** | 🟡 Wire | results | questions/subjects/lectures |
| **Home / ProgramFunnel** | 🟡 Wire | "842 students", testimonials | subjects + marketing (some can stay static) |
| **Creator Studio** | 🔴 Build | lectures, **payouts**, student counts | lectures + **payouts (new)** |
| **Payment / Paywall** | 🔴 Build | prices, checkout | subjects prices + **payments (new)** |
| Universities/majors (dropdowns in Auth/Account) | 🟡 Seed | "Cairo University", "University of Jordan" | universities/majors (tables exist, **empty**) |

---

## 1a. Verified wiring status (from code, 2026-07-16)

The §1 audit above is the *planning* view. This section is the **ground truth**,
extracted by grepping every `.dc.html` for actual `RecallAuth.authedFetch('/rest/v1/…')`
calls. Only **6 pages** make live database calls today; the rest are still on
`localStorage`/hard-coded data regardless of what §1 aspired to.

**Pages that actually hit the database:**

| Page | Tables / RPCs called | Operations |
|------|----------------------|-----------|
| Admin Console | `profiles`, `subjects`, `topics`, `questions`, `lectures`, rpc `admin_list_questions` | full CRUD + RPC read |
| Question Import | `profiles`, `subjects`, `topics`, rpc `admin_upsert_questions` | read + insert + RPC write |
| Browse | `profiles`, `subject_stats` (view), `enrollments` | read-only |
| Search | `subject_stats` (view), `enrollments`, `questions` | read-only |
| Question Bank | `session_progress` | read/write/delete |
| Auth | `profiles` | read-only |

**Corrections to §1 (now stale):**
- **Browse** and **Search** are 🟢 Real, not 🟡 Wire — both went live today.
- **Account** makes **zero** data calls (only `RecallAuth.signOut()`); its counters are still fake → 🟡 Wire, not "🟢 mostly".
- **Question Bank** persists progress to `session_progress` but does **not** yet
  fetch questions or grade via `get_question_full` / `submit_answer` — those RPCs
  exist server-side but no page calls them.
- **My Courses, Practice, ProgramFunnel, Payment, Dashboard, Performance, Results,
  Saved, Create Test, Paywall, Creator Studio, Lectures** — all make **0** REST
  calls (still 🟡 Wire / 🔴 Build, confirmed).

**Schema objects defined but not consumed by any front-end call:**
- Tables: `universities`, `majors`, `custom_tests`, `attempts`, `attempt_items`,
  `saved_questions`, `trial_usage`, `topic_stats` (view).
- Feature RPCs built but unwired: `get_question_full`, `submit_answer`,
  `get_lecture_playback`.
- Internal-only (correctly never called from the browser): `set_updated_at`,
  `handle_new_user`, `guard_profile_role`, `current_app_role`, `trial_seen`.

**Verified conversion order** (unwired feature pages, dependency order):
ProgramFunnel (`universities`/`majors`) → Create Test (`custom_tests`) →
Results/Performance (`attempts`/`attempt_items`) → Saved (`saved_questions`) →
wire Question Bank to `get_question_full`/`submit_answer` → Paywall (`trial_usage`).

---

## 2. What's fake that you specifically named

- **Browse page** → hard-coded subject cards + "2,480 live" → build from `subjects` with live question counts.
- **Lectures** → hard-coded list → read `lectures` (already has admin CRUD).
- **Questions** → ✅ already real (that's what we spent today on).
- **Payments** → no table yet → §4.
- **University names** ("Cairo University", "University of Jordan") → tables exist but empty; needs the real Jordanian university/major list seeded.
- **Payouts** → no table yet → §4.
- **Numbers** ("2,480", "842 students", accuracy %, streaks) → almost all are hard-coded literals; each should be a `count`/aggregate query.

---

## 3. Tables that exist but are EMPTY (need real data, not code)

- ~~`universities`, `majors`~~ — ✅ **seeded 2026-07-16** (migration `0016`): University
  of Jordan + Jordan University of Science and Technology (JUST), each with a
  `Medicine` major. Add more universities/majors the same way.
- `lectures` — empty until you add real lectures (admin Lectures tab already writes here).
- `subjects` — ✅ **years 2–4 seeded 2026-07-16** (migration `0017`): Year 2 (HLS,
  MSS, RS), Year 3 (NS, UGS, CVS, GI, Endocrine), Year 4 (Internal Medicine, Surgery,
  Minors). Years 1, 5, 6 intentionally left empty ("soon"). Admin → Pricing now edits
  each subject's **name, year, price, and active** and sorts by year, so the catalogue
  is managed from the Console (no more migrations needed to add subjects).
- `enrollments`, `attempts`, etc. — fill naturally as students use the site; no seeding needed.

---

## 4. Tables that DON'T exist yet (must be created) 🔴

1. **payments / transactions** — one row per purchase: user, subject(s), amount,
   currency, provider (Stripe/Paddle/manual), status, created_at. Powers
   Payment/Paywall history and revenue numbers. Needs a real payment provider
   decision (see §6).
2. **payouts** — creator earnings: creator, period, amount, status, paid_at.
   Powers Creator Studio payouts. Depends on payments existing first.
3. (maybe) **lecture_progress** — if you want "resume lecture at 12:30"; or reuse
   `session_progress`.

---

## 5. Suggested order of work (phased)

**Phase A — Catalogue pages (highest impact, no new tables)**
Browse, Lectures, Create Test, Search. All read existing tables. This makes the
"shopping"/content side real. ~fastest wins.

**Phase B — Student progress (the "numbers")**
Dashboard, Performance, Results, Practice, Saved, My Courses. Wire to
attempts/session_progress/saved_questions/enrollments. Replaces every fake
streak/accuracy/count with a real query.

**Phase C — Seed reference data**
Universities + majors (real Jordanian list). Small but unblocks Auth/Account
dropdowns being real.

**Phase D — Money (needs decisions) 🔴**
Payments + Paywall + Creator payouts. Requires choosing a payment provider and
creating the payments/payouts tables. Do last — it's the biggest and needs your
business decisions.

**Phase E — Marketing polish**
Home/ProgramFunnel testimonials & hero numbers. Some of this is fine to keep as
curated marketing copy; we just flag which numbers are real vs. promotional.

---

## 6. Decisions I need from you (blocks Phase D mainly)

1. **Payments provider?** Stripe is the usual choice; is it available/legal for
   your market (Jordan)? Or manual/bank-transfer approval to start?
2. **Universities/majors** — do you want to give me the real list, or should I
   seed a starter list of Jordanian medical schools you then edit in the console?
3. **Which pages are "real app" vs. "marketing"?** e.g. Home hero stats — real
   or promotional? Testimonials — real or curated?
4. **Priority** — agree with A→B→C→D→E, or reorder? (e.g. if you want Browse +
   Lectures real first for a demo, we do Phase A immediately.)

---

## 7. How each fix will be done (the pattern)

Same proven pattern as the Admin Console/Question Bank:
1. Add an admin editor where the owner creates the real data (most already exist).
2. Replace the page's hard-coded array with a `RecallAuth.authedFetch` read.
3. Replace hard-coded numbers with `count`/aggregate queries (or a small RPC).
4. Keep RLS strict (students read only what they're enrolled in; owner manages).
5. Flag anything that must stay static (pure marketing) explicitly in the page.

Nothing here needs a rebuild — it's wiring + a little new schema for money.

---

## 8. Worked conversion spec — ProgramFunnel (first unwired page)

ProgramFunnel is the `University → Major → Year → Subject` picker modal
(`ProgramFunnel.dc.html`). It currently reads three hard-coded objects — `DATA`
(6 universities + their majors), `YEARS`, and `COURSES` (year → subject list) —
and stores the choice in `localStorage` under `recall-program` and `recall-subject`.

### 8.1 ⚠️ Schema mismatch to resolve first (blocks a truthful wiring)

The funnel is **4 levels deep** (uni → major → year → subject) but the schema is
only **~2.5 levels deep**:

- `universities (id, name, city, country)` — ✅ maps to step 1.
- `majors (id, university_id, name)` — ✅ maps to step 2 (scoped to a university).
- **year** — not a table. `subjects` has a `year int` column. **Decision
  (2026-07-16): Medicine uses a fixed 6-year structure (Year 1–6)** that the funnel
  always shows; the subject step then reads `subjects WHERE year = N` (a year may be
  empty until its subjects are seeded — today only Year 4 has any).
- `subjects (id, name UNIQUE, discipline, year, price…)` — here's the gap:
  **subjects have no `major_id` and no `university_id`.** A subject's name is
  globally unique and it carries only `year` (int) and `discipline` (text).

**Consequence:** as the schema stands, every major at every university would show
the *same* subject list for a given year (filtered only by `year`/`discipline`).
The funnel's "major" step would be cosmetic. Two ways forward:

- **(a) Accept global-by-year subjects** — simplest. Steps 1–2 come from
  `universities`/`majors` (real), step 3 is `DISTINCT subjects.year`, step 4 is
  `subjects WHERE year = ?`. Major is collected for the profile but doesn't
  filter subjects. Good enough if your catalogue is genuinely shared across
  majors (common for pre-clinical years).
- **(b) Scope subjects to major/discipline** — add `major_id uuid references
  majors(id)` (or a `subjects_majors` join table if a subject spans majors) so
  the funnel's major step actually narrows the list. More correct long-term;
  needs a migration + admin UI change. Recommend (a) now, (b) when a second
  major's catalogue diverges.

### 8.2 ID vs name handoff

The funnel stores **display names** (`recall-subject = "Internal Medicine"`), but
the live pages key off **`subject_id` UUIDs** (Browse/Search read
`enrollments.subject_id`, Question Bank uses `subject_id`). When wiring, store the
UUID alongside the name so downstream pages can match without a name lookup:
`recall-program = { university_id, major_id, year, subject_id, subject_name }`.

### 8.3 The wiring (follows the §7 pattern)

1. Seed `universities` + `majors` first (Phase C) — the funnel is empty until then.
2. Replace `DATA`/`YEARS`/`COURSES` with three `authedFetch` reads, lazily per step:
   - uni: `/rest/v1/universities?select=id,name&order=name` (name only — no city/meta)
   - major: `/rest/v1/majors?university_id=eq.<id>&select=id,name&order=name`
   - year: `/rest/v1/subjects?select=year&order=year` (distinct client-side) — or a
     `year_label` lookup if you keep "Final year" style labels.
   - subject: `/rest/v1/subjects?year=eq.<n>&active=eq.true&select=id,name&order=name`
     (add `&major_id=eq.<id>` if you take option (b)).
3. Keep the `registeredOnly` mode: intersect the subject step with the student's
   `enrollments` (`/rest/v1/enrollments?user_id=eq.<uid>&select=subject_id,status`)
   instead of the current `recall-courses` localStorage set.
4. Store both id + name in `recall-program`/`recall-subject` (§8.2).
5. Empty-state and loading: the modal must handle "no universities seeded yet"
   gracefully (today it always has 6 hard-coded ones).

### 8.4 Blockers
- ~~Needs `universities`/`majors` **seeded**~~ — ✅ done (migration `0016`): 2 unis + Medicine.
- ~~Year model decision~~ — ✅ fixed 6 years (Year 1–6), see §8.1.
- **Still open:** §8.1 (a) vs (b) — whether `subjects` gets a `major_id` so the major
  step filters subjects. Deferred until a second major's catalogue diverges; go with
  (a) global-by-year for now.
- ~~**Not yet done:** ProgramFunnel is still unwired~~ — ✅ **wired 2026-07-16.**
  `DATA`/`YEARS`/`COURSES` removed; the modal now loads `universities`, `majors`,
  `subject_stats`, and the student's `enrollments` in one `authedFetch` batch
  (Browse's `load()` pattern), took option **(a)** global-by-year, and stores the
  `subject_id`/`university_id`/`major_id` ids alongside the display names in
  `recall-program` + a new `recall-subject-id` (§8.2). `recall-courses` is no longer
  read — the registered-subject shortcuts come from live `enrollments`. Loading,
  signed-out, error, and empty-catalogue states added. **Still deferred:** §8.1
  (a) vs (b), unchanged.

---

## 9. Question figures — move to Supabase Storage 🟡 (one command left)

**Reality check (DB queried 2026-07-17):** the §9 premise was stale — the
earlier `upload_images.py` fix (`4b852c9`) already did most of the migration
into the existing public **`question-images`** bucket (kept; no second
`question-media` bucket). `questions.image` is empty on all 392 rows; figures
live only in `explanation_blocks`. Of its **200 image blocks**:
- **191** already point at Storage ✅
- **7** still hot-link external hosts (osmosis ×5, ahajournals, an *expiring*
  Facebook CDN URL) 🔴
- **2** still relative (`assets/imported/q4_fmf.png`, `q5_oa.png`) — they were
  missed because the script only indexed `data/imports/assets/` (228 files),
  not repo-root `assets/imported/` (230) 🔴

**Done 2026-07-17:**
- `upload_images.py` now indexes **both** asset roots, so the 2 missed files
  (and any future `assets/imported/` figures) upload on the next run.
- **Migration `0019` (applied live):** `storage.objects` had *zero* policies —
  browser uploads were impossible. Now: admin-only INSERT/UPDATE/DELETE on
  `question-images` (`current_app_role() = 'admin'`), read for all. Verified:
  anon POST → 403 RLS; public URL fetch → 200 straight from Supabase, no repo
  server involved.
- `RecallAuth.uploadImage(fileOrDataUri, prefix)` added to
  `supabase-client.js` — SHA-256-named, content-addressed, upserts to the
  bucket, returns the permanent public URL.
- **Admin Console** stem + explanation image pickers now upload on pick/drop
  and store the URL (base64 never reaches the DB; failures toast).
- **Question Import** hosts any `data:` URI (stem or explanation block) on
  Storage at publish time, deduped, before `admin_upsert_questions`.

**Remaining — needs your service key (one command, idempotent):**
```
set SUPABASE_SERVICE_KEY=<service_role key>
python data/imports/upload_images.py
```
This uploads the 2 missed files, re-hosts the 7 external hot-links, and
rewrites those 9 srcs in the DB. Expected end state: 200/200 image blocks on
Storage, 0 external, 0 relative. Do the Facebook one soon — its URL carries an
expiry token.

**Tradeoff (unchanged):** the bucket is public-read; SHA names make URLs
impractical to guess, but anyone holding a URL can fetch that figure even
before answering (explanation images are otherwise content-protected). Move to
signed URLs if that ever matters. `assets/imported/` stays in the repo as
backup only.

# 777Uni — Developer Handoff

This is a fully-designed, click-through prototype (Cupertino-style design system) for a medical-exam-prep
platform. Every page is a standalone HTML file (`*.dc.html`) that runs entirely client-side — there is
**no backend**. All "persistence" is `localStorage`/`sessionStorage` under a `recall-*` key namespace,
acting as a stand-in for real API calls. This doc tells you exactly what to replace with what.

The fastest path: stand up Supabase (Postgres + Auth + Storage), then swap each `localStorage.getItem` /
`setItem` call below for a real fetch/query at the same call site. The state shapes below are your schema.

## Page inventory

| File | Purpose |
|---|---|
| `Home.dc.html` | Public marketing homepage (hero, pricing, testimonials) |
| `Auth.dc.html` | Sign in / sign up (student or creator) |
| `Dashboard.dc.html` | Student home after login |
| `Browse.dc.html` | University → major → year picker, browse subjects |
| `My Courses.dc.html` | Student's unlocked subjects (question bank + lecture access) |
| `Practice.dc.html` | Practice hub: resume blocks, manual test builder, saved/flagged |
| `Question Bank.dc.html` | The actual test-taking runtime (this is the core product surface) |
| `Create Test.dc.html` | (legacy) test setup — superseded by Practice's inline builder |
| `Results.dc.html` | Post-test score screen, reads what Question Bank saved |
| `Performance.dc.html` | Aggregate analytics across all finished sets |
| `Saved.dc.html` | Flagged + bookmarked questions with notes |
| `Lectures.dc.html` | Video lecture library + protected player |
| `Search.dc.html` | Global subject search |
| `Payment.dc.html` | Per-subject subscription checkout |
| `Account.dc.html` | Profile settings |
| `Creator Studio.dc.html` | Creator dashboard: publish lectures, group into subjects, earnings |
| `Admin Console.dc.html` | Owner console: question CRUD, content, account management |
| `AppHeader.dc.html` | Shared nav (imported by every logged-in page) |
| `ProgramFunnel.dc.html`, `Paywall.dc.html` | Shared modals for choosing university/year and paywalling locked subjects |

## `localStorage` keys (the entire "API surface" today)

Replace every one of these with a real table/endpoint. Shape shown as the JSON currently stored.

### Identity / session
- **`recall-signed-in`** — `"1"` | absent. → becomes a real auth session (Supabase Auth).
- **`recall-role`** — `"guest" | "student" | "creator" | "creator-pending" | "admin"`. → a `role` column on the `users` table, or Supabase custom claims.
- **`recall-return`** — page to redirect to after sign-in. → keep as a client-side redirect param, no DB needed.
- **`recall-profile`** — `{ name, email }`. → `users` table row.

### Student program / enrollment
- **`recall-program`** — `{ uni, major, year }` chosen in the Browse/ProgramFunnel flow. → `users.university_id`, `users.major`, `users.year` (foreign keys to a `universities`/`majors` lookup table).
- **`recall-courses`** — array of subject names (or `{name}` objects) the student has unlocked for **question bank** access. → an `enrollments` table: `(user_id, subject_id, product='qbank', expires_at)`.
- **`recall-lecture-courses`** — same shape, but for **lecture** access (kept deliberately separate — a student can own one without the other). → same `enrollments` table with `product='lectures'`.
- **`recall-pay-subject`** — the subject the user clicked "Buy" on, read by `Payment.dc.html` to preselect it. → just a query param/router state once there's a real router.

### Question bank runtime & progress
- **`recall-subject`** — the subject currently being practiced/watched. → route param (e.g. `/practice/:subjectId`).
- **`recall-qbank-progress`** — `{ [subjectName]: { [blockIndex]: questionsAnsweredCount } }`. → an `attempts` table aggregated per `(user_id, block_id)`, or a materialized `progress` view.
- **`recall-custom-tests`** — array of manually-built tests: `{ id, subject, topics[], count, mode, pool, done, created }`. → a `custom_tests` table (`user_id, subject_id, topics jsonb, question_count, mode, pool, created_at`) + a `custom_test_progress` counter.
- **`recall-trial-used`** / **`recall-signed-in`** gate the **30-question free trial** on locked subjects (see Question Bank.dc.html `TRIAL_LIMIT`). → `trial_usage` table: `(user_id, subject_id, questions_used)`, capped server-side (don't trust the client for this in production).
- **`recall-last-set`** — the summary Question Bank writes when the student clicks **Finish set**; Results.dc.html reads it: `{ subject, total, answered, correct, flagged, timeSec, when, mode, items[] }` where each `item` is `{ topic, status: 'correct'|'incorrect'|'unanswered', flagged, letter, correctLetter }`. → an `attempts` row (`user_id, subject_id, block_id, score, duration_sec, created_at`) + child rows in an `attempt_items` table (one per question answered, for the per-topic breakdown).
- **`recall-set-history`** — append-only array (capped at 50) of past `recall-last-set`-shaped summaries, consumed by `Performance.dc.html` to compute accuracy/percentile/topic weakness. → just query the `attempts`/`attempt_items` tables directly; no client-side history array needed once there's a DB.
- **`recall-saved-notes`** — `{ [questionId]: { subject, note, ... } }`, the student's flagged/bookmarked questions with personal notes. → a `saved_questions` table: `(user_id, question_id, note, flagged_at)`.
- **`recall-saved-cleared`** — array of subject names the student has "reset" (clears their saved/flagged for that subject only — see the reset feature in Practice). → just `DELETE FROM saved_questions WHERE user_id=? AND subject_id=?` — no need for a cleared-list once it's real deletes.

### Creator Studio
- **`recall-role`** — `'creator'` (approved) vs `'creator-pending'` (applied, awaiting owner approval) vs student/guest. → same `users.role`, plus an `applied_at`/`approved_at` timestamp.
- Creator's lectures/subjects are currently **hardcoded demo data** in `Creator Studio.dc.html` (`this.LECTURES`, `this.SUBJECTS`) — not yet wired to any localStorage key. → `lectures` table (`creator_id, title, subject_id, topic, status: draft|in_review|published, video_url, duration_sec`) and a `subjects` table for the playlists creators build (`creator_id, name, discipline, year, price_cents, billing_cycle`).

### Admin Console
- **`recall-admin-questions`** — array of `{ id, stem, subject, topic, difficulty }`, edited via the Admin Console's question editor. → the real **`questions`** table. This is the one the whole product hangs off — see below.
- **`recall-admin-accounts`** — array of `{ name, meta, role, active }` for the account-management tab. → `users` table, filtered/joined with `enrollments`.

## The core data model to design first

Everything above collapses into a handful of real tables:

```
universities (id, name, city, country)
majors (id, university_id, name)
subjects (id, name, discipline, year, creator_id, price_cents, billing_cycle)  -- the purchasable "playlist"
topics (id, subject_id, name)                                                  -- e.g. "ECG interpretation"
questions (id, subject_id, topic_id, stem, choices jsonb, correct_letter, explanation, difficulty)
lectures (id, subject_id, topic_id, creator_id, title, video_url, duration_sec, status)
users (id, email, role, university_id, major_id, year, name)
enrollments (id, user_id, subject_id, product: 'qbank'|'lectures', expires_at)
custom_tests (id, user_id, subject_id, topics jsonb, question_count, mode, pool, created_at)
attempts (id, user_id, subject_id, block_id, custom_test_id nullable, score, duration_sec, created_at)
attempt_items (id, attempt_id, question_id, topic_id, status, selected_letter, flagged)
saved_questions (id, user_id, question_id, note, flagged_at)
trial_usage (id, user_id, subject_id, questions_used)
```

## Gated pages / role checks to reimplement server-side

Client-side role checks (`localStorage.getItem('recall-role')`) are for demo purposes only — anyone can
open devtools and set `recall-role` to `admin`. Before going live:
- **`Admin Console.dc.html`** — gate must move to a real server-side check (Supabase RLS policy on the
  `questions`/`users` tables, keyed off `auth.uid()`'s role).
- **`Creator Studio.dc.html`** — same; a `creator-pending` account should not be able to call any
  "publish" endpoint until an admin flips their status.
- **Question Bank's 30-question trial cap** — must be enforced server-side (increment
  `trial_usage.questions_used` in the same transaction as recording the attempt), not just trusted from
  the client's `recall-trial-used` counter.

## Payment
`Payment.dc.html` is a fully designed per-subject subscription checkout UI (monthly/weekly billing toggle,
bundle discount, promo code) but has **no real payment processor wired in** — "Pay" just simulates
success. Wire it to **Stripe Billing** (subscriptions map naturally to the per-subject/per-cycle model
already designed) or Apple Pay via Stripe's Payment Request Button (the UI already advertises Apple Pay).

## Suggested build order
1. Supabase project → run the schema above → Auth (email/password + roles).
2. Wire `Auth.dc.html` to real sign-up/sign-in; replace `recall-signed-in`/`recall-role`.
3. Wire `Browse.dc.html` + `ProgramFunnel.dc.html` to real `universities`/`majors` tables; replace `recall-program`.
4. Wire `Payment.dc.html` to Stripe; on success, insert into `enrollments`; replace `recall-courses`/`recall-lecture-courses`.
5. Build the `questions` table + admin CRUD (Admin Console already has the UI — just point its save/delete at Supabase instead of `localStorage`).
6. Wire `Question Bank.dc.html`'s answer/submit/finish flow to insert `attempt_items`/`attempts` instead of `recall-last-set`/`recall-set-history`.
7. Wire `Performance.dc.html` and `Results.dc.html` to query those tables instead of reading the history array.
8. Creator Studio + lecture upload/hosting (consider Mux or Cloudflare Stream for the protected-playback requirements already designed into `Lectures.dc.html` — watermarking, expiring links, device limits).

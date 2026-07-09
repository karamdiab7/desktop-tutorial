# 777Uni — Backend Build Brief (for Claude Code)

**Read this first, then `HANDOFF.md` and `IMPORT-GUIDE.md` in this same folder.**
This document is the build order. The other two are the reference detail.

---

## 0. What this project is

777Uni is a **university-exam-prep web app** for medical/health students. The frontend is
already built and working as a set of HTML "Design Components" (`*.dc.html`) in this folder.
Everything currently persists to the browser's `localStorage` under `recall-*` keys — there is
**no server, no database, no real auth, no payments yet.** Your job is to build that backend and
swap the `localStorage` reads/writes for real API calls, **without changing the look or the flows.**

Do NOT redesign the UI. Treat the `.dc.html` files as the source of truth for behaviour and shape.

---

## 1. Recommended stack (change only with a good reason)

- **Database + Auth + Storage:** Supabase (Postgres + Row Level Security + Storage buckets).
- **Payments/subscriptions:** Stripe (per-subject subscriptions, monthly & weekly prices).
- **Protected video:** Mux or Cloudflare Stream (signed playback URLs — never raw MP4s).
- **Hosting:** Vercel or Netlify for the static frontend; Supabase edge functions / a small
  Node service for Stripe webhooks.

Rationale: the current data shapes map 1:1 onto Postgres tables, and RLS gives per-student
data isolation with almost no server code.

---

## 2. Build in this order (milestones)

### M1 — Database schema
Create these tables (full column detail in `HANDOFF.md`). Minimum viable set:

- `universities`, `majors`, `years` (the Browse hierarchy) — or collapse into a `courses` table
  with `university`, `major`, `year`, `subject` columns.
- `subjects` — id, name, university/major/year refs, `price_monthly`, `price_weekly`, `active`.
- `questions` — **this is the core table. It maps 1:1 to the admin question schema (see §4).**
- `lectures` — id, subject_id, title, topic, duration, video_id (Mux/Stream), status.
- `profiles` — extends Supabase `auth.users`: display name, university, major, current_year, role.
- `enrollments` — user_id, subject_id, status, `expires_at` (subscription period end).
- `attempts` — user_id, question_id, chosen_letter, correct (bool), seconds, flagged (bool), created_at.
- `saved_questions` — user_id, question_id, note (text).
- `test_sets` — user_id, subject, topics[], mode, size, progress, status (in-progress/completed).

Add RLS: a student may read only `questions` for subjects they're enrolled in (plus the free-trial
allowance, see §5), and read/write only their own `attempts`, `saved_questions`, `test_sets`,
`enrollments`, `profile`.

### M2 — Auth + roles
Three roles on `profiles.role`: `student` (default), `creator`, `admin`.
The frontend already gates pages on these via `localStorage['recall-role']` — replace that read
with the authenticated user's role. Gated pages: **Admin Console** (`admin`), **Creator Studio**
(`creator`/`admin`).

### M3 — Wire the frontend to the API
Replace each `recall-*` localStorage access with a Supabase call. `HANDOFF.md` lists **every key,
the file it lives in, and its data shape.** The important ones:

- `recall-admin-questions` → `questions` table (Admin Console CRUD + Question Bank read).
- `recall-last-set` → write an `attempts` batch on "Finish set"; Results reads it back.
- `recall-progress` / block progress → `test_sets` + `attempts`.
- `recall-courses` / `recall-program` → `enrollments` + `profile`.
- `recall-saved` / flags → `saved_questions` + `attempts.flagged`.
- `recall-role` → `profiles.role`.

Keep the exact same object shapes the components expect so the UI doesn't change.

### M4 — Question import pipeline (see §4 and `IMPORT-GUIDE.md`)
Build a real importer: accept a JSON file (the schema in `IMPORT-GUIDE.md`), validate, upload any
figures to Supabase Storage, rewrite image fields to the hosted URLs, and insert into `questions`.
The frontend `Question Import.dc.html` already parses & validates this JSON client-side and converts
it to the admin schema — reuse that converter logic server-side or call an insert endpoint from it.

### M5 — Payments
Stripe products = subjects; two prices each (monthly, weekly). On successful checkout webhook,
create/update an `enrollment` row with `expires_at`. The paywall/lock logic already exists in the
UI (`Paywall.dc.html`, locked states) — point it at `enrollments` instead of `recall-courses`.

### M6 — Protected video
Store only a `video_id` per lecture. Generate short-lived signed playback URLs server-side, gated
by enrollment. The player (`Lectures.dc.html`) already has a protected/fullscreen shell.

---

## 3. The PDF/screenshot → questions workflow the owner wants

The owner will hand you a **PDF (or screenshots) containing questions** — each with the question,
answer, explanation, why the other choices are wrong, and support images.

Your task when given that PDF:
1. Extract every question into the JSON schema in `IMPORT-GUIDE.md` (one object per question).
2. If the PDF is scanned (images, not selectable text), OCR it — and **always cross-check the
   correct-answer letter against the answer key**; that is the one field extraction gets wrong.
3. Extract embedded figures to image files, upload to Supabase Storage, and put the resulting URLs
   in `stemImage` / `explanationImages`.
4. Insert into the `questions` table (via M4 importer). Work in batches of ~50 and report a
   per-batch summary (count, subjects/topics touched, any questions you couldn't parse) so the
   owner can verify before publish.

Never guess a correct answer. If a question is ambiguous, mark it `status: "Draft"` and flag it
for human review rather than publishing it.

---

## 4. Question schema (the contract)

Import/friendly shape (what the PDF extraction should produce — see `IMPORT-GUIDE.md`):

```json
{
  "subject": "Cardiovascular System",
  "topic": "Ischaemic heart disease",
  "stem": "A 67-year-old man presents with…",
  "question": "Which coronary artery is most likely occluded?",
  "choices": [
    { "text": "Left anterior descending" },
    { "text": "Right coronary artery", "correct": true, "why": "" },
    { "text": "Left circumflex", "why": "The circumflex produces lateral changes (I, aVL, V5–V6)." }
  ],
  "explanation": ["Paragraph one…", "Paragraph two…"],
  "whyNot": { "A": "The LAD supplies the anterior wall…", "C": "…" },
  "stemImage": "https://…/ecg.png",
  "explanationImages": ["https://…/coronary-map.png"],
  "status": "Published"
}
```

Admin internal shape (what the app stores — the DB `questions` row should hold this or map to it):

```json
{
  "id": "11427",
  "subject": "Cardiovascular System",
  "topic": "Ischaemic heart disease",
  "status": "Published",
  "stem": "…",
  "choices": [ { "letter": "A", "text": "…" }, { "letter": "B", "text": "…" } ],
  "correct": "B",
  "image": "",
  "explanationBlocks": [ { "type": "text", "value": "…" }, { "type": "image", "value": "https://…" } ],
  "wrongWhy": { "A": "…", "C": "…" }
}
```

`Question Import.dc.html` contains a `convertOne()` function that turns the friendly shape into the
admin shape (assigns letters, resolves the correct letter, folds explanation + images into
`explanationBlocks`, maps `whyNot`/per-choice `why` into `wrongWhy`). Reuse its rules exactly.

---

## 5. Business rules to preserve

- **Per-subject subscriptions.** A student buys access to individual subjects, not the whole site.
  Monthly and weekly prices per subject (weekly for exam-crunch periods).
- **Free trial:** 30 free questions on a locked subject, **sign-in required**; after that it hard-gates
  to the paywall. (Currently tracked in `localStorage`; move the counter server-side per user+subject.)
- **Enrollment expiry:** access ends at `expires_at`; show the expiry date in My Courses / Account.
- **Recommendations** should be filtered by the student's university + current year.
- **Question Bank is a pure runtime** — subjects/topics are chosen in Practice / Create Test; landing
  there with nothing selected redirects to Practice. Don't reintroduce a subject picker there.

---

## 6. Definition of done

- A student can sign up, get recommended subjects for their university/year, start a 30-question free
  trial, subscribe to a subject (Stripe), practise real questions from the DB, flag/save with notes,
  finish a set, and see Results computed from their own attempts — all persisted server-side and
  visible across devices.
- An admin can log in, CRUD questions (with images + explanations + why-wrong), manage subjects/
  pricing/lectures, and run a PDF/JSON import.
- A creator can publish lectures grouped into subjects.
- No `recall-*` localStorage key remains as a source of truth (fine to keep as a cache).

Ask the owner before changing any pricing, copy, or flow. Keep the frontend visuals identical.

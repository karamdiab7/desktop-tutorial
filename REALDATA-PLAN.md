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

- `universities`, `majors` — seed with the real Jordanian universities + medical majors/years.
- `lectures` — empty until you add real lectures (admin Lectures tab already writes here).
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

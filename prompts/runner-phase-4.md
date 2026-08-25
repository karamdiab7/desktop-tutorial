# Phase 4 — the sign-in funnel, offline payments, and the pages that lie

> **STATUS BOARD — read this first, then the plan below.**
>
> Everything below the status board is the researched plan, agreed with the
> owner on 25 August 2026. The decisions in it were made by the owner and do
> **not** need re-asking.
>
> | Phase | State |
> |---|---|
> | **0 — repo/DB drift on `reset_progress`** | ✅ **DONE** — `0050_reset_functions_sync.sql`, applied and verified byte-identical |
> | **1.1 — header: real initials / Sign in / Sign out** | ✅ **DONE** — verified live in Chrome |
> | **1.3 — `?next=` return-to-destination** | ✅ **DONE** — `tools/test-auth-next.js`, 26 cases |
> | **1.2 — the 8 signed-out dead ends** | ⬜ **NEXT** |
> | **1.4 — signup: phone + two steps** | ⬜ not started |
> | **1.5 — `admin_set_role` + role dropdown** | ⬜ not started |
> | **2 — course requests, CliQ, admin inbox** | ⬜ not started |
> | **3 — Practice: the ✕ and the fake progress bar** | ⬜ not started |
> | **4 — Performance** | ⬜ not started |
> | **5 — Create Test cap + reset filters** | ⬜ not started |
>
> **Phase 4's diagnosis is now confirmed on screen.** Signed in, Performance
> shows "Across 1 answered question · 1 set" and "Questions done: 1" in its
> headline tiles, while the table below sums to 27 done and the card beside it
> reads "14 questions you are getting wrong". One page, three totals — the
> tiles read `attempts` (finished sets only), the table reads the live view.
>
> ## Operational notes for whoever picks this up
>
> * **Deploy:** pushes to `main` do **not** reliably trigger a Cloudflare build.
>   Trigger one with `POST /accounts/{id}/pages/projects/777uni-app/deployments`.
>   See `deploy/README.md`.
> * **Pushing:** `git push origin main` pushes the *stale local* `main` and
>   exits 0 doing nothing. Always `git push origin HEAD:main` and then compare
>   `git rev-parse --short HEAD origin/main`.
> * **`?v=` is at `20260825b`.** Bump it whenever `shell.js`, `support.js`,
>   `supabase-client.js` or `image-slot.js` changes — they are served
>   `immutable` for a year.
> * **Owner still owes:** rotate the `service_role` key; enable leaked-password
>   protection. Both one dashboard toggle.

---

## Context

The site is live at https://777uni-app.pages.dev with a working database. What is
missing is the path a student actually walks: **find it → sign up → try it → pay
→ get access.** That path is broken at nearly every step, and several pages state
things that are not true.

The headline defect is small and everywhere: `AppHeader.dc.html:80` renders the
hard-coded string **`AM`** — the initials of "Alex Morgan", a demo persona — as an
avatar on all 15 pages carrying the header, signed in or not. The header never
calls `RecallAuth.isSignedIn()`, and offers **no way to sign in and no way to sign
out**. `RecallAuth.signOut()` is reachable from exactly one place in the entire
app: `Account.dc.html:229`.

Three more, each verified in code:

- **8 signed-out dead ends.** Performance, Saved, Create Test, My Courses,
  Browse, Search, Results, Lectures and the Paywall give a signed-out visitor no
  route to `Auth.dc.html`. Four print *"Sign in to…"* as inert text next to a
  header offering no way to do it.
- **The payment button already lies.** `Payment.dc.html:286-293` — `pay()` is
  `this.setState({ paid: true })`. The button reads *"Request activation"*, the
  banner *"Request noted"*. Nothing is sent, stored, or seen by anyone.
- **Two pages report numbers that are not measured.** Practice's block card
  counts lifetime history ∩ pool, so a revision block is born "53 / 53 ·
  Completed" before it is opened. Performance's **"Predicted score"**
  (`Performance.dc.html:333`) buckets lifetime accuracy into a letter grade and
  captions it *"On current trajectory"* — **no trajectory is computed.**

**Outcome:** a student signs up with a phone number, tries 30 free questions,
requests a course, pays by CliQ, and is activated by you in one click — and every
number shown is one they earned.

---

## Decisions made

| | |
|---|---|
| Header, signed out | **"Sign in"** only |
| Free trial | Sign-in stays the hard gate; 30 questions, already server-enforced |
| Signup | **Two steps** — account (name, email, phone, password), then program |
| Phone | **Required**, Jordan format, no SMS verification |
| Plans | **Admin-editable table** — name, duration, price |
| Currency | **JOD** everywhere |
| Payment proof | CliQ alias + amount; student attaches **screenshot or sender name** |
| On approve | **Auto-enroll**, expiry from the plan |
| Roles | **student ↔ creator only.** `admin` stays database-only |
| On expiry | Keep all data, hide behind a renew prompt |

---

## Phase 0 — Fix the repo/database drift FIRST

**`supabase/migrations/0038_reset_progress.sql` declares a 4-argument
`reset_progress`. The live database has 5.** Confirmed directly against
`pg_proc`:

```
deployed: reset_progress(p_subject_id uuid, p_topics text[],
                         p_include_tests boolean, p_include_saved boolean,
                         p_include_mistakes boolean)
on disk:  ...(p_subject_id, p_topics, p_include_tests, p_include_saved)
```

`shell.js:985` sends all five. Production was patched out-of-band and the
migration was never updated, so **the repo cannot rebuild production** — a clean
`supabase db reset` ships the 4-arg version and every reset fails with PGRST202.

Nothing else in Phase 5 is safe to build on top of this. Bring `0038` back in
sync (as a new forward migration, not by editing history) before touching reset.

---

## Phase 1 — The auth funnel

### 1.1 The header — `AppHeader.dc.html`

Replace the hard-coded `AM` at `:80`. Read real auth state, not
`localStorage['recall-role']` — which `Admin Console.dc.html:1396-1401` already
documents as untrustworthy and which the header alone still trusts.

- Signed out → **"Sign in"**, carrying the current page as return destination.
- Signed in → real initials. **Reuse `Account.dc.html:242`**, do not write a
  third copy (`shell.js:1142` is already a second, for subject branding).
- Add **Sign out** to the header menu.
- Fix the dead branch at `:208-215`: `showStudio` is `role === 'creator'` only,
  so a `creator-pending` user gets no Creator Studio link despite the label
  logic computing a "pending" variant for them.

### 1.2 Kill the dead ends

Real sign-in routes on `Performance.dc.html:352`, `Saved.dc.html:608`,
`Create Test.dc.html:399`, `My Courses.dc.html:258`, plus `Browse.dc.html` and
`Search.dc.html` (silent today) and `Paywall.dc.html` (sends a signed-out
visitor to checkout rather than sign-in).

`Results.dc.html:167-196` differs: signed out it renders the stale
`recall-last-set` from localStorage with no indication. It must say so.

### 1.3 Return-to-destination

`Auth.dc.html` has no `?next=`. The only mechanism is
`localStorage['recall-return']`, written by one caller
(`Question Bank.dc.html:1467`); every other entry point dumps the student on the
Dashboard. Add `?next=` **validated against an allowlist of app pages** so it
cannot become an open redirect.

### 1.4 Signup — phone, two steps

- **Migration:** add `phone text` to `profiles` (`0001:58-69`). No phone column
  exists anywhere today.
- Step 1: name, email, **phone**, password. Step 2: university, major, year
  (columns already exist) — this drives recommendations.
- Jordan validation (`+962` / `07XXXXXXXX`), stored normalised.
- **Fix the `org` bug:** collected at `Auth.dc.html:77-82`, never sent (`:160`
  passes only `name` and `wants_role`). Wire it or drop it.
- **Remove the OAuth buttons** (`:107-108` → `ssoComingSoon` at `:226`) until
  they are real. Two dead buttons above the live one cost signups.

### 1.5 Roles in the Admin Console

- **New RPC `admin_set_role(p_user_id uuid, p_role text)`** — security definer,
  admin-guarded, **rejecting `'admin'` as a target**. Today role changes are a
  raw PostgREST PATCH (`Admin Console.dc.html:2288`) and the only transition
  offered is `creator-pending → creator` (`:2281-2295`).
- Role dropdown per Accounts row (`:524-577`).
- **Fix:** `ROLE_UI` (`:1506`) has no `admin` entry, so **admin accounts display
  as "Student"**.
- The `guard_profile_role()` trigger (`0018:7-23`) already blocks
  self-promotion; this is its admin-side counterpart and does not weaken it.

---

## Phase 2 — Course requests, CliQ, admin inbox

### 2.1 Schema

**`plans`** — `id, name, days int, price_fils int, active bool, sort int`
(`fils` = JOD minor units, matching the `price_cents_*` integer convention at
`0001:41-42`).

**`course_requests`** — model on **`question_reports` (`0042`)**, the only
request-shaped table in the schema, which gets the RLS exactly right:
`insert own`; `read own OR admin`; **`update` admin-only with a column-scoped
grant** (`0042:67`); **no delete** — *"a request that can be withdrawn silently
is a request an admin cannot rely on having seen"* (`0042:47-50`).

Columns: `user_id, subject_id, plan_id, amount_fils, reference,
proof_url, sender_name, status ('pending'|'approved'|'rejected'), created_at,
resolved_at, resolved_by`. Require `proof_url` **or** `sender_name`.

**Do not** add `'pending'` to `enrollments.status`. That column is unconstrained
text (`0001:116-126`) and the lock predicate is **copy-pasted in seven places** —
a `'pending'` value would pass the database and read as *locked* everywhere.

### 2.2 Payment proofs need a PRIVATE bucket

`RecallAuth.uploadImage()` (`supabase-client.js:149-167`) **cannot be reused** —
it hardcodes `question-images` and returns a `/object/public/` URL. Migration
0019's own comment records the tradeoff: *"anyone holding a URL can fetch that
image."* For a bank screenshot — names, account numbers, amounts — that is not
acceptable. Build a private `payment-proofs` bucket: insert only under the
student's own uid prefix, **no public read**, admin views via short-lived signed
URLs.

### 2.3 Student flow

Paywall/Payment → subject + plan → confirm → screen shows **your CliQ alias, the
amount in JOD, and a short reference** (`R-4F21`) → student transfers → uploads
screenshot **or** types sender name → request filed.

`Payment.dc.html:286-293` becomes a real insert. `Paywall.dc.html` fetches the
weekly price at `:59` and **never renders it** (`:71`, `:76-77` read only
`monthly`) and hardcodes *"per month · cancel anytime"* — replace with the plan
picker. Currency `'$'` (`Paywall.dc.html:64`, `Payment.dc.html:246`) → JOD.

### 2.4 Admin inbox

New **Requests** tab: one entry in `NAV` (`Admin Console.dc.html:2479-2491`),
one `<sc-if>`, one `tabRequests` line at `:3022`.

**Approve reuses what exists.** `setEnrollment(userId, subjectId, grant,
expiresAt)` (`:2328-2348`) already does an optimistic flip with rollback and
toast, and `accessExpiry()` (`:2317-2327`) already stacks extensions on remaining
time rather than shortening. Approving calls it with the plan's duration. An
Overview pending-count card copies the *"Access expiring soon"* panel
(`:199-214`) in shape.

`question_reports` has **no admin write RPC** — the resolve path is new here, not
copied.

---

## Phase 3 — Practice blocks

### 3.1 The `✕` destroys work with no warning

`Practice.dc.html:178` → `deleteTest()` (`:521-538`). A 12px `✕` inside a card
whose whole surface is "Resume" fires two DELETEs with no confirm, no undo, no
toast. It destroys the `custom_tests` row including **`pool`** — the exact
question set and order, irrecoverable for a revision block computed once at build
time — and the `session_progress` snapshot: **every letter picked**, flags,
per-question seconds, and position. It also orphans
`localStorage['recall-progress:test:<id>']`, which `RecallReset` sweeps
(`shell.js:723`) but `deleteTest` does not.

**Fix: reuse `RecallReset`'s pattern** — preview → confirm sheet → 10-second
**Undo** toast (`shell.js:679-1000`). The app already has a correct destructive
flow; this control just doesn't use it.

### 3.2 The progress bar is a different fact from the runner's state

Root cause is semantic. The card computes **lifetime history ∩ pool**
(`:688-702`, from an unfiltered all-time `question_responses` fetch at `:382`).
A revision block is *built out of questions you already answered*, so it is born
complete. `pushTestProgress()` (`Question Bank.dc.html:1263-1272`) then **bakes
that inflated number into `custom_tests.done`**, the very fallback the card uses
when the pool is unavailable.

Four mechanisms, all needing fixes:

1. **Position comes only from the snapshot, the count only from responses.**
   Delete the snapshot (§3.1, `finishSet()`, `RecallReset` all do) and the card
   is unchanged while the runner opens at question 1.
2. **First render unreconciled.** `loadProgress` returns early at `:1291`;
   `markServerAnswered` (`:1325-1334`) sets `submittedMap` but never syncs
   `state.submitted`/`selected` for the current index — only `goTo()` does
   (`:1511`). Question 1 paints clickable while the navigator says "30 of 53".
3. **A race.** `answeredOnServer` arrives from an unawaited `loadWhy()` (`:871`,
   fills at `:926`), so `afterLoad`'s call usually finds it empty.
4. **Different denominators.** Card ÷ `question_count`; runner ÷
   `QUESTIONS.length` (pool ∩ Published). Neither `question_responses` query is
   paginated — past PostgREST's row cap the two pages can get *different* subsets.

**Fix:** define block progress as *answers recorded for this block*, and have the
card and runner read one shared computation.

---

## Phase 4 — Performance

### 4.1 The core bug — it reads a table that a migration already replaced

`Performance.dc.html:189-200` makes three raw PostgREST calls and **no RPC**. Three
of its four headline stats come from `attempts`, which `0001:142` defines as
*"one row per **finished** set"* — written only by `finishSet()`.

Migration **`0035_progress_views_read_live_answers.sql:5-11` fixed exactly this
bug** and says so: *"Dashboard, Practice and Performance lagged behind reality…
one account was showing 21 questions done when the true figure was 30."* It
repointed the **views** at `question_responses`. **Performance was never moved
onto them** and still reads `attempts` directly.

So Performance can show **"Questions done: 0" beside a fully populated
"Performance by system" table** — your exact symptom. The fix already exists:
`user_subject_stats` (`0035:59-95`), used by `Dashboard.dc.html:288` and
`shell.js:599`, unused here.

### 4.2 Numbers that are not measured — remove or make real

- **`:333` "Predicted score"** — a letter grade bucketed from lifetime accuracy,
  captioned *"On current trajectory"* at `:359`. No trajectory exists. It cannot
  move with trend, recency, coverage or difficulty. **Remove it or compute it.**
- **`:83` "▲ trending up"** — static markup. Says "trending up" while accuracy
  collapses, and on a single data point.
- **`:91-93`** — y-axis labels `80/60/40%` are literal text on fixed gridlines.

### 4.3 Other defects

- **`:219-259 reviewMistakes()`** — the header counts wrong questions across
  **all** subjects (`:328`) but the button builds from **only the first**
  (`:221`, `:225`). "Review my 37 mistakes" can yield a 12-question block.
- **Two definitions of "Incorrect".** Performance reads only
  `question_responses.correct = false`; `Create Test.dc.html:276` also unions
  `question_mistakes`. Same student, two totals.
- **Two definitions of topic accuracy.** Performance uses
  `items_answered`/`items_correct` (per **answer**) and ignores
  `questions_correct`, while Practice (`:371`) and Dashboard (`:289`) use
  per-**question** mastery. Same topic, two percentages.
- **`:287`** — set numbering is wrong whenever any attempt has `answered === 0`
  (`recent` is filtered, the offset uses unfiltered length). `:279` silently caps
  the chart at 8 sets with no label.
- **Signed out** (`:184`): renders the *entire* page as zeros, including **"0
  questions you are getting wrong"**, with no sign-in button.
- Unpaginated fetches, latent past PostgREST's 1000-row default.

### 4.4 Breakdowns to add

`user_daily_activity` (`0035:101-113`) already exists and is unused — streaks and
per-day activity come free. `due_review_counts()` exists and is already wrapped by
`shell.js:1006-1013` — "due today" is a one-line add. `subject_stats` gives the
missing denominator ("42 of 404 in this course").

**Rule:** a section renders only when its data is real. No zero-filled charts
standing in for absent data.

---

## Phase 5 — Create Test and Reset

### 5.1 Create Test — the cap

**`Create Test.dc.html:443`** is the whole bug:

```js
const maxCount = Math.max(5, Math.min(80, Math.floor(avail / 5) * 5)) || 5;
```

Three limiters, all client-side, none required by the schema or any RPC:

1. **Hard ceiling of 80.** 300 incorrect questions → you may revise 80.
2. **Round down to a multiple of 5** (plus `step="5"` at `:146`). `avail = 12` →
   max 10; you can never build a 7-, 12- or 23-question block.
3. **Floor of 5.** With `avail = 3` the button reads *"Revise 5 questions ›"* and
   you get 3.

And **`:468` `availLabel: maxCount`** shows the *capped* max, not the available
count — while the summary card at `:485` says the truth (*"300 available · using
80 of them"*). The page contradicts itself.

**Fix:** the real available pool is the only bound; drive the maximum, the slider
label and the button text from that one figure; drop the step-of-5 rounding.
There is no server-side limit to change (`goStart` at `:537-546` POSTs the full
array).

**Watch:** the runner loads a block via a GET with every id in the URL
(`Question Bank.dc.html:833`). A 640-question pool is a ~7.5 KB request URI —
fine now, but this is what breaks first if "no limit" means "all 640". Batch the
fetch if pools get large.

### 5.2 Reset — notes and highlights

After Phase 0, add independent keep/delete choices:

- **Highlights are currently never deleted** — `question_highlights` (`0040`) is
  referenced by none of `reset_progress`, `reset_preview`, `reset_undo`
  (verified against `pg_proc`). They survive every reset silently and the sheet
  never says so. Add `p_include_highlights`, joining `public.questions` for
  subject/topic scope — the table has neither column — exactly as
  `p_include_saved` does for `saved_questions` (`0038:317-320`).
- **Notes cannot currently be kept.** A note is `saved_questions.note`
  (`0001:171-180`), so `p_include_saved` drops the bookmark, the flag *and* the
  note together. Add `p_include_notes` that does `update saved_questions set
  note = null` rather than deleting the row.

**Also fix:** `want.prog` is **display-only** (`shell.js:828`, `:940-944`) — it
changes the preview sentence but is never sent to the RPC (`:982-986`). Unticking
*"Question progress"* and ticking only *"Saved"* still deletes every answer, set
and session. A tickbox that silently does nothing is worse than no tickbox.

---

## Things you did not ask about but should know

1. **`isSignedIn()` is a localStorage truthiness check** (`supabase-client.js:177`)
   — no expiry check. An expired session renders as signed-in, every fetch then
   fails, and the UI sits empty with no re-auth prompt. Only Question Bank
   handles it (`:1419`).
2. **No cross-tab auth sync.** Signing out in one tab leaves others logged in.
3. **The lock predicate is copy-pasted in 7 places.** Extract one helper — it is
   the root of several "pages disagree" bugs.
4. **`Account.dc.html:275` renders `invoices: []`** — hardcoded empty.
5. **`recall-signed-in` and `recall-profile` are written and never read.**

---

## Verification

Offline gates each phase: `python tools/check-pages.py`, the four `cscript`
suites, `python tools/build-site.py`, `python tools/page-map.py`.

Database work probed **as a non-owner uuid with `role authenticated`**, never by
reading grants — the method that proved 0049. Specifically: a student cannot file
a `course_request` for another user, cannot update their own request's status,
cannot read anyone else's; a non-admin cannot call `admin_set_role`; `'admin'` is
rejected as a role target; a payment proof is **not** fetchable without a signed
URL; and `reset_progress` keeps notes and highlights when asked to.

Then driven in Chrome end to end: signed out → header shows "Sign in" → sign up
with phone → 30 free questions → paywall → request a course → it appears in the
admin inbox → approve → access opens. Then
`python tools/healthcheck.py --site https://777uni-app.pages.dev`.

# Plan — Phase 3: the sign-in funnel, course access, Performance, and four data bugs

Plan only. Nothing in this document has been built.

Six parts. Part A is the largest because the sign-in funnel is not one broken
thing — it is a funnel that was never finished, and the header is only where you
noticed it. Part B is the one where you asked for suggestions rather than fixes,
so it is written as a proposal with a recommendation.

Everything below was verified against the code today, at `7e14dc8`.

---

## Part A — Sign in / sign up

### What is actually there

`Auth.dc.html` is 232 lines and does the mechanics correctly: real Supabase
password auth, real password reset, a role-intent field, and a `recall-return`
key so you land back where you came from. The mechanics are not the problem.

**The funnel around it does not exist.** Four findings, in order of severity.

---

#### A1 · The header is a picture of a signed-in user, always

`AppHeader.dc.html:80`:

```html
<a href="Account.dc.html" title="Your account" style="…border-radius:50%;…">AM</a>
```

`AM` is **literal text in the markup.** It is not initials, not a fallback, not
a default — it is two characters typed into the file. It shows the same for
every student, signed in or not.

And the reason it never changed: **`AppHeader.dc.html` contains no auth code at
all.** I grepped it — zero references to `RecallAuth`, `isSignedIn`, or any
session state. It has no way to know whether anyone is signed in.

That header is on **fifteen pages**: Account, Auth, Browse, Create Test,
Dashboard, Home, Lectures, My Courses, Payment, Performance, Practice, Results,
Saved, Search. So every page in the product tells a signed-out visitor they are
signed in as somebody.

---

#### A2 · There is no way to sign in

This is the one that matters most, and it follows directly from A1.

`Auth.dc.html` is reachable from exactly **two** places in the entire product:

| Where | Line |
|---|---|
| Question Bank, after you try to submit an answer | `goSignIn()` |
| Payment, when you have picked a course and are signed out | `Payment.dc.html:325` |

Both are **dead ends you have to walk into.** There is no "Sign in" in the
header, none in the rail, none on Home, none on Browse. A student who visits
777Uni signed out and wants to sign in has **no route to the sign-in page** —
they have to start unlocking a course to find one. That is what you noticed.

The avatar makes it worse: the one control that *should* be the entrance is
occupied by a fake profile chip that links to Account, which then cannot load
anything.

---

#### A3 · The sign-up form silently discards what students type

`Auth.dc.html:216`:

```js
const data = await RecallAuth.signUp(email.trim(), password, { name: name.trim(), wants_role: role });
```

The form collects **Medical school** into `state.org` — and `org` is never
passed to `signUp`, never written to `profiles`, never sent anywhere. The
student types their university, presses Create account, and it is dropped.

`profiles` has `university_id` and `major_id` columns waiting for it
(`0001_m1_initial_schema.sql:58`). They are never populated at signup, which is
also why the course funnel has to ask for university/major again later.

Also missing from the form: **no confirm-password field** (one typo and the only
recovery is the reset email), and **no phone** — which is your next request.

**One thing that is right, and worth stating so nobody "fixes" it:** the role
picker is safe. Migration `0006_signup_role_intent.sql` reads `wants_role` in a
trigger, honours only `'creator'`, and ignores everything else — **`admin` can
never be self-assigned at signup.** I checked. Do not change that trigger.

---

#### A4 · The two SSO buttons do nothing

`ssoComingSoon()` — "Continue with Apple" and "Continue with Google" both open
an info message saying they are coming soon. They are the two most prominent
controls under the form. Two dead buttons on the page where trust matters most
is worse than no buttons.

---

### What gets built

#### A-fix-1 · An auth-aware header

`AppHeader` learns about the session — one `RecallAuth.isSignedIn()` check plus
the cached `recall-profile` it already writes at sign-in, so **no extra network
request**.

**Signed out** — the avatar is replaced by two controls:

```
[ Sign in ]  [ Create account ]
```

Sign in is a quiet text link; Create account is the filled accent pill. On
narrow screens the pair collapses to a single **Sign in** pill.

**Signed in** — a real avatar showing **that student's initials**, computed from
`profiles.name` by the `initials()` function **that already exists in
`shell.js:1118`** and is currently used only for course logos. One initial for a
single name, two for a full name, falling back to the first letter of the email.
Clicking it opens a small menu — name and email, Dashboard, My courses, Account,
Sign out — rather than jumping straight to Account.

Same treatment for `Home.dc.html`, which has its own header markup.

#### A-fix-2 · Sign-in is reachable from everywhere

- Header, both states, on all fifteen pages (from A-fix-1).
- The study rail in `shell.js` gets a **Sign in** entry when signed out, in
  place of Account.
- Home and Browse get a signed-out call to action.
- **Every page that needs an account says so instead of showing an empty
  shell.** Dashboard, Performance, Saved, Practice and Results all currently
  render their empty state to a signed-out visitor — which reads as "you have no
  data" rather than "you are not signed in". Each gets a single signed-out panel
  with a Sign in button and one line saying what is behind it.
- `recall-return` is set on every one of those, so signing in returns the
  student to the page they wanted. That mechanism already works; it is just only
  wired to two places.

#### A-fix-3 · The sign-up form keeps what it collects

1. **Phone number** — a required field on sign-up, with a Jordan-aware layout:
   a `+962` country prefix shown as a fixed affix and the national number typed
   beside it. Stored E.164 (`+9627XXXXXXXX`) in a new `profiles.phone` column, so
   it is one canonical format whatever the student types. Validated
   client-side for shape only — we are not sending SMS, so we do not pretend to
   verify it. Also stored on the auth user's metadata at signup so it is never
   lost if the profile insert lags.
   *Why it matters here:* for CliQ (Part B) the phone number is how you match a
   transfer to a student. It should be captured at signup, not chased later.
2. **Medical school is actually saved** — `org` is passed through to `signUp`
   metadata, and `0006`'s trigger writes it to the profile. Where it matches a
   known university it links `university_id`; otherwise it is kept as free text
   so nothing is lost.
3. **Confirm password**, with a live match indicator.
4. **A password strength meter** — length, plus a check against the leaked-password
   list. *This requires you to turn on leaked-password protection in the Supabase
   dashboard, which has been on your list for a while. It is one toggle.*
5. **Year of study**, optional — it is asked later in the course funnel anyway,
   and asking once is better than twice.

#### A-fix-4 · The funnel, end to end

This is the "$100k website" part. The mechanics are fine; what is missing is
that a first-time visitor is never *led* anywhere.

**Five states, each with exactly one obvious next step:**

| State | What they see | One action |
|---|---|---|
| Visitor, never signed in | Home, with what 777Uni is and a free-trial offer | **Start free — 30 questions** |
| Signed in, no course | Dashboard with a real empty state, not a broken one | **Browse courses** |
| Signed in, trial running | Trial counter, honest count remaining | **Unlock this course** |
| Signed in, requested access | Request status, what happens next, your reference | *(waiting — see Part B)* |
| Signed in, enrolled | The product | **Continue studying** |

**The rules that make it feel finished:**

- **Never a dead end.** Every gated action either does the thing or explains in
  one sentence what is missing and offers the control that fixes it.
- **Never lose the student's place.** Any gate sets `recall-return` before
  redirecting. Already built — just used in two places out of a dozen.
- **Never ask twice.** University, major and year collected at signup pre-fill
  the course funnel.
- **Sign-out is real.** Clears the session, `recall-signed-in`, `recall-role`,
  `recall-profile`, every `RecallCache` key and the progress ping — **and the
  local progress snapshots**, which currently survive a sign-out and would show
  the next person on a shared computer the previous student's answers. *That is
  a genuine privacy bug and it goes in the first commit.*
- **Email confirmation is handled honestly.** If your Supabase project requires
  confirmation, `signUp` returns no token and the page says "check your email" —
  that path exists but has never been tested end to end. It gets tested, and a
  resend-confirmation link.
- **The SSO buttons come out** until they work. A disabled-looking button that
  apologises is worse than a clean form.

#### A-fix-5 · Account types from the Admin Console

Today `toggleAccount()` (`Admin Console.dc.html:2281`) can do exactly two
things: approve a `creator-pending` account, and suspend or restore. **There is
no way to set a role.** You cannot make someone an admin, cannot make a creator
a student, cannot fix a mis-picked role at signup.

It also PATCHes `profiles.role` directly from the browser, which means the role
column has to be student-writable-by-admin at the RLS layer — a wider surface
than it needs.

**What gets built:**

1. **A migration adding `admin_set_role(p_user_id uuid, p_role text)`** —
   SECURITY DEFINER, callable only by an admin, with three guards that matter:
   - the target role must be one of `student` / `creator` / `admin`;
   - **you cannot change your own role** (no accidental self-demotion);
   - **the last admin cannot be demoted** — checked inside the transaction, so
     two admins demoting each other at once cannot lock you out of your own
     console.
   Every change writes an audit row: who, whom, from, to, when.
2. **A role control on each account row** — a three-way segmented control
   (Student · Creator · Admin), with a confirmation step for Admin because it
   grants access to every student's data.
3. **The demo data goes.** `SEED_ACCOUNTS` (line 1361) is still rendered when
   the real fetch returns nothing, so an empty console shows invented students.
   On a live product that is indistinguishable from a bug.

---

## Part B — Course access without online payment (CliQ)

You asked for suggestions here rather than a fix, so this is a proposal.

### What you have already

More than you might think:

- `enrollments` has `product`, `status` and **`expires_at`** — a time-limited
  subscription model is already in the schema (`0001:117`).
- **Expiry is enforced server-side.** `0008_content_protection.sql:73` and four
  other places all gate on `expires_at is null or expires_at > now()`. A lapsed
  student loses the content automatically; nothing to build.
- `subjects` carries `price_cents_monthly` and `price_cents_weekly`.
- `admin_set_enrollment` (`0021`) already grants and revokes.
- `Payment.dc.html:107` already says checkout is not live and access is granted
  manually — so the honest version of what you want is half-written.

**One bug to fix before any of this is used.** `0021_admin_set_enrollment.sql:33`:

```sql
do update set status = 'active', expires_at = null;
```

On conflict it **nulls the expiry**. So re-granting a course to a student who
already had it silently converts a monthly subscription into permanent free
access. With manual approvals that will happen constantly. It must set the new
expiry, not clear it.

### What is missing

There is no way for a student to *ask*. Today they pick courses on Payment, see
a total, and the trail ends — nothing reaches you, and they have no idea whether
anything happened.

### Proposal

**One new table, `access_requests`:**

| Column | Why |
|---|---|
| `user_id`, `subject_id`, `product` | who wants what |
| `plan` | `weekly` / `monthly` / `quarterly` |
| `amount_cents` | **the price at the moment of the request** — so changing your prices later never rewrites what someone was quoted |
| `reference` | a short code, e.g. `U7-4K2M` |
| `status` | `pending` → `approved` / `rejected` / `cancelled` |
| `student_note`, `admin_note` | free text both ways |
| `created_at`, `decided_at`, `decided_by` | audit |

**The reference code is the important idea.** A CliQ transfer arrives with a
name and an amount and nothing else. Two students named Mohammad sending 15 JOD
on the same evening are indistinguishable. If the student sends the reference in
the CliQ message, **every payment matches exactly one request** with no
screenshots and no guessing. Show it large, with a copy button, and repeat it in
the confirmation.

**The student flow — four screens, no dead ends:**

1. **Browse / Payment** — pick courses and a plan. Button becomes
   **"Request access"**.
2. **Request screen** — the amount, your CliQ alias, the reference code, a copy
   button, and one line: *"Send the amount to this CliQ alias with the reference
   in the message. Access is usually activated within a few hours."*
3. **Confirmation** — "Request sent". Status appears on Dashboard and Account.
4. **On approval** — the course unlocks. An email, since you have their address,
   and the phone from A-fix-3 as a fallback.

**Your flow — a Requests tab in the Admin Console:**

- A list, newest first, showing student name, phone, course, plan, amount,
  reference, age of the request.
- **A pending badge on the Admin Console tab itself**, so you see there is
  something waiting without going looking.
- **Approve** — one click. Computes `expires_at` from the plan
  (weekly = +7 days, monthly = +1 month, quarterly = +3 months) **from today, or
  from the current expiry if the student is renewing early** — so nobody loses
  days by renewing on time. Calls `admin_set_enrollment` with the real expiry.
- **Reject** with a reason the student sees.
- Filters: pending / all / by course.

**Four things I would add, in order of value:**

1. **Renewal reminders.** With `expires_at` enforced, a student's course
   vanishes without warning. A banner at 3 days out and a "Renew" button that
   pre-fills a new request. This is the single biggest revenue difference, and
   it is small.
2. **A pending-request badge for the student too.** Someone who has paid and is
   waiting should see that state everywhere, not wonder whether it worked.
3. **Optional receipt upload** — a photo of the CliQ confirmation, into a
   **private** Storage bucket readable only by admins. Optional, because the
   reference code should make it unnecessary; useful when a transfer is
   disputed.
4. **Do not build discount codes yet.** `Payment.dc.html` already has a `code`
   field in state. With manual approval you can simply approve at a different
   amount, and a code system is a real surface to get wrong.

**What I would deliberately not do:** store any payment credential, card number
or bank detail, and no "mark as paid" that a student can press themselves. The
request records intent; only you record payment.

---

## Part C — Performance

You called it critical and you are right — it is the only page that claims to
summarise everything. It currently contradicts itself, and I found why.

### The core defect: two different definitions of "answered" on one page

Every headline stat comes from `attempts` (`Performance.dc.html:270`):

```js
const answered = attempts.reduce((a, h) => a + (h.answered || 0), 0);
const correct  = attempts.reduce((a, h) => a + (h.correct  || 0), 0);
```

**`attempts` rows are only written when a student presses Finish set.** Answer
two hundred questions across five blocks you never finished and this page says:

> **Questions done: 0** — "No questions answered yet — finish a set to see your stats"

Meanwhile the topic table directly underneath reads `user_topic_progress`, which
migration `0035` redefined to read `question_responses` — **every answer, live.**
So the same page shows an empty headline above a full topic breakdown.

The comment at line 285 documents a previous instance of exactly this bug
("the same topic read 36 here and 30 there"). The topic table was fixed. **The
headline was left behind.**

Everything derived from that base is wrong the same way: overall accuracy,
minutes practised (`duration_sec` is only on finished sets), and **"Predicted
score"**, which is a grade shown to a student, computed from an undercount.

### Four more, all real

1. **The trend chart is per finished set, not per day.** Practising by topic
   block without pressing Finish produces no trend at all — a flat empty chart
   for a student who studied every day this week. `user_daily_activity` was
   redefined by `0035` to read live answers and is sitting unused.
2. **Double counting.** `attempts.answered` counts a question again each time it
   appears in a finished set. `question_responses` is one row per question with
   `times_answered`, so it can tell "40 questions" from "40 answers".
3. **No row limit anywhere.** Three unbounded PostgREST reads. PostgREST caps
   response rows by configuration and returns the truncated set **without an
   error** — so past that ceiling the page quietly reports smaller numbers than
   the truth, which is the worst possible failure for an analytics page.
4. **"Review mistakes" silently covers one course.** `reviewMistakes()` takes
   `rows[0].subject` and filters everything to it. A student with wrong answers
   in three courses gets a block from whichever course happened to sort first,
   with nothing saying so.

### The rebuild

**One source of truth: `question_responses`.** Same table the runner writes on
every answer, the same table Dashboard, Practice and the topic views already
read. When every number on the page comes from one place, they cannot disagree.

1. **A single SECURITY DEFINER RPC, `performance_summary(p_from, p_to)`**,
   returning everything the page draws in one round trip: headline totals, the
   daily series, per-subject and per-topic breakdowns, and the mistake pool
   count. Aggregating in the database also removes the row-limit problem
   entirely — the totals are computed over every row, and only the summary
   crosses the wire.
2. **Honest definitions, printed on the page:**
   - *Questions answered* — distinct questions with a response.
   - *Accuracy* — correct ÷ total answers (per answer, because that is what
     accuracy means).
   - *Time practised* — from the runner's per-question timer, not from finished
     sets only.
   - *Sets finished* — stays on `attempts`, because that is genuinely what it
     counts.
3. **The trend becomes daily**, from `user_daily_activity`, with a range control
   (7 / 30 / 90 days / all). A chart that moves when you study.
4. **"Predicted score" gets a confidence floor.** Below ~50 answered questions it
   shows *"Needs more data"* rather than a number. A predicted grade off twelve
   questions is not a statistic, it is a guess with a percent sign.
5. **Review mistakes covers every course**, or asks which — and says how many
   are in each.
6. **A reconciliation test.** One script that reads the same student from
   `question_responses`, `user_topic_progress` and `performance_summary` and
   asserts all three agree. This class of bug has now happened twice; the third
   time should fail a test rather than reach you.

---

## Part D — Revision: the question count is wrong

`Create Test.dc.html:443`:

```js
const maxCount = Math.max(5, Math.min(80, Math.floor(avail / 5) * 5)) || 5;
```

Three distortions stacked in one line, and together they are exactly what you
saw:

| Available | Slider allows | Wrong because |
|---|---|---|
| 214 incorrect | **80** | hard-coded `Math.min(80, …)` |
| 92 | **90** | `Math.floor(avail/5)*5` rounds down to a multiple of five |
| 7 | **5** | same rounding — the last two are unreachable |
| 4 | **5** | `Math.floor(4/5)*5` = 0, then `Math.max(5, 0)` = 5 — **it offers more questions than exist** |

And the input itself is `min="5" step="5"` (line 146), so 1, 2, 3 and every
non-multiple of five are unselectable regardless.

**The fix, as you asked: the only limit is what exists.**

```js
const maxCount = Math.max(1, avail);
```

with `min="1" step="1"`. Plus:

- **A number field next to the slider.** Dragging to 173 out of 214 is not
  something a slider is good at. Type it, or drag it.
- **"Use all" quick action** — the common case for a revision block.
- Sensible presets (10 / 25 / 50 / All) as chips, since most students want a
  round number and should not have to aim.
- **A warning above ~200**, not a limit: a 200-question block is a long sitting,
  and the student should know before starting, not be prevented.
- The label already handles "Only *n* available — your block will use all of
  them" (line 484). That stays, and becomes true.

---

## Part E — Reset: choose what happens to notes and highlights

`0038_reset_progress.sql` currently resets: answers, attempts, session progress,
blocks, and — behind `p_include_saved` — saved/flagged rows.

**Two gaps:**

1. **Highlights are never touched.** `question_highlights` (migration `0040`)
   is not mentioned anywhere in the reset. After a reset the answers are gone
   and the highlights remain, anchored to text in questions the student is about
   to see fresh. Not harmful, but not a choice anyone made.
2. **Notes are collateral damage.** A note lives in `saved_questions.note`. It
   is deleted whenever `p_include_saved` is on — so **"also clear my flags"
   silently destroys every note attached to those questions**, with nothing in
   the dialog saying so. That is real data loss the student did not agree to.

**What gets built — reset becomes four independent choices, not two:**

```
Reset progress for  Cardiology ▾   ( ) whole course   (•) chosen topics

  What to clear
  ☑ Answers and results          214 answers, 6 blocks
  ☐ Flags and bookmarks           23 questions
  ☐ My notes                      11 notes          ← new, independent
  ☐ My highlights                 47 highlights     ← new
```

- **Answers ticked by default; the other three are not.** Notes and highlights
  are things a student *wrote* — the default must be to keep them.
- `reset_preview()` already returns per-category counts and gets two more, so
  the confirmation says exactly what is about to go.
- **Notes separate from flags.** A note survives clearing a flag unless notes are
  ticked too. Reading it back: *"the question resets, my writing stays"* — which
  is what you asked for.
- Both new categories go into the existing 24-hour `backup.reset_undo`, so the
  10-second undo covers them like everything else.
- Highlights are scoped by topic the same way, via the question's topic.

---

## Part F — Practice: the ✕ and the lying progress bar

Two bugs, and they share a cause.

### F1 · ✕ deletes a block, its answers and its progress, with no warning

`Practice.dc.html:508`, `deleteTest(id)` — there is **no confirmation of any
kind.** One click on a 12px `✕` inside the block card and it:

1. removes the block from the list,
2. `DELETE`s the `custom_tests` row,
3. `DELETE`s its `session_progress` row — **every answer position, every flag,
   every restored explanation in that block.**

The `✕` is a `<span>` at `font-size:12px` sitting inside a card whose whole
surface is clickable to open the block. It is a mis-tap away at all times, and
there is no undo.

**The fix:**

1. **Confirm first**, naming the block and what it costs: *"Delete
   'Cardiology · 40 questions'? You have answered 12 — those answers stay in
   your progress, but this block and its place in it will be gone."*
2. **A 10-second undo toast** afterwards — the same pattern already built for
   the scoped reset in Part E's predecessor. The `custom_tests` row is held for
   those ten seconds rather than deleted immediately.
3. **Make the target deliberate** — the ✕ becomes a proper 32px button revealed
   on hover/focus, out of the card's main click path.
4. **Say the true consequence.** Answers live in `question_responses` and
   genuinely survive — the block does not. Students should not have to guess
   which.

### F2 · The progress bar shows a number the block no longer has

There are **two independent records of progress for one block**, and nothing
keeps them in agreement:

| Record | Written by | Read by |
|---|---|---|
| `custom_tests.done` | `pushTestProgress()` on each answer | **Practice — the bar and "12 / 40 answered"** |
| `session_progress.snapshot` | `queueSave()`, debounced | **The runner, on resume** |

The runner only restores a snapshot when the question set matches exactly
(`loadProgress`: *"only restore if the question set is identical — same ids,
same order"*). When it does not match — the pool changed, the row was cleared,
a reset ran, the snapshot was lost — the runner correctly starts fresh. **But
`custom_tests.done` is never touched**, so Practice keeps showing 12 / 40 for a
block that now opens at question 1 with nothing answered.

That is your "the progress bar stays preserved but it's fake".

**The fix — stop having two records:**

1. **`done` is derived, not stored.** Practice computes it from the same
   `question_responses` rows everything else reads: how many of this block's
   pool ids this student has answered. One source, so it cannot drift.
2. **`custom_tests.done` becomes a cache with a version stamp** rather than the
   truth — kept for the resume card's instant paint, but never the number shown
   after the real one arrives.
3. **When a snapshot is rejected as stale, say so.** The runner knows the set
   changed; the student is told *"This block changed since you last opened it —
   starting fresh"* instead of silently losing their place.
4. **The status chip follows.** "In progress" / "Completed" derive from the same
   count, so a block cannot be listed as half-done and open empty.
5. **A test** asserting the number Practice shows equals the number of the
   block's pool the student has answered.

---

## Order of work

| # | Item | Why here | Risk |
|---|---|---|---|
| 1 | **F1** confirm before deleting a block · **A-fix-4** sign-out clears local progress | Two live data-loss bugs, both small | low |
| 2 | **A-fix-1 / A-fix-2** auth-aware header, sign-in reachable, signed-out states | The reported bug, and the whole funnel depends on it | low |
| 3 | **D** revision question count | One line plus an input; immediately visible | low |
| 4 | **A-fix-3** phone, school saved, confirm password | One migration (`profiles.phone`), form work | low |
| 5 | **F2** derived progress | Touches Practice and the runner together | medium |
| 6 | **C** Performance rebuild | New RPC, then the page reads only it | medium |
| 7 | **E** reset filters for notes and highlights | Extends `reset_preview` / `reset_progress` | medium |
| 8 | **A-fix-5** role management + audit | Migration with the last-admin guard | medium |
| 9 | **B** access requests + the `0021` expiry bug | Largest; needs your answers below first | medium |

Steps 1–4 are one session. Each of 5–9 gets its own commit.

---

## What I need from you

**For Part B, four things I cannot decide:**

1. **Your CliQ alias**, exactly as students should type it.
2. **Which plans to offer.** The schema has weekly and monthly prices. Do you
   want quarterly or per-semester as well? Jordanian medical terms run roughly
   four months, so a semester plan may sell better than three monthlies.
3. **Trial length.** Currently 30 questions per course, server-enforced. Keep,
   or switch to time-based?
4. **What happens at expiry.** Access stops — that is enforced already. But does
   their *progress* stay visible (answers, flags, notes) so renewing feels like
   coming home rather than starting over? **I would strongly recommend yes.**

**One flag, not a question.** Your Supabase `service_role` key has been visible
on screen in shared screenshots and **still has not been rotated.** That key
bypasses every rule in this document — every gate in Part B, every guard in
A-fix-5. It is a dashboard button and takes about a minute. It should happen
before any of this ships.

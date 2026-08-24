# START HERE — Phase 3 (PC session)

Paste this into Claude Code on the PC:

> Read `START-PHASE-3.md` at the repo root and begin at Step 0.

Branch: `claude/test-wqbg7q`. Full reasoning and root-cause detail for every
item: **`prompts/runner-phase-3.md`** — read the relevant section before
building that step; this file is the running order, not the argument.

Written after `e5bf739`. Phase 2 is done and pushed — do not redo it.

---

## Step 0 — Before writing any code

```bash
git pull --rebase origin claude/test-wqbg7q
python3 tools/check-pages.py          # must print OK before you start
```

Then **verify the five preconditions below still hold.** They were true at
`e5bf739`. If any has changed, someone else has been in the file — stop and say
so rather than building on top of a different reality.

```bash
grep -c ">AM<" AppHeader.dc.html                 # expect 1  (the hard-coded avatar)
grep -c "RecallAuth" AppHeader.dc.html           # expect 0  (no auth awareness)
grep -n "signUp(" Auth.dc.html                   # expect: org NOT passed
grep -n "const maxCount" "Create Test.dc.html"   # expect the Math.min(80,…) line
grep -c "confirm" Practice.dc.html               # expect 0  (no delete confirmation)
```

**Rules for the whole phase:**

- One commit per step. Never batch two steps into one commit.
- `python3 tools/check-pages.py` green before every commit.
- `git push -u origin claude/test-wqbg7q` after each step, with retry/backoff.
- **Never force-push.** A force-push once removed six commits from this branch.
  If a push is rejected, `git pull --rebase` and re-run the checker.
- Migrations are numbered from `0049` upward, one concern per file.
- Do not touch `0006_signup_role_intent.sql`. It is the guard that stops a
  student self-assigning `admin` at signup. It is correct.
- If a step turns out to be wrong once you are inside the file, **say so and
  stop that step** — finish the others. Do not silently redesign.

---

## Step 1 — Two live data-loss bugs (do these first)

Smallest changes in the phase, and both are losing student data right now.

### 1a · `Practice.deleteTest()` has no confirmation

`Practice.dc.html:508`. One click on a 12px `✕` inside the block card deletes
the `custom_tests` row **and** its `session_progress` row — every answer
position and flag in that block. No dialog, no undo.

Build:
- a confirmation naming the block and its answered count;
- a 10-second undo toast (hold the row, delete after the timeout);
- the `✕` becomes a real 32px button revealed on hover/focus, out of the card's
  main click path;
- the message states the true consequence: answers live in `question_responses`
  and survive; the block and your place in it do not.

### 1b · Sign-out leaves the previous student's progress on the machine

Sign-out clears the session but not the local progress snapshots
(`recall-progress:*`), `recall-profile`, `recall-role`, or the `RecallCache`
keys. On a shared computer the next person sees the previous student's answers.

Build: one `RecallAuth.signOut()` path that clears **all** of it, and route every
sign-out through it.

**Commit 1.** Verify: sign out, reload, confirm no `recall-progress:*` keys
remain in `localStorage`.

---

## Step 2 — The header knows who is signed in, and sign-in is reachable

The reported bug, and everything else in Part A depends on it.
Read `prompts/runner-phase-3.md` §A1, §A2, §A-fix-1, §A-fix-2.

`AppHeader.dc.html` has **no auth code at all** and the avatar is the literal
string `AM` on line 80. It is imported by fifteen pages.

Build:

1. **Signed out** — avatar replaced by `[ Sign in ]` (quiet link) +
   `[ Create account ]` (accent pill). Collapses to one Sign in pill on narrow
   screens.
2. **Signed in** — real initials from `profiles.name`, using
   **`initials()` which already exists in `shell.js:1118`** — do not write a
   second one. Falls back to the email's first letter. Clicking opens a small
   menu: name + email, Dashboard, My courses, Account, Sign out.
3. **No extra network request** — read the cached `recall-profile` that
   `Auth.completeSession()` already writes.
4. Same treatment for `Home.dc.html`, which has its own header markup.
5. **The study rail** (`shell.js`) shows Sign in instead of Account when signed
   out.
6. **Signed-out states.** Dashboard, Performance, Saved, Practice and Results
   currently render an *empty* state to a signed-out visitor, which reads as
   "you have no data". Each gets one panel: what is behind it, and a Sign in
   button that sets `recall-return` first.

`recall-return` already works — it is simply only wired to two of a dozen
places. Use it everywhere.

**Commit 2.** Verify signed out and signed in, on Home + two study pages.

---

## Step 3 — Revision question count

`Create Test.dc.html:443`. Read §D.

```js
const maxCount = Math.max(5, Math.min(80, Math.floor(avail / 5) * 5)) || 5;
```

Hard cap of 80, rounded down to a multiple of five, on an input with
`min="5" step="5"`. With 4 questions available it offers 5.

Build: `maxCount = Math.max(1, avail)`, `min="1" step="1"`, a number field beside
the slider, presets (10 / 25 / 50 / All), and a warning — not a limit — above
~200. The "Only *n* available" label at line 484 stays and becomes true.

**Commit 3.** Verify with a pool of 4, of 92, and of 214.

---

## Step 4 — Signup keeps what it collects

Read §A3, §A-fix-3. Migration `0049_profiles_phone.sql`.

1. **Phone, required.** `+962` shown as a fixed affix; stored **E.164**
   (`+9627XXXXXXXX`) in a new `profiles.phone` column, so it is one canonical
   format whatever is typed. Shape-validated only — we send no SMS, so do not
   imply verification. Also written to auth user metadata at signup so it
   survives a lagging profile insert.
2. **Medical school is actually saved.** `Auth.dc.html:160` collects `org` into
   state and **never passes it to `signUp`** — the student types it and it is
   dropped. Pass it through; the `0006` trigger writes it. Link `university_id`
   on a known match, keep free text otherwise.
3. **Confirm password**, with a live match indicator.
4. **Remove the two SSO buttons** until they work. `ssoComingSoon()` apologises;
   two dead buttons on the trust page are worse than none.

**Commit 4.** Verify a real signup end to end: phone and school land in
`profiles`.

---

## Step 5 — Practice progress stops lying

Read §F2. Two independent records of one block's progress:
`custom_tests.done` (what Practice shows) and `session_progress.snapshot` (what
the runner restores). The runner correctly refuses a stale snapshot; `done` is
never touched, so Practice shows 12 / 40 for a block that opens empty.

Build:
1. `done` is **derived** — count this block's pool ids present in
   `question_responses`. One source, so it cannot drift.
2. `custom_tests.done` demoted to a cache for the resume card's instant paint,
   never the number shown once the real one arrives.
3. When a snapshot is rejected as stale, **say so**: *"This block changed since
   you last opened it — starting fresh."*
4. The status chip derives from the same count.
5. A test asserting Practice's number equals answered-of-pool.

**Commit 5.**

---

## Step 6 — Performance rebuild

Read §C in full before starting. This is the most important correctness work in
the phase.

Every headline stat reduces over `attempts`, which is **only written on Finish
set**. The topic table underneath reads `user_topic_progress`, which `0035`
moved onto `question_responses`. So the page shows "Questions done: 0" above a
full breakdown. The comment at `Performance.dc.html:285` documents the previous
instance of this same bug — the table was fixed, the headline was not.

Build:
1. **Migration `0050_performance_summary.sql`** — one SECURITY DEFINER RPC
   `performance_summary(p_from, p_to)` returning headline totals, the daily
   series, per-subject and per-topic breakdowns, and the mistake count. Aggregate
   in the database: it also removes the silent PostgREST row-limit truncation on
   the three unbounded reads.
2. The page reads **only** that RPC.
3. Definitions, and print them on the page: *questions answered* = distinct
   questions with a response; *accuracy* = correct ÷ total answers; *time
   practised* from the per-question timer, not finished sets; *sets finished*
   stays on `attempts`, which is what it genuinely counts.
4. **Trend becomes daily** from `user_daily_activity` (redefined by `0035`,
   currently unused), with 7 / 30 / 90 / all.
5. **"Predicted score" gets a floor** — below ~50 answered it reads "Needs more
   data". A grade off twelve questions is a guess with a percent sign.
6. `reviewMistakes()` covers **every** course, or asks which. Today it silently
   takes `rows[0].subject`.
7. **A reconciliation test**: same student read from `question_responses`,
   `user_topic_progress` and `performance_summary` — assert all three agree.
   This bug has now happened twice.

**Commit 6.**

---

## Step 7 — Reset: notes and highlights become choices

Read §E. Migration `0051_reset_notes_highlights.sql`, extending `0038`.

Two gaps: `question_highlights` (`0040`) is **never touched** by reset, and a
note lives in `saved_questions.note` — so ticking "also clear my flags"
**silently destroys every note on those questions**.

Build four independent categories:

```
☑ Answers and results      ☐ Flags and bookmarks
☐ My notes                 ☐ My highlights
```

- Answers ticked by default; **the other three are not.** Notes and highlights
  are things the student wrote — the default is to keep them.
- `reset_preview()` returns two more counts so the confirmation is exact.
- Both new categories go into the 24-hour `backup.reset_undo`, so the 10-second
  undo covers them.
- Highlights scoped by topic via the question's topic.

**Commit 7.**

---

## Step 8 — Account types from the Admin Console

Read §A-fix-5. Migration `0052_admin_set_role.sql`.

Today `toggleAccount()` (`Admin Console.dc.html:2281`) can only approve a
pending creator and suspend/restore. There is no way to set a role.

Build `admin_set_role(p_user_id uuid, p_role text)` — SECURITY DEFINER,
admin-only, with three guards:

1. role ∈ {`student`, `creator`, `admin`};
2. **you cannot change your own role**;
3. **the last admin cannot be demoted** — checked *inside the transaction*, so
   two admins demoting each other concurrently cannot lock you out.

Every change writes an audit row: who, whom, from, to, when.

UI: a three-way segmented control per account row, with a confirmation step for
Admin. **Delete `SEED_ACCOUNTS` (line 1361)** — invented students still render
when the real fetch is empty, which on a live product looks like a bug.

**Commit 8.**

---

## Step 9 — Access requests (CliQ) — BLOCKED, do not start

Read §B. **This step needs four answers from Karam that are not in the repo:**
the CliQ alias, which plans to offer, trial length, and whether progress stays
visible after expiry. Ask before building.

One thing you **can** do now, and should, in its own commit:

**`0021_admin_set_enrollment.sql:33` has `do update set … expires_at = null`.**
Re-granting a course to a student who already has it silently converts a monthly
subscription into permanent free access. With manual approvals that will happen
constantly. Fix it to set the new expiry rather than clear it — migration
`0053`, and check whether any existing row has already been nulled this way.

---

## Owner-only, not your task — but flag it in your first reply

The Supabase **`service_role` key has still not been rotated**, and it has been
visible on screen in shared screenshots. It bypasses every guard in Steps 8 and
9. Also: leaked-password protection is still off, and Step 4's strength meter
depends on it. Both are dashboard toggles.

---

## Done means

- Steps 1–8 committed and pushed, one commit each.
- `python3 tools/check-pages.py` green.
- Step 9 raised as questions, with the `0021` expiry fix shipped separately.
- Anything you skipped, said plainly and why.

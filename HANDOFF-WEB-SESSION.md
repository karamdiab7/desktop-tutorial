# Handoff from the web session — read before continuing

Last updated: 2026-08-02, commit `27d464b` on `claude/test-wqbg7q`.

**Do this first: `git pull`.** If the pull refuses because of local changes, do
not resolve it by overwriting — see [§5](#5-what-went-wrong-last-time) first.

---

## 1. What is done and pushed

Six commits, all verified against the live database where relevant.

| | Change | Files |
|---|---|---|
| **A1** | Removed the dead peer-stats tile. `peerPct` read `peer ? '71%' : 'Hidden'` with `peer` hard-coded `false` — every student saw a tile reading "Got it right: Hidden", a third of the stats row spent on a non-answer. Hidden entirely; the row reflows to two columns until B2 supplies a real figure. | `Question Bank.dc.html` |
| **A2** | **One session per topic.** This is the important one — see §2. | `Practice.dc.html` |
| **A3** | Audited every other launch site. All the rest build a real block (custom tests, mistake review, flagged sets). `Practice.handoff()` lost its `topic` parameter so the bug cannot return through it. | `Practice.dc.html` |
| **A4** | The 20-question fallback used to be silent. It now says "Showing 20 of 92 — the full block could not be built", with a retry. | `Question Bank.dc.html` |
| **A5** | **Progress reads the live answer table.** See §3. | migration 0035, `Practice.dc.html` |
| **A6** | `RecallCache.drop()` + `RecallProgress`. Answering, resetting or building a block drops the cached numbers and refreshes — in this tab and every other open one. | `shell.js`, four pages |
| **C1** | Create Test no longer pre-ticks every topic. Only the question pool keeps its default (Unused). | `Create Test.dc.html` |
| **C2** | Each topic row shows `92 total · 47 unused · 12 incorrect`, plus a "done" badge when nothing unused is left. Summary says what remains *after* the block. | `Create Test.dc.html` |
| **C5** | Back button goes back: referrer → history → Dashboard. Plain `history.back()` alone breaks on a fresh tab or bookmark. | `shell.js`, `Question Bank.dc.html` |
| **B1** | **Spaced repetition.** See §4. | migrations 0036/0037, `shell.js`, `Dashboard.dc.html` |

---

## 2. A2 — the bug behind three separate complaints

`Practice.dc.html` had its own `handoff()` that set `recall-topic` but **never a
`recall-test-id`**. Dashboard, Performance and the nav rail all went through
`RecallNav.goPractise`, which builds or resumes a real `custom_tests` block.

One omission, three symptoms:

- **no pool** → the runner fell back to `loadBySubject()` and its
  `SUBJECT_FALLBACK_LIMIT = 20`, so Practice served 20 questions of a 92-question
  topic;
- **no test id** → `progressKey()` returned `qbank:<subject>:topic:<topic>`
  instead of `qbank:test:<id>`, so the same topic opened from two places wrote to
  **two different `session_progress` rows** — answering in one never showed in
  the other;
- consequently the two felt like different places, because they were.

**Rule going forward: never write the hand-off keys by hand. Call
`RecallNav.goPractise` / `goSubject` / `goDue`.**

---

## 3. A5 — why every progress number changed

`submit_answer` writes `question_responses` on **every answer**;
`user_topic_progress` and `user_subject_stats` were built from `attempts` /
`attempt_items`, which are only written when a set is **finalised**. Dashboard,
Practice and Performance were therefore showing progress as of the last time the
student pressed "End test". Create Test read the live table, which is exactly why
it alone was correct.

Measured before applying: an account showing **21** questions done had actually
answered **30**.

Migration **0035** redefines the three views **in place** — same names, same
columns, same types — so every existing query picks up the fix and no call site
could be missed. Session-level facts (sets finished, time spent) still come from
`attempts`, because those genuinely describe sessions.

### The knock-on you must not undo

Making progress live **broke the reset**, and the fix is part of A5. Practice's
reset cleared `session_progress` and `custom_tests` but never the answers.
Against the new views that reset leaves every number untouched — it looks
completely broken. It now also deletes `question_responses` and `attempts` for
the subject. RLS on all three is `ALL` scoped to `auth.uid()`, and
`attempt_items` cascades from `attempts` — both checked.

---

## 4. B1 — spaced repetition (live on the database)

Ladder: **1 → 3 → 7 → 16 → 35 → 90 days**, capped at 180. Correct moves up one
rung; wrong returns to rung 1 (1 day), **not to zero** — relearning is faster
than learning, and dropping a nearly-known question to the bottom wastes the
student's evening.

Reasoning is in migration 0036's header, not in anyone's memory: the spacing
effect (Cepeda et al.'s 254-study meta-analysis), gaps scaling to roughly 10–20%
of the retention interval, and expanding-over-fixed chosen for cost with an
honest note that that particular question is unsettled in the literature.

- `srs_step` + `due_at` on `question_responses`, with existing answers
  **backfilled** so it works today rather than only for new answers.
- `submit_answer` extended **from its deployed definition**
  (`pg_get_functiondef`), not from the migration file — working from a stale copy
  would have silently dropped the trial gate or the enrollment check.
- `due_review_counts()` / `due_review_ids()` require a **live enrollment** as
  well as a matching `auth.uid()`. A lapsed subscription must not keep serving
  questions through the review path. Verified by impersonation: the owner gets
  their 19 ids, a different uuid asking for the same subject gets 0.
- Dashboard shows the card **only when something is actually due** — a review
  card that appears empty every day teaches people to ignore it.

Confidence tagging ("how sure were you?") was considered and **dropped by
decision**. Do not build it.

---

## 5. What went wrong last time

The previous PC push **force-replaced the branch tip** and removed six of my
commits from history entirely. I recovered them from the reflog and cherry-picked
them back on top of your work (`27d464b`). Both sides survived — your self-hosted
`lucide` line, the vendored bundles and `.gitattributes` are all intact, and the
24-page validator passes.

That combination was more dangerous than it sounds: migrations 0035/0036/0037
were **already live on the database** while the code that goes with them had been
reverted. In that state the reset button silently did nothing.

**If a pull conflicts, do not resolve by discarding one side.** Keep both, or
ask. `git reflog` recovers anything that looks lost.

---

## 6. Live database state

Applied and verified from the web session:

| Migration | What |
|---|---|
| `0035_progress_views_read_live_answers` | the three progress views now read `question_responses` |
| `0036_spaced_repetition` | `srs_step`, `due_at`, `srs_gap_days()`, backfill |
| `0037_srs_submit_and_due_rpcs` | `submit_answer` schedules; `due_review_counts/ids` |

Also earlier: topics created for **Introductory Course 4th year** (9 topics,
names cleaned — `SURGARY`→Surgery, `derma`→Dermatology, `ortho`→Orthopedics,
`INTERNAL MED`→Internal Medicine, `PEDIATRIC1-3`→Pediatrics), and the
dropped-rowspan table repair applied to 35 questions with
`backup.questions_pre_realign` kept as the undo.

**Do not re-apply these.** They are already on the live project.

---

## 7. What is next, in order

From [`prompts/ROADMAP-NEXT.md`](prompts/ROADMAP-NEXT.md) — decisions are locked
at the bottom of that file.

1. **C3 · scoped reset** — whole course or chosen topics, one `SECURITY DEFINER`
   RPC rather than four client-side DELETEs that can half-fail. Must clear
   answers + blocks + sessions + attempts. **Saved/flagged is spared by default,
   with a tick-box to include it.** Needs a confirmation screen naming exact
   counts **and** a 10-second undo. Both decided.
2. **C4 · reset entry points** — Create Test, Practice, and the left rail.
3. **B2 · real peer percentages** — a `question_difficulty` materialized view over
   `question_responses`, nightly refresh, gated on a minimum sample. This is what
   fills the tile A1 emptied.
4. **B3 · wrong-answer-key detection** — feed B2's outliers into the admin "Needs
   attention" tab. A question 90% of students get wrong is usually a bad key, not
   a hard question.
5. **B5 · report a question** — one tap from the runner into the admin queue.
6. **D1 · streaks** — `user_daily_answers` already exists and nothing surfaces it.

Still outstanding and unrelated: rotate the Supabase `service_role` key, enable
leaked-password protection, and the 107 questions with unreachable figures should
stay `Draft`.

---

## 8. Suggested split, to stop the collisions

Two machines editing the same files caused this twice. Pick one:

- **PC owns** `data/`, `.claude/skills/`, the import and repair scripts, the
  question content and the Admin Console.
- **Web owns** the student-facing `.dc.html` pages, `shell.js`, and the
  student-facing migrations.

Whichever way round — say so and both sides stay out of the other's files.

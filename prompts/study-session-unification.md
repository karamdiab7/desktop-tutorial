# Practice / Dashboard / Create Test — one session, live numbers, scoped reset

Seven reported problems. Three of them are the same bug, and the "lag" has a
single cause. Findings first, then the plan.

---

# What is actually wrong

## Finding 1 — Practice launches a topic differently from everywhere else

`Practice.dc.html` has its own `handoff()` that sets `recall-topic` but **never a
`recall-test-id`**. Every other entry point (Dashboard, Performance, the nav
rail) goes through `RecallNav.goPractise`, which builds or resumes a real
`custom_tests` block and hands over its id.

That single omission causes **three** of the reported problems:

| Symptom | Why |
|---|---|
| Practice gives ~20 questions, not the whole topic | no pool → Question Bank falls back to `loadBySubject()`, which caps at `SUBJECT_FALLBACK_LIMIT = 20` |
| Answers don't carry between Dashboard and Practice | `progressKey()` returns `qbank:test:<uuid>` with a test id and `qbank:<subject>:topic:<topic>` without one — **two different `session_progress` rows for the same topic** |
| The two look like separate places | because they are: different pool, different key, different saved state |

## Finding 2 — the progress numbers are read from the stale table

`submit_answer` writes `question_responses` **on every answer** — migration 0030
calls it "the source of truth". `user_topic_progress` and `user_subject_stats`
are views over `attempts` / `attempt_items`, which are only written when an
attempt is **finalised**.

What each page reads today:

| Page | live (`question_responses`) | stale (attempt views) |
|---|---|---|
| Dashboard | 2 | 5 |
| Practice | 1 | 3 |
| **Performance** | 1 | **3** |
| Create Test | 2 | 1 |

So Create Test knows what you just answered and Dashboard doesn't — exactly the
reported behaviour, and it confirms the suspicion that Performance is affected
too (it is the worst of the three).

`RecallCache` then renders the last-known values instantly on top of that, so a
reset appears to do nothing until a revalidation lands.

## Finding 3 — the rest

- **Back button**: `Question Bank.dc.html` line 38 is a hardcoded
  `<a href="Dashboard.dc.html">`. It always goes to Dashboard, whatever you came
  from.
- **Create Test preselects every topic**: `topics.forEach(t => topicSel[t.id] = true)`.
- **No per-topic counts** in the builder, so there is no way to see what is left.
- **Reset exists only on Practice, and only course-wide.** Create Test has none.

---

# The plan

## Phase 1 — one session per topic (fixes 3 problems, smallest change)

**1a.** `Practice.launch()` calls `RecallNav.goPractise(sub, topic)` and deletes
its local `handoff()`. Every route into a topic now builds/resumes the same
`custom_tests` block, so the pool is the full topic and the progress key matches.

**1b.** Audit every remaining launch site. `grep` for `recall-topic` and
`Question Bank.dc.html` — anything setting the hand-off by hand instead of
calling `RecallNav` is the same bug waiting to recur.

**1c.** Keep `SUBJECT_FALLBACK_LIMIT` as a *fallback* only, and make it visible:
when it fires, the runner should say "showing 20 of N — the block couldn't be
built" rather than silently serving a fifth of the topic. A silent cap is what
hid this.

**Verify:** open a topic from Dashboard, answer 3, go to Practice, open the same
topic → same block, 3 already answered, same correct/incorrect.

## Phase 2 — live numbers everywhere

**2a.** Add two views built from `question_responses`:

```sql
create view public.user_topic_progress_live   -- (user_id, subject_id, subject, topic,
                                              --  answered, correct, ever_correct, last_at)
create view public.user_subject_stats_live    -- same, rolled up per subject
```

Both `security_invoker = true`, same grants as 0026.

**2b.** Repoint Dashboard, Practice and Performance at the `_live` views for
anything per-question: answered, correct, accuracy, coverage, per-topic bars.

Keep the attempt-based views **only** for genuinely attempt-level facts — sets
finished, time spent, the accuracy-trend sparkline. Those are per-session by
definition and are not stale for that purpose.

**2c.** Cache invalidation. `RecallCache` must be dropped for the affected keys
when a student answers or resets — not merely revalidated behind a stale render.
Add `RecallCache.drop(key)` and call it from the answer path and the reset path.

**2d.** Cross-tab sync. Two tabs open on the same topic should agree:
- a `storage` event listener (fires in *other* tabs) to re-read progress;
- re-read on `visibilitychange` → visible, so returning to a tab refreshes;
- both in `shell.js` so every page gets it once.

## Phase 3 — back button goes back

Add `RecallNav.back()` to `shell.js`:
1. if `document.referrer` is same-origin and not the current page → go there;
2. else `history.length > 1` → `history.back()`;
3. else Dashboard.

Replace the hardcoded link in Question Bank, and use it for any other
back affordance. Label it with the destination where it is known.

## Phase 4 — Create Test builder

**4a.** Start with **no topics selected** — `topicSel = {}`. Keep "Which
questions → Unused" as the only default. Disable Start until at least one topic
is picked, and say why.

**4b.** Per-topic counts on every row, so the student can see where they are:

```
Cardiology          92 total · 47 unused · 12 incorrect
Respiratory         73 total ·  0 unused — all used
```

All of it is already in state (`subjQ`, `attempted`, `allocated`, `incorrect`);
it only needs rendering per topic instead of as one summary. Recompute after a
block is created so the unused count visibly drops.

**4c.** Show the same totals in the header summary: selected topics, questions
available in the chosen pool, and how many remain after this block is built.

## Phase 5 — reset, scoped and shared

**5a.** One implementation, in `shell.js`, used by Practice, Create Test and the
left rail. Three copies of a destructive action is how they drift.

**5b.** Scope picker: **whole course** or **specific topics** (multi-select).

**5c.** Be explicit about what is cleared — a reset that leaves half the state
behind is worse than none:

| Cleared | Why |
|---|---|
| `question_responses` for the scope | the answers themselves |
| `custom_tests` blocks in scope | frees allocation, so questions return to Unused |
| `session_progress` rows in scope | kills in-flight sessions that would resurrect old answers |
| `attempts` / `attempt_items` in scope | otherwise Performance still shows the old accuracy |
| `saved_questions` | **not** by default — a separate list. Offer as a checkbox. |

**5d.** Do it in **one `SECURITY DEFINER` RPC**, `reset_progress(p_subject_id,
p_topics text[], p_include_saved boolean)`, gated on `auth.uid()`. Four
client-side DELETEs can half-fail and leave a student in a state no one can
reason about.

**5e.** After it returns: drop the caches (2c), re-read, and show the new counts
without a manual refresh.

---

# Order, and why

1. **Phase 1** — smallest change, fixes three complaints, and everything else is
   easier to verify once there is one session per topic.
2. **Phase 2** — the numbers must be true before a reset can be seen to work.
3. **Phase 5** — reset depends on 2c/2d to look instant.
4. **Phase 4** — independent, safe to do any time.
5. **Phase 3** — smallest, do it alongside anything.

# Risks worth stating

- **Phase 2 changes what every progress number means.** Coverage and accuracy
  will shift on first load, because they will finally count answers from
  sessions that were never formally ended. That is the fix working, but it will
  look like a data change. Worth a note in the UI or a heads-up before deploying.
- **Phase 5 is destructive and irreversible per scope.** The confirm sheet must
  name the scope and the counts ("This clears 47 answers across 3 topics"), not
  just say "Reset".
- **Phase 1 retires the un-pooled topic path.** Any `session_progress` row under
  an old `qbank:<subject>:topic:<topic>` key becomes orphaned. Decide: migrate
  them onto the new block, or leave them (they simply stop being read). Migrating
  is the kinder option for anyone mid-topic.

# Fix the block model, Dashboard focus, Saved page, Performance, and the Unused-pool bug

Five connected problems found in live testing. They share one root cause: the
app still lets a student open a whole course as a single unbounded session, and
"used" questions are tracked by *answers* instead of *allocation*. Fix in the
order below. Hold the engineering standard in `prompts/student-ia.md` (security,
all states, no regressions, accessibility, verification). Commit + push + verify
each part on localhost.

---

## 1. KILL the mega-block (highest priority — breaks the product approach)

**Symptom:** Dashboard shows "CONTINUE WHERE YOU LEFT OFF · Internal Medicine ·
Item 6 of **404**"; Practice shows "CONTINUE · Internal Medicine · 0 of **404**
questions" and "Internal Medicine — Cardiology · 0 of **92**". A student is
dropped into the entire course as one endless block. This is against the product
model: study happens in **sized, labeled blocks**.

**Root cause (verified):** `shell.js` → `goPractise(sub)` called with **no
topic** sets only `recall-subject`, clears `recall-test-id`, and opens the
runner, which then loads *every* published question in the subject as one
session. `launchQuestionBank()` calls exactly that. The resulting
`session_progress` row (`qbank:<subject>`) is what renders as those black
CONTINUE bars on Dashboard and Practice.

**Fix:**
- **Remove the subject-wide launch entirely.** Delete `launchQuestionBank()` and
  any `goPractise(sub)` call without a topic. A subject click must route to that
  course's block view (topics + your tests), never straight into 404 questions.
- **Topic practice must create a real, sized, labeled block** — not an unbounded
  session. Practising a topic creates a `custom_tests` row (default size ~20,
  respecting the pool rules in §5) with a full label
  ("Internal Medicine · Cardiology · 20 Q · tutor · <date>") and launches that.
  If a topic has fewer questions than the block size, use what's there.
- **Migrate the existing bad sessions:** any `session_progress` row that is
  subject-wide (no topic, no test id) must stop rendering as a CONTINUE bar.
  Don't delete a student's answered history — hide/retire the row and let the
  answers stand (they already live in `attempt_items`).
- **Done when:** no path produces a block containing an entire course; every
  CONTINUE/resume row on Dashboard and Practice refers to a labeled block with a
  finite, sensible size; a fresh student clicking a subject lands on that
  course's topics/tests, not the runner.

## 2. Fix the "Unused" pool so questions leave it when ALLOCATED

**Symptom (your example):** a student builds 50 Q from **Unused**, finishes it,
then builds another 50 Q from Unused — and gets the **same 50 questions** again.

**Root cause (verified, `Create Test.dc.html` ~line 266):**
`if (pool === 'unused') return !s.attempted[id];` — `attempted` is built ONLY
from answered `attempt_items`. Nothing accounts for questions already **assigned
to a created block**, so an allocated (or unfinished, or skipped) question stays
"Unused" forever and gets handed out again.

**Fix — allocation-based exclusion (this is how UWorld behaves):**
- A question becomes **used** the moment it is placed into a block, not when it
  is answered. Compute `allocated` = the union of `question_id`s in this user's
  existing `custom_tests.pool` values (plus any topic-practice blocks from §1),
  and exclude them from the Unused pool:
  `unused = published ∧ ¬attempted ∧ ¬allocated`.
- Do this in ONE place so every consumer agrees: prefer a user-scoped SQL view
  (e.g. `user_question_state` → question_id, subject_id, topic, attempted,
  correct/incorrect, flagged, allocated) and have Create-a-Test, Practice pool
  counts, and topic practice all read it. No per-page re-derivation.
- **Pool exhaustion must be honest:** if Unused has fewer than the requested
  count, say so ("Only 32 unused questions left in these topics") and offer
  either a smaller block or another pool — never silently repeat questions.
- Add a **"Reset used questions"** action per course (with confirm) so a student
  can deliberately start over. Deleting a block should return its unanswered
  questions to Unused.
- **Done when:** building two consecutive 50 Q Unused blocks yields **100
  distinct questions**; pool counts drop by the block size immediately after
  creation; exhaustion is stated clearly; deleting an unstarted block returns
  its questions to the pool.

## 3. Dashboard — refocus on courses and their topics

**Symptom:** the Dashboard leads with a mega-block bar and scattered stat cards
(Questions done / Overall correct / Avg time / Flagged / Build a test / Focus
next / Recent blocks / My subscriptions). The main object of the product — **the
courses and their topics** — is a small strip. It reads unfocused.

**Fix:** rebuild the Dashboard around the course as the primary object:
- **Primary: your courses.** Each enrolled course as a substantial card showing
  real progress (distinct questions done / total, % correct), its **topics**
  underneath with per-topic progress, and a direct action per topic (practise)
  and per course (build a test). This is the hero of the page, not a strip.
- **Secondary: continue** — resume the most recent *labeled block* (post-§1), if
  any. One row, not a giant black banner.
- **Tertiary, compact:** a small stat strip (questions done, accuracy, streak)
  and quick links (Saved & flagged, Performance, Create a test).
- Remove or fold in: "Recent blocks" (belongs in Practice), "Build a test" card
  (make it an action on the course card), "Focus next" (fold into the weakest
  topic on its course card), "My subscriptions" (merge into the course cards —
  show expiry/renew there).
- Keep the shipped SWR caching, skeletons, empty and error states. A student
  with no course yet sees one clear "Browse courses" call to action.
- **Done when:** courses+topics visibly dominate the page; every number is real;
  no giant course-wide block; a new student and a heavy user both get a sensible
  page; nothing regresses.

## 4. Saved & flagged gets its own page

**Note — this REVERSES part of an earlier locked decision.** The student-IA plan
merged Saved into the Dashboard; testing shows it needs to be a real destination.
`My Courses` stays merged (its content belongs on the course cards, §3).

**Fix:** restore/keep `Saved.dc.html` as a first-class page, linked from the
sidebar (it already is) and the Dashboard:
- Full list of saved & flagged questions grouped by course, filter chips
  (all / flagged / has-note), search.
- **Full question preview inline** — stem, choices, correct answer, explanation
  blocks, wrong-why — via the gated `get_saved_question_full` RPC from the
  student-IA spec (returns nothing unless the caller saved or attempted that
  question). This is the "saved questions don't have the full preview" fix.
- Edit/remove the note inline (optimistic, with rollback), unsave, and
  "practise these" → builds a block from the flagged set.
- Handle: a saved question later unpublished/deleted (tidy "no longer
  available"), saved-but-unattempted, empty state, signed-out.
- **Done when:** Saved & flagged is reachable as its own page, shows the full
  question + explanation inline, and the RPC is verified to return nothing for a
  question the caller never saved/attempted.

## 5. Performance — make it matter or delete it

**Symptom:** the page is thin and doesn't help a student decide anything.

**Decision required from the owner. Recommendation: rebuild it, don't delete it**
— exam-prep students pay precisely for feedback, and the data already exists
(`user_topic_progress`, `user_subject_stats`, `user_daily_activity`,
`attempt_items`). A version that earns its place:
- **Topic mastery grid** per course: every topic as a cell coloured by accuracy,
  with coverage (distinct answered / total). One glance = where you stand.
- **Weakest topics, actionable:** ranked list (min-attempt threshold so 1/1
  doesn't read as 100%), each with a one-click **"Practise this topic"** that
  builds a block (§1/§2 rules).
- **Trend:** accuracy and questions/day over time; current streak.
- **Mistake review:** your incorrect questions, with a "build a block from these"
  action (this is the single most valuable feature in a QBank).
- **Timing:** average seconds/question vs your own baseline (no peer data —
  don't fabricate percentiles).
- Honest zero-state for a new student explaining what will appear.
- **If the owner chooses deletion instead:** move streak + accuracy + weakest
  topic onto the Dashboard course cards, delete `Performance.dc.html`, and prune
  every nav/link reference. Do not leave a stub.
- **Done when:** every element answers "what should I study next?", or the page
  is fully removed with its value relocated — no thin middle ground.

---

## Cross-cutting acceptance
1. **Two consecutive Unused blocks share zero questions** (the headline bug).
2. **No block contains a whole course**; every block is labeled and finite.
3. Dashboard leads with courses + topics; Practice holds blocks/tests; Saved is
   its own page; Performance is either genuinely useful or gone.
4. Pool counts, progress, and mastery all read from ONE shared source — no page
   re-derives them differently.
5. States: new student (no course, no history), mid-use, pool exhausted, expired
   access, signed-out, error+retry — all handled on every touched page.
6. No regression in the runner, Results, Create-a-Test hand-off, or admin.
7. Post a QA log: what changed, the states exercised, and proof of #1 and #2
   (e.g. the distinct-question counts from two consecutive blocks).

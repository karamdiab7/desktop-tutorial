# 777Uni — what to build next, in plain language

Each item says: **what happens now**, **what should happen**, and **how long**.
Cross out anything you don't want, or move it up or down.

> **Status, 4 August 2026.** This list is no longer untouched, and "Nothing is
> started" — which is what this line used to say — would send the next reader to
> rebuild finished work. Done: **all of Block A**, **all of Block C**, and B1's
> engine plus the card that finally surfaces it. Dropped by decision: **B4**.
> Still to build: **B2**, **B3**, **B5**, and Block D. Each heading below carries
> its own state, so this summary and the items cannot drift apart.

---

# BLOCK A — make the numbers honest

Everything else is hard to check while the app shows wrong numbers.

### A1 · Delete the fake "71%"

> **Done. The runner shows a peer figure only when there is a real one to show (there is not yet), and Results stopped deriving one from a hardcoded 68.**

**Now:** under every question it says *"71% of peers got this right."* That
number is fake. It is typed into the code and shown on every single question.
**Should be:** show nothing there, until A-block item B2 makes it real.
**Why it matters:** if a student notices one invented number, they stop trusting
all of them.
**Time:** 15 minutes.

### A2 · Make "practise a topic" go to the same place everywhere

> **Done. RecallNav.goSubject is the single route; the rail opens the course in place rather than reloading.**

**Now:** opening Cardiology from the **Dashboard** and opening Cardiology from
the **Practice page** create *two separate sessions*. Different questions,
separate answers. That's why answering in one doesn't show in the other, and why
the Practice page only gives 20 questions instead of the whole topic.
**Should be:** one topic = one session, wherever you open it from.
**Why it matters:** this single fix solves three of the problems you reported.
**Time:** 1–2 hours.

### A3 · Check no other button has the same problem

> **Done. Swept repo-wide; "Practise all topics" was the last offender and is gone.**

**Now:** the Practice page had its own private way of opening a topic. Other
buttons might too.
**Should be:** every button uses the same one.
**Time:** 30 minutes.

### A4 · Stop the app silently cutting a topic to 20 questions

> **Done. A topic is served whole. The 20-cap survives only for the free preview of a course you have not bought, where it is the truth.**

**Now:** when something goes wrong, the app quietly serves 20 questions and says
nothing. That's how A2 stayed hidden.
**Should be:** it says *"showing 20 of 92 — something went wrong."*
**Time:** 30 minutes.

### A5 · Make Dashboard, Practice and Performance show live progress

> **Done. user_topic_progress / user_subject_stats drive all three pages.**

**Now:** the app records your answer immediately, but Dashboard, Practice and
Performance read from an **older record** that only updates when you press "End
test". So they lag behind. Create Test reads the live one, which is why it's
correct and the others aren't.
**Should be:** all pages read the live record.
**Why it matters:** this is the lag you noticed, and yes, it affects Performance
most.
**Time:** 3–4 hours.

### A6 · Update instantly, and across open tabs

> **Done. RecallProgress fires across tabs.**

**Now:** the app shows the last-remembered numbers first, so after a reset it
looks like nothing happened. And two open tabs don't tell each other anything.
**Should be:** answering or resetting updates the screen straight away, in every
open tab.
**Time:** 2 hours.

---

# BLOCK B — turn the bank into a study system

This is the part that makes 777Uni different from "a pile of questions". All of
it is small, because the app **already records** what's needed and just doesn't
use it.

### B1 · Bring back questions you got wrong, at the right time

> **Engine done (0037: due_at on every answer, srs_gap_days, due_review_counts/ids, the Due pool). The card that tells you something is due shipped 4 Aug — until then the schedule ran in silence.**

**Now:** you get a question wrong, and unless you go looking for it, you never
see it again.
**Should be:** the app schedules it — 1 day, then 3, 7, 16, 35, 90 (the
research-backed schedule under *Decisions* below). The Dashboard gets one card:
**"Due today — 23 questions."**
**Why it matters:** this is the difference between *"I did 400 questions"* and
*"I remember 400 questions"* — and it's the reason someone renews their
subscription. It also gets better the longer someone uses the app.
**Time:** 1 day. This is the most valuable item on the whole list.

### B2 · Real peer percentages (replacing the fake one)

> **NOT STARTED. The tile is built and stays hidden until this is real.**

**Now:** fake 71%.
**Should be:** the true figure, calculated from what your actual students
answered. Shown only once enough students have answered it — otherwise it says
"not enough data yet".
**Bonus:** you can then offer *"hard questions only"* when building a test.
**Time:** half a day.

### B3 · Automatically catch wrong answer keys

> **NOT STARTED.**

**Now:** you found 47 questions with answer problems by hand, and it took a day.
**Should be:** if 90% of students get a question wrong, that's usually **not a
hard question — it's a wrong answer**. The app flags those into the admin
"Needs attention" list by itself.
**Why it matters:** wrong answers destroy trust faster than missing questions.
**Time:** 2 hours.

### B5 · Let students report a bad question

> **NOT STARTED.**

**Now:** a student who spots a wrong answer has no way to tell you.
**Should be:** one tap, straight into your admin list.
**Time:** 2 hours.

---

# BLOCK C — the things you asked for

### C1 · Create Test: don't pre-tick every topic

> **Done. Nothing is pre-ticked.**

**Now:** all topics are selected by default.
**Should be:** nothing selected. The student chooses. The only default stays
**"Which questions → Unused"**. The Start button stays off until they pick a
topic.
**Time:** 1 hour.

### C2 · Show how many questions are left, per topic

> **Done. Each topic shows its unused count.**

**Now:** no way to see what's remaining.
**Should be:** each topic row shows `Cardiology — 92 total · 47 unused · 12
incorrect`, and the "unused" number drops as they build tests.
**Time:** 2 hours.

### C3 · A reset that lets you choose what to reset

> **Done. Tick-boxes for tests, saved and mistake history.**

**Now:** reset exists only on the Practice page, and it wipes the entire course.
**Should be:** choose **whole course** or **specific topics**.
**Important:** it must clear *everything* — answers, created tests, unfinished
sessions, and history. If history isn't cleared, Performance keeps showing the
old score and the reset looks broken.
**Time:** half a day.

### C4 · Put reset where people need it

> **Done. On the course page and in the rail.**

**Should be:** on Create Test, on Practice, and in the left menu.
**Time:** 1 hour.

### C5 · Make the back button go back

> **Done. Block identity lives in the URL, so Back and refresh both work.**

**Now:** the arrow at the top left always goes to the Dashboard, no matter where
you came from.
**Should be:** it goes to the page you were actually on.
**Time:** 30 minutes.

---

# BLOCK D — keeping students coming back

### D1 · Streaks and a daily goal

> **NOT STARTED — out of scope for now.**

The app **already counts** how many questions you answer each day — it just
never shows it. A streak and a "20 today" goal is the cheapest way to bring
people back daily.
**Time:** 3 hours.

### D2 · A real mock exam

> **NOT STARTED — out of scope for now.**

Timed, no explanations until the end, then a score report showing where they
rank. This is what students buy in the weeks before an exam.
**Time:** 2–3 days.

### D3 · Works without internet

> **NOT STARTED — out of scope for now.**

Your students are on mobile data and on the bus. Download a block, answer
offline, and it syncs when they're back online.
**Time:** 3–4 days.

---

# Still outstanding, separate from all this

- **Change your Supabase key** — it appeared on screen in old screenshots. Only
  you can do this.
- **Turn on leaked-password protection** — one toggle in Supabase settings.

Two items that used to live here are done, and are recorded rather than deleted
because a stale "still outstanding" list is worse than none — anyone reading it
would act on something that is no longer true:

- ~~The 640 new questions are imported but unpublished.~~ **Done.** All 1044
  questions across both courses are `Published`.
- ~~107 questions have broken images.~~ **Done.** Every figure is self-hosted:
  928 storage objects referenced, none missing, no third-party URLs in either
  the database or the repo files. `python data/imports/doctor.py` is the check.

---

# Decisions — answered, locked

| | Question | Answer |
|---|---|---|
| 1 | Explain the corrected scores, or fix silently? | **Quietly correct.** No notice. |
| 2 | Move people mid-topic onto the new session? | **No — accept they restart.** |
| 3 | Repetition timing | **Use a research-backed schedule** (see below) |
| 4 | "How sure were you?" tagging | **Dropped entirely.** Not building B4. |
| 5 | Should reset clear saved/flagged? | **No — plus a tick-box for those who want it.** |
| 6 | Reset safety | **Confirmation screen AND a 10-second undo.** |
| 7 | Next exam period | Unknown — mock exam stays where it is, movable later. |

## The repetition schedule (decision 3)

Grounded in the distributed-practice literature rather than picked by feel:

- **The spacing effect** (Ebbinghaus, 1885; Cepeda et al., *Psychological
  Bulletin*, 2006 — a meta-analysis over 254 studies) — spaced review beats
  cramming, reliably and by a wide margin.
- **Gap size should scale to how far away the test is** (Cepeda et al.,
  *Psychological Science*, 2008): the best gap is roughly **10–20% of the
  retention interval**. For an exam weeks-to-months out, that means gaps of days
  to a few weeks — not hours.
- **Expanding vs fixed gaps is genuinely unsettled.** Karpicke & Roediger (2007)
  found equal intervals can match or beat expanding ones. Expanding is chosen
  here because it costs far fewer reviews for similar retention, which matters
  when a student has a thousand questions and limited evenings.
- **Lapses relearn faster than new material**, so a wrong answer returns to a
  short gap but not all the way to zero (Leitner, 1972; SM-2, Wozniak 1990).

**The schedule:**

| Step | Gap | |
|---|---|---|
| new | — | first seen |
| 1 | **1 day** | |
| 2 | **3 days** | |
| 3 | **7 days** | |
| 4 | **16 days** | |
| 5 | **35 days** | |
| 6 | **90 days** | |
| cap | **180 days** | effectively "known" |

- **Right** → move up one step.
- **Wrong** → back to step 1 (1 day), not to zero — relearning is faster than
  learning, and dropping a nearly-known question to nothing wastes the student's
  evening.
- Because B4 was dropped, the only signal is right/wrong. That is exactly what a
  Leitner-style stepped schedule is designed for, so nothing is lost by cutting
  it.

**Worth revisiting once exam dates exist.** If a student tells us their exam is
in six weeks, the gaps should compress to fit — that is the single biggest
improvement available to this schedule, and it needs one date field.

# If you want the fastest visible improvement

Do these, in this order — about a week:

**A1 → A2 → A5 → A6 → C1 → C2 → C5 → B1 → B2 → B3**

You'd end up with: honest numbers, topics that work the same everywhere, live
progress, a test builder that shows what's left, a working back button, questions
that come back when you're about to forget them, and automatic detection of wrong
answers.

Reset (C3, C4) comes straight after — it's only later because it needs A5 and A6
first, or it will look broken.

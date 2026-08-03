# Plan — Phase 2: the 20-question bug, the layout, and making "flagged" mean one thing

Follows `runner-tools-and-shortcuts.md`, which is built. Nine items, grouped so
the ones that share a root cause get fixed once instead of three times.

Every claim below was checked against the code in this repo today. Line numbers
are from the files as they stand after `e7b3085`.

**Three of the nine turn out to be the same bug wearing different clothes.**
That is the most useful thing in this document, so it is first.

---

## Part A — Bugs

### A1 · The set collapses to 20 questions

You reported it from the Results page. It is not a Results bug. It is a runner
bug that Results is one of several ways to trigger, so I audited every entry
point rather than patching the one you saw.

**The mechanism.** `Question Bank.dc.html:594`:

```js
loadQuestionSet() {
  let testId = null; try { testId = localStorage.getItem('recall-test-id'); } catch (e) {}
  if (!testId) { this.loadBySubject(); return; }
  try { localStorage.removeItem('recall-test-id'); } catch (e) {}   // ← consumed here
  …
}
```

The block id is **read once and immediately deleted**. If anything makes the
runner load its questions a second time, the id is gone, so it falls through to
`loadBySubject()` — and that function ends with (line 586):

```js
filter += '&limit=' + this.SUBJECT_FALLBACK_LIMIT;   // SUBJECT_FALLBACK_LIMIT = 20
```

**Twenty. Hard-coded.** That is where the 20 comes from, in every case.

**Every way to reach it.** I traced all twelve routes into the runner:

| Route | Sets the block id? |
|---|---|
| Practice → your tests (`Practice.dc.html:453`) | yes |
| Practice → topic (`shell.js:396`) | yes |
| Rail → Continue / resume (`shell.js:466`) | yes |
| Dashboard → due for review (`shell.js:598`) | yes |
| Saved → "Practise these" (`Saved.dc.html:462`) | yes |
| Performance → weak topic (`Performance.dc.html:247`) | yes |
| Revision → start (`Create Test.dc.html:528`) | yes |
| **Results → "Retry this set in exam mode"** (`Results.dc.html:199`) | **only when the source block still has a pool.** If `pool.length` is 0 it calls `done(null)` and navigates anyway — straight into the 20-question fallback. **This is the one you saw.** |
| **Browser refresh, mid-block** | **no — the id was deleted on first load.** Refresh a 92-question block and you come back to 20. |
| **"Try again" after a network error** (`retryLoad`, line 533) | **no — same reason.** The id is already consumed, so recovering from a dropped connection silently swaps your block for a 20-question slice. |
| **Switching subject in-page** (`onPickSubject`) | no — by design, but it lands in the same silent cap |
| Direct navigation / bookmark | no |

So: **four broken paths, not one.** "Sometimes" is the refresh.

**The fix.**

1. **Stop consuming the id.** Move it from `localStorage` to a durable key that
   is cleared on *Finish*, not on *read*. A block is a thing you are inside
   until you finish it; the id should live exactly that long.
2. **`retryLoad()` and `onPickSubject()` prefer `state.testId`** when it is
   set, so a retry reloads *your* block.
3. **`Results.retryExam()` must not navigate on an empty pool.** If the source
   block has no pool there is nothing to retry — say so and keep the student on
   the page, rather than sending them somewhere that quietly does something
   else.
4. **`loadBySubject()` stops being a silent slicer.** When a topic is known it
   builds the real block (the same path `RecallNav.goPractise` uses) instead of
   taking 20 rows. The 20-cap survives only for the genuinely unbounded case —
   a whole course with no topic — and there it keeps the warning banner that is
   already written (`isCapped` / `cappedMsg`).
5. **A guard test** so this cannot come back: given a block id, the runner must
   load the pool; assert `QUESTIONS.length === pool.length`.

**Also check:** the same "read-once, delete" pattern is used for
`recall-topic` (line 706). It has the same failure on refresh — a topic block
loses its topic and widens to the whole course. Same fix, same commit.

---

### A2 · Clicking an incorrect question in the "Incorrect" filter makes it vanish

Real bug, one line, and it is a design error rather than a typo.

`Question Bank.dc.html:1520`:

```js
const state = isCur ? 'current'
  : !done ? 'unanswered'
  : hideMarks ? 'answered'
  : gotRight ? 'correct' : 'incorrect';
```

`isCur` wins over everything. And the filter (line 1541) is:

```js
if (s.navFilter === 'incorrect') return p.state === 'incorrect';
```

So the moment you click an incorrect tile, that question becomes the current
one → its state flips from `'incorrect'` to `'current'` → **the filter excludes
the tile you just clicked.** If it was the last one wrong, the grid empties
entirely. Exactly what you saw.

The `unanswered` filter has a hand-patch for the same problem
(`|| (p.state === 'current' && …)`), which is the tell: the shape was already
causing trouble and got papered over once.

**The root cause: "current" is not a state, it is a decoration.** Where you are
and how you did are independent facts, and one is overwriting the other.

**The fix — three independent visual channels:**

| Channel | Meaning | How |
|---|---|---|
| **Fill** | how you did | white unanswered · green correct · red incorrect · grey answered-in-exam-mode |
| **Ring** | where you are | 2px accent outline with a 2px offset, *on top of* the fill |
| **Wedge** | flagged | the corner triangle, unchanged |

`state` then only ever means how you did, so the filter reads it safely and no
tile can disappear from under the cursor. This also fixes A3 for free.

---

### A3 · After submitting, the current tile hides its own result

Same line, same cause. `Question Bank.dc.html:1530`:

```js
if (isCur) st = { ...st, background: accent, borderColor: accent, color: '#fff', fontWeight: '600' };
```

The current tile is painted solid blue **after** the green/red is applied, so it
overwrites it. Submit an answer and stay on the question: the navigator tells
you nothing about how it went until you navigate away. In exam mode the tile is
solid blue against grey neighbours, so "where am I" is visible but "did I answer
this" is not.

The ring-instead-of-fill change in A2 fixes this by construction: fill keeps
showing the result, ring keeps showing the position, and **both are visible at
once, in both modes.** Nothing extra to build.

One deliberate exception, already agreed in the earlier plan (amendment d):
while an **exam-mode** set is live the fill stays neutral grey for every
answered question. Exam mode's whole promise is that you do not learn your score
until the end. The ring still shows you where you are — that is navigation, not
feedback.

---

## Part B — Flags, names and labels

### B1 · The flag button is a single switch, everywhere

You are right that it does not behave that way, and I found why. It is subtler
than a missing write — **the server side is already correct.** `toggleFlag()`
writes `saved_questions`, `toggleSave()` is an alias for it, and the Saved page
and Revision's Flagged pool both read that table. The plumbing is fine.

The bug is in the *button*, at `Question Bank.dc.html:1049` and `:1454`:

```js
const curFlagged = !!s.flags[s.idx] || !!s.saved[q.qid];   // display: OR of both
…
toggleFlag() {
  const was = !!this.state.flags[i];                       // action: ONE of them
```

Two different sources for one control:

- `flags` is keyed by **position in this block** and lives in the session
  snapshot.
- `saved` is keyed by **question id** and comes from the server.

The *display* ORs them, so a question you flagged last week correctly shows
"Flagged" when it turns up in a Revision block. But the *click handler* reads
only `flags[i]`, which is `false` in a block you have never flagged anything in.
So it computes "was not flagged → flag it" and **writes another flag.** The
button says Flagged, you press it to remove the flag, and it stays flagged.
**You cannot un-flag a question outside the block you first flagged it in** —
which is precisely what you described.

There is a second symptom from the same split: the navigator's flag wedge and
the "Flagged *n*" filter count read `s.flags[i]` **only** (lines 1529, 1544).
So in a Revision block the toolbar says "Flagged" while the navigator shows no
wedge and the filter counts zero. Two indicators of one fact, disagreeing.

**The fix — one source of truth, the server:**

1. `curFlagged`, `toggleFlag()`, the navigator wedge and the Flagged filter all
   read **`s.saved[q.qid]`**. Question id, not block position.
2. `flags` stops being state and becomes what it should have been: an offline
   mirror, written after the server write succeeds, read only when signed out.
3. `loadSaved()` already runs per subject on load, so a block opens with the
   correct flag state on every question with no extra request.
4. Un-flagging from anywhere — runner, Saved page, a Revision block — is the
   same `DELETE`, so it takes effect everywhere at once.

After this: flag it in a topic block, it appears on Saved & flagged; open a
Revision block built from your flags, the button is lit; press it, the flag is
gone from the Saved page too. One switch.

---

### B2 · Block names say what the block is

`Practice.dc.html:613`:

```js
title: t.title ? (t.title + ' · ' + count + ' questions')
  : t.mode === 'topic' ? (topics[0] + ' · ' + count + ' questions')
  : (count + '-question ' + (t.mode === 'exam' ? 'exam' : 'tutor') + ' test'),
```

That last line is your **"2 questions tutor test"**. It only fires for blocks
with no `title` — which means every block created before migration `0039` added
the column. So this *was* fixed, for new blocks only, and your existing blocks
kept the old name. The naming code is not wrong; the old rows are unnamed and
the fallback has nothing to work with.

**The fix:**

1. **A migration to backfill `title` on existing rows**, derived from what each
   block actually contains — `mode`, `topics`, and where possible the pool's
   overlap with your incorrect and flagged sets. Old blocks stop needing a
   fallback at all.
2. **The name format you asked for**, on one line:
   `2 incorrect/flagged questions · tutor mode`
   — count, what the questions *are*, then the mode. Where a block draws from
   more than one source they are listed in the name, because "Revision · 12"
   does not tell you whether you are about to redo mistakes or review flags.
3. **A second line underneath: course, then topic.**
   `Cardiology · Ischaemic heart disease`
   Today that line (`topics:`) shows topics and a date, and never names the
   course — so two blocks from two courses look identical in the list. Date
   moves to the right, next to the status chip, where it belongs.
4. The same naming function is used by Practice's block list, the resume card
   (`Practice.dc.html:533`, which currently builds its own third variant), and
   the runner's header — so all three cannot drift apart again.

---

### B3 · Every question says why it is in the block

This is built (`whyChips`, `Question Bank.dc.html:1479`) with three labels —
*Got this wrong last time*, *Due for review*, *Flagged* — but two things limit
it:

1. **It hides itself after you submit** (`if (!s.submitted)`, line 1480). The
   reasoning was that "Incorrect" beside a correct answer contradicts itself.
   Fair, but it means half the time the label is not there, and a student
   flicking through a block sees it appear and vanish.
2. **"Saved" is not a separate label.** Saving and flagging are one act now
   (that was the right call), so there are three real sources — *wrong before*,
   *flagged*, *due* — and the chip set should say exactly those three.

**The fix:** keep the chips visible after submit, but reword the tense so they
cannot contradict the result — *"You got this wrong before"* stays true whatever
happens this time. Add the matching marker to the navigator tile so the same
information is available without opening every question: a thin left edge in the
chip's colour. That makes the navigator a map of *why*, not just *how*.

---

### B4 · Practice sidebar: a subject opens its topics

`shell.js:357`:

```js
function goSubject(sub) {
  … localStorage.setItem('recall-subject', sub.name); …
  go('Practice.dc.html');
}
```

It sets the subject and reloads Practice at the top of the page. If you are
already on Practice, the visible result is a page flash and nothing else — the
topics are further down and not opened. That is your "it takes me to the home of
the practice page".

**The fix:**

1. `goSubject` records which subject to open (`recall-open-subject`) and, when
   Practice is already the current page, **does not navigate** — it calls into
   the page to expand that subject.
2. Practice reads the key on load, expands that subject's topic list, and
   scrolls it to the top of the viewport with `scrollIntoView`.
3. The subject's row in the rail gets the `on` class while it is the open one,
   so the rail shows where you are — today only page links do.

Result: clicking Cardiology in the rail shows Cardiology's topic blocks,
wherever you clicked it from.

---

### B5 · "Create a test" is gone from the interface

The rail is already correct — `shell.js:506` says **Revision**. The old wording
survives in five other places:

| File | Line | What it says |
|---|---|---|
| `Practice.dc.html` | 63 | `+ New test` (the main button) |
| `Practice.dc.html` | 201 | `+ New test` (the empty-state button) |
| `Practice.dc.html` | 141 | `Your tests · made by you` |
| `Practice.dc.html` | 286 | `Advanced options ›` → the Revision page |
| `Lectures.dc.html` | 45 | `Create a test` |
| `Home.dc.html` | 416 | `Create a test` |

**The fix — one sweep, with the right word in each place.** These are not all
the same thing, so they do not all become "Revision":

- The two `+ New test` buttons build a block from *your* questions → **"New
  revision block"**.
- `Your tests · made by you` → **"Your blocks"** (they are not all tests, and
  some were built by Practice).
- `Advanced options` → **"More revision options ›"**.
- `Lectures` and `Home` → **"Start revision"**.

The file stays `Create Test.dc.html` — renaming it touches two dozen references
for no student-visible gain — but no student-visible string says "create a
test" anywhere.

I will also grep the whole repo for `test` in student-facing strings as part of
this, so the sweep is complete rather than the six I happened to find.

---

## Part C — The layout

You described the problem accurately, so this section is about *why* it happens
— the specific numbers — and what replaces them.

### What is actually wrong, measured

**1. The page is capped at 1160px.** `Question Bank.dc.html:97`:

```html
<div class="qgrid" style="width:100%;max-width:1160px; … gap:20px">
```

On a 1920px screen: 1920 − 264 (navigator) − 44 (page padding) = **1612px
usable, of which 1160 is used.** 452px thrown away, 226 on each side. On a
1440px laptop it happens to fit almost exactly — which is why this was never
caught. The waste starts at about 1500px and grows.

**2. Every panel wears a modal's shadow.** The cards use
`rgba(0,0,0,.22) 3px 5px 30px 0px` — that is `--shadow-card`, and the design
system's own token file says *"Shadow is rare and always soft."* It is meant to
lift a dialog off the page. Applied to three panels that sit side by side, it
makes each one look detached and hovering. **That is the "floating" you are
seeing, and it is a token used against its own instructions.**

**3. There is no spacing system.** Counting the padding, margin and gap values
in this one file: 6, 8, 9, 10, 11, 13, 14, 18, 20, 22, 24, 26, 28, 30. **Four­teen
different values.** Nothing lines up with anything because nothing was ever
meant to.

**4. The navigator is a separate object.** It has its own `border-left`, its own
background, its own internal padding scale (14px, where the question card uses
28/30). It reads as a panel bolted to the side of a page rather than a column of
one workspace.

**5. The columns are proportioned by feel.** Line 1644:

```js
gridCols: showMarks ? 'minmax(0,1.04fr) minmax(0,0.96fr)' : 'minmax(0,1fr) minmax(0,0.74fr)'
```

`1.04fr / 0.96fr` is not a ratio anyone can align to — and it *changes when you
submit*, so the whole page shifts sideways at the exact moment you start
reading.

### The redesign

**One workspace, three columns, one surface.**

```
┌──────────────────────────────────────────────────────────────────────┐
│  toolbar — flush, 52px, hairline under                               │
├────────────────────────────┬────────────────────────┬────────────────┤
│  QUESTION                  │  EXPLANATION           │  NAVIGATOR     │
│  chips · stem · figure     │  (in place after       │  summary       │
│  choices                   │   submit, same         │  filters       │
│                            │   surface, hairline    │  grid          │
│                            │   between)             │  finish        │
├────────────────────────────┴────────────────────────┼────────────────┤
│  footer — prev · submit/next                        │                │
└─────────────────────────────────────────────────────┴────────────────┘
```

**Width.** `max-width: 1160px` → `min(100%, 1560px)`, with the page padding on
the 8px scale. Reading comfort is protected where it actually matters — the
**stem's measure is capped at 72 characters** — instead of by narrowing the
entire application. Long tables and wide figures get the full width they need;
prose does not.

**Grid.** A real 12-column grid at 8px gutters:

| Viewport | Question | Explanation | Navigator |
|---|---|---|---|
| ≥ 1440px | 5 cols | 4 cols | 3 cols (280px) |
| 1100–1440 | 7 cols | 5 cols | drawer |
| < 1100 | 12 cols, stacked | 12 cols | drawer (already built) |

Fixed at every width — **the columns do not move when you submit.** Before
submitting, the explanation column holds the "choose an answer to unlock"
placeholder that already exists, so the space is not empty, it is promised.

**Spacing — 8 / 16 / 24 / 32, nothing else.**

| Use | Value |
|---|---|
| Inside a chip, between tiles | 8 |
| Between elements in a group | 16 |
| Card padding, column gutters | 24 |
| Between major sections | 32 |

Every one of the fourteen current values maps to one of these four. Nothing is
left at 13 or 22 or 26.

**Surface and depth.** The three columns become **one white surface** with
`--radius-large` on the outside only, divided by 1px `#ececf0` hairlines. No
shadow on anything that is part of the page. `--shadow-card` is kept for what it
is for: the figure viewer, the notes drawer, the shortcuts popover, the mobile
navigator. **Depth then means "this is on top of the page", which is
information.**

**Hierarchy.** One scale, four steps, and the question is the largest thing on
screen:

| Element | Size / weight |
|---|---|
| Question line | 20px / 600 |
| Stem | 17px / 400, line-height 1.6, ≤72ch |
| Choices | 15px / 400 |
| Explanation body | 15px / 400, line-height 1.65 |
| Meta, chips, labels | 12px / 600 uppercase, `--text-tertiary` |

**Alignment.** Every control on one of two heights — 32px (chips, filters, tool
buttons) or 40px (primary actions, navigator tiles). All text baselines on a 4px
rhythm. The toolbar, the column tops and the navigator header share a single
top line, so the eye has one horizontal to rest on rather than three.

**Density.** Card padding 28/30 → 24. Footer 60px → 56px. Toolbar unchanged at
52px. Roughly **60px of vertical space returned to the question** — about two
more lines of a vignette visible without scrolling on a 768px-tall laptop.

**Colour.** Unchanged, and deliberately so: one accent (`--blue`), green and red
reserved for correctness, everything else greyscale. The premium feel you are
after comes from restraint and alignment, not from adding colour.

### What this is measured against

Not "does it look nicer" — three checks that can be answered yes or no:

1. **Density.** On a 1440×900 screen, the stem, all five choices and the submit
   button visible without scrolling. Today they are not.
2. **Alignment.** Every spacing value in the file is 8, 16, 24 or 32. Checkable
   by grep, and I will add it to `tools/check-pages.py` so it stays true.
3. **Stability.** The layout does not shift when you submit. Checkable by
   comparing the computed grid before and after.

Verified by hand at 1920, 1440, 1366×768 and the 1100px drawer breakpoint,
because the Chrome extension is not connected and none of this can be checked by
looking at it from here.

---

## Order of work

| # | Item | Why here | Risk |
|---|---|---|---|
| 1 | **A1** 20-question bug (all four paths + `recall-topic`) | Students are losing three quarters of their blocks right now | low |
| 2 | **A2 + A3** navigator state vs. position | One line, two bugs, and A2 makes the panel misbehave under the cursor | low |
| 3 | **B1** flag as one switch | Silent data bug — un-flagging does nothing and looks like it worked | low |
| 4 | **B4 + B5** subject opens topics · wording sweep | Small, self-contained, immediately visible | low |
| 5 | **B2 + B3** block names · per-question labels | One migration to backfill old blocks | medium |
| 6 | **Part C** the layout | Largest change; wants the bugs gone first so a regression is obviously the layout's fault | medium |

Steps 1–4 are one session. Step 6 is its own, and gets its own commit so it can
be reverted cleanly if it does not feel right on your screen.

Every step: `tools/check-pages.py` green, then pushed to `claude/test-wqbg7q`.

---

## Two things I need from you

1. **The block name format.** I have proposed
   `2 incorrect/flagged questions · tutor mode` with
   `Cardiology · Ischaemic heart disease` beneath it. Confirm that reads right
   to you before I backfill every existing block to match — the migration is
   easy to run and tedious to run twice.
2. **Layout width.** I am proposing 1560px maximum with the stem capped at 72
   characters. If you study on an ultrawide and want it to fill more, say so —
   the number is a constant, but the *decision* about reading measure is one I
   should not make for you.

Everything else in this document I will proceed with on the reasoning given.

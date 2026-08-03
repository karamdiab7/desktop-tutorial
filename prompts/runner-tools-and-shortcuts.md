# Plan — Saved figures, bold stems, keyboard shortcuts, and working tools

Four requests, in the order you gave them. Each section says **what is wrong
today** (verified in the code, with line numbers), **what it should do**, and
**how it gets built**. Nothing here is guesswork — I read every file first.

Read the "Decisions I need from you" list at the bottom before we start. There
are only four, and I have a recommendation for each, so if you agree with all
four just say "go".

---

## Block 1 — Saved & flagged shows no figures

### What is wrong

The Saved reader throws the pictures away on purpose. Not a loading bug, not a
permissions bug — a line of code that replaces every figure with the word
"[Figure]".

`Saved.dc.html`, in `readerVals()` around line 295, there is a helper called
`flat()`. It walks the explanation blocks and turns each one into a plain
string:

```js
if (b.type === 'image') return b.caption ? ('[Figure] ' + this.plain(b.caption)) : '[Figure]';
if (b.type === 'table') return b.title  ? ('[Table] '  + this.plain(b.title))   : '[Table]';
```

So an ECG becomes the text `[Figure] ECG on admission`, and a comparison table
becomes the text `[Table] Causes of hypercalcaemia`. The reader template
(line 201) then loops over those strings and prints them as paragraphs. There
is no `<img>` tag anywhere on the page.

Two things are lost, not one:

1. **Figures inside the explanation** — flattened to a label, as above.
2. **Figures attached to the question itself** — the stem image. The reader
   never even looks at them. `Saved.dc.html` reads `d.explanationBlocks` and
   never reads `d.image` or `d.images`.

The good news: **the data is already arriving.** Migration `0034` made
`get_saved_question_full()` return the full payload —

```sql
'stem', q.stem, 'choices', q.choices, 'image', q.image, 'images', q.images,
'correct', q.correct, 'explanationBlocks', q.explanation_blocks, 'wrongWhy', q.wrong_why
```

— so every picture the Question Bank can show, the Saved page is already being
handed. It just drops them on the floor. **This is a front-end-only fix. No
migration, no database change, no re-import.**

### What it should do

The Saved reader should look like the Question Bank's explanation panel:
stem figure at the top, explanation prose with real images in place, real
tables with real borders, and every picture clickable to open full size.

### How it gets built

The Question Bank already solved all of this. We port its renderer across
rather than writing a second one.

1. **Copy the block builder into `Saved.dc.html`.** From
   `Question Bank.dc.html` lines 539–578: `figurePart(src, caption)`,
   `cellView(c)` (which handles the in-cell `![caption](src)` figures the PC
   session added), and the explanation-blocks → parts mapping. `Saved.dc.html`
   already has the `runs(t)` and `plain(t)` helpers these depend on, so they
   drop straight in.
2. **Replace `flat()`** with a builder that returns typed parts instead of
   strings: `{isText, runs}` / `{isImg, src, caption, onOpen}` /
   `{isTable, headers, rows}`. Delete the `[Figure]` / `[Table]` fallbacks —
   they only ever existed because the template couldn't render the real thing.
3. **Rewrite the explanation section of the template** (line 201) as a
   three-way `sc-if` inside the `sc-for`, matching the Question Bank's markup
   exactly so the two pages look identical.
4. **Add the stem figure.** Read `d.image` / `d.images` from the RPC payload
   and render them under the stem, same as the runner does.
5. **Add the full-size viewer** — `openFigure` / `closeFigure` state and the
   overlay. A table thumbnail is capped at 88px; that is fine for a pedigree
   symbol and useless for an ECG, which is exactly why the runner has a viewer.

**Risk: low.** One file, no shared code changed, nothing else reads
`readerVals`.

---

## Block 2 — Bold text on the question itself

### What is wrong

Two separate problems that look like one.

**(a) The page can't render bold in a stem even if it were there.**
`Question Bank.dc.html` line 105 is `<p>{{ stemText }}</p>` — a raw string. So
is `Saved.dc.html` line 187, `{{ rd.stem }}`. Explanations were taught to split
text into runs (`RecallText.runs`) so `**bold**` renders as weight; **stems
never were.** Right now a `**` in a stem would print on screen as two literal
asterisks.

**(b) There is no bold in any stem to render.** I checked all 1044 imported
questions in `data/courses/`:

```
questions: 1044   with markers in stem: 0
```

The capture pipeline kept `<strong>` in the explanation and dropped it in the
stem. So even after (a), nothing changes until the content carries emphasis.

There is also a third, cosmetic thing worth knowing. The runner template has
two lines:

```html
<p style="margin:0 0 14px">{{ stemText }}</p>                        <!-- clinical vignette -->
<p style="margin:0;font-weight:600;color:#1d1d1f">{{ questionText }}</p>  <!-- the asked question -->
```

The second one is already bold. But the loader (line 392) sets
`question: ''` for every question — the whole thing goes into `stem`. So the
bold line is always empty and every question renders as one flat grey block.
That is why the questions look unweighted.

### What it should do

The question a student is actually being asked should carry visual weight, and
any emphasis MCQology put on a key term in the vignette should survive.

### How it gets built

Three pieces, in order of how quickly you see a difference:

1. **Weight the question line — visible today, no re-import.**
   Split the stem client-side: the trailing interrogative sentence (the last
   sentence ending in `?`, or a recognised lead-in like *"Which of the
   following…"*, *"The most likely diagnosis is"*) becomes `questionText`;
   everything before it stays `stemText`. If no split point is found, the whole
   stem renders in the weighted style — so nothing ever comes out unstyled.
   Deterministic, reversible, and it works on all 1044 existing questions
   immediately. Applied in both `Question Bank.dc.html` and `Saved.dc.html`.

2. **Teach the stem to render runs — one line each page.**
   `stemText` → `stemRuns`, `questionText` → `questionRuns`, using the same
   `runs()` helper the explanations use. From then on `**term**` in a stem
   renders as bold, `==term==` as highlight. Costs nothing and makes the
   content pipeline forward-compatible.

3. **Start capturing stem bold — for new imports, and a backfill for old ones.**
   - `tools/mcqology-session-exporter.user.js`: keep `<strong>`/`<b>` inside
     the stem node the same way the explanation capture already does.
   - A `data/imports/restore_stem_bold.py`, modelled on the existing
     `restore_bold.py`, to re-apply emphasis to already-imported questions from
     the raw MCQology sessions you still have.

Pieces 1 and 2 land in one commit. Piece 3 is content work and can follow.

**Risk: low for 1 and 2; piece 3 touches stored content, so it runs
dry-run-first with a backup, exactly like `restore_bold.py` did.**

---

## Block 3 — Keyboard shortcuts for the Question Bank

### What is wrong

Nothing is broken — there is simply no keyboard handling on the page at all.
Every action costs a mouse trip. On a 92-question topic block that is a lot of
mouse trips.

### What it should do

| Key | Does |
|---|---|
| `A` `B` `C` `D` `E` | pick that choice |
| `1` `2` `3` `4` `5` | same, for the number-row habit |
| `Enter` | submit if a choice is picked; if already submitted, go to next |
| `→` / `Space` | next question |
| `←` | previous question |
| `F` | flag / unflag |
| `S` | save / unsave |
| `H` | highlighter on / off |
| `N` | open / close notes |
| `T` | Tutor ↔ Exam |
| `?` | open the shortcut tutorial |
| `Esc` | close whatever is open (figure viewer, notes, tutorial) |

`Enter` doing double duty — submit, then next — is deliberate: it means a
student can answer a whole block without ever leaving the Enter key, which is
the single biggest speed win.

### How it gets built

1. **One `keydown` listener** on `document`, added in `componentDidMount`,
   removed in `componentWillUnmount` (the page already has both, for the
   timer).
2. **Guards, in this order** — this is where keyboard layers usually go wrong:
   - ignore if the event target is an `input` / `textarea` / anything
     `contenteditable` (otherwise typing "A" in the notes panel jumps the
     question);
   - ignore if `Ctrl` / `Cmd` / `Alt` is held (never steal browser shortcuts);
   - if the figure viewer or the tutorial is open, only `Esc` is live;
   - if `grading` is true, ignore everything (no double-submits);
   - if the question is already submitted, choice keys do nothing.
3. **Route through the existing methods** — `select()`, `submit()`, `next()`,
   `prev()`, `toggleFlag()`, `toggleSave()`. No new logic, so a shortcut can
   never behave differently from the button next to it.
4. **Only bind letters that exist.** `E` does nothing on a four-choice
   question; the map is built from `q.choices`, not hard-coded.
5. **`preventDefault()` only on keys we handle** — Space and the arrows scroll
   the page otherwise, but we must not swallow anything we don't use.

### The tutorial button

A small `⌘`/keyboard-icon button in the top-right tool cluster, next to the
highlighter and notes buttons (`Question Bank.dc.html` lines 61–64). Clicking
it — or pressing `?` — opens a compact popover listing the table above, keys
rendered as little grey key-caps. Closed by `Esc`, by clicking outside, or by
the ✕. Same pattern as the notes drawer that is already there, so it inherits
the styling.

It also **auto-opens once, on a student's first ever visit**, then never again
(a flag in `localStorage`). A shortcut layer nobody knows about is worth
nothing.

**Note:** these are desktop shortcuts. On a phone the button hides itself
(the toolbar already has a `.toolhide` class for exactly this).

**Risk: low.** Additive; if the listener never fires, the page behaves as it
does today.

---

## Block 4 — Make the tools actually work

I went through every button in the toolbar. Here is the honest state of each.

| Tool | Where | What it actually does today |
|---|---|---|
| **Timer** | line 57 | Works. Counts up, per set. |
| **Save to my list** | line 754 | **Works properly.** Writes `saved_questions`, optimistic with rollback. |
| **Flag** | line 752 | Half-works. Flips a flag in the *session snapshot* only. **It never reaches the Saved & flagged page** — that page reads `saved_questions`, which flagging never writes to. Finish the set and every flag is gone. |
| **Tutor / Exam** | line 772 | **Cosmetic.** Flips a label and a colour. Nothing in the page reads `mode` to change behaviour — the explanation shows immediately in both. |
| **Highlighter** | lines 773, 796 | **Barely works.** Details below. |
| **My notes** | lines 774, 807 | Half-works. Saves to `localStorage` under `pyq-notes-<qid>` — device-only. Meanwhile `saved_questions.note` exists and the Saved page reads and writes it. **Two note stores that never meet:** a note typed in the runner is invisible on the Saved page, and vice versa. |
| **Lab values** | line 63 | **Dead.** No `onClick` at all. A button that does nothing. |
| **Calculator** | line 64 | **Dead.** Same. |

### 4a. Highlighter — the one you called out

Today, `onStemMouseUp()` (line 796) does this:

```js
const mark = document.createElement('mark');
try { range.surroundContents(mark); sel.removeAllRanges(); } catch (e) {}
```

It reaches into the live page and wraps the selected text in a `<mark>` tag.
Five things wrong with that:

1. **It is not saved anywhere.** Not to the server, not even to `localStorage`.
2. **It disappears on the next render.** React owns that paragraph; the moment
   anything on the page updates — you pick a choice, the timer ticks a state
   change, you come back to the question — React rebuilds the paragraph from
   the original text and the `<mark>` is gone.
3. **No colour choice.** Always the browser's default yellow.
4. **Stem only.** `if (!stem.contains(...)) return;` — you cannot highlight the
   explanation, which is where students most want to highlight.
5. **`surroundContents` throws** whenever the selection crosses an element
   boundary — which is any selection spanning a bold term. The `catch(e) {}`
   swallows it and nothing happens, silently.

**The fix — stop doing DOM surgery.** We already have a mechanism that renders
styled spans inside text: `RecallText.runs`, which turns `**bold**` and
`==highlight==` into weighted/shaded runs. A student highlight is the same
idea, so it becomes **a second marker layer merged into the same run
computation** rather than a `<mark>` fighting React.

Concretely:

- A highlight is stored as **character offsets into the plain text** of a
  specific target — `{target: 'stem' | 'expl:3' | 'choice:B', start, end,
  color}`. Offsets into the *plain* text (markers stripped), so an emphasis
  marker in the source can never shift a student's highlight.
- On render, `runs()` takes an optional list of highlights and splits the text
  at those boundaries too, applying the chosen background colour. Existing
  behaviour is untouched when the list is empty.
- Because it renders from data, it **survives every re-render, every
  navigation, and every reload — by construction, not by luck.**

**Storage** — a new table, because highlights are per-user content that must
follow them across devices:

```sql
create table public.question_highlights (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.profiles(id) on delete cascade,
  question_id text not null references public.questions(id) on delete cascade,
  target      text not null,           -- 'stem' | 'expl:<n>' | 'choice:<letter>'
  start_off   int  not null,
  end_off     int  not null,
  color       text not null default 'yellow',
  created_at  timestamptz not null default now()
);
```

RLS: a student sees and writes only their own rows — the same policy shape as
`saved_questions`. No new privileged RPC needed; highlights are not protected
content.

**The colour picker** — selecting text with the highlighter on pops a small
inline bar at the selection: five colours (yellow, green, blue, pink, orange)
plus an eraser. Click a colour → the highlight is written and appears; click
the eraser on an existing highlight → it is deleted. Writes are debounced and
optimistic, like `toggleSave`, so it feels instant and rolls back if the
network fails.

**Where it works** — the stem, every explanation paragraph, and the choices.
Not just the stem.

### 4b. Flag — make it reach the Saved & flagged page

Add one column and one write:

```sql
alter table public.saved_questions add column is_flag boolean not null default false;
```

`toggleFlag()` then upserts/deletes a `saved_questions` row with
`is_flag = true`, exactly the way `toggleSave()` already does for bookmarks.
The Saved page gets two chips — **Saved** and **Flagged** — instead of calling
everything "flagged", and the counts on the subject cards split accordingly.

The in-session `flags` state stays, so the flag ribbon in the question navigator
keeps working offline; the server row is what makes it durable.

### 4c. Notes — one note per question, everywhere

Move the runner's notes off `localStorage` and onto `saved_questions.note` —
the column that already exists and that the Saved page already uses. Same
debounced write as the highlights. Typing a note in the runner creates the
`saved_questions` row if there isn't one (a note *is* an implicit bookmark),
which is the behaviour students expect anyway.

`localStorage` stays as the offline cache and the migration path: on first load
of a question, if there is a `pyq-notes-<qid>` value and no server note, push it
up. **No existing note is lost.**

### 4d. Tutor / Exam — make the switch mean something

Right now it is a coloured pill. It should do what the name says:

- **Tutor** — the explanation appears the moment you submit. (Today's
  behaviour, in both modes.)
- **Exam** — submitting records the answer and moves on; no explanation, no
  correct/incorrect colouring until the set is finished. Then "Finish set"
  reveals everything at once on the Results page.

The grading call is unchanged — `submit_answer` still runs and still records to
`question_responses`, so progress and spaced repetition are unaffected. Only
what is *displayed* changes. The mode is already saved in the session snapshot
(line 610), so it survives a resume.

### 4e. Lab values and Calculator — build them or remove them

They are dead buttons. Two honest options:

- **Build them.** Calculator: a small numeric pad in a popover (the kind of
  arithmetic an MCQ needs — anion gap, corrected calcium, BMI — not a
  scientific calculator). Lab values: a searchable reference table of normal
  ranges, which for a Jordanian medical curriculum should be *your* reference
  ranges, not a generic list — so this one needs content from you.
- **Remove them** for now, and bring them back when the content exists.

**My recommendation:** build the calculator (self-contained, genuinely useful,
half a day), and **hide Lab values** until you can give me the reference-range
list. A button that does nothing is worse than no button.

---

## Order of work

Sequenced so you see the fixes fastest, and so the risky parts come last.

| # | Work | Why here | Risk |
|---|---|---|---|
| 1 | **Block 1** — Saved figures | Pure front-end, no migration, biggest visible gap | low |
| 2 | **Block 2**, pieces 1–2 — weighted question line + stem runs | Two files, immediate visual change on all 1044 questions | low |
| 3 | **Block 3** — shortcuts + tutorial button | Additive; nothing existing changes | low |
| 4 | **4b** flag → `saved_questions`, **4c** notes → server | One small migration, fixes two silent data-loss bugs | medium |
| 5 | **4a** highlighter | The largest piece: migration + `runs()` change + colour UI | medium |
| 6 | **4d** Tutor/Exam, **4e** calculator | Behavioural; wants a careful look before shipping | medium |
| 7 | **Block 2**, piece 3 — stem bold capture + backfill | Content work; needs the raw MCQology sessions | content |

Every step ends with `tools/check-pages.py` green and a push to
`claude/test-wqbg7q`.

---

## What this does *not* touch

Stated so nothing gets undone by accident:

- The progress plumbing (`question_responses`, `RecallProgress`, migrations
  0035–0037). Untouched.
- The content-protection RPCs. No column becomes readable that wasn't.
- `RecallText.runs` gains an **optional** second argument. Called with one
  argument it behaves exactly as it does now, so every page that already uses
  it is unaffected.
- The `ROADMAP-NEXT.md` items still open — C3/C4 scoped reset, B2 peer
  percentages, B3 wrong-key detection, B5 report-a-question, D1–D3. Still open.

---

## Decisions I need from you

1. **Highlight colours** — five (yellow, green, blue, pink, orange), or just
   yellow and green? *Recommendation: five. It costs nothing and students
   colour-code.*
2. **Exam mode** — should it also hide the timer and the correct/incorrect
   colouring until the set is finished, or only the explanation?
   *Recommendation: hide the explanation and the colouring, keep the timer —
   the timer is part of exam conditions, not a spoiler.*
3. **Lab values** — build it now (I need your reference-range list), or hide the
   button until you have one? *Recommendation: hide it now.*
4. **`Enter` doing two jobs** — submit, then next. Some students will
   double-tap and skip past an explanation. Add a short guard (Enter does
   nothing for ~400ms after submitting), or leave it fast?
   *Recommendation: add the guard. A skipped explanation is a wasted question.*

If all four recommendations are fine, say "go" and I'll start at step 1.

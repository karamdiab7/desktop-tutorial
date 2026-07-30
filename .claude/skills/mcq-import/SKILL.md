---
name: mcq-import
description: >-
  Extract exam questions from MCQology "Finish & review" PDF exports into the
  777Uni question bank (the public.questions table / admin question schema).
  Use when the user provides MCQ / MCQology / question-session PDFs (or asks to
  import, ingest, or bulk-load exam questions) and wants them turned into
  structured, database-ready questions. The skill transcribes the answer the PDF
  already gives — it never answers or grades the questions. Its validation is a
  COMPLETENESS check: it proves every part of the PDF (question, all choices,
  every explanation paragraph, tables and figures) was captured, reporting
  content-coverage % and any missed lines, and flags tables/figures for a human
  formatting pass.
---

# MCQ Import (MCQology → 777Uni question bank)

## Principle
This skill **extracts**, it does not **answer**. The correct option is taken
verbatim from each PDF's own `Correct Answer:` line. All validation is about
faithful extraction, never about deciding the medicine. See
`references/accuracy.md` for the full contract.

## When to use
The user hands over one or more MCQology question PDFs (the multi-page
"Finish & review" export) and wants them in the question bank, and/or says
"import / ingest / bulk-load these questions". Always ask for the **subject** and
**topic** for the batch if not given (e.g. subject "Internal Medicine", topic
"Rheumatology").

## Inputs the user provides
- The **PDFs** (one question per PDF, or a whole session PDF — if multi-question,
  say so and split before extracting).
- The **subject** and **topic** for the batch.
- Optional but recommended: an **answer key** CSV (`source,letter`) so extracted
  answers can be double-checked against the user's own key.

## Capturing a session (the fast path, preferred over PDFs)

`tools/mcqology-session-exporter.user.js` — a Tampermonkey userscript. Install
it, open the session on mcqology.com, **page through every question** so the
script sees each `/api/questions` response, then click the green button.

It writes **one self-contained file per session**, not one per page:
`mcqology_session_<id>.json`, shaped
`{ data: [...], images: {src: dataURI}, meta: {...}, session_id }`.

Two properties the rest of the pipeline depends on:
- the `explanation` field is stored **verbatim as HTML**. `<strong>`, `<mark>`,
  `bgcolor` and `rowspan` all live in there — strip them at capture time and the
  emphasis and table structure become unrecoverable;
- figure keys in `images` must match what `norm_src()` builds, i.e. the
  canonical `https://www.mcqology.com` origin. The converter also matches
  loosely (`img_key()`), so older captures made on the bare domain still
  resolve.

The button shows `captured / total` once a response carries `meta.total` — if
those disagree, keep paging before downloading, or the session imports as if it
were complete.

Then convert (`mcqology_json_to_admin.py`) and continue from step 2 below.

## Pipeline (PDF path)

1. **Extract** (produces admin-schema JSON + validation flags; saves figure
   candidates). Two entry points:
   - **One PDF per question** → `extract_mcq.py`:
     ```bash
     python .claude/skills/mcq-import/scripts/extract_mcq.py \
       --subject "Internal Medicine" --topic "Rheumatology" \
       --assets assets/imported --asset-prefix assets/imported \
       --out /tmp/batch.admin.json  path/to/*.pdf
     ```
   - **One combined PDF holding a whole session** (preferred — keeps the
     automatic 1..N numbering and duplicate checks) → `split_extract.py`:
     ```bash
     python .claude/skills/mcq-import/scripts/split_extract.py \
       --subject "Internal Medicine" --topic "Infectious Disease" \
       --assets assets/imported --asset-prefix assets/imported \
       --out /tmp/batch.admin.json  path/to/combined.pdf
     ```
     It slices on "Finish & review" pages, runs the same per-question extractor,
     and reports numbering gaps/dupes, within-file duplicates, coverage, figures.
     If a topic PDF exceeds the ~10 MB download cap, split it into 2–3 combined
     chunks (e.g. Q1–15, Q16–30) — NOT one file per question.
   Work in **chunks of ~25** and report per chunk.

2. **Validate / report** (gate — non-zero exit on any core failure or key conflict):
   ```bash
   python .claude/skills/mcq-import/scripts/validate_mcq.py /tmp/batch.admin.json \
     [--answer-key key.csv]
   ```
   Present the summary to the user: how many are ready, how many need a review
   pass, and any failures/conflicts. **Never publish a `Draft`.**

3. **Duplicate check** (within the batch, and against what's already imported):
   ```bash
   # export existing questions first (via Supabase MCP) to existing.json:
   #   select id, stem, choices from public.questions;
   python .claude/skills/mcq-import/scripts/dedupe_mcq.py /tmp/batch.admin.json \
     --existing /tmp/existing.json
   ```
   Report any duplicates to the user and skip already-in-database matches; do not
   silently drop — let the user confirm which to keep.

4. **Human polish pass** (only for questions flagged with tables/figures):
   - **Tables** — `find_tables()` is unreliable (misses real tables, mis-reads
     bulleted why-wrong lists as tables), so transcribe by reading the page:
     ```bash
     # render tight crops of every detected table region
     python .claude/skills/mcq-import/scripts/crop_tables.py combined.pdf \
       --admin /tmp/batch.admin.json --out /tmp/tblshots
     # ALSO scan page text for ALL-CAPS captions to catch tables the crop missed
     ```
     Read the crops, transcribe each real table into `tables.json`
     (`{"<qnum>": {title, headers, rows}}`, or a list for a question with
     several tables), then merge — this injects `{type:"table"}` blocks, strips
     the flattened run-on table text, and clears false-positive table flags:
     ```bash
     python .claude/skills/mcq-import/scripts/merge_tables.py \
       --admin /tmp/batch.admin.json --tables /tmp/tables.json
     ```
     Transcribe what is printed; never invent rows.
   - **Figures** — review each `_media.figure_candidates` image; attach the
     relevant ones as `{type:"image", src, caption}` (the app renders from `src`).
   - Flip the question's `status` to `"Published"` once it looks right.
   - Spot-check the correct letter against the PDF on a sample.

5. **Preview** (optional, recommended before publishing a new batch): seed the
   questions into the Question Bank via `localStorage['recall-admin-questions']`
   and screenshot with the repo's preview harness pattern, so the user can eyeball
   the rendering (stem, choices, correct answer, explanation, tables, figures).

6. **Load into the database** — generate idempotent SQL, then apply via the
   Supabase MCP (`apply_migration`):
   ```bash
   python .claude/skills/mcq-import/scripts/gen_seed.py \
     --in /tmp/batch.admin.json --out /tmp/batch.seed.sql
   ```
   By default only non-Draft rows are emitted. Ensure the subject exists in
   `public.subjects` and the topic in `public.topics`, then backfill
   `subject_id`/`topic_id` (see `supabase/migrations/0003_catalog_and_links.sql`
   for the pattern).

## Question schema (admin/internal shape)
```json
{
  "id": "mcq-...", "subject": "Internal Medicine", "topic": "Rheumatology",
  "status": "Published|Draft",
  "stem": "…", "choices": [{"letter":"A","text":"…"}, …],
  "correct": "A",
  "image": "",
  "explanationBlocks": [
    {"type":"text","value":"…"},
    {"type":"table","title":"…","headers":["…"],"rows":[["…"]]},
    {"type":"image","src":"assets/imported/…png","caption":"…"}
  ],
  "wrongWhy": {"B":"…","C":"…"}
}
```
Image blocks use `src` (not `value`) — that is what the app renders.

### Emphasis (bold + highlight) in explanations and tables
MCQology prints the key term of an explanation in **bold** and shades cells in
its comparison tables. Both are teaching content — they are what the student's
eye is meant to land on.

`explanationBlocks[].value`, `explanationBlocks[].rows[][]` and
`wrongWhy[letter]` are plain strings, so emphasis travels inside them as two
markers:

| marker | meaning |
|---|---|
| `**bold**` | the key term |
| `==highlight==` | a shaded run, or a shaded table cell |

```json
{"type":"text","value":"Loss of the **Lovibond angle** with a positive **Schamroth sign**."}
{"type":"table","headers":["CD4+ Cell Count","Pathogen"],
 "rows":[["**< 500/mm³**","Candida albicans"],["**< 500/mm³**","==EBV=="]]}
```

Where they come from:
- `mcqology_json_to_admin.py` reads `<strong>` / `<b>` / `<h1..h6>` for bold and
  `<mark>` / a non-blank `bgcolor` or `background-color` for highlight, in prose
  **and** in table cells. This is the accurate path — the source markup is
  explicit.
- `extract_mcq.py` reads the PDF span font flags (`flags & 16`, or a font name
  containing bold/black/heavy) — a best effort, since a PDF carries the typeface
  rather than the author's intent. It emits no tables, so bold only.

Rules the scripts enforce, and any new script must too:
- markers go on **explanation prose, table cells and why-wrong text** — never on
  the stem, the choices, or a table's `title`/`headers` (a header row already
  renders bold; a marker there would just double up);
- markers never affect parsing: every structural rule reads the unmarked text
  (`unmark()`), so coverage checks, header detection and answer matching behave
  exactly as before;
- a white / transparent / `none` background is the default paper, not a
  highlight — MCQology sets it on plain cells too, and treating it as emphasis
  would highlight whole tables;
- an unpaired `**` or `==` is stripped rather than stored. A visible marker on a
  student's screen is worse than lost emphasis.

`shell.js` (`RecallText.runs`) turns the markers back into weighted text at
render time — a scan over toggles, so `==**both**==` nests correctly. DCLogic
templates render text and never HTML, so nothing from the database is parsed as
markup: the emphasis cannot carry an injection.

### `rowspan` in tables
`ExplParser` expands `rowspan` by repeating a spanning cell into the rows below
it, at the same column (`_emit_row`). This is **not** optional polish: when it
was ignored, every row underneath a spanning cell shifted one column left, so a
three-column HIV table put "EBV" under *CD4+ Cell Count* instead of *Pathogen*.
A misaligned table states a fact the source never made — worse than dropping the
table entirely, because it looks authoritative.

### Restoring either one for questions already loaded
Both must come from the source (session JSON, or the PDFs). Neither is
reconstructable from stored text: emphasis would mean guessing which words were
bold, and alignment would mean guessing which cell used to span.

`data/imports/restore_bold.py` does it — it re-parses the source, matches by
stem, and patches only `explanation_blocks` / `wrong_why`, only when the text is
identical once markers are stripped. `--fix-tables` additionally allows a table
to change shape, but only when it holds exactly the same distinct cell values,
which is what a rowspan repair does and nothing else.

## Hard rules
- Never guess, change, or infer a correct answer — transcribe the PDF's.
- Never auto-publish a question flagged `Draft` (core failure, or unreviewed
  table/figure).
- Report a per-batch summary (counts, subjects/topics, anything unparsed) so the
  user can verify before publish.
- Keep the frontend visuals unchanged; only add question data.

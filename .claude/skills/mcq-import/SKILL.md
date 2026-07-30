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

## Pipeline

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

### Bold / emphasis in explanation text
MCQology prints the key term of an explanation in **bold**, and that emphasis is
teaching content — it is the phrase the student's eye is meant to land on.

`explanationBlocks[].value` and `wrongWhy[letter]` are plain strings, so bold
travels inside them as Markdown-style `**markers**`:

```json
{"type":"text","value":"Loss of the **Lovibond angle** with a positive **Schamroth sign**."}
```

Both importers capture it:
- `mcqology_json_to_admin.py` reads `<strong>` / `<b>` / `<h1..h6>` from the
  session-JSON explanation HTML (this is the accurate path — the source markup
  is explicit);
- `extract_mcq.py` reads the PDF span font flags (`flags & 16`, or a font name
  containing bold/black/heavy) — a best effort, since a PDF only carries the
  typeface, not the author's intent.

Rules the scripts enforce, and any new script must too:
- markers are attached to **explanation prose and why-wrong text only** — never
  to the stem, the choices, or table cells;
- markers never affect parsing: every structural rule reads the unmarked text
  (`unmark()`), so coverage checks and answer matching behave exactly as before;
- an unpaired `**` is stripped rather than stored. A visible `**` on a student's
  screen is worse than lost emphasis.

`shell.js` (`RecallText.runs`) turns the markers back into weighted text at
render time. DCLogic templates render text and never HTML, so nothing from the
database is parsed as markup — the emphasis cannot carry an injection.

**Re-import is the only way to restore emphasis for questions already loaded.**
The markers must come from the source (session JSON, or the PDFs); they cannot
be reconstructed from text already stored without guessing which words were
bold, and guessing would teach students the wrong emphasis.

## Hard rules
- Never guess, change, or infer a correct answer — transcribe the PDF's.
- Never auto-publish a question flagged `Draft` (core failure, or unreviewed
  table/figure).
- Report a per-batch summary (counts, subjects/topics, anything unparsed) so the
  user can verify before publish.
- Keep the frontend visuals unchanged; only add question data.

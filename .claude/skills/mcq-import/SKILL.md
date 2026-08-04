---
name: mcq-import
description: >-
  The complete 777Uni question pipeline, A to Z: capture or extract exam
  questions (MCQology session JSON or "Finish & review" PDFs), convert them to
  the admin schema, validate, de-duplicate, review answers and tables, host every
  figure on our own Storage, load into the database, publish, and pull Admin
  Console edits back into the repo. Use when the user provides MCQ / MCQology
  question sources, or asks to import, ingest, bulk-load, re-host, repair,
  publish or sync questions. The skill transcribes the answer the source gives —
  it never answers or grades. Each stage is a gate that exits non-zero, because
  every failure this pipeline has had reported success while losing data.
---

# MCQ pipeline (capture → published → synced)

## Principle

This skill **extracts**; it does not **answer**. The correct option is taken
verbatim from the source. All validation is about faithful extraction, never
about deciding the medicine.

**Read `references/invariants.md` before changing anything here.** Six rules;
the rest of this file is machinery for keeping them. `references/failure-modes.md`
is the catalogue of what has actually gone wrong, with detection and fix for
each.

## The one thing to know

Every failure this pipeline has had **reported success**. Nothing crashed —
runs printed "Done" while silently skipping 44 questions, uploading an HTML
error page as a figure, or destroying a console edit. That is why each stage
below is a gate that exits non-zero rather than a step in a guide.

---

# The pipeline

```
0 preflight → 1 capture → 2 convert → 3 validate → 4 dedupe → 5 review
     → 6 host figures → 7 load → 8 publish → 9 verify
                              ↑                      │
                              └── pull console edits ─┘
```

Stages 0, 3, 6, 7 and 9 block on failure. Do not work around a block — it is
reporting something that will otherwise be lost.

---

## 0 · Preflight — refuse a losing import

```bash
python data/imports/preflight.py --course <slug> [--session <capture.json>]
```

Blocks on: no key, uncommitted course files, **pending console edits**, a
capture short of its own reported total, a missing subject, or a third-party
URL in the repo.

The console-edits check is the important one. If it fails, stage 9's pull is
your next step — not `--force`.

## 1 · Capture (preferred) or extract

**Session JSON — the accurate path.** MCQology's own API gives the stem,
choices, correct answer (`options[].is_correct`) and the explanation as HTML,
so nothing is OCR'd or guessed.

`tools/mcqology-session-exporter.user.js` (Tampermonkey). Install it, open the
session, **ANSWER every question** (see below), then click the green button. It
writes one file per session:
`{ data: [...], images: {src: dataURI}, meta, session_id }`.

> ### ANSWER THE SESSION. Do not just page through it.
>
> Each option carries `percentage` — the share of people who picked it. The site
> only sends it for a question **you have already answered**; browsing past a
> question returns `percentage: null`. That is deliberate on their side, since
> the top option is the correct one ~98% of the time.
>
> So a capture made by paging looks complete, imports cleanly, and is silently
> missing every statistic. It happened to **1100 of 1677 questions** across three
> courses, and it was not noticed for months. It cannot be recovered afterwards
> except by answering those questions again.
>
> The exporter now reports `N with stats` on the button and **refuses a FULL
> export when that is zero**. TEXT ONLY is never blocked — a repair capture
> legitimately has none.

Three properties the rest of the pipeline depends on:

- `explanation` is stored **verbatim as HTML**. `<strong>`, `<mark>`, `bgcolor`
  and `rowspan` live in there — strip them at capture and the emphasis and table
  structure are **unrecoverable**.
- figure keys in `images` must match what `norm_src()` builds (canonical
  `https://www.mcqology.com` origin).
- `options[].percentage` is the answer distribution and seeds the cohort
  statistics (peer percentages, automatic wrong-key detection). Present only if
  the question was answered before export.

The button shows `captured / total · N with stats`. If captured and total
disagree, keep paging. If `with stats` is below the captured count, you browsed
past those questions rather than answering them.

**PDF path**, for questions that exist only on paper:

```bash
# one combined session PDF (preferred — keeps 1..N numbering and dup checks)
python .claude/skills/mcq-import/scripts/split_extract.py \
  --subject "Internal Medicine" --topic "Infectious Disease" \
  --assets assets/imported --asset-prefix assets/imported \
  --out /tmp/batch.admin.json  path/to/combined.pdf

# or one PDF per question
python .claude/skills/mcq-import/scripts/extract_mcq.py --subject … --topic … \
  --out /tmp/batch.admin.json  path/to/*.pdf
```

Work in chunks of ~25 and report per chunk.

## 2 · Convert to the admin schema

```bash
python .claude/skills/mcq-import/scripts/mcqology_json_to_admin.py \
  mcqology_session_<id>.json \
  --subject "Introductory Course 4th year" --topic "Pediatrics" \
  --out data/courses/<course>/<topic>/questions.admin.json
```

Session files are **positional** and may be several (`page1.json page2.json …`).
`--subject` and `--topic` are required. `--answers` takes an answer-key CSV;
`--local` with `--assets`/`--asset-prefix` decodes figures to disk instead of
embedding them.

Writes UTF-8 and creates its output folder. Reads `<strong>`/`<b>`/`<h1..6>` as
`**bold**` and `<mark>`/`bgcolor` as `==highlight==`, in prose **and** table
cells; expands `rowspan`.

## 3 · Validate — a gate, not a report

```bash
python .claude/skills/mcq-import/scripts/validate_mcq.py <file> [--answer-key key.csv]
```

Non-zero on any core failure or key conflict. Present the summary: how many are
ready, how many need review, any failures. **Never publish a `Draft`.**

## 4 · De-duplicate

```bash
python .claude/skills/mcq-import/scripts/dedupe_mcq.py <file> --existing /tmp/existing.json
python data/imports/dedupe_across_topics.py <course>   # same question filed twice
```

`dedupe_across_topics.py` takes a course slug and is dry-run until `--apply`
(`--prefer` picks the winning topic).

Report duplicates and let the user choose. Do not silently drop.

## 5 · Review what the tools cannot decide

**Answers** — `python data/imports/audit_answers.py <src_dir> <course_root>`
re-derives every answer that did *not* come from `is_correct` and reports
AGREE / BLANK / LETTER-STALE / MISMATCH. A human resolves the last three into
`data/courses/<course>/answer-overrides.json`, with the reasoning. An override
**only fills a blank** — it can never change an existing answer. `"letter": null`
records a question deliberately left unanswered.

**Tables** — `find_tables()` is unreliable. Render crops
(`crop_tables.py`), read them, transcribe into `tables.json`, merge with
`merge_tables.py`. Transcribe what is printed; never invent rows. A misaligned
table states a fact the source never made — worse than no table.

**Figures** — review each `_media.figure_candidates`; attach the relevant ones
as `{type:"image", src, caption}`.

## 6 · Host every figure — the self-hosting gate

```bash
python data/imports/upload_images.py          # upload + rehost + rewrite srcs
python data/imports/verify_hosting.py         # gate: proves it worked
```

`upload_images.py` uploads local assets under their pinned Storage keys, fetches
each third-party figure, **checks the bytes really are an image**, uploads it and
rewrites the src. It retries transport failures, recovers Wikimedia originals,
and falls back to a Referer-less request.

`verify_hosting.py` then proves the rule: no third-party URL anywhere in the
files **or** the database, and every referenced object actually exists.
`--fix` runs the rehoster and re-checks; `--files-only` needs no key.

Anything it cannot fetch is genuinely dead — replace the figure through the
console, then pull (stage 9).

## 7 · Load into the database

```bash
python data/imports/load_questions.py --dir data/courses/<course> [--dry-run]
python data/imports/rebuild_course_manifests.py
```

**The import will not overwrite a console edit.** It compares each question
against the database first and holds back anything that differs, naming it.
If questions are held back, go to stage 9 and come back. `--force` exists, and
means "throw the console's version away" — be sure.

## 8 · Publish

Flip `status` to `Published` only for questions that passed stage 3 and whose
tables and figures were reviewed. Never publish a `Draft`.

## 9 · Verify, and pull the console back

```bash
python data/imports/doctor.py                       # whole-bank health
python data/imports/pull_course_edits.py <course>   # dry run first
python data/imports/pull_course_edits.py <course> --apply
python data/imports/rebuild_course_manifests.py
git diff data/courses/<course>                      # review, then commit
```

`doctor.py` checks row count against the page cap, third-party references on
both sides, missing Storage objects, answerless questions, the Draft/Published
split and files-versus-database divergence.

**The pull is not optional cleanup.** The console is authoritative, and the repo
is what the next import pushes. Anything edited in the console and not pulled is
one import away from being destroyed.

---

# Question schema (admin shape)

```json
{
  "id": "mcq-…", "subject": "…", "topic": "…", "status": "Published|Draft",
  "stem": "…", "choices": [{"letter":"A","text":"…"}],
  "correct": "A",
  "image": "", "images": [{"src":"…","caption":"…"}],
  "explanationBlocks": [
    {"type":"text","value":"…"},
    {"type":"table","title":"…","headers":["…"],"rows":[["…"]]},
    {"type":"image","src":"…","caption":"…"}
  ],
  "wrongWhy": {"B":"…"}
}
```

Image blocks use `src` (not `value`). `images` holds every figure shown with the
stem (migration 0034); `image` mirrors the first for older readers.

Private bookkeeping the database never sees — `_src_id`, `_year`,
`_answer_from`, `_validation` — is carried across a pull by id.

## Emphasis

| marker | meaning |
|---|---|
| `**bold**` | the key term |
| `==highlight==` | a shaded run or table cell |

On explanation prose, table cells and why-wrong text — **never** on the stem,
the choices, or a table's title/headers. Markers never affect parsing (every
structural rule reads `unmark()`ed text). An unpaired marker is stripped: a
visible `**` on a student's screen is worse than lost emphasis. A white or
transparent background is paper, not a highlight.

---

# Hard rules

- Never guess, change, or infer a correct answer — transcribe the source's.
- Never publish a `Draft`.
- Never let an import overwrite a console edit.
- Never leave content pointing at a third-party host.
- Page every read of `questions` — PostgREST stops at 1000 silently.
- Report a per-batch summary so the user can verify before publishing.
- Keep the frontend visuals unchanged; only add question data.

# Companion docs

- `references/invariants.md` — the six rules and why each exists
- `references/failure-modes.md` — symptom → detection → fix for everything that
  has gone wrong
- `references/accuracy.md` — the extraction contract
- `IMPORT-GUIDE.md` (repo root) — the narrative walkthrough, including repair of
  content already uploaded

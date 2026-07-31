# 777Uni — MCQology import & repair guide

Two things, in order:

1. **[Part 1](#part-1--from-mcqology-to-published)** — the pipeline for new content:
   capture on mcqology.com → published on the site, and what protects the content
   at each step.
2. **[Part 2](#part-2--repairing-what-is-already-uploaded)** — repairing the
   questions already in the database, and the ones not extracted yet.

Everything here is the **session-JSON path**. It is the accurate one: MCQology's
own API already gives us the stem, the choices, the correct answer
(`options[].is_correct`) and the explanation as HTML, so nothing is OCR'd or
guessed. The PDF path (`extract_mcq.py`) still exists for questions that only
exist on paper, but prefer JSON whenever you can get it.

---

# Part 0 — before either part

Do these once. Skipping any of them is the usual cause of a run that "worked"
but produced nothing visible on the site.

### 0.1 · Update the repo

```bash
git pull origin claude/test-wqbg7q
```

Everything below assumes the current scripts. An older checkout still has the
converter that drops `<strong>` and ignores `rowspan`.

### 0.2 · Update the Tampermonkey script to v3.2

**Needed before your next capture. Not needed for repairing what's already
uploaded** — that runs off session files you already downloaded.

Tampermonkey dashboard → the *MCQology Session Exporter* script → select all →
paste in the contents of `tools/mcqology-session-exporter.user.js` → save. Check
the header now reads `@version 3.2`.

What v3.1 got wrong: figure keys used `location.origin`, while the converter
looks them up under a hard-coded `https://www.mcqology.com`. A session captured
on the **bare** `mcqology.com` domain produced keys that never matched, and every
figure in it was silently recorded as "not embedded" — no error, just missing
pictures. v3.2 also shows `captured / total` so a half-paged session is visible
before you download it.

### 0.3 · Python

Python 3.8+. **No `pip install` needed** for the session-JSON path or the repair
— they use only the standard library. Only the PDF path (`extract_mcq.py`,
`split_extract.py`) needs `pip install pymupdf`.

### 0.4 · The service key

Put your Supabase `service_role` key in `data/imports/keyfile.txt` (git-ignored),
or set `SUPABASE_SERVICE_KEY`. Every script that touches the database reads it
from there.

⚠️ **Rotate this key first if you haven't.** It appeared on screen in earlier
screenshots. Supabase → Settings → API → reset, then update `keyfile.txt`.

### 0.5 · Create the course and topic first

Admin Console → Courses → add the subject, then its topics. The import maps a
question's `subject`/`topic` **strings** onto existing catalogue rows; if they
don't exist yet, the questions load with no `subject_id` and never appear under
any course. Match the names exactly.

### 0.6 · Take a backup

```bash
python data/imports/export_questions.py --out backups/questions-YYYY-MM-DD.json
```

Do this before any bulk import and before any `--apply`. The repair scripts are
conservative, but conservative is not reversible — this file is what makes a bad
run undoable. It also warns you how many questions have no `subject_id`.

---

# Part 1 — from MCQology to published

## Step 1 · Capture the session

Install `tools/mcqology-session-exporter.user.js` in Tampermonkey. Open the
session on mcqology.com and **page through every question** — the script only
sees a question once the site has actually fetched it.

The green button shows `captured / total`. **Wait until those match** before
clicking, or you download a partial session that looks complete.

**Two buttons — pick the right one:**

| Button | Contents | Use it for |
|---|---|---|
| **Full session** | questions **+ every figure as base64** | a **new import**. The only export carrying the pictures. Tens of MB. |
| **Text only** | questions, no figures | a **repair**, or any time the file has to be sent somewhere. ~50× smaller. |

Emphasis and table structure live entirely in the `explanation` HTML, so the
text-only file loses nothing a repair needs — but it has no figures, so never
use it to import new questions.

Output: one file per session, `mcqology_session_<id>.json` (or `…_text.json`),
containing every question in order.

> **Why this step can't be skipped or shortcut:** the `explanation` field is
> saved as raw HTML. `<strong>`, `<mark>`, `bgcolor` and `rowspan` all live in
> there. Anything that flattens it to text at capture time destroys the emphasis
> and the table structure permanently — they cannot be reconstructed later.

## Step 2 · Convert to the admin schema

```bash
export SUPABASE_SERVICE_KEY=...        # Windows: set SUPABASE_SERVICE_KEY=...
python .claude/skills/mcq-import/scripts/mcqology_json_to_admin.py \
  --subject "Internal Medicine" --topic "Cardiology" \
  --out data/courses/internal-medicine/cardiology/questions.admin.json \
  path/to/mcqology_session_*.json
```

Write it straight into its course/topic folder — one topic per file. See
[`data/courses/README.md`](data/courses/README.md) for the layout and how to add
a new course. Afterwards run
`python data/imports/rebuild_course_manifests.py`, which refreshes the manifest
and fails if a file has landed in the wrong folder.

This is where the content actually gets built:

- **explanation HTML → blocks** (`text` / `table` / `image`), with `**bold**`
  and `==highlight==` markers preserved, and `rowspan` expanded so table cells
  sit in the right columns;
- **figures → Supabase Storage.** The base64 bytes are uploaded to the
  `question-images` bucket and the block stores the permanent public URL. No
  separate upload step, and no hotlinks to mcqology.com that can rot;
- **correct answer** comes from `is_correct`, never inferred. If the field is
  missing it falls back to the explanation's own "Correct Answer: X)" line, and
  only if the letter's text matches that option;
- **everything lands as `status: "Draft"`.** Nothing auto-publishes.

Add `--local` for a fully offline run (figures written to `--assets` instead).

## Step 3 · Validate (a gate, not a report)

```bash
python .claude/skills/mcq-import/scripts/validate_mcq.py /tmp/cardiology.admin.json \
  [--answer-key key.csv]
```

Exits non-zero on any core failure — no stem, fewer than two choices, no correct
letter, a letter that isn't among the choices, or a conflict with your own answer
key. **Do not proceed past a non-zero exit.**

## Step 4 · De-duplicate against what's already imported

The deduper compares against a dump of the current bank, so produce one first
(this is the same command as the Part 0 backup — one file, both uses):

```bash
python data/imports/export_questions.py --out /tmp/existing.json
python .claude/skills/mcq-import/scripts/dedupe_mcq.py /tmp/cardiology.admin.json \
  --existing /tmp/existing.json
```

Reports duplicates inside the batch and against the database. It never silently
drops one — you decide which copy to keep.

## Step 5 · Review the flagged ones

Anything with a table or a figure is flagged for a human pass. Open the batch and
check those specifically: a table that parsed wrong is worse than no table,
because it looks authoritative. Read [Part 2's table section](#22--misaligned-tables)
for what "wrong" looks like.

## Step 6 · Load into the database

**Preferred — Admin Console → Question Import.** Upload the `.admin.json`, map
the subject/topic, import. It calls the `admin_upsert_questions` RPC in batches
of 50 and **resolves `subject_id` / `topic_id`**, which is what makes the
questions appear under the right course.

**Alternative — SQL.** Only if you need a migration file:

```bash
python .claude/skills/mcq-import/scripts/gen_seed.py \
  --in /tmp/cardiology.admin.json --out /tmp/cardiology.seed.sql
```

Emits only non-Draft rows by default. ⚠️ **This path does not set
`subject_id` / `topic_id`** — you must backfill them afterwards (see
`supabase/migrations/0003_catalog_and_links.sql` for the pattern) or the
questions exist but never show under a course.

Both paths are idempotent, keyed on `id`. Re-running updates rather than
duplicating.

## Step 7 · Publish

Flip `Draft` → `Published` in Admin Console → Courses → Questions, per question
or per subject. Only `Published` questions reach students.

## Step 8 · Verify as a student

Sign in as a student account, open the course, build a topic block, answer one
question and check the explanation renders: paragraphs, bold terms, highlighted
cells, tables aligned, figures loading.

---

## What protects the content (the "prevention" side)

These are already in place; nothing in the pipeline above turns them off.

| Concern | Protection | Where |
|---|---|---|
| Students reading answers straight from the API | `correct`, `explanation_blocks`, `wrong_why` have SELECT revoked for `anon`/`authenticated` | migrations 0008, 0009 |
| Admin writes needing those same columns | `admin_upsert_questions` — SECURITY DEFINER, gated on `current_app_role() = 'admin'` | 0015 |
| A student reading a question they haven't earned | `get_saved_question_full` returns content only for a question they saved or answered; otherwise `NULL` | 0032 |
| Grading leaking the answer early | `submit_answer` grades server-side and returns the explanation only after submission | — |
| Scraping every figure without paying | `question-images` bucket SELECT narrowed to admins, so the list API returns nothing to anon — while public object URLs still render | 0033 |
| Half-reviewed questions going live | everything imports as `Draft`; `gen_seed.py` skips Drafts; `validate_mcq.py` exits non-zero on core failures | — |
| Figures rotting or hotlinking | base64 → Supabase Storage at convert time, permanent URLs | converter |
| Re-running an import duplicating the bank | upsert keyed on `id`, both paths | 0015, `gen_seed.py` |

**Two owner-only items still outstanding:**

1. **Rotate the `service_role` key.** It appeared on screen in earlier
   screenshots. Supabase → Settings → API → reset, then update the git-ignored
   `data/imports/keyfile.txt`. Do this soon — the import scripts use that key.
2. **Enable leaked-password protection.** Supabase → Authentication → Policies →
   the HaveIBeenPwned check. Dashboard toggle, not SQL.

---

# Part 2 — repairing what is already uploaded

The 404 questions already in the database were imported by an earlier version of
the converter that had two defects. Both are fixed for new imports; this section
is about the rows already loaded.

## 2.1 · Lost emphasis

`<strong>` / `<b>` matched none of the parser's cases, so the tag was dropped and
only its text survived. Every explanation in the bank is currently flat.

## 2.2 · Misaligned tables

`rowspan` was ignored, so every row under a spanning cell **shifted one column
left**. In `mcq-6429` that puts "EBV" under *CD4+ Cell Count* instead of
*Pathogen*. 36 tables across 35 questions show this — the ids are in
[`data/imports/misaligned-tables.md`](data/imports/misaligned-tables.md).

This one matters more than the emphasis: the table still renders, it just says
something the source never said.

## 2.3 · Possibly missing figures

The exporter keyed embedded figures off `location.origin`, while the converter
looked them up under a hard-coded `https://www.mcqology.com`. Any session
captured on the **bare** `mcqology.com` domain produced keys that never matched,
and every figure in it was silently recorded as "not embedded". Both sides are
fixed now, including a loose match so old captures still resolve.

## The repair — with no PC

The table misalignment does **not** need a local machine or the source export.
Supabase Dashboard → SQL Editor → paste `supabase/manual/realign-tables.sql` →
Run. Works from a phone. Take a backup first if you can
(`export_questions.py`), though the script only writes `explanation_blocks` and
skips anything ambiguous.

It fixes 35 questions. **It does not restore emphasis** — bold and highlight are
not in the database to recover, so that part still needs the source files and the
steps below.

## The repair — from the source, step by step

Neither the emphasis nor the table alignment can be reconstructed from the
stored text; both have to come back from the original session JSON. You have it.

**Step 0 · [Part 0](#part-0--before-either-part)** — in particular the repo pull
and the backup. You do **not** need to update Tampermonkey for the repair; it
reads session files you already have.

```bash
python data/imports/export_questions.py --out backups/before-repair.json
```

**Step 2 · Confirm the source still has the HTML** — no key, no network:

```bash
python data/imports/restore_bold.py --session path/to/mcqology_session_*.json --check
```

Three possible answers, and they need different responses:
- *markup present, emphasis found* → good, continue;
- *markup present, nothing emphasised* → those pages genuinely have no bold; try
  another subject's file;
- *no markup at all* → that capture stripped the HTML. Re-capture it with the
  current userscript.

**Step 3 · Dry run, emphasis only.** Writes nothing:

```bash
python data/imports/restore_bold.py --session path/to/mcqology_session_*.json
```

Check the numbers before going further: `unmatched` should be ~0 and nearly
everything should say *matched by question id*. If `explanation differs` is high,
that file is a different session than the one imported — **stop** and find the
right export rather than applying.

**Step 4 · Dry run including the table repair:**

```bash
python data/imports/restore_bold.py --session path/to/*.json --fix-tables
```

**Step 5 · Apply:**

```bash
python data/imports/restore_bold.py --session path/to/*.json --fix-tables --apply
```

What it is allowed to touch: `explanation_blocks` and `wrong_why`, only when the
text is identical once markers are stripped. With `--fix-tables` a table may also
change shape, but only when it holds *exactly the same distinct cell values* —
which is what re-aligning a dropped rowspan does and nothing else can. Question
ids, answers, image srcs, student responses and saved lists are never touched.
Idempotent: re-running writes nothing.

**Step 6 · Re-host any figures still pointing at mcqology.com:**

```bash
python data/imports/upload_images.py
```

Safe to re-run any time. It rewrites any remaining remote or local image src to a
permanent Supabase Storage URL and reports the ones it can't reach.

**Step 7 · Spot-check in the app.** Open one of the questions from
`misaligned-tables.md` and confirm the table columns line up and the bold terms
render.

## If a session file is missing

`restore_bold.py` will report those questions as unmatched or unchanged — it
never guesses. The fallback is manual: Admin Console → Questions → edit the
question → fix the table block by hand. 35 questions is a few hours, and only for
tables; the missing emphasis on those is cosmetic by comparison.

## Content not yet extracted

Nothing special to do — just run [Part 1](#part-1--from-mcqology-to-published).
Every fix described here is already in the converter, so anything imported from
now on arrives with emphasis intact, tables aligned and figures hosted.

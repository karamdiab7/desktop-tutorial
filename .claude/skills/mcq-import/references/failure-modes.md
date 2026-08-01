# Failure modes

Everything that has actually gone wrong in this pipeline, as *symptom →
why → detection → fix*. None of these are hypothetical; each cost real work.

They share one shape: **the run reported success.** That is what makes them
expensive. A crash is cheap — you see it. These were all silent.

---

## Silent truncation at 1000 rows

**Symptom** A script processes the bank, prints "Done", and the last few dozen
questions are untouched.

**Why** PostgREST caps a response at 1000 rows and does not say so. The bank
holds 1044.

**Detection** `doctor.py` prints the row count and warns when it is past the
cap. Compare a script's reported count against it.

**Fix** Page: `&order=id&offset=N&limit=500`, loop until a short page. Fixed in
`upload_images.py`, `restore_bold.py`, `repair_tables_inplace.py` — check any new
script.

---

## An error page uploaded as a figure

**Symptom** A rehost is logged as successful; the question still shows nothing.
The broken image is now served from our own domain, so it looks legitimate.

**Why** A host refusing a hot-link answers **200 with an HTML page**, not an
error code. Three questions ended up pointing at 125 KB of `<!DOCTYPE html>`
named `.jpg`.

**Detection** `verify_hosting.py` confirms objects exist, but *not* that they are
images — check the byte size and magic bytes if a hosted figure renders blank.

**Fix** `is_image()` in `upload_images.py` checks magic bytes before any upload.
Never trust a 200.

---

## A console edit destroyed by an import

**Symptom** A correction made in the Admin Console is simply gone. No error,
nothing in a diff.

**Why** `load_questions.py` upserts the course files by id. The files are older
than the console.

**Detection** `preflight.py --course <slug>` reports pending console edits, and
`doctor.py` shows files-vs-database divergence.

**Fix** `pull_course_edits.py <course> --apply`, commit, then import. The import
now holds back diverged questions on its own. **Happened twice before the guard
existed.**

---

## A third-party URL re-inserted from the repo

**Symptom** Figures were rehosted, then some go back to pointing at osmosis.

**Why** The database was cleaned but the *files* were not, and the files are
pushed into the database by the next import. Seven survived this way in
`internal-medicine`.

**Detection** `verify_hosting.py --files-only` (no key needed).

**Fix** Pull the course back, or rehost and pull. Never clean only one side.

---

## Dead figure hosts

**Symptom** A figure that used to work renders broken.

**Why** Each host fails differently:

| host | failure |
|---|---|
| `scontent.*.fbcdn.net` | the `oe=` token expires; unrecoverable |
| `upload.wikimedia.org` | arbitrary thumbnail widths rejected — "Use thumbnail sizes listed on…" |
| `luna.gale.com` | signed URL dies with its signature |
| `meded.ucsd.edu`, `ahajournals` | refuse hot-links outright |
| `osmosis.org/_next/image` | Next.js proxy 403s bots; the wrapped CloudFront URL works |

**Fix** `unwrap()` recovers the Wikimedia and osmosis cases automatically.
The rest need a replacement figure, uploaded through the console.

---

## The Referer that helps one host and breaks another

**Symptom** Wikimedia returns an HTML notice instead of an image.

**Why** The `osmosis.org` Referer is what makes *their* CDN serve us a figure,
but it is a lie to every other host.

**Fix** `fetch()` tries with the Referer, and retries without it when what comes
back is not an image.

---

## A stale correct-answer letter

**Symptom** The stored answer disagrees with the explanation, or the editor
defaults an answer to A.

**Why** MCQology sometimes sets no `options[].is_correct`, so the answer is
derived from the explanation — where the printed **letter** can point outside
the option list while the **wording** names a real option.

**Detection** `audit_answers.py` re-derives every non-`is_correct` answer
independently and reports AGREE / BLANK / LETTER-STALE / MISMATCH.

**Fix** A human decides; the decision goes in `answer-overrides.json` with its
reasoning. Overrides only fill blanks — never change an existing answer.

---

## A misaligned table

**Symptom** A comparison table states a fact the source never made — "EBV" under
*CD4+ Cell Count* instead of *Pathogen*.

**Why** `rowspan` was ignored, so every row under a spanning cell shifted one
column left.

**Why it is the worst kind** It looks authoritative. Dropping the table entirely
would have been safer.

**Fix** `ExplParser._emit_row` expands `rowspan`. `repair_tables_inplace.py`
repairs stored ones.

---

## Lost emphasis

**Symptom** Explanations render flat; the key term no longer stands out.

**Why** The capture stripped `<strong>` / `<mark>` / `bgcolor`. Once stripped it
is **unrecoverable** — restoring it would mean guessing which words were bold.

**Fix** Keep the explanation verbatim as HTML at capture time.
`restore_bold.py` re-derives it from the original source, matching by id and
patching only where the unmarked text is identical.

---

## An incomplete capture that imports as complete

**Symptom** A topic imports with fewer questions than the session held, and
nothing reports a problem.

**Why** The exporter shows `captured / total`; if you download before paging
through every question, the file is short but well-formed.

**Detection** `preflight.py --session <file>` compares `len(data)` against
`meta.total`.

---

## A 9,686-line diff with one real edit in it

**Symptom** A pull produces an unreviewable diff.

**Why** PostgREST returns jsonb in its own key order — semantically identical,
textually different on every line.

**Fix** `CANON` in `pull_course_edits.py` rebuilds nested structures in the
converter's key order. Same pull, one-line diff.

---

## Storage key drift

**Symptom** An image run uploads hundreds of duplicates and the questions still
point at the originals.

**Why** Figures were reorganised into `<course>/<topic>/`, but their Storage
object keys were minted from the old flat layout and the database points at
those.

**Fix** `assets/imported/storage-keys.json` pins the historical keys. Anything
unlisted takes a key matching its path.

---

## Two copies of the asset tree

**Symptom** Editing a figure changes nothing, or changes back.

**Why** `data/imports/assets` held a byte-identical duplicate of all 228 files.
"Two copies, one wins on collision" is a bug waiting to happen.

**Fix** Removed. `assets/imported/` is the one figure tree.

---

## A health check that cries wolf

**Symptom** A report always shows the same failure, so everyone stops reading it.

**Why** `mcq-21357` is not a multiple-choice question — reviewed and
deliberately left unanswered — but every run reported it as a defect.

**Fix** `answer-overrides.json` records the decision with `"letter": null`, and
`doctor.py` excludes those from the answer and choice-count checks, listing them
separately. **A gate is only useful while it is believed.**

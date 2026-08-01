# The invariants

Six rules. Everything else in this skill is machinery for keeping them. If a
step in a run would break one of these, the step is wrong — not the rule.

---

## 1 · The Admin Console wins

An edit made in the Admin Console is authoritative. An import must never
overwrite it.

The course files are what `load_questions.py` upserts by id, so a console edit
is destroyed by the next import with no error and nothing in a diff to notice.
This has happened twice.

**Kept by:** `load_questions.py` compares every question against the database
before writing and holds back anything that differs (`--force` to override).
`preflight.py` blocks the run entirely while edits are pending.

**When the two disagree, the database wins.** Pull with
`pull_course_edits.py <course> --apply`, commit, then import. Never "fix" a
divergence by importing over it.

---

## 2 · Everything is self-hosted

No question content may point at a third-party host — not a figure, not a link
in a stem, not a URL in a why-wrong line.

A hot-linked figure rots on someone else's schedule. Every dead figure repaired
by hand arrived that way: an fbcdn URL past its `oe=` token, Wikimedia dropping
the thumbnail widths that were stored, `meded.ucsd.edu` and `ahajournals`
refusing a hot-link, a Gale URL dying with its signature.

**Both sides count.** A clean database is not enough, because the files are
pushed *into* it. Seven hot-links survived in the `internal-medicine` files
after the database was already clean; the next import would have restored all
seven.

**Kept by:** `verify_hosting.py` (gate, both sides, plus object existence),
`upload_images.py` (fetches and rehosts).

---

## 3 · Never guess an answer

The correct option is transcribed from the source, never inferred, never
defaulted. A wrong answer presented confidently is worse than no question.

Where the source sets no `is_correct`, the answer is derived from the
explanation and only when the letter *and* the wording agree. Where they do not,
a human decides and the decision is recorded in `answer-overrides.json` with its
reasoning. An override only ever **fills a blank** — it can never change an
answer that already exists.

An entry with `"letter": null` means reviewed and **deliberately** left
unanswered. Tools must treat that as a healthy state, not a defect.

**Kept by:** `audit_answers.py`, `answer-overrides.json`, `doctor.py`.

---

## 4 · Never publish a Draft

`Draft` means something is unresolved — a core failure, or an unreviewed table
or figure. Publishing it puts an unchecked question in front of a student.

The reverse also bites: the whole 4th-year course sat at `Draft` in the files
while the console had it `Published`. An import would have silently unpublished
640 questions.

**Kept by:** `validate_mcq.py` (gate), `doctor.py` (status split).

---

## 5 · Page every read

PostgREST caps a response at 1000 rows and says nothing about it.

The bank holds more than 1000. Three separate scripts read it unpaged and
silently skipped the tail while printing a clean summary — `upload_images.py`,
`restore_bold.py`, `repair_tables_inplace.py`. A run that skips most of the bank
and reports success is worse than one that fails.

**Any new script that reads `questions` pages with `&order=id&offset=N&limit=500`
and loops until a short page.**

---

## 6 · A diff nobody can read gets committed unread

PostgREST returns jsonb in its own key order. Writing it back verbatim rewrote
every line of every file: the first pull produced a **9,686-line diff with one
real edit buried in it**.

Nested structures are rebuilt in the converter's key order (`CANON` in
`pull_course_edits.py`), which brings the same pull down to a one-line diff.

This is not cosmetic. A sync tool whose output cannot be reviewed is a sync tool
whose output is not reviewed.

---

## The shape of every rule here

Each of these was learned the same way: something was lost or silently wrong,
and the fix was to move the rule out of somebody's memory and into code that
fails loudly. When adding to this pipeline, prefer a gate that exits non-zero
over a line in a guide.

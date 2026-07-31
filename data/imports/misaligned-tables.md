# Explanation tables that need re-aligning (found 2026-07-30)

The original importer ignored HTML `rowspan`. Where a cell spanned several rows,
every row beneath it **shifted one column left** and was padded with an empty
cell on the right. The table still renders — it just says the wrong thing.

Worked example, `mcq-6429` ("Common Diseases in HIV-Positive Adults"):

| CD4+ Cell Count | Pathogen | Presentation |
|---|---|---|
| < 500/mm³ | Candida albicans | Oral thrush |
| **EBV** ← wrong column | Oral hairy leukoplakia | *(empty)* |

`EBV` is a pathogen sitting under *CD4+ Cell Count*. In `mcq-6520` the same bug
makes "Isoniazid + Rifampin (once daily)" read as a regimen **category** rather
than a regimen.

The importer is fixed (`ExplParser._emit_row`), so nothing imported from now on
is affected. These are the rows already in the database.

## How to repair

**No PC, no source files needed — paste one SQL file.**
Supabase Dashboard → SQL Editor → paste `supabase/manual/realign-tables.sql` →
Run. It works from a phone.

Nothing was deleted by the bug: the spanning value is still in the carrier row
above, and the shift is exactly one column, so the inverse is mechanical — shift
right, refill column 0 from the last full row. The SQL computes that against
whatever is currently stored, skips any table where the signature is ambiguous,
and is idempotent.

Verified against a real PostgreSQL 16 instance loaded with these exact rows: it
updates 35 questions, produces output byte-identical to the Python
implementation across all 404 questions, leaves zero corruption signatures, and
a second run reports `UPDATE 0`.

This recovers **alignment only**. Emphasis still needs the source (below).

**From the original source — recovers the bold and highlight too:**

```
python data/imports/restore_bold.py --session path/to/session*.json --fix-tables
python data/imports/restore_bold.py --session path/to/session*.json --fix-tables --apply
```

It only reshapes a table when the new one holds exactly the same distinct cell
values, so it cannot invent or lose a cell.

**If the source export is gone:** these have to be fixed by hand in Admin
Console → Questions → edit → the table block. Compare against MCQology and drag
the shifted cells back one column. 35 questions, ~5 minutes each.

## Affected question ids

Detected by signature: a table where some rows fill the last column and others
leave it empty. 36 tables across 35 questions.

| Subject file | n | ids |
|---|---|---|
| `cardiology.admin.json` | 10 | mcq-5117, mcq-6458, mcq-6550, mcq-6573, mcq-6580, mcq-7751, mcq-7998, mcq-8013, mcq-10726, mcq-11198 |
| `gi.admin.json` | 11 | mcq-5145, mcq-6340, mcq-6426, mcq-6497, mcq-7753, mcq-7759, mcq-7979, mcq-8021, mcq-8026, mcq-52557, mcq-53227 |
| `respiratory.admin.json` | 9 | mcq-5485, mcq-6352, mcq-6517, mcq-7889, mcq-7891, mcq-7973, mcq-8002, mcq-8022, mcq-10741 |
| `infectious-disease.admin.json` | 3 | mcq-6429, mcq-6520, mcq-8028 |
| `nephrology.admin.json` | 2 | mcq-5335, mcq-6452 |

`rheumatology` and `others` are clean.

## Caveat on the count

The signature is conservative in one direction and loose in the other: a table
whose spanning cell sat in the **last** column leaves no empty cell behind, so it
would not be detected here — and a source table that genuinely has a blank final
cell would be. Treat 35 as the working list, not a proof. Running
`restore_bold.py --fix-tables` against the real source is what settles it: it
compares every table and reports exactly which ones differ.

---

## Status: APPLIED to the live database — 2026-07-31

Run from the web session over the Supabase connector.

1. `backup.questions_pre_realign` — snapshot of all 404 rows' `explanation_blocks`
   taken first. It sits in a `backup` schema, **not** `public`: PostgREST only
   serves configured schemas, so it is unreachable from the API. Verified 0
   grants to `anon`/`authenticated`. Keep it until the tables look right in the
   app, then drop it.
2. Preview matched the prediction exactly — 35 questions: Cardiology 10,
   Gastrointestinal 11, Respiratory 9, Infectious Disease 3, Nephrology 2.
3. `UPDATE 35`.

Verified after applying, against the live data:

| Check | Result |
|---|---|
| tables still showing the corruption signature | **0** of 201 |
| re-running would change anything | **0** (idempotent) |
| questions whose distinct table-cell set changed | **0** of 185 |

That last one is the real integrity proof: comparing every distinct non-empty
cell (rows **and** headers) against the backup, not one value was lost or gained
anywhere. A rowspan repair only re-positions cells and repeats the carrier, so
an identical set is exactly what a correct repair must produce. Five questions
did move values between `headers` and `rows` — the intended header-row
demotion — and those net to zero across both.

The helper functions were dropped afterwards; the backup was kept.

**Emphasis is still missing.** Bold and highlight are not in the database to
recover — only 2 questions carry any marker, and those are incidental. That part
needs the original MCQology export via `restore_bold.py`. Section labels
("Correct Answer:") render bold from the client-side rule on 343 questions.

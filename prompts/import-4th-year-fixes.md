# Introductory Course 4th year — resolving the four findings

Continue from the converted output already on disk. Nothing is committed yet;
that is correct, because step A changes the converter and everything gets
re-converted in step C.

**Re-converting is cheap.** `make_storage_host` HEADs each object and skips
anything already uploaded, so the 1200 figures do not upload twice. The second
run is text-only work.

The four findings, and who fixes each:

| # | Finding | Where |
|---|---|---|
| 1 | `validate_mcq.py` fails 100% of JSON-path batches | tooling bug — step A/B |
| 2 | 47 questions with no correct answer | 41 recoverable — step A |
| 3 | 15 source ids duplicated across topics | silent data loss — step D |
| 4 | 107 figures still offsite | step H, after import |

---

## A. Converter: recover the 41, and emit real validation

`.claude/skills/mcq-import/scripts/mcqology_json_to_admin.py`

### A1 — widen the answer fallback, anchored

MCQology prints the answer as `A) text` in some sessions and `B. text` in
others. The current regex only accepts `)`.

```python
LETTER_TEXT_RE = re.compile(r'(?:^|[\s>])([A-Fa-f])[).]\s+(\S[^\n]*)')
```

**Anchor it exactly as above.** The obvious widening — `([A-Fa-f])[).]\s*(...)`
— matches `e.g.` as letter **E**, which is how a wrong answer gets into a paid
question bank. Tested:

```
"The answer is e.g. not a letter"   unanchored → letter 'E'    anchored → no match
"Correct Answer: B. COPD"           unanchored → 'B'           anchored → 'B'
"C. Thrill over right second..."    unanchored → 'C'           anchored → 'C'
"A) Oral thrush"                    unanchored → 'A'           anchored → 'A'
```

Keep both existing guards in `fallback_correct_from_explanation`, and add the
index check:

- the letter must exist among the parsed choices;
- `match_score(quoted, opt["text"]) >= 0.3` — the text after the letter must
  actually resemble that option;
- **new:** `LETTERS.index(letter) < len(ordered)`.

If any guard fails, return `""`. A blank answer is a question an admin fixes in
five minutes; a wrong answer is a student taught something false.

### A2 — emit `_validation`

`convert()` returns no `_validation` block, which is why the validator fails
everything (step B). Add one, computed from what the conversion actually found:

```python
def validate_row(row, blocks, n_missing_figures):
    notes, conf = [], "high"
    letters = {c["letter"] for c in row["choices"]}
    if not row["stem"]:
        notes.append("empty stem"); conf = "fail"
    if len(row["choices"]) < 2:
        notes.append("only %d choice(s)" % len(row["choices"])); conf = "fail"
    if not row["correct"]:
        notes.append("no correct answer in source (is_correct unset, and the "
                     "explanation did not state one)"); conf = "fail"
    elif row["correct"] not in letters:
        notes.append("correct letter %s not among choices" % row["correct"]); conf = "fail"

    if not [b for b in blocks if b["type"] == "text" and (b.get("value") or "").strip()]:
        notes.append("no explanation text")
        if conf == "high": conf = "review"
    if [b for b in blocks if b["type"] == "table"]:
        notes.append("table present — check the columns line up")
        if conf == "high": conf = "review"
    if n_missing_figures:
        notes.append("%d figure(s) not embedded — will render broken" % n_missing_figures)
        if conf == "high": conf = "review"
    return {"confidence": conf, "notes": notes, "figures_missing": n_missing_figures}
```

`save_embedded_images` already appends to `missing`; count the entries it adds
for that row and pass the number in. Everything still imports as `Draft` — this
adds signal, it does not change what publishes.

## B. Validator: stop failing what it cannot judge

`.claude/skills/mcq-import/scripts/validate_mcq.py`

`conf = v.get("confidence", "fail")` treats "no metadata" as "failed". After A2
that block always exists, but the trap should go regardless:

- if **no** row in the batch has `_validation`, print
  `"no _validation metadata in this batch — cannot judge; run the converter that emits it"`
  and exit **non-zero without listing 655 failures**;
- a missing block on an individual row → `"unknown"`, reported separately from
  `fail`.

A gate that fails everything is the same as no gate: it gets ignored.

## C. Re-convert all nine topics

Same nine commands as `prompts/import-introductory-4th-year.md` phase 2. Then
report per topic: questions out, `confidence` counts (high / review / fail), and
figures not embedded.

**Expected:** the 47 answerless should fall to roughly 6.

## D. The 15 duplicated source ids — the one that silently loses data

`id` is `"mcq-" + _src_id` and it is the **primary key**. The same MCQology
question appearing in two topic sessions means the second import **overwrites**
the first: 655 rows become 640, and whichever topic imported first loses that
question with no error.

Do not solve this by suffixing the id per topic. That puts the same question in
the bank twice — counted twice in coverage, allocated twice by Create Test, and
shown twice to a student working both topics.

**Keep one copy.** Choose it by this rule, in order:

1. the copy whose `correct` is non-empty (if exactly one has it);
2. else the copy with more explanation blocks;
3. else the copy with the longer explanation text;
4. else — report it and stop; do not guess.

Write a script that applies this across
`data/courses/introductory-4th-year/*/questions.admin.json`, removes the losing
copy from its file, and prints a table of all 15:

```
_src_id | kept in | removed from | reason | stem (80 chars)
```

Post that table. If any row looks wrong to the user, they will say so — the rule
is a default, not a verdict.

## E. Make the collision impossible to reintroduce

`data/imports/rebuild_course_manifests.py`

Add a check across every course and topic: collect all question `id`s, and fail
if one appears in more than one file, naming both. This is a one-line class of
bug that silently deletes content; it belongs in the guard that already runs on
every import, not in someone's memory.

## F. Validate and de-duplicate

```bat
for /d %d in (data\courses\introductory-4th-year\*) do @python .claude\skills\mcq-import\scripts\validate_mcq.py "%d\questions.admin.json"
python data\imports\rebuild_course_manifests.py
python data\imports\export_questions.py --out %TEMP%\existing.json
for /d %d in (data\courses\introductory-4th-year\*) do @python .claude\skills\mcq-import\scripts\dedupe_mcq.py "%d\questions.admin.json" --existing %TEMP%\existing.json
```

`rebuild_course_manifests.py` must pass. Report anything else.

## G. Commit and push — files only

```bat
git add data/courses/introductory-4th-year .claude/skills/mcq-import/scripts data/imports/rebuild_course_manifests.py
git status
git commit -m "Import Introductory Course 4th year: <N> questions across 9 topics"
git push -u origin claude/test-wqbg7q
```

Confirm `git status` shows nothing from `Downloads`, no `keyfile.txt`, no
`backups/`.

**Stop here.** The database import runs from the web session — it has the
Supabase connector and does not need the 150 MB. Post the per-topic counts, the
15-collision table, and the remaining answerless ids.

## H. Figures — after the web session has imported

```bat
python data\imports\upload_images.py
```

It re-hosts every reachable offsite image and prints the ones it cannot fetch
(expired tokens, hotlink protection). Post that list.

Questions whose figure stays unreachable **must not be published** — a question
that says "the ECG shown" with a broken image is worse than a missing question.
They stay `Draft` until the figure is replaced or the question is judged
readable without it. The web session will gate them.

---

## Rules

- Never Read a session JSON. Pass its path to a script.
- Never invent a correct answer. Blank and flagged beats wrong.
- Nothing publishes here — everything stays `Draft`.
- Don't commit raw captures, `keyfile.txt`, or `backups/`.
- If a count moves in a way you did not expect, stop and say so.

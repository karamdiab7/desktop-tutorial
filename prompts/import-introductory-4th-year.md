# Import: Introductory Course 4th year

Paste this whole file into **Claude Code on the PC**, from the repo folder
(`Documents\GitHub\desktop-tutorial`).

**Why the PC and not the web session:** the captures are ~150 MB, almost all of
it figures embedded as base64. That data has to get from your disk to Supabase
Storage, and there is no route for it through a chat. The figures also cannot be
re-fetched server-side — the userscript pulled them using your logged-in
mcqology session, which is why they are embedded in the first place.

**Do not commit the raw session JSONs.** Git keeps them forever, even after a
delete, and they are the paid content. Only the converted `questions.admin.json`
files (~1–2 MB total) belong in the repo.

---

## The captures

`Downloads\Introductory Course 4th year\` — **13 files → 9 topics**. Gynecology,
Pediatrics and Surgery were each captured across several files and **must be
passed to a single converter run each**, or the extra parts import as a
separate, duplicated set.

The `--topic` column below is exact. Those strings are what
`supabase/manual/create-topics-introductory-4th-year.sql` creates, and the
importer matches on the name — a mismatch loads questions with no `topic_id`,
and they never appear under the course.

| `--topic` (exact) | File(s) | Filename said |
|---|---|---|
| `General History and Examination` | `GENERAL HISTORY AND EXAMINATION.json` | shouty |
| `Internal Medicine` | `INTERNAL MED.json` | abbreviated |
| `Surgery` | `SURGARY1.json` **+** `SURGARY2.json` | misspelt |
| `Pediatrics` | `PEDIATRIC1.json` **+** `PEDIATRIC2.json` **+** `PEDIATRIC3.json` | singular |
| `Gynecology` | `gynecology1.json` **+** `gynecology2.json` | |
| `Neurology` | `neurology.json` | |
| `Orthopedics` | `ortho.json` | shorthand |
| `Dermatology` | `derma.json` | shorthand |
| `Others` | `others.json` | |

(The converter de-duplicates by source id across the files it is given, so a
question captured twice — once before and once after it was answered — lands
once, keeping the answered copy.)

---

## Task

### 0. Before anything

- The course exists; the nine topics are created by
  `supabase/manual/create-topics-introductory-4th-year.sql`, run in the Supabase
  SQL editor. **Confirm they are there before importing** — the importer maps
  the `--subject` / `--topic` strings onto rows that must already exist, and
  questions imported against a missing topic get no `topic_id` and never appear
  under the course:

  ```bat
  python data\imports\export_questions.py --out %TEMP%\existing.json
  ```
  or just look at Admin Console → Courses → the course → Topics. Expect exactly
  the nine names in the table above, spelled that way.
- Use the exact `--subject` name as it appears in `public.subjects`, not the
  folder name on disk.
- `git pull origin claude/test-wqbg7q`
- Back up first: `python data/imports/export_questions.py --out backups/before-4th-year.json`
- Set the key: `set SUPABASE_SERVICE_KEY=<service_role key>`
  (or leave it in `data/imports/keyfile.txt`).

### 1. Convert each topic

Output goes straight into its course/topic folder — see
`data/courses/README.md` for the layout. Use the real course name as
`--subject`, exactly as it appears in Admin Console.

```bat
set SRC=%USERPROFILE%\Downloads\Introductory Course 4th year
set CONV=.claude\skills\mcq-import\scripts\mcqology_json_to_admin.py
set OUT=data\courses\introductory-4th-year

python %CONV% --subject "Introductory Course 4th year" --topic "Dermatology" ^
  --out %OUT%\dermatology\questions.admin.json "%SRC%\derma.json"

python %CONV% --subject "Introductory Course 4th year" --topic "Gynecology" ^
  --out %OUT%\gynecology\questions.admin.json ^
  "%SRC%\gynecology1.json" "%SRC%\gynecology2.json"

python %CONV% --subject "Introductory Course 4th year" --topic "Pediatrics" ^
  --out %OUT%\pediatrics\questions.admin.json ^
  "%SRC%\PEDIATRIC1.json" "%SRC%\PEDIATRIC2.json" "%SRC%\PEDIATRIC3.json"

python %CONV% --subject "Introductory Course 4th year" --topic "Surgery" ^
  --out %OUT%\surgery\questions.admin.json ^
  "%SRC%\SURGARY1.json" "%SRC%\SURGARY2.json"
```

…and the same pattern for the remaining five, using the exact `--topic` strings
from the table above:

```bat
python %CONV% --subject "Introductory Course 4th year" --topic "General History and Examination" ^
  --out %OUT%\general-history-and-examination\questions.admin.json "%SRC%\GENERAL HISTORY AND EXAMINATION.json"

python %CONV% --subject "Introductory Course 4th year" --topic "Internal Medicine" ^
  --out %OUT%\internal-medicine\questions.admin.json "%SRC%\INTERNAL MED.json"

python %CONV% --subject "Introductory Course 4th year" --topic "Neurology" ^
  --out %OUT%\neurology\questions.admin.json "%SRC%\neurology.json"

python %CONV% --subject "Introductory Course 4th year" --topic "Orthopedics" ^
  --out %OUT%\orthopedics\questions.admin.json "%SRC%\ortho.json"

python %CONV% --subject "Introductory Course 4th year" --topic "Others" ^
  --out %OUT%\others\questions.admin.json "%SRC%\others.json"
```

Note the folder slug is derived from the **cleaned** topic name (`ortho.json` →
`orthopedics/`), not the filename. `rebuild_course_manifests.py` in step 2
enforces that.

The converter uploads every embedded figure to the `question-images` bucket and
stores the permanent URL, so there is no separate image step. Report per topic:
questions in / questions out, table blocks, image blocks, and **figures not
embedded** — a non-zero "not embedded" means that capture missed them and is
worth re-capturing before publishing.

### 2. Check the layout

```bat
python data/imports/rebuild_course_manifests.py
```

Fails if a file landed in the wrong folder, holds two topics, or the manifest is
stale. Fix anything it reports before continuing.

### 3. Validate and de-duplicate

```bat
python .claude\skills\mcq-import\scripts\validate_mcq.py %OUT%\<topic>\questions.admin.json
python data\imports\export_questions.py --out %TEMP%\existing.json
python .claude\skills\mcq-import\scripts\dedupe_mcq.py %OUT%\<topic>\questions.admin.json --existing %TEMP%\existing.json
```

`validate_mcq.py` exits non-zero on a core failure (no stem, <2 choices, no
correct letter, letter not among the choices). **Do not proceed past a
failure** — report it instead.

### 4. Commit and push — converted files only

```bat
git add data/courses/introductory-4th-year
git commit -m "Import Introductory Course 4th year: <N> questions across 11 topics"
git push -u origin claude/test-wqbg7q
```

Confirm `git status` shows **no** `.json` from Downloads staged. If any raw
session file is inside the repo folder, move it out rather than ignoring it.

### 5. Report back

Post the per-topic counts, anything `validate_mcq.py` flagged, any duplicates
against the existing bank, and any figures that failed to embed.

**Everything imports as `Draft`. Do not publish.** The web session will review
the flagged questions — tables and figures especially — and publish from there.

---

## Rules

- Never change a correct answer; it comes from `options[].is_correct`.
- Never publish a `Draft`.
- Don't commit raw session JSONs, `keyfile.txt`, or anything from `backups/`.
- If a topic's question count looks far off what MCQology showed, stop and say
  so — a half-paged capture imports silently as if it were complete.

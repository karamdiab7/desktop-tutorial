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

`Downloads\Introductory Course 4th year\` — 13 files, one course, 11 topics.
Three topics were captured across several files and **must be passed to a single
converter run each**, or the second half becomes a separate, duplicated import:

| Topic | File(s) |
|---|---|
| Dermatology | `derma.json` |
| General History and Examination | `GENERAL HISTORY AND EXAMINATION.json` |
| Gynecology | `gynecology1.json` **+** `gynecology2.json` |
| Internal Medicine | `INTERNAL MED.json` |
| Neurology | `neurology.json` |
| Orthopedics | `ortho.json` |
| Others | `others.json` |
| Pediatrics | `PEDIATRIC1.json` **+** `PEDIATRIC2.json` **+** `PEDIATRIC3.json` |
| Surgery | `SURGARY1.json` **+** `SURGARY2.json` |

(The converter de-duplicates by source id across the files it is given, so a
question captured twice — once before and once after it was answered — lands
once, keeping the answered copy.)

---

## Task

### 0. Before anything

- Confirm the course and every topic above already exist in Admin Console →
  Courses. The importer maps the `--subject` / `--topic` **strings** onto rows
  that must already be there; if they are missing the questions load with no
  `subject_id` and never appear under the course. Names must match exactly.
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

…and the same pattern for General History and Examination, Internal Medicine,
Neurology, Orthopedics, Others.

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

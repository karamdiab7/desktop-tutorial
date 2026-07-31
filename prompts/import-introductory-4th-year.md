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

## Read this before anything else

**Never open a session JSON with the Read tool. Not to check the format, not to
"see one question", not the small ones.** They run 0.4–30 MB and are almost
entirely base64 image data on one line. A single Read will bury your context and
the run ends there.

The files stay outside the repo, in `Downloads\Introductory Course 4th year\`.
That is fine and intended — you never read them, you pass their paths to the
converter and Python does the reading. Quote every path; the folder name has
spaces.

If you need to see the shape of one, print a slice instead:

```bat
python -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); q=d['data'][0]; print(len(d['data']),'questions'); print({k:(str(v)[:200]) for k,v in q.items()})" "%SRC%\derma.json"
```

Everything below is a two-phase job. **Do phase 1, stop, and report. Do not
start phase 2 until the user approves.**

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

### 1. PHASE 1 — convert ONE topic, then stop

Start with Dermatology. It is the smallest capture (448 KB), so it fails fast if
anything is wrong, and it still exercises the whole path: HTML → blocks, figures
→ Supabase Storage, answer from `is_correct`.

```bat
set SRC=%USERPROFILE%\Downloads\Introductory Course 4th year
set CONV=.claude\skills\mcq-import\scripts\mcqology_json_to_admin.py
set OUT=data\courses\introductory-4th-year

python %CONV% --subject "Introductory Course 4th year" --topic "Dermatology" ^
  --out %OUT%\dermatology\questions.admin.json "%SRC%\derma.json"
```

Then check the output — **without** opening the session file:

```bat
python -c "import json;d=json.load(open(r'data/courses/introductory-4th-year/dermatology/questions.admin.json',encoding='utf-8'));print(len(d),'questions');print('with figures:',sum(1 for q in d for b in q['explanationBlocks'] if b['type']=='image'));print('with tables:',sum(1 for q in d for b in q['explanationBlocks'] if b['type']=='table'));print('no correct letter:',[q['id'] for q in d if not q['correct']][:10]);print('SAMPLE:',json.dumps(d[0],ensure_ascii=False)[:1200])"
python .claude\skills\mcq-import\scripts\validate_mcq.py %OUT%\dermatology\questions.admin.json
```

**Stop here and report:**

- questions in the capture vs questions written out;
- how many carry figures, and how many figures were **not embedded** (the
  converter prints this — non-zero means that capture missed images);
- how many carry tables;
- anything `validate_mcq.py` flagged, and any question with no correct letter;
- one full sample question, pasted, so the user can eyeball stem / choices /
  correct answer / explanation / **bold** markers.

Do not convert the other eight until the user approves. If the sample looks
wrong, it is far cheaper to find out on a 448 KB file than after 150 MB.

### 1b. PHASE 2 — the remaining eight (only after approval)

Same command per topic, exact `--topic` strings from the table above. The
folder slug comes from the **cleaned** topic name (`ortho.json` →
`orthopedics/`), not the filename — `rebuild_course_manifests.py` enforces it.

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

The three multi-file topics — **one run each**, all parts on the same line:

```bat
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

Neurology is 30 MB and Pediatrics ~54 MB across three files — those runs upload
a lot of figures and will take minutes. Let them finish; do not interrupt and
retry, or you will re-upload from scratch.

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

- **Never Read a session JSON.** Pass its path to a script; let Python read it.
- Phase 1 is one topic. Stop and report before phase 2.
- Never change a correct answer; it comes from `options[].is_correct`.
- Never publish a `Draft`.
- Don't commit raw session JSONs, `keyfile.txt`, or anything from `backups/`.
- If a topic's question count looks far off what MCQology showed, stop and say
  so — a half-paged capture imports silently as if it were complete.

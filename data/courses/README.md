# `data/courses/` — the question content, one folder per course

Everything a course owns lives under its own folder, and every topic gets a
folder inside it. Adding a second course is a `mkdir`, not a decision.

```
data/courses/
  <course-slug>/
    course.json                       ← manifest: display name, topics, counts
    <topic-slug>/
      questions.admin.json            ← the questions for that topic
    <topic-slug>/
      questions.admin.json
```

Today:

```
data/courses/internal-medicine/
  course.json
  cardiology/questions.admin.json           92
  gastrointestinal/questions.admin.json     87
  infectious-disease/questions.admin.json   26
  nephrology/questions.admin.json           49
  others/questions.admin.json               20
  respiratory/questions.admin.json          73
  rheumatology/questions.admin.json         52
```

## Rules

**One topic per file.** `questions.admin.json` holds only questions whose
`topic` matches its folder. A file spanning two topics is the thing this layout
exists to prevent — it is what made "which questions are in Cardiology?" a grep
rather than a listing.

**Slugs are lowercase and hyphenated**, derived from the topic name as it exists
in `public.topics` (`Infectious Disease` → `infectious-disease`). The `name`
field in `course.json` carries the real display name; the slug is only a path.

**`course.json` is generated, not hand-edited.** Regenerate after any change:

```bash
python data/imports/rebuild_course_manifests.py
```

It also fails loudly if a file's questions disagree with its folder, so a
mis-filed batch is caught at commit time rather than in the app.

**The slug is not the source of truth — the database is.** A question's
`subject` / `topic` strings are what the importer maps onto `public.subjects`
and `public.topics`. These folders mirror that; they do not define it. Renaming
a folder renames nothing in the app.

## Adding a course

1. Create the subject and its topics in Admin Console → Courses. Do this first —
   the importer maps onto rows that must already exist, and questions imported
   against a missing subject load with no `subject_id` and never appear.
2. `mkdir -p data/courses/<course-slug>/<topic-slug>/`
3. Convert a captured session into `questions.admin.json` there (see
   [`IMPORT-GUIDE.md`](../../IMPORT-GUIDE.md)).
4. `python data/imports/rebuild_course_manifests.py`

## What is *not* here

- **Tooling** — `data/imports/` (import, repair and export scripts, plus the
  historical `load_*.sql` and working files under `_work/`).
- **Figures** — `data/imports/assets/`. They are already hosted on Supabase
  Storage and the questions reference the permanent URLs, so the local copies
  are a historical record. `upload_images.py` resolves paths relative to that
  folder, which is why they have not moved.
- **Raw session captures** — deliberately not committed. They are large, and a
  copy of the paid content in git is a liability even in a private repo. Keep
  them wherever you keep your own backups.

## A note on this being a private repo

These files contain `correct` and `explanationBlocks` — the answers and
explanations students pay for. The repository is private, and that is load
bearing. If it is ever made public, the entire question bank goes with it.

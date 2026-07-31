import json, os

# Content lives under data/courses/ — see data/courses/README.md
C = "data/courses/internal-medicine/%s/questions.admin.json"
FILES = [
    ("Rheumatology",       C % "rheumatology"),
    ("Nephrology",         C % "nephrology"),
    ("Infectious Disease", C % "infectious-disease"),
    ("Cardiology",         C % "cardiology"),
    ("Respiratory",        C % "respiratory"),
    ("Gastrointestinal",   C % "gastrointestinal"),
    ("Others",             C % "others"),
]
TOPIC_IDS = {
    "Rheumatology":       "ddba94bf-ef14-4ab1-b5c4-a89d100dac04",
    "Nephrology":         "996986b3-6fac-4a5f-a59f-164d7d12be02",
    "Infectious Disease": "9d64d568-5d19-402a-810d-7144a01363f2",
    "Cardiology":         "5e44c4af-c2eb-421d-9b24-4da320c2e4fd",
    "Respiratory":        "b2d3dad8-29aa-4391-9654-4f70c5f3dc7d",
    "Gastrointestinal":   "cc328228-741c-4ca4-969c-34b3dc786556",
    "Others":             "ac5daa47-547a-4a31-99b5-121a2f286411",
}
SUBJECT_ID = "7cece2df-7fd8-49e8-87ef-75e56c6ae4fc"
OUTDIR = "data/imports/load_parts"
CHUNK = 1000  # whole topic per file (<=270KB, under the ~1MB editor cap)

def esc(s): return "'" + (s or "").replace("'", "''") + "'"
def jb(v):  return "'" + json.dumps(v, ensure_ascii=False).replace("'", "''") + "'::jsonb"

os.makedirs(OUTDIR, exist_ok=True)
# wipe any prior run
for f in os.listdir(OUTDIR):
    os.remove(os.path.join(OUTDIR, f))

# 00 — subject + topics setup
setup = (
    "-- STEP 00 — subject + topics (run this first). Idempotent.\n"
    "insert into public.subjects (id, name) values\n"
    "  ('%s', 'Internal Medicine')\non conflict do nothing;\n\n"
    "insert into public.topics (id, subject_id, name) values\n" % SUBJECT_ID
    + ",\n".join("  ('%s', '%s', %s)" % (TOPIC_IDS[t], SUBJECT_ID, esc(t)) for t, _ in FILES)
    + "\non conflict do nothing;\n"
)
open(os.path.join(OUTDIR, "00_setup.sql"), "w", encoding="utf-8").write(setup)

def upsert(rows):
    return ("insert into public.questions "
            "(id, subject, topic, status, stem, choices, correct, image, explanation_blocks, wrong_why, subject_id, topic_id)\nvalues\n"
            + ",\n".join(rows)
            + "\non conflict (id) do update set\n"
              "  subject=excluded.subject, topic=excluded.topic, status=excluded.status, stem=excluded.stem,\n"
              "  choices=excluded.choices, correct=excluded.correct, image=excluded.image,\n"
              "  explanation_blocks=excluded.explanation_blocks, wrong_why=excluded.wrong_why,\n"
              "  subject_id=excluded.subject_id, topic_id=excluded.topic_id, updated_at=now();\n")

manifest = []
step = 1
for topic, path in FILES:
    d = json.load(open(path))
    tid = TOPIC_IDS[topic]
    for ci in range(0, len(d), CHUNK):
        chunk = d[ci:ci+CHUNK]
        rows = []
        for q in chunk:
            rows.append("(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '%s'::uuid, '%s'::uuid)" % (
                esc(q["id"]), esc(q["subject"]), esc(q["topic"]), esc(q["status"]),
                esc(q["stem"]), jb(q["choices"]), esc(q.get("correct") or ""),
                esc(q.get("image") or ""), jb(q["explanationBlocks"]), jb(q.get("wrongWhy") or {}),
                SUBJECT_ID, tid))
        slug = topic.lower().replace(" ", "_")
        fn = "%02d_%s_%d.sql" % (step, slug, ci // CHUNK + 1)
        body = "-- STEP %02d — %s (%d questions)\n%s" % (step, topic, len(chunk), upsert(rows))
        p = os.path.join(OUTDIR, fn)
        open(p, "w", encoding="utf-8").write(body)
        manifest.append((fn, len(chunk), os.path.getsize(p)))
        step += 1

for fn, n, sz in manifest:
    print("%-32s %3d Q  %6.1f KB" % (fn, n, sz/1024))
print("files:", len(manifest)+1, "(incl. 00_setup) | questions:", sum(m[1] for m in manifest))

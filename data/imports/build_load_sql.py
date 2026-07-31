import json, os

# Content moved to data/courses/<course>/<topic>/questions.admin.json — see
# data/courses/README.md. Kept as an explicit list rather than a glob because
# the topic_ids below are positional to it.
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
OUT = "data/imports/load_internal_medicine.sql"

def esc(s): return "'" + (s or "").replace("'", "''") + "'"
def jb(v):  return "'" + json.dumps(v, ensure_ascii=False).replace("'", "''") + "'::jsonb"

parts = []
parts.append("""-- 777Uni — one-shot loader for the staged Internal Medicine question bank.
-- Idempotent: safe to run more than once (questions upsert on id; the subject
-- and topics are created only if missing). Targets project ylvioepdnlzkmhnsvnxs.
-- Run in the Supabase SQL editor or: psql "<conn>" -f load_internal_medicine.sql
begin;

-- Subject + topics first, with explicit ids, so the questions' FK columns resolve.
insert into public.subjects (id, name) values
  ('%s', 'Internal Medicine')
on conflict do nothing;

insert into public.topics (id, subject_id, name) values
%s
on conflict do nothing;
""" % (SUBJECT_ID, ",\n".join(
    "  ('%s', '%s', %s)" % (TOPIC_IDS[t], SUBJECT_ID, esc(t)) for t, _ in FILES)))

grand = 0
for topic, path in FILES:
    d = json.load(open(path))
    grand += len(d)
    rows = []
    for q in d:
        tid = TOPIC_IDS.get(q["topic"])
        rows.append(
            "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '%s'::uuid, %s)" % (
                esc(q["id"]), esc(q["subject"]), esc(q["topic"]), esc(q["status"]),
                esc(q["stem"]), jb(q["choices"]), esc(q.get("correct") or ""),
                esc(q.get("image") or ""), jb(q["explanationBlocks"]), jb(q.get("wrongWhy") or {}),
                SUBJECT_ID, ("'%s'::uuid" % tid) if tid else "NULL"))
    parts.append(
        "\n-- %s (%d)\ninsert into public.questions "
        "(id, subject, topic, status, stem, choices, correct, image, explanation_blocks, wrong_why, subject_id, topic_id)\nvalues\n"
        % (topic, len(d))
        + ",\n".join(rows)
        + "\non conflict (id) do update set\n"
          "  subject=excluded.subject, topic=excluded.topic, status=excluded.status, stem=excluded.stem,\n"
          "  choices=excluded.choices, correct=excluded.correct, image=excluded.image,\n"
          "  explanation_blocks=excluded.explanation_blocks, wrong_why=excluded.wrong_why,\n"
          "  subject_id=excluded.subject_id, topic_id=excluded.topic_id, updated_at=now();\n")

parts.append("\ncommit;\n")
open(OUT, "w", encoding="utf-8").write("".join(parts))
print("wrote", OUT, "|", grand, "questions |", os.path.getsize(OUT), "bytes")

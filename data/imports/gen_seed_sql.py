#!/usr/bin/env python3
"""Generate an idempotent SQL seed for the 5 rheumatology sample questions,
from rheumatology-sample.admin.json, targeting the public.questions table."""
import json, os

here = os.path.dirname(os.path.abspath(__file__))
admin = json.load(open(os.path.join(here, "rheumatology-sample.admin.json")))

def sql_str(s):
    return "'" + str(s).replace("'", "''") + "'"

def sql_json(obj):
    return "'" + json.dumps(obj, ensure_ascii=False).replace("'", "''") + "'::jsonb"

rows = []
for q in admin:
    rows.append(
        "  (" + ", ".join([
            sql_str(q["id"]),
            sql_str(q["subject"]),
            sql_str(q.get("topic", "")),
            sql_str(q.get("status", "Published")),
            sql_str(q["stem"]),
            sql_json(q.get("choices", [])),
            sql_str(q.get("correct", "")),
            sql_str(q.get("image", "")),
            sql_json(q.get("explanationBlocks", [])),
            sql_json(q.get("wrongWhy", {})),
        ]) + ")"
    )

sql = """-- =============================================================
-- 777Uni — seed: 5 rheumatology sample questions (from MCQology PDFs)
-- Idempotent: re-running updates the same rows (keyed on id).
-- NOTE: figure paths in explanation_blocks are repo-relative for now;
-- they will be re-pointed to Supabase Storage URLs once figures are hosted.
-- =============================================================
insert into public.questions
  (id, subject, topic, status, stem, choices, correct, image, explanation_blocks, wrong_why)
values
""" + ",\n".join(rows) + """
on conflict (id) do update set
  subject            = excluded.subject,
  topic              = excluded.topic,
  status             = excluded.status,
  stem               = excluded.stem,
  choices            = excluded.choices,
  correct            = excluded.correct,
  image              = excluded.image,
  explanation_blocks = excluded.explanation_blocks,
  wrong_why          = excluded.wrong_why,
  updated_at         = now();
"""

out = os.path.join(here, "..", "..", "supabase", "migrations", "0002_seed_rheumatology_sample.sql")
out = os.path.normpath(out)
open(out, "w").write(sql)
print("wrote", out, "(", len(admin), "questions )")

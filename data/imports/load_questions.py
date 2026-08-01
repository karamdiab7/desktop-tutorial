#!/usr/bin/env python3
"""
777Uni — load question banks into Supabase. RUN THIS LOCALLY.

Why this exists: pushing questions through an AI chat is slow and expensive
(the model has to re-emit every byte). This script sends the data straight
from your JSON files to the database, so importing is cheap and reliable no
matter how many questions there are.

It is fully driven by the files — for a NEW batch you just drop the new
*.admin.json files into data/imports/ and run it again. It:
  1. makes sure every subject and topic named in the files exists,
  2. upserts every question (idempotent — safe to run as many times as you like),
  3. prints the per-topic counts at the end.

WHAT IT WILL NOT DO: overwrite an edit made in the Admin Console. The console
is authoritative. Before writing, it compares each question against what the
database already holds and holds back any that differ, naming them, so a fix
made in the console is never silently replaced by an older file. Run
pull_course_edits.py to bring that work into the files, or --force to make the
files win anyway.

Only Python's standard library is used — nothing to pip install.

------------------------------------------------------------------------------
USAGE
------------------------------------------------------------------------------
1. Get your service_role key: Supabase dashboard -> Project Settings -> API ->
   "service_role" secret (starts with sb_secret_ or eyJ...). It bypasses RLS,
   so keep it private — do NOT commit it or paste it into chat.

2. From the repo folder:

   Windows (Command Prompt):
       set SUPABASE_SERVICE_KEY=your_key_here
       python data/imports/load_questions.py

   Mac / Linux:
       SUPABASE_SERVICE_KEY=your_key_here python3 data/imports/load_questions.py

   (If you don't set the variable, it will prompt you to paste the key.)

   Add --dry-run to see what it would do without touching the database.
------------------------------------------------------------------------------
"""
import json, os, sys, glob, urllib.request, urllib.error, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# The same database-row -> file-shape normalisation the pull uses. Sharing it
# matters: if the two ever disagreed about what "unchanged" means, this script
# would either wave through an overwrite or cry conflict on all 640 questions.
from pull_course_edits import to_admin as db_row_to_admin   # noqa: E402

PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
BASE = f"https://{PROJECT_REF}.supabase.co/rest/v1"
IMPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))
CHUNK = 50            # questions per request
DRY = "--dry-run" in sys.argv
FORCE = "--force" in sys.argv

# The main subject already has a fixed id + topic ids in the live DB; reusing
# them keeps existing rows linked. Any subject/topic NOT listed here is created
# on the fly by name, so new batches (e.g. a new subject) just work.
KNOWN_SUBJECT_IDS = {
    "Internal Medicine": "7cece2df-7fd8-49e8-87ef-75e56c6ae4fc",
}
KNOWN_TOPIC_IDS = {
    ("Internal Medicine", "Rheumatology"):       "ddba94bf-ef14-4ab1-b5c4-a89d100dac04",
    ("Internal Medicine", "Nephrology"):         "996986b3-6fac-4a5f-a59f-164d7d12be02",
    ("Internal Medicine", "Infectious Disease"): "9d64d568-5d19-402a-810d-7144a01363f2",
    ("Internal Medicine", "Cardiology"):         "5e44c4af-c2eb-421d-9b24-4da320c2e4fd",
    ("Internal Medicine", "Respiratory"):        "b2d3dad8-29aa-4391-9654-4f70c5f3dc7d",
    ("Internal Medicine", "Gastrointestinal"):   "cc328228-741c-4ca4-969c-34b3dc786556",
    ("Internal Medicine", "Others"):             "ac5daa47-547a-4a31-99b5-121a2f286411",
}


def get_key():
    k = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not k:
        # The git-ignored file every other script in this folder already reads.
        # Being the one that ignored it meant the import alone stopped to prompt,
        # which is exactly what breaks an unattended or scripted run.
        kf = os.path.join(IMPORTS_DIR, "keyfile.txt")
        if os.path.isfile(kf):
            with open(kf) as f:
                k = f.read().strip()
    if not k and not DRY:
        try:
            k = input("Paste your Supabase service_role key: ").strip()
        except EOFError:
            pass
    if not k and not DRY:
        sys.exit("No key given. Set SUPABASE_SERVICE_KEY or paste it when asked.")
    return k


KEY = get_key()


def api(method, path, body=None, prefer=None):
    if DRY:
        return []  # no network in dry-run
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("apikey", KEY)
    req.add_header("Authorization", "Bearer " + KEY)
    req.add_header("Content-Type", "application/json")
    if prefer:
        req.add_header("Prefer", prefer)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        raise SystemExit(f"\nAPI error {e.code} on {method} {path}:\n{detail}\n")


def ensure_subject(name):
    if name in KNOWN_SUBJECT_IDS:
        # make sure it really exists (id may be created if the DB was reset)
        rows = api("GET", f"/subjects?id=eq.{KNOWN_SUBJECT_IDS[name]}&select=id")
        if rows:
            return KNOWN_SUBJECT_IDS[name]
        api("POST", "/subjects", {"id": KNOWN_SUBJECT_IDS[name], "name": name}, "resolution=merge-duplicates")
        return KNOWN_SUBJECT_IDS[name]
    rows = api("GET", f"/subjects?name=eq.{urllib.parse.quote(name)}&select=id")
    if rows:
        return rows[0]["id"]
    created = api("POST", "/subjects", {"name": name}, "return=representation")
    return created[0]["id"]


def ensure_topic(subject_name, subject_id, topic_name):
    key = (subject_name, topic_name)
    if key in KNOWN_TOPIC_IDS:
        tid = KNOWN_TOPIC_IDS[key]
        rows = api("GET", f"/topics?id=eq.{tid}&select=id")
        if not rows:
            api("POST", "/topics", {"id": tid, "subject_id": subject_id, "name": topic_name}, "resolution=merge-duplicates")
        return tid
    rows = api("GET", f"/topics?subject_id=eq.{subject_id}&name=eq.{urllib.parse.quote(topic_name)}&select=id")
    if rows:
        return rows[0]["id"]
    created = api("POST", "/topics", {"subject_id": subject_id, "name": topic_name}, "return=representation")
    return created[0]["id"]


# Everything an import would write over. `id` is the key and `subject_id` /
# `topic_id` are derived, so neither is a meaningful edit.
GUARDED = ("subject", "topic", "status", "stem", "choices", "correct",
           "image", "images", "explanationBlocks", "wrongWhy", "difficulty")
SELECT = ("id,subject,topic,status,stem,choices,correct,image,images,"
          "difficulty,explanation_blocks,wrong_why")


def same(a, b):
    """Is this the same content? Empty, missing, null and "" all mean absent,
    and PostgREST's key order is not an edit — only the values are."""
    if a in (None, "", [], {}):
        a = ""
    if b in (None, "", [], {}):
        b = ""
    return (json.dumps(a, sort_keys=True, ensure_ascii=False)
            == json.dumps(b, sort_keys=True, ensure_ascii=False))


def console_edits(questions):
    """Questions the Admin Console has changed since the files were written.

    The console is where the course owner actually works — fixing an answer,
    repairing a figure, rewording a stem. This script upserts the files by id,
    which is a blind overwrite: any console fix it lands on disappears with no
    error and nothing in a diff to notice. That has already happened twice, and
    the only thing that ever prevented it was remembering to run
    pull_course_edits.py first.

    So ask the database what it already holds, and treat anything that differs
    from the file as console work worth more than the import. Returns
    {id: [fields that differ]}.
    """
    ids = sorted({q["id"] for q in questions})
    stored = {}
    for i in range(0, len(ids), 100):
        lst = ",".join('"%s"' % q for q in ids[i:i + 100])
        for row in api("GET", "/questions?id=in.(%s)&select=%s"
                       % (urllib.parse.quote(lst), SELECT)) or []:
            stored[row["id"]] = row

    out = {}
    for q in questions:
        row = stored.get(q["id"])
        if row is None:
            continue                      # new question — nothing to protect
        db = db_row_to_admin(row, {})
        diff = [k for k in GUARDED if not same(db.get(k), q.get(k))]
        if diff:
            out[q["id"]] = diff
    return out


def source_files():
    """Where to read questions from. Defaults to this folder, as before.

    `--dir PATH` reads a course tree instead -- PATH/*.admin.json and
    PATH/<topic>/*.admin.json -- so data/courses/<course> can be imported
    without first copying every file into data/imports/ under a new name.
    """
    argv = sys.argv[1:]
    if "--dir" in argv:
        i = argv.index("--dir")
        if i + 1 >= len(argv):
            sys.exit("--dir needs a path")
        base = argv[i + 1]
        if not os.path.isdir(base):
            sys.exit("--dir is not a directory: " + base)
        pats = [os.path.join(base, "*.admin.json"),
                os.path.join(base, "*", "*.admin.json")]
    else:
        base = IMPORTS_DIR
        pats = [os.path.join(IMPORTS_DIR, "*.admin.json")]
    found = set()
    for p in pats:
        found.update(glob.glob(p))
    files = sorted(f for f in found
                   if "sample" not in os.path.basename(f).lower())
    if not files:
        sys.exit("No *.admin.json files found in " + base)
    return files


def main():
    files = source_files()
    print("reading %d file(s):" % len(files))
    for f in files:
        print("   ", os.path.relpath(f))

    questions = []
    for f in files:
        questions.extend(json.load(open(f, encoding="utf-8")))

    subjects = sorted(set(q["subject"] for q in questions))
    print(f"{len(questions)} questions across {len(subjects)} subject(s): {', '.join(subjects)}")
    if DRY:
        print("(dry run — not contacting the database)")

    subj_ids, topic_ids = {}, {}
    for sname in subjects:
        subj_ids[sname] = ensure_subject(sname) if not DRY else "DRY"
    for q in questions:
        k = (q["subject"], q["topic"])
        if k not in topic_ids:
            topic_ids[k] = ensure_topic(q["subject"], subj_ids[q["subject"]], q["topic"]) if not DRY else "DRY"

    rows = [{
        "id": q["id"], "subject": q["subject"], "topic": q["topic"],
        "status": q.get("status", "Draft"), "stem": q["stem"],
        "choices": q["choices"], "correct": q.get("correct") or None,
        # `images` holds every figure shown with the stem; `image` mirrors the
        # first so anything still reading a single image keeps working.
        "image": q.get("image", ""), "images": q.get("images", []),
        "difficulty": q.get("difficulty") or None,
        "explanation_blocks": q.get("explanationBlocks", []),
        "wrong_why": q.get("wrongWhy", {}),
        "subject_id": subj_ids[q["subject"]], "topic_id": topic_ids[(q["subject"], q["topic"])],
    } for q in questions]

    # --- the console wins ---------------------------------------------------
    held = {}
    if not DRY:
        held = console_edits(questions)
        if held and FORCE:
            print("\n!! --force: overwriting %d console-edited question(s)." % len(held))
        elif held:
            rows = [r for r in rows if r["id"] not in held]
            print("\nHolding back %d question(s) edited in the Admin Console." % len(held))
            print("The console version is newer than the file, so importing would")
            print("destroy it. Everything else still imports.\n")
            for qid in sorted(held)[:20]:
                print("   ~ %-12s %s" % (qid, ", ".join(held[qid])))
            if len(held) > 20:
                print("   … and %d more" % (len(held) - 20))
            print("\nTo keep that work:  python data/imports/pull_course_edits.py"
                  " <course> --apply")
            print("then commit the result and run this again. To throw it away and")
            print("make the files win instead, re-run with --force.\n")

    sent = 0
    for i in range(0, len(rows), CHUNK):
        batch = rows[i:i + CHUNK]
        api("POST", "/questions", batch, "resolution=merge-duplicates")
        sent += len(batch)
        print(f"  upserted {sent}/{len(rows)}")
    if held and not FORCE:
        print("  skipped %d (console edits kept)" % len(held))

    # verify
    counts = {}
    if not DRY:
        for sname in subjects:
            got = api("GET", f"/questions?subject=eq.{urllib.parse.quote(sname)}&select=topic")
            for r in got:
                counts[r["topic"]] = counts.get(r["topic"], 0) + 1
        print("\nPer-topic counts now in the database:")
        for t in sorted(counts):
            print(f"  {t:24s} {counts[t]}")
        print(f"  {'TOTAL':24s} {sum(counts.values())}")
    print("\nDone." if not DRY else "\nDry run complete — structure looks valid.")


if __name__ == "__main__":
    main()

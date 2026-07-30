#!/usr/bin/env python3
"""
777Uni — dump the whole question bank to a local JSON file.
RUN THIS LOCALLY (needs internet + your service key).

Two jobs, one file:

  1. BACKUP. Run it before restore_bold.py --apply, or before any bulk import.
     The repair scripts are conservative, but "conservative" is not "reversible"
     — this file is what makes a bad run undoable.

  2. The --existing input for dedupe_mcq.py, which needs an export of
     public.questions as [{"id","stem","choices"}, ...]. Extra keys are ignored
     by the deduper, so the full dump works as-is.

Reads through the service key, so it can see the columns that are locked from
students (correct / explanation_blocks / wrong_why) — a backup missing those
would be worthless.

------------------------------------------------------------------------------
USAGE (from the repo folder)
  python data/imports/export_questions.py --out /tmp/existing.json

  Key: set SUPABASE_SERVICE_KEY, or put it in data/imports/keyfile.txt
  (git-ignored), or paste it when asked.

RESTORING from a backup, if a run ever goes wrong: the file is a plain array of
question rows. Feed it back through Admin Console -> Question Import, or ask
Claude to generate an upsert from it.
------------------------------------------------------------------------------
"""
import argparse, json, os, sys
import urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
URL = "https://%s.supabase.co" % PROJECT_REF
PAGE = 500          # PostgREST caps a response; page through rather than truncate

COLUMNS = ("id,subject,topic,status,stem,choices,correct,image,difficulty,"
           "explanation_blocks,wrong_why,subject_id,topic_id")


def get_key():
    k = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not k:
        kf = os.path.join(HERE, "keyfile.txt")
        if os.path.isfile(kf):
            with open(kf) as f:
                k = f.read().strip()
    if not k:
        try:
            k = input("Paste your Supabase service_role key: ").strip()
        except EOFError:
            pass
    if not k:
        sys.exit("No key. Set SUPABASE_SERVICE_KEY, put it in "
                 "data/imports/keyfile.txt, or paste it when asked.")
    return k


def fetch_page(key, offset, limit):
    path = "/rest/v1/questions?select=%s&order=id&offset=%d&limit=%d" % (
        COLUMNS, offset, limit)
    r = urllib.request.Request(URL + path, method="GET")
    r.add_header("apikey", key)
    r.add_header("Authorization", "Bearer " + key)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit("Read failed: %s %s" % (e.code, e.read()[:200]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="where to write the JSON array")
    args = ap.parse_args()

    key = get_key()
    rows, offset = [], 0
    while True:
        page = fetch_page(key, offset, PAGE)
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
        print("   … %d" % len(rows))

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)

    published = sum(1 for r in rows if r.get("status") == "Published")
    unlinked = sum(1 for r in rows if not r.get("subject_id"))
    print("wrote %d question(s) -> %s" % (len(rows), args.out))
    print("  published: %d · draft/in-review: %d" % (published, len(rows) - published))
    if unlinked:
        # these exist but never appear under a course — the classic symptom of
        # loading via gen_seed.py without backfilling subject_id/topic_id
        print("  ⚠️  %d question(s) have no subject_id — they will not show under "
              "any course." % unlinked)


if __name__ == "__main__":
    main()

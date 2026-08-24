#!/usr/bin/env python3
"""777Uni - take a full logical backup of the database to a timestamped folder.

WHY THIS EXISTS RATHER THAN `supabase db dump`. The CLI is not installed on the
machine this project is developed on, and neither is npx, so a documented CLI
recipe would be a recipe nobody here can run. This talks to PostgREST with the
service key, which is the same door every other script in this repo already
uses.

WHAT IT DOES NOT DUPLICATE. data/imports/export_questions.py already dumps
public.questions, including the columns locked from students, and it is the
input format the deduper expects. That implementation is not copied here -- it
is invoked, so there is exactly one question dump in this project and no chance
of the two drifting into disagreement about what a backup contains.

WHAT IT CANNOT REACH. auth.users lives in a schema PostgREST does not expose.
Profiles carry the app-side account row, but the credentials themselves are
Supabase's to back up, which is what point-in-time recovery is for. This backup
restores the product; it does not restore the ability to log in.

Usage
  python tools/backup-db.py                     # -> backups/2026-08-25T2130/
  python tools/backup-db.py --out somewhere/

  Key: set SUPABASE_SERVICE_KEY, or put it in data/imports/keyfile.txt
  (git-ignored). backups/ is git-ignored too -- these files carry the paid
  content and other people's account rows, and must never be committed.

Exit codes
  0  every table read, manifest written
  1  a table failed, or a table that should never be empty came back empty
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPORTS = os.path.join(ROOT, "data", "imports")
PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
URL = "https://%s.supabase.co" % PROJECT_REF
PAGE = 1000

# Each table says why it is here. "Regenerable" is not the same as "cheap to
# regenerate", and anything a student created is irreplaceable by definition --
# there is no second copy of somebody's year of answers.
TABLES = [
    # catalogue: rebuildable by hand, tedious, and everything else references it
    ("subjects",              "course catalogue"),
    ("topics",                "topic catalogue"),
    ("universities",          "university list and logos"),
    ("majors",                "programs the funnel assigns"),
    ("lectures",              "lecture catalogue and playback ids"),
    # money and access: the rows that decide who can see what
    ("profiles",              "account rows, roles, university/major links"),
    ("enrollments",           "who has paid for what, and until when"),
    ("trial_usage",           "free-preview counters"),
    # a student's own work: no second copy of this anywhere
    ("question_responses",    "every answer, with the review schedule on it"),
    ("attempts",              "finished sets"),
    ("attempt_items",         "per-question record of a finished set"),
    ("custom_tests",          "blocks students built or resumed"),
    ("session_progress",      "unfinished sets"),
    ("saved_questions",       "flags and notes"),
    ("question_highlights",   "highlighting inside explanations"),
    ("question_mistakes",     "mistake history that survives a reset"),
    ("question_reports",      "student reports of a bad question"),
    # the imported cohort, loadable again from the capture files but slow to redo
    ("question_cohort_seed",  "imported answer distribution"),
]

# Tables that being empty means something went wrong rather than nothing exists.
NEVER_EMPTY = {"subjects", "topics", "universities"}


def get_key():
    k = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not k:
        kf = os.path.join(IMPORTS, "keyfile.txt")
        if os.path.isfile(kf):
            with open(kf) as f:
                k = f.read().strip()
    if not k:
        sys.exit("No key. Set SUPABASE_SERVICE_KEY or put it in "
                 "data/imports/keyfile.txt")
    return k


def fetch_all(key, table):
    """Page through a table. PostgREST caps a response; a backup that silently
    stopped at the cap would be the worst possible kind of backup."""
    rows, offset = [], 0
    while True:
        path = "/rest/v1/%s?select=*&offset=%d&limit=%d" % (table, offset, PAGE)
        req = urllib.request.Request(URL + path, method="GET")
        req.add_header("apikey", key)
        req.add_header("Authorization", "Bearer " + key)
        with urllib.request.urlopen(req, timeout=120) as resp:
            page = json.loads(resp.read())
        rows.extend(page)
        if len(page) < PAGE:
            return rows
        offset += PAGE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M")
    out = os.path.abspath(args.out or os.path.join(ROOT, "backups", stamp))
    os.makedirs(out, exist_ok=True)

    key = get_key()
    manifest = {"taken_at": datetime.datetime.now().isoformat(timespec="seconds"),
                "project": PROJECT_REF, "tables": {}}
    problems = []

    for table, why in TABLES:
        try:
            rows = fetch_all(key, table)
        except urllib.error.HTTPError as e:
            body = e.read()[:200].decode("utf-8", "replace")
            problems.append("%s: HTTP %s %s" % (table, e.code, body))
            print("  FAIL %-22s %s" % (table, e.code))
            continue
        except Exception as e:                                  # noqa: BLE001
            problems.append("%s: %s" % (table, e))
            print("  FAIL %-22s %s" % (table, e))
            continue

        with open(os.path.join(out, table + ".json"), "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        manifest["tables"][table] = {"rows": len(rows), "why": why}
        print("  ok   %-22s %6d" % (table, len(rows)))

        if not rows and table in NEVER_EMPTY:
            problems.append("%s: empty, and this table is never legitimately "
                            "empty -- treat this backup as suspect" % table)

    # questions go through the one implementation that already exists
    qout = os.path.join(out, "questions.json")
    print("  ... questions via data/imports/export_questions.py")
    rc = subprocess.call([sys.executable,
                          os.path.join(IMPORTS, "export_questions.py"),
                          "--out", qout])
    if rc != 0 or not os.path.isfile(qout):
        problems.append("questions: export_questions.py exited %d" % rc)
    else:
        with open(qout, encoding="utf-8") as f:
            manifest["tables"]["questions"] = {
                "rows": len(json.load(f)),
                "why": "the question bank, via export_questions.py"}

    manifest["problems"] = problems
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    total = sum(t["rows"] for t in manifest["tables"].values())
    print("\n%s  %d tables, %d rows" % (out, len(manifest["tables"]), total))

    if problems:
        print("\nINCOMPLETE BACKUP -- do not rely on this one:")
        for p in problems:
            print("  " + p)
        return 1

    print("OK - every table read")
    return 0


if __name__ == "__main__":
    sys.exit(main())

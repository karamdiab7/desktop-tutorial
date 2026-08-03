#!/usr/bin/env python3
"""
777Uni — one read-only health report over the question bank.

Run this when something looks wrong, before an import, or after one. It writes
nothing, anywhere. Every check here exists because the thing it looks for went
wrong at least once and was noticed late, or not at all.

  row count vs the page cap   PostgREST returns 1000 rows and says nothing.
                              Three scripts read the bank unpaged and silently
                              skipped the tail while reporting success.
  third-party figures         a hot-link rots on someone else's schedule.
  missing storage objects     a URL under our bucket still renders broken if
                              the object was never uploaded.
  answerless questions        a question nobody can get right.
  files vs database           the console is authoritative; a divergence means
                              console work the repo has not captured, and an
                              import would destroy it.
  draft / published           a Draft is invisible to students; the whole
                              4th-year course sat Draft in the files while the
                              console had published it.

USAGE
    python data/imports/doctor.py
    python data/imports/doctor.py --course introductory-4th-year
"""
import argparse, json, glob, os, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
COURSES = os.path.normpath(os.path.join(HERE, "..", "courses"))

import verify_hosting as VH
from pull_course_edits import to_admin

PAGE = 500
GUARDED = ("subject", "topic", "status", "stem", "choices", "correct",
           "image", "images", "explanationBlocks", "wrongWhy")


def same(a, b):
    if a in (None, "", [], {}):
        a = ""
    if b in (None, "", [], {}):
        b = ""
    return (json.dumps(a, sort_keys=True, ensure_ascii=False)
            == json.dumps(b, sort_keys=True, ensure_ascii=False))


def read_all(key):
    rows, offset = [], 0
    while True:
        st, body = VH.req("GET", "/rest/v1/questions?select=id,subject,topic,status,stem,"
                          "choices,correct,image,images,difficulty,explanation_blocks,wrong_why"
                          "&order=id&offset=%d&limit=%d" % (offset, PAGE), key)
        if st != 200:
            sys.exit("Could not read questions: %s %s" % (st, body[:200]))
        page = json.loads(body)
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    return rows


def deliberately_unanswered():
    """Questions reviewed and left without an answer ON PURPOSE.

    answer-overrides.json records these with "letter": null — some captured
    items are not really multiple-choice, and their explanation makes the point
    without naming an option. Reporting them as defects on every run is how a
    health check earns the right to be ignored, so they are excluded from the
    answer and choice-count checks and listed separately.
    """
    out = {}
    for f in glob.glob(os.path.join(COURSES, "*", "answer-overrides.json")):
        for k, v in json.load(open(f, encoding="utf-8")).items():
            if k != "_readme" and isinstance(v, dict) and v.get("letter") is None:
                out["mcq-" + k] = v.get("why", "reviewed, no answer")
    return out


def load_files(course=None):
    out, where = {}, {}
    pat = os.path.join(COURSES, course or "*", "*", "questions.admin.json")
    for f in sorted(glob.glob(pat)):
        c = os.path.basename(os.path.dirname(os.path.dirname(f)))
        for q in json.load(open(f, encoding="utf-8")):
            out[q["id"]] = q
            where[q["id"]] = c
    return out, where


def line(ok, label, detail):
    print("  %s  %-34s %s" % ("PASS" if ok else "FAIL", label, detail))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--course", help="limit the files/database comparison to one course")
    args = ap.parse_args()

    print("777Uni question-bank doctor\n===========================")
    key = VH.get_key()
    rows = read_all(key)
    files, where = load_files(args.course)
    healthy = True

    print("\nscale")
    healthy &= line(True, "questions in the database", "%d" % len(rows))
    if len(rows) >= 1000:
        print("        note: past PostgREST's 1000-row cap — any unpaged read in a")
        print("        script is silently skipping %d question(s)." % (len(rows) - 1000))
    healthy &= line(True, "questions in the repo files", "%d" % len(files))

    print("\nhosting")
    third = [q for q in rows if any(VH.classify(u) != "ours" for _, u in VH.urls_in(q))]
    healthy &= line(not third, "third-party refs in database", "%d" % len(third))
    fbad = VH.scan_files()
    healthy &= line(not fbad, "third-party refs in repo files", "%d" % len(fbad))
    for c, qid, w, u in fbad[:8]:
        print("        [%s] %s %s %s" % (c, qid, w, u[:60]))

    file_rows = list(files.values())
    keys = VH.referenced_objects(rows, file_rows)
    have = VH.bucket_contents(key)
    missing = {k: v for k, v in keys.items() if k not in have}
    healthy &= line(not missing, "referenced objects present",
                    "%d referenced, %d missing" % (len(keys), len(missing)))
    for k, v in sorted(missing.items())[:8]:
        print("        %-52s %s" % (k, " ".join(sorted(v))[:30]))

    print("\ncontent")
    ok_blank = deliberately_unanswered()
    noans = [q for q in rows
             if not (q.get("correct") or "").strip() and q["id"] not in ok_blank]
    healthy &= line(not noans, "questions with a correct answer",
                    "%d without" % len(noans))
    for q in noans[:8]:
        print("        %-14s %s" % (q["id"], (q.get("stem") or "")[:60]))

    nostem = [q for q in rows if not (q.get("stem") or "").strip()]
    healthy &= line(not nostem, "questions with a stem", "%d without" % len(nostem))
    fewch = [q for q in rows
             if len(q.get("choices") or []) < 2 and q["id"] not in ok_blank]
    healthy &= line(not fewch, "questions with 2+ choices", "%d without" % len(fewch))
    if ok_blank:
        line(True, "reviewed, deliberately unanswered", "%d" % len(ok_blank))
        for qid, why in sorted(ok_blank.items())[:5]:
            print("        %-14s %s" % (qid, why[:62]))

    print("\npublishing")
    st = {}
    for q in rows:
        st[q.get("status") or "?"] = st.get(q.get("status") or "?", 0) + 1
    line(True, "status in the database", ", ".join("%s %d" % kv for kv in sorted(st.items())))

    print("\nfiles vs database   (the console is authoritative)")
    only_db = [q["id"] for q in rows if q["id"] not in files]
    only_file = [qid for qid in files if qid not in {r["id"] for r in rows}]
    # A question recorded as deliberately unanswered is EXPECTED to differ on the
    # answer fields: the repo holds the reviewed blank while the console editor
    # fills in whatever it defaults to. Reporting that as console work the repo
    # has not captured is how a known-and-accepted state turns into noise that
    # gets scrolled past — the same reasoning that put these in
    # answer-overrides.json in the first place.
    #
    # Narrow on purpose. Only these two fields, only for these ids: if such a
    # question diverges on its stem, its status or its explanation, that IS real
    # console work and still fails.
    EXPECTED = ("choices", "correct")
    diverged, excused = [], []
    for r in rows:
        f = files.get(r["id"])
        if not f:
            continue
        d = [k for k in GUARDED if not same(to_admin(r, {}).get(k), f.get(k))]
        if r["id"] in ok_blank:
            if [k for k in d if k in EXPECTED]:
                excused.append(r["id"])
            d = [k for k in d if k not in EXPECTED]
        if d:
            diverged.append((r["id"], d))
    if args.course:
        only_db = [q for q in only_db]
    healthy &= line(not diverged, "questions matching the files",
                    "%d diverged" % len(diverged))
    for qid, d in diverged[:10]:
        print("        %-14s %s" % (qid, ", ".join(d)))
    if diverged:
        print("        -> console work the repo has not captured. Run:")
        print("           python data/imports/pull_course_edits.py <course> --apply")
    if excused:
        # listed, not hidden: the same treatment the answer check gives them
        line(True, "answer fields left as reviewed", "%d" % len(excused))
        for qid in excused[:5]:
            print("        %-14s console editor filled it in; the repo keeps the blank" % qid)
    line(True, "in database only", "%d" % len(only_db))
    line(True, "in files only", "%d" % len(only_file))
    for qid in only_file[:8]:
        print("        %-14s (%s) — never imported, or deleted in the console"
              % (qid, where.get(qid, "?")))

    print("\n%s" % ("HEALTHY — nothing to do." if healthy else
                    "PROBLEMS FOUND — see the FAIL lines above."))
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())

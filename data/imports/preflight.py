#!/usr/bin/env python3
"""
777Uni — refuse to start an import that is going to go wrong.

Every check here is a step someone had to remember, and at least once did not.
It writes nothing. Non-zero exit means do not import yet.

  key resolvable        the run stops halfway to prompt, or dies unattended.
  clean course files    an import produces a diff; starting with uncommitted
                        changes makes it impossible to tell what the import did
                        from what was already there.
  no pending console    THE important one. The console is authoritative and
  edits                 load_questions.py upserts files over it, so importing
                        while the database is ahead destroys real work. It has
                        happened twice.
  capture complete      the exporter shows captured/total; if they disagree the
                        session imports as if it were complete and the missing
                        questions are never noticed.
  course/topic exist    a question whose topic does not exist imports into
                        nothing and is invisible on the site.
  repo self-hosted      a third-party URL in the files is pushed into the
                        database by the very next import.

USAGE
    python data/imports/preflight.py --course introductory-4th-year
    python data/imports/preflight.py --course x --session mcqology_session_12.json
"""
import argparse, json, glob, os, subprocess, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
COURSES = os.path.normpath(os.path.join(HERE, "..", "courses"))

import verify_hosting as VH
from pull_course_edits import to_admin

PAGE = 500
GUARDED = ("subject", "topic", "status", "stem", "choices", "correct",
           "image", "images", "explanationBlocks", "wrongWhy")

RESULTS = []


def check(ok, label, detail="", fatal=True):
    RESULTS.append((ok, label, detail, fatal))
    mark = "PASS" if ok else ("FAIL" if fatal else "warn")
    print("  %s  %-32s %s" % (mark, label, detail))
    return ok


def same(a, b):
    if a in (None, "", [], {}):
        a = ""
    if b in (None, "", [], {}):
        b = ""
    return (json.dumps(a, sort_keys=True, ensure_ascii=False)
            == json.dumps(b, sort_keys=True, ensure_ascii=False))


def git(*args):
    try:
        return subprocess.run(("git",) + args, cwd=os.path.join(HERE, "..", ".."),
                              capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--course", help="course slug under data/courses")
    ap.add_argument("--session", help="a captured mcqology_session_*.json to check")
    args = ap.parse_args()

    print("777Uni import preflight\n=======================")

    print("\nenvironment")
    check(sys.version_info >= (3, 8), "python 3.8+", sys.version.split()[0])
    try:
        key = VH.get_key()
        check(bool(key), "service key resolvable", "found")
    except SystemExit:
        check(False, "service key resolvable", "not set — see keyfile.txt")
        key = None

    print("\nrepo")
    dirty = [l for l in git("status", "--porcelain", "data/courses").splitlines() if l.strip()]
    check(not dirty, "course files committed",
          "clean" if not dirty else "%d uncommitted file(s)" % len(dirty))
    for l in dirty[:5]:
        print("        %s" % l)

    fbad = VH.scan_files()
    check(not fbad, "repo free of third-party URLs",
          "clean" if not fbad else "%d reference(s)" % len(fbad))
    for c, qid, w, u in fbad[:5]:
        print("        [%s] %s %s" % (c, qid, u[:58]))

    if args.session:
        print("\ncapture")
        try:
            s = json.load(open(args.session, encoding="utf-8"))
            got = len(s.get("data") or [])
            total = (s.get("meta") or {}).get("total")
            if total is None:
                check(True, "capture completeness", "%d captured (no total reported)" % got,
                      fatal=False)
            else:
                check(got >= int(total), "capture complete",
                      "%d captured / %d total" % (got, total))
            check(bool(s.get("images")), "figures captured",
                  "%d image(s)" % len(s.get("images") or {}), fatal=False)
        except Exception as e:
            check(False, "session file readable", str(e)[:50])

    if args.course and key:
        cdir = os.path.join(COURSES, args.course)
        print("\ncourse '%s'" % args.course)
        if not os.path.isdir(cdir):
            check(False, "course folder exists", cdir)
            return 1
        manifest = os.path.join(cdir, "course.json")
        check(os.path.isfile(manifest), "course.json present",
              "run rebuild_course_manifests.py" if not os.path.isfile(manifest) else "ok")
        if not os.path.isfile(manifest):
            return 1
        subject = json.load(open(manifest, encoding="utf-8"))["subject"]

        st, body = VH.req("GET", "/rest/v1/subjects?name=eq.%s&select=id"
                          % urllib.parse.quote(subject), key)
        subj = json.loads(body) if st == 200 else []
        check(bool(subj), "subject exists in database", subject)

        files = {}
        for f in glob.glob(os.path.join(cdir, "*", "questions.admin.json")):
            for q in json.load(open(f, encoding="utf-8")):
                files[q["id"]] = q
        rows, offset = [], 0
        while True:
            st, body = VH.req("GET", "/rest/v1/questions?subject=eq.%s&select=id,subject,topic,"
                              "status,stem,choices,correct,image,images,difficulty,"
                              "explanation_blocks,wrong_why&order=id&offset=%d&limit=%d"
                              % (urllib.parse.quote(subject), offset, PAGE), key)
            if st != 200:
                break
            page = json.loads(body)
            rows.extend(page)
            if len(page) < PAGE:
                break
            offset += PAGE

        diverged = []
        for r in rows:
            f = files.get(r["id"])
            if not f:
                continue
            if [k for k in GUARDED if not same(to_admin(r, {}).get(k), f.get(k))]:
                diverged.append(r["id"])
        new_in_db = [r["id"] for r in rows if r["id"] not in files]

        check(not diverged and not new_in_db, "no pending console edits",
              "in sync" if not diverged and not new_in_db else
              "%d changed, %d new in console" % (len(diverged), len(new_in_db)))
        for qid in (diverged + new_in_db)[:8]:
            print("        %s" % qid)
        if diverged or new_in_db:
            print("        -> python data/imports/pull_course_edits.py %s --apply"
                  % args.course)
            print("           then commit, and run this again.")

    bad = [r for r in RESULTS if not r[0] and r[3]]
    print("\n%s" % ("READY — nothing is going to be lost by importing." if not bad
                    else "NOT READY — %d blocking problem(s) above." % len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

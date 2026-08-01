#!/usr/bin/env python3
"""
Regenerate every `data/courses/<course>/course.json` from the question files,
and check the folder layout actually matches what the files contain.

Run it after adding, moving or re-importing any questions. No key, no network.

The check matters more than the manifest. A `questions.admin.json` sitting in
the wrong topic folder still imports fine — the database reads the `topic` field
inside it, not the path — so the mistake is invisible until someone goes looking
for a question where the folder says it should be. This fails loudly instead.

  python data/imports/rebuild_course_manifests.py           # rewrite + check
  python data/imports/rebuild_course_manifests.py --check   # check only
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
COURSES = os.path.normpath(os.path.join(HERE, "..", "courses"))
FILENAME = "questions.admin.json"


def slugify(name):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', (name or '').lower())).strip('-')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify only, write nothing")
    args = ap.parse_args()

    if not os.path.isdir(COURSES):
        sys.exit("No %s directory." % COURSES)

    # Question ids are the primary key in public.questions, so the same id in two
    # files does not error on import -- the second row overwrites the first and a
    # topic silently loses a question. Checked across every course, not just
    # within one, because the key is global.
    problems, total_q, seen_ids = [], 0, {}
    for course_slug in sorted(os.listdir(COURSES)):
        cdir = os.path.join(COURSES, course_slug)
        if not os.path.isdir(cdir):
            continue

        topics, subjects = [], set()
        for topic_slug in sorted(os.listdir(cdir)):
            path = os.path.join(cdir, topic_slug, FILENAME)
            if not os.path.isfile(path):
                continue
            try:
                rows = json.load(open(path, encoding="utf-8"))
            except Exception as e:
                problems.append("%s/%s: unreadable — %s" % (course_slug, topic_slug, e))
                continue
            if not isinstance(rows, list) or not rows:
                problems.append("%s/%s: not a non-empty question list" % (course_slug, topic_slug))
                continue

            names = {q.get("topic", "") for q in rows}
            subjects |= {q.get("subject", "") for q in rows}
            if len(names) > 1:
                problems.append("%s/%s: holds %d topics (%s) — one topic per file"
                                % (course_slug, topic_slug, len(names),
                                   ", ".join(sorted(names))))
            name = sorted(names)[0] if names else topic_slug
            if slugify(name) != topic_slug:
                problems.append("%s/%s: questions say topic %r, which slugs to %r"
                                % (course_slug, topic_slug, name, slugify(name)))

            missing = [q.get("id") for q in rows if not q.get("stem")]
            if missing:
                problems.append("%s/%s: %d question(s) with no stem" %
                                (course_slug, topic_slug, len(missing)))

            here = "%s/%s" % (course_slug, topic_slug)
            for q in rows:
                qid = q.get("id")
                if not qid:
                    continue
                if qid in seen_ids:
                    problems.append(
                        "duplicate question id %s — in both %s and %s; it is the "
                        "primary key, so importing both silently drops one"
                        % (qid, seen_ids[qid], here))
                else:
                    seen_ids[qid] = here

            topics.append({"slug": topic_slug, "name": name, "questions": len(rows)})
            total_q += len(rows)

        if not topics:
            continue
        if len(subjects) > 1:
            problems.append("%s: spans %d subjects (%s) — a course is one subject"
                            % (course_slug, len(subjects), ", ".join(sorted(subjects))))

        subject = sorted(subjects)[0] if subjects else course_slug
        manifest = {
            "slug": course_slug,
            "name": subject,
            "subject": subject,
            "topics": topics,
            "questions": sum(t["questions"] for t in topics),
        }
        out = os.path.join(cdir, "course.json")
        existing = None
        if os.path.isfile(out):
            try:
                existing = json.load(open(out, encoding="utf-8"))
            except Exception:
                pass
        if args.check:
            if existing != manifest:
                problems.append("%s/course.json is stale — re-run without --check" % course_slug)
        else:
            with open(out, "w", encoding="utf-8") as f:
                json.dump(manifest, f, ensure_ascii=False, indent=2)
                f.write("\n")
        print("%-22s %d topic(s), %d question(s)"
              % (course_slug, len(topics), manifest["questions"]))

    print("\ntotal: %d question(s)" % total_q)
    if problems:
        print("\n%d problem(s):" % len(problems))
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("layout OK")


if __name__ == "__main__":
    main()

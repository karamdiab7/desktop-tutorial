#!/usr/bin/env python3
"""
777Uni — pull edits made in the Admin Console back into the course files.

WHY THIS EXISTS

The course files under data/courses/<course>/ are the source of truth:
load_questions.py upserts them into the database by id. That means an edit made
in the console — fixing an answer, adding a caption, rewording a stem — is
temporary. The next import overwrites it, silently, with no error and nothing in
the diff to notice. This script is the other direction, so console work can be
reviewed and committed like anything else.

    console edit  ->  pull_course_edits.py  ->  git diff  ->  commit
                                                              |
                             load_questions.py  <-------------+

WHAT IT DOES

Reads every question of one course through the service key, and writes each one
back into data/courses/<course>/<topic-slug>/questions.admin.json:

  * fields the database owns (stem, choices, correct, status, images,
    explanation blocks, wrong-why) are taken from the database;
  * private bookkeeping the database never sees (_src_id, _year, _answer_from,
    _validation) is carried over from the existing file, matched by id, so a
    pull does not erase the import's own provenance;
  * a question whose topic changed in the console MOVES to the right folder;
  * a question added in the console is written into its topic's file;
  * a question deleted in the console is removed from the files.

Dry run by default. It prints what would change and writes nothing until
--apply, because "sync from the database" is exactly the kind of command that
should never surprise anyone.

USAGE
    python data/imports/pull_course_edits.py introductory-4th-year
    python data/imports/pull_course_edits.py introductory-4th-year --apply

Key: SUPABASE_SERVICE_KEY, or data/imports/keyfile.txt (git-ignored).

AFTERWARDS
    python data/imports/rebuild_course_manifests.py
    git diff data/courses/<course>
"""
import argparse, json, os, re, sys
import urllib.parse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
COURSES = os.path.normpath(os.path.join(HERE, "..", "courses"))
FILENAME = "questions.admin.json"
PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
URL = "https://%s.supabase.co" % PROJECT_REF
PAGE = 500

COLUMNS = ("id,subject,topic,status,stem,choices,correct,image,images,"
           "difficulty,explanation_blocks,wrong_why")

# Written by the converter, meaningless to the database, and worth keeping:
# where an answer came from, what the conversion vouched for, the MCQology id.
PRIVATE = ("_src_id", "_year", "_answer_from", "_validation")


def slugify(name):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', (name or '').lower())).strip('-')


def get_key():
    k = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not k:
        kf = os.path.join(HERE, "keyfile.txt")
        if os.path.isfile(kf):
            with open(kf) as f:
                k = f.read().strip()
    if not k:
        sys.exit("No key. Set SUPABASE_SERVICE_KEY or put it in "
                 "data/imports/keyfile.txt.")
    return k


def fetch(key, subject):
    rows, offset = [], 0
    while True:
        path = ("/rest/v1/questions?select=%s&subject=eq.%s&order=id&offset=%d&limit=%d"
                % (COLUMNS, urllib.parse.quote(subject), offset, PAGE))
        r = urllib.request.Request(URL + path, method="GET")
        r.add_header("apikey", key)
        r.add_header("Authorization", "Bearer " + key)
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                page = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            sys.exit("Read failed: %s %s" % (e.code, e.read()[:200]))
        rows.extend(page)
        if len(page) < PAGE:
            return rows
        offset += PAGE


# PostgREST returns jsonb with its own key order ("text" before "letter", say),
# which is semantically identical to what the converter wrote but rewrites every
# line of every file. A pull whose diff is 9,000 lines of reordering hides the
# one real edit inside it, so nested structures are rebuilt in the converter's
# order and anything unrecognised falls back to sorted keys.
CANON = {
    "choice": ("letter", "text"),
    "image": ("src", "caption"),
    "block_text": ("type", "value"),
    "block_image": ("type", "src", "caption"),
    "block_table": ("type", "title", "headers", "rows"),
}


def _order(d, keys):
    out = {k: d[k] for k in keys if k in d}
    for k in sorted(d):
        if k not in out:
            out[k] = d[k]
    return out


def canon_block(b):
    if not isinstance(b, dict):
        return b
    t = b.get("type")
    if t == "text":
        return _order(b, CANON["block_text"])
    if t == "image":
        return _order(b, CANON["block_image"])
    if t == "table":
        return _order(b, CANON["block_table"])
    return _order(b, ("type",))


def to_admin(row, private):
    """Database row -> the admin file shape, keeping the private fields."""
    out = {
        "id": row["id"],
        "subject": row.get("subject") or "",
        "topic": row.get("topic") or "",
        "status": row.get("status") or "Draft",
        "stem": row.get("stem") or "",
        "choices": [_order(c, CANON["choice"]) for c in (row.get("choices") or [])],
        "correct": row.get("correct") or "",
        "image": row.get("image") or "",
        "images": [_order(i, CANON["image"]) for i in (row.get("images") or [])],
        "explanationBlocks": [canon_block(b) for b in (row.get("explanation_blocks") or [])],
        "wrongWhy": row.get("wrong_why") or {},
    }
    if row.get("difficulty"):
        out["difficulty"] = row["difficulty"]
    for k in PRIVATE:
        if k in private:
            out[k] = private[k]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course", help="course slug under data/courses")
    ap.add_argument("--apply", action="store_true", help="write the files")
    args = ap.parse_args()

    cdir = os.path.join(COURSES, args.course)
    if not os.path.isdir(cdir):
        sys.exit("No such course: " + cdir)
    manifest = os.path.join(cdir, "course.json")
    if not os.path.isfile(manifest):
        sys.exit("No course.json in %s — run rebuild_course_manifests.py first." % cdir)
    subject = json.load(open(manifest, encoding="utf-8"))["subject"]

    # what is on disk now
    on_disk, private, where = {}, {}, {}
    for slug in sorted(os.listdir(cdir)):
        p = os.path.join(cdir, slug, FILENAME)
        if not os.path.isfile(p):
            continue
        for q in json.load(open(p, encoding="utf-8")):
            on_disk[q["id"]] = q
            where[q["id"]] = slug
            private[q["id"]] = {k: q[k] for k in PRIVATE if k in q}

    # Questions reviewed as deliberately unanswered. answer-overrides.json
    # records these with "letter": null — the item is not really
    # multiple-choice, so it is left without an answer ON PURPOSE.
    #
    # The console still shows such a question as a question, and its editor will
    # happily put an option and an answer on it: mcq-21357 came back as
    # "Choose it" / "Choose the above" with A correct. Pulling that in would
    # overwrite a recorded human decision with an editor default, in a bank
    # students pay for. Only the two answer fields are held back — everything
    # else about the question pulls normally, so a real console edit to its
    # stem or explanation is still captured.
    KEEP = ("choices", "correct")
    unanswered = set()
    ovr = os.path.join(cdir, "answer-overrides.json")
    if os.path.isfile(ovr):
        for k, v in json.load(open(ovr, encoding="utf-8")).items():
            if k != "_readme" and isinstance(v, dict) and v.get("letter") is None:
                unanswered.add("mcq-" + k)

    rows = fetch(get_key(), subject)
    print("database: %d question(s) in %r" % (len(rows), subject))
    print("on disk : %d question(s)" % len(on_disk))

    changed, added, moved, held = [], [], [], []
    by_slug = {}
    for row in rows:
        qid = row["id"]
        rec = to_admin(row, private.get(qid, {}))
        if qid in unanswered and qid in on_disk:
            for k in KEEP:
                rec[k] = on_disk[qid].get(k)
            held.append(qid)
        slug = slugify(rec["topic"])
        by_slug.setdefault(slug, []).append(rec)

        old = on_disk.get(qid)
        if old is None:
            added.append((qid, slug, (rec["stem"] or "")[:56]))
            continue
        if where.get(qid) != slug:
            moved.append((qid, where.get(qid), slug))
        diff = [k for k in ("stem", "choices", "correct", "status", "image",
                            "images", "explanationBlocks", "wrongWhy", "topic")
                if json.dumps(old.get(k), sort_keys=True, ensure_ascii=False)
                != json.dumps(rec.get(k), sort_keys=True, ensure_ascii=False)]
        if diff:
            changed.append((qid, where.get(qid), diff,
                            old.get("correct"), rec.get("correct")))

    removed = [(qid, where[qid]) for qid in on_disk if qid not in {r["id"] for r in rows}]

    print("\nchanged in the console : %d" % len(changed))
    print("added in the console   : %d" % len(added))
    print("moved to another topic : %d" % len(moved))
    print("deleted in the console : %d" % len(removed))

    for qid, slug, diff, was, now in changed[:40]:
        extra = ""
        if "correct" in diff:
            extra = "   ANSWER %s -> %s" % (was or "(none)", now or "(none)")
        print("  ~ %-12s %-32s %s%s" % (qid, slug, ", ".join(diff), extra))
    for qid, slug, stem in added[:20]:
        print("  + %-12s %-32s %s" % (qid, slug, stem))
    for qid, a, b in moved[:20]:
        print("  > %-12s %s -> %s" % (qid, a, b))
    for qid, slug in removed[:20]:
        print("  - %-12s %s" % (qid, slug))
    if held:
        print("\nheld back (reviewed as deliberately unanswered) : %d" % len(held))
        for qid in held[:10]:
            print("  = %-12s answer fields kept as reviewed, not pulled" % qid)

    if not (changed or added or moved or removed):
        print("\nfiles already match the database — nothing to pull.")
        return
    if not args.apply:
        print("\ndry run — pass --apply to write the files")
        return

    written = 0
    for slug, recs in by_slug.items():
        d = os.path.join(cdir, slug)
        os.makedirs(d, exist_ok=True)
        recs.sort(key=lambda r: r["id"])
        with open(os.path.join(d, FILENAME), "w", encoding="utf-8") as f:
            json.dump(recs, f, ensure_ascii=False, indent=2)
        written += len(recs)
    # a topic emptied in the console leaves a stale file behind
    for slug in sorted(os.listdir(cdir)):
        p = os.path.join(cdir, slug, FILENAME)
        if os.path.isfile(p) and slug not in by_slug:
            os.remove(p)
            print("  removed now-empty %s/%s" % (slug, FILENAME))

    print("\nwrote %d question(s) across %d topic file(s)" % (written, len(by_slug)))
    print("next: python data/imports/rebuild_course_manifests.py && git diff data/courses/%s"
          % args.course)


if __name__ == "__main__":
    main()

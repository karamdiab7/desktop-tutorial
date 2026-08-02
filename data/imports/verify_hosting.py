#!/usr/bin/env python3
"""
777Uni — prove every figure is ours, and optionally make it so.

THE RULE

No question content may point at a third-party host. Not osmosis, not Wikimedia,
not a Facebook CDN — nothing we do not serve ourselves. A hot-linked figure is
not content we own: it rots on someone else's schedule. Every dead figure this
project has had to repair by hand arrived exactly that way.

  * an fbcdn URL stops working when its oe= token expires,
  * Wikimedia stopped generating the thumbnail widths that were stored,
  * meded.ucsd.edu and ahajournals simply refuse a hot-link,
  * a signed Gale URL dies with its signature.

WHY IT CHECKS BOTH SIDES

The database being clean is not enough. load_questions.py pushes the course
files INTO the database, so a third-party URL sitting in a repo file is a
re-infection waiting for the next import. That is not hypothetical: seven
hot-links survived in the internal-medicine files after the database had already
been cleaned, and the next import of that course would have restored all seven.

A URL under our own bucket is also not proof on its own. It has to resolve to an
object that actually exists, or the page renders a broken image just the same.

USAGE
    python data/imports/verify_hosting.py                 # check everything
    python data/imports/verify_hosting.py --files-only    # no key needed
    python data/imports/verify_hosting.py --fix           # rehost what it can

Exit code 0 clean, 1 if anything is third-party or missing. Meant to be used as
a gate, so a failure stops whatever is running it.
"""
import argparse, json, glob, os, re, sys, urllib.parse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
COURSES = os.path.normpath(os.path.join(HERE, "..", "courses"))
PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
URL = "https://%s.supabase.co" % PROJECT_REF
BUCKET = "question-images"
PUBLIC_BASE = "%s/storage/v1/object/public/%s/" % (URL, BUCKET)
PAGE = 500

# Any absolute URL, anywhere in a question. Deliberately not limited to the
# image fields: a stem or a why-wrong line can carry a markdown link, and that
# is third-party content too.
URL_RE = re.compile(r'https?://[^\s"\'<>)\]]+')

# A figure stored inside a table cell, as ![caption](src). Only the src is
# captured — the caption is prose, and this file audits where bytes come from.
CELL_IMG_RE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')

# Relative paths the converter writes before hosting. Not third-party, but not
# servable either — the site cannot load them, which is the bug that started all
# of this.
LOCAL_PREFIX = "assets/imported/"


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
        sys.exit("No key. Set SUPABASE_SERVICE_KEY or put it in data/imports/keyfile.txt")
    return k


def req(method, path, key, data=None, headers=None):
    r = urllib.request.Request(URL + path, data=data, method=method)
    r.add_header("apikey", key)
    r.add_header("Authorization", "Bearer " + key)
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def classify(url):
    """ours | local | third-party"""
    if url.startswith(PUBLIC_BASE):
        return "ours"
    if url.startswith(LOCAL_PREFIX):
        return "local"
    return "third-party"


def urls_in(q):
    """Every URL a question carries, with the field it came from.

    Image srcs are pulled out by name so a report can say "the figure" rather
    than "somewhere in the JSON"; everything else is swept from the serialised
    question so a link buried in prose cannot hide.
    """
    found = []
    if q.get("image"):
        found.append(("image", q["image"]))
    for i, im in enumerate(q.get("images") or []):
        if im.get("src"):
            found.append(("images[%d]" % i, im["src"]))
    for i, b in enumerate(q.get("explanationBlocks") or q.get("explanation_blocks") or []):
        if isinstance(b, dict) and b.get("src"):
            found.append(("block[%d]" % i, b["src"]))
        # A figure inside a table cell rides in the cell's string as
        # ![caption](src). The sweep below would catch an http one as "text",
        # but an assets/imported/ path is not a URL and would be caught by
        # nothing at all — the gate would pass a question whose legend points at
        # a local file that was never uploaded.
        if isinstance(b, dict) and b.get("type") == "table":
            for ri, row in enumerate(b.get("rows") or []):
                for ci, cell in enumerate(row):
                    if not isinstance(cell, str):
                        continue
                    for m in CELL_IMG_RE.finditer(cell):
                        found.append(("block[%d].rows[%d][%d]" % (i, ri, ci), m.group(1)))
    seen = {u for _, u in found}
    for u in URL_RE.findall(json.dumps(q, ensure_ascii=False)):
        if u not in seen:
            found.append(("text", u))
            seen.add(u)
    return found


def scan_files():
    out = []
    for f in sorted(glob.glob(os.path.join(COURSES, "*", "*", "questions.admin.json"))):
        course = os.path.basename(os.path.dirname(os.path.dirname(f)))
        for q in json.load(open(f, encoding="utf-8")):
            for where, u in urls_in(q):
                if classify(u) != "ours":
                    out.append((course, q["id"], where, u))
    return out


def scan_db(key):
    rows, offset = [], 0
    while True:
        st, body = req("GET", "/rest/v1/questions?select=id,image,images,explanation_blocks"
                       "&order=id&offset=%d&limit=%d" % (offset, PAGE), key)
        if st != 200:
            sys.exit("Could not read questions: %s %s" % (st, body[:200]))
        page = json.loads(body)
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    bad = []
    for q in rows:
        for where, u in urls_in(q):
            if classify(u) != "ours":
                bad.append(("database", q["id"], where, u))
    return rows, bad


def referenced_objects(rows, file_rows):
    keys = {}
    for q in list(rows) + list(file_rows):
        for _, u in urls_in(q):
            if u.startswith(PUBLIC_BASE):
                keys.setdefault(urllib.parse.unquote(u[len(PUBLIC_BASE):]), set()).add(q["id"])
    return keys


def bucket_contents(key):
    """Every object in the bucket, including the ones at the root.

    Listing per prefix and forgetting the root is an easy way to report a
    present file as missing, so the root is listed explicitly.
    """
    have, prefixes = set(), set()
    st, body = req("POST", "/storage/v1/object/list/" + BUCKET, key,
                   data=json.dumps({"prefix": "", "limit": 1000}).encode(),
                   headers={"Content-Type": "application/json"})
    if st == 200:
        for o in json.loads(body):
            if o.get("id"):
                have.add(o["name"])
            else:
                prefixes.add(o["name"])
    for pre in sorted(prefixes):
        off = 0
        while True:
            st, body = req("POST", "/storage/v1/object/list/" + BUCKET, key,
                           data=json.dumps({"prefix": pre + "/", "limit": 1000,
                                            "offset": off}).encode(),
                           headers={"Content-Type": "application/json"})
            if st != 200:
                break
            got = json.loads(body)
            for o in got:
                if o.get("id"):
                    have.add(pre + "/" + o["name"])
            if len(got) < 1000:
                break
            off += 1000
    return have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--files-only", action="store_true",
                    help="scan the repo only (no key, no network)")
    ap.add_argument("--fix", action="store_true",
                    help="rehost third-party figures via upload_images.py, then re-check")
    args = ap.parse_args()

    print("777Uni hosting check\n====================")

    file_bad = scan_files()
    print("repo course files : %d third-party reference(s)" % len(file_bad))

    if args.files_only:
        for c, qid, where, u in file_bad[:40]:
            print("   [%s] %-14s %-12s %s" % (c, qid, where, u[:80]))
        return 1 if file_bad else 0

    key = get_key()
    rows, db_bad = scan_db(key)
    print("database          : %d question(s), %d third-party reference(s)"
          % (len(rows), len(db_bad)))

    file_rows = []
    for f in glob.glob(os.path.join(COURSES, "*", "*", "questions.admin.json")):
        file_rows.extend(json.load(open(f, encoding="utf-8")))

    keys = referenced_objects(rows, file_rows)
    have = bucket_contents(key)
    missing = {k: v for k, v in keys.items() if k not in have}
    print("storage objects   : %d referenced, %d present, %d MISSING"
          % (len(keys), len(have), len(missing)))

    bad = file_bad + db_bad
    if args.fix and bad:
        print("\n--fix: handing the third-party figures to upload_images.py…")
        print("  (it fetches each one, checks the bytes really are an image,")
        print("   uploads it to our bucket and rewrites the src)")
        os.system('"%s" "%s"' % (sys.executable, os.path.join(HERE, "upload_images.py")))
        print("\nre-checking…")
        rows, db_bad = scan_db(key)
        file_bad = scan_files()
        bad = file_bad + db_bad
        if file_bad:
            print("NOTE: the repo files still hold third-party URLs. upload_images.py"
                  " fixes the\n      database; run pull_course_edits.py <course> --apply"
                  " to bring the files\n      back in line, or the next import undoes it.")

    if not bad and not missing:
        print("\nPASS — every figure is served from our own bucket, and every"
              " object exists.")
        return 0

    if bad:
        print("\nFAIL — %d third-party reference(s):" % len(bad))
        for src, qid, where, u in bad[:40]:
            print("   [%s] %-14s %-12s %s" % (src, qid, where, u[:80]))
        if len(bad) > 40:
            print("   … and %d more" % (len(bad) - 40))
    if missing:
        print("\nFAIL — %d referenced object(s) not in the bucket:" % len(missing))
        for k, v in sorted(missing.items())[:20]:
            print("   %-60s  %s" % (k, " ".join(sorted(v))[:40]))
    print("\nTo fix:  python data/imports/verify_hosting.py --fix")
    print("Then :  python data/imports/pull_course_edits.py <course> --apply")
    return 1


if __name__ == "__main__":
    sys.exit(main())

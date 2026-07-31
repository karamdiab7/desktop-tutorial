#!/usr/bin/env python3
"""
777Uni — host all question images on Supabase Storage and fix the database
so images actually load. RUN THIS LOCALLY (needs internet + your service key).

The problem this solves: imported questions reference images by local paths
like `assets/imported/cardiology/xyz.png`, which don't resolve to anything the
website can load, so images appear broken. This script:

  1. creates a PUBLIC storage bucket "question-images" (if missing),
  2. uploads every image under assets/imported/ to it, under its pinned
     Storage key (see assets/imported/storage-keys.json),
  3. re-hosts the few remote hot-linked images (osmosis/AHA/Facebook) too,
  4. rewrites every question's image src in the database to the permanent
     Supabase Storage URL — so images load on localhost AND in production.

It is idempotent: safe to re-run any time (e.g. after importing new questions,
run it again to host+fix their images). Only Python's standard library is used.

------------------------------------------------------------------------------
USAGE (from the repo folder)
  Windows:  set SUPABASE_SERVICE_KEY=your_service_role_key
            python data/imports/upload_images.py
  Mac/Linux: SUPABASE_SERVICE_KEY=your_key python3 data/imports/upload_images.py

Get the key: Supabase dashboard -> Project Settings -> API -> service_role
secret. Keep it private; it is never stored by this script.
------------------------------------------------------------------------------
"""
import os, sys, glob, json, hashlib, mimetypes, urllib.request, urllib.error

PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
URL = "https://%s.supabase.co" % PROJECT_REF
BUCKET = "question-images"
# Repo-root assets/imported/ is the ONE figure tree. data/imports/assets used to
# hold a byte-identical duplicate of all 228 files; it was removed rather than
# kept in sync, since "two copies, one wins on collision" is a bug waiting to
# happen.
REPO_ASSETS_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "imported"))

# Figures are filed under <course>/<topic>/ to mirror data/courses/. Their
# Supabase Storage object keys, however, were minted from the OLD flat layout
# (`cardiology/x.png`, `infectious_v2/y.png`) and the database already points at
# those URLs. Deriving a key from the new path would upload 230 duplicates and
# leave every question pointing at the originals, so the historical keys are
# pinned in a manifest beside the files. New figures — anything not listed —
# take a key matching their path.
KEYMAP_FILE = os.path.join(REPO_ASSETS_DIR, "storage-keys.json")


def load_keymap():
    try:
        with open(KEYMAP_FILE, encoding="utf-8") as f:
            return json.load(f).get("keys", {})
    except Exception:
        return {}
LOCAL_PREFIX = "assets/imported/"           # how the DB references local images
PUBLIC_BASE = "%s/storage/v1/object/public/%s/" % (URL, BUCKET)

KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
if not KEY:
    # same git-ignored file "Upload questions.bat" saves the key to
    keyfile = os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyfile.txt")
    if os.path.isfile(keyfile):
        with open(keyfile) as f:
            KEY = f.read().strip()
if not KEY:
    try: KEY = input("Paste your Supabase service_role key: ").strip()
    except EOFError: pass
if not KEY:
    sys.exit("No key. Set SUPABASE_SERVICE_KEY, put it in data/imports/keyfile.txt, "
             "or paste it when asked.")

EXT_CT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
          ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}


def req(method, path, data=None, headers=None, host=URL):
    r = urllib.request.Request(host + path, data=data, method=method)
    r.add_header("apikey", KEY)
    r.add_header("Authorization", "Bearer " + KEY)
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r) as resp:
            raw = resp.read()
            return resp.status, raw
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def ensure_bucket():
    status, body = req("POST", "/storage/v1/bucket",
                       data=json.dumps({"id": BUCKET, "name": BUCKET, "public": True}).encode(),
                       headers={"Content-Type": "application/json"})
    if status in (200, 201):
        print("  created public bucket '%s'" % BUCKET); return
    # already exists -> make sure it's public
    req("PUT", "/storage/v1/bucket/" + BUCKET,
        data=json.dumps({"public": True}).encode(),
        headers={"Content-Type": "application/json"})
    print("  bucket '%s' ready" % BUCKET)


def upload(key, raw, ext):
    ct = EXT_CT.get(ext.lower(), "application/octet-stream")
    status, body = req("POST", "/storage/v1/object/%s/%s" % (BUCKET, key), data=raw,
                       headers={"Content-Type": ct, "x-upsert": "true"})
    if status not in (200, 201):
        print("    ! upload failed for %s: %s %s" % (key, status, body[:120]))
        return False
    return True


BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def unwrap(src):
    """Osmosis serves figures through a Next.js image proxy
    (/_next/image?url=<encoded CDN url>&w=..&q=..) that 403s bots. The wrapped
    CloudFront URL itself is fetchable, so unwrap to it."""
    if "/_next/image" in src and "url=" in src:
        inner = urllib.parse.parse_qs(urllib.parse.urlparse(src).query).get("url", [None])[0]
        if inner:
            return inner
    return src


def sniff_ext(raw, url):
    """Trust the bytes over the URL's extension (osmosis names webp files _.png)."""
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return ".webp"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if raw[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    ext = os.path.splitext(url.split("?")[0])[1].lower()
    return ext if ext in EXT_CT else ".png"


def fetch(url):
    r = urllib.request.Request(url, headers={
        "User-Agent": BROWSER_UA,
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "Referer": "https://www.osmosis.org/",
    })
    with urllib.request.urlopen(r, timeout=30) as resp:
        return resp.read()


def main():
    print("777Uni image hosting\n====================")
    print("1) ensuring storage bucket…")
    ensure_bucket()

    # --- upload every local asset, keyed by its path relative to assets/ ---
    print("2) uploading local images…")
    keymap = load_keymap()
    disk = {}          # relpath -> full path
    by_base = {}       # basename -> relpath (fallback resolver)
    if os.path.isdir(REPO_ASSETS_DIR):
        for p in glob.glob(os.path.join(REPO_ASSETS_DIR, "**", "*"), recursive=True):
            if not os.path.isfile(p) or p.endswith("storage-keys.json"):
                continue
            rel = os.path.relpath(p, REPO_ASSETS_DIR).replace(os.sep, "/")
            disk[rel] = p; by_base[os.path.basename(p)] = rel

    def storage_key(rel):
        """The object key this file lives under. Pinned for anything already
        uploaded, so a re-run overwrites rather than duplicating."""
        return keymap.get(rel, rel)

    up, pinned = 0, 0
    for rel, p in disk.items():
        key = storage_key(rel)
        if key != rel:
            pinned += 1
        with open(p, "rb") as f:
            if upload(key, f.read(), os.path.splitext(p)[1]):
                up += 1
    print("   uploaded/refreshed %d local images (%d under pinned legacy keys)"
          % (up, pinned))

    # --- read the whole question bank (service key can read locked columns) ---
    print("3) reading questions…")
    status, body = req("GET", "/rest/v1/questions?select=id,image,explanation_blocks")
    if status != 200:
        sys.exit("Could not read questions: %s %s" % (status, body[:200]))
    questions = json.loads(body)
    print("   %d questions" % len(questions))

    # --- rewrite srcs -> permanent Storage URLs ---
    print("4) rehosting remote images + rewriting srcs…")
    remote_cache, unresolved = {}, []

    def new_url_for(src, qid=None):
        if not src:
            return None
        if src.startswith(PUBLIC_BASE):
            return None  # already hosted
        if src.startswith(LOCAL_PREFIX):
            # The URL must name the object KEY, which for anything uploaded
            # before the course/topic reshuffle is the old flat path — not the
            # file's current location. Always resolve through storage_key().
            tail = src[len(LOCAL_PREFIX):]
            if tail in disk:
                return PUBLIC_BASE + storage_key(tail)
            base = os.path.basename(tail)
            if base in by_base:
                return PUBLIC_BASE + storage_key(by_base[base])
            unresolved.append((qid, src, "no local file")); return None
        if src.startswith("http"):
            if src in remote_cache:
                return remote_cache[src]
            target = unwrap(src)
            try:
                raw = fetch(target)
            except Exception as e:
                # a dead/expired or hotlink-protected remote (e.g. an fbcdn URL
                # past its oe= token, or ahajournals) can't be rehosted from
                # source — flag it for a manual replacement figure
                unresolved.append((qid, src, str(e))); return None
            ext = sniff_ext(raw, target)
            key = "remote/" + hashlib.sha1(raw).hexdigest()[:16] + ext
            upload(key, raw, ext)
            u = PUBLIC_BASE + key; remote_cache[src] = u; return u
        return None

    changed = 0
    for q in questions:
        touched = False
        blocks = q.get("explanation_blocks") or []
        for b in blocks:
            if b.get("type") == "image":
                nu = new_url_for(b.get("src"), q["id"])
                if nu:
                    b["src"] = nu; touched = True
        patch = {}
        if touched:
            patch["explanation_blocks"] = blocks
        nu_img = new_url_for(q.get("image"), q["id"])
        if nu_img:
            patch["image"] = nu_img
        if patch:
            st, bd = req("PATCH", "/rest/v1/questions?id=eq." + urllib.parse.quote(q["id"]),
                         data=json.dumps(patch).encode(), headers={"Content-Type": "application/json"})
            if st in (200, 204):
                changed += 1
            else:
                print("    ! patch failed for %s: %s %s" % (q["id"], st, bd[:120]))

    print("   rewrote image URLs on %d questions" % changed)
    if unresolved:
        print("\n%d image(s) could not be resolved (left as-is) — these need a"
              " manual fix (replace the figure) since the source is unreachable:" % len(unresolved))
        for qid, src, why in unresolved[:30]:
            print("   - [%s] %s  (%s)" % (qid or "?", src[:110], why))
    print("\nDone. Refresh the site — images should now load everywhere.")


import urllib.parse  # noqa: E402
if __name__ == "__main__":
    main()

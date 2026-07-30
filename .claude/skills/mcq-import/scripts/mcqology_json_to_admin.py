#!/usr/bin/env python3
"""
Convert MCQology's own session JSON (the /api/questions?...session_id=... feed)
straight into the 777Uni admin question schema.

This is the fast path: because the site already returns the stem, choices,
correct answer (options[].is_correct), and explanation — with tables as real
<table> HTML and figures as <img> — nothing needs OCR or image-reading. We just
parse the HTML into ordered explanation blocks.

Usage:
  python mcqology_json_to_admin.py --subject "Internal Medicine" --topic "X" \
      --out out.admin.json  page1.json [page2.json ...]

Pass every page of a session (page=1, page=2, …) and they're concatenated in
order. The correct answer is taken verbatim from is_correct — never guessed.
"""
import argparse, json, re, sys, os, base64, hashlib
import urllib.request, urllib.error
import html as _html
from html.parser import HTMLParser

LETTERS = "ABCDEFGH"
STORAGE = "https://www.mcqology.com"


MARKED_RE = re.compile(r'\*\*([^*]+)\*\*')


def unmark(s):
    """Drop emphasis markers. Used wherever the text is matched or compared —
    markers are presentation, never content."""
    return MARKED_RE.sub(r'\1', s or '').replace('**', '')


def _tighten(mo):
    """Push padding whitespace outside the emphasis: '** term **' -> ' **term** '."""
    inner = mo.group(1)
    if not inner.strip():
        return inner
    return (inner[:len(inner) - len(inner.lstrip())] + '**' + inner.strip()
            + '**' + inner[len(inner.rstrip()):])


def tidy_markers(s):
    """Normalise the markers a tag walk produces: merge '**a** **b**' into one
    phrase, drop empty pairs, keep whitespace out of the emphasis, and strip the
    lot if anything came out unpaired — a visible '**' on a student's screen is
    worse than lost emphasis."""
    s = re.sub(r'\*\*(\s*)\*\*', r'\1', s or '')
    if s.count('**') % 2:
        return s.replace('**', '')
    return MARKED_RE.sub(_tighten, s)


def html_to_text(h):
    if not h:
        return ""
    h = re.sub(r'(?i)<br\s*/?>', ' ', h)
    h = re.sub(r'(?i)</(p|div|h[1-6]|li|tr)>', '\n', h)
    h = re.sub(r'<[^>]+>', '', h)
    h = _html.unescape(h).replace('\xa0', ' ')
    h = re.sub(r'[ \t]+', ' ', h)
    return re.sub(r'\n\s*\n+', '\n\n', h).strip()


def norm_src(src):
    src = (src or '').strip()
    src = re.sub(r'^(\.\./)+', '/', src)          # ../../../storage/x -> /storage/x
    if src.startswith('/'):
        return STORAGE + src
    return src


BLOCK_TAGS = {'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'div'}
# MCQology bolds the key term of an explanation, and that emphasis is teaching
# content — it is what the student's eye is meant to land on. It used to be
# thrown away here: <strong>/<b> matched none of the cases below, so the tag
# was dropped and only its text survived. We now carry it through as
# Markdown-style **markers** inside the stored string; shell.js
# (RecallText.runs) turns them back into weighted text at render time. Headings
# count too — MCQology marks section labels with <h*>/<strong> alike.
BOLD_TAGS = {'strong', 'b', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}


class ExplParser(HTMLParser):
    """Walk explanation HTML into ordered blocks: text / table / image."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.cur = []
        self.in_table = False
        self.table_rows = None
        self.row = None
        self.cell = None
        self.cell_attrs = {}
        self.bold_depth = 0

    def _flush(self):
        t = re.sub(r'\s+', ' ', ''.join(self.cur)).strip()
        t = tidy_markers(t)
        if t:
            self.blocks.append({"type": "text", "value": t})
        self.cur = []

    def _open_bold(self):
        # only opens once for nested <strong><b>…</b></strong>
        if self.bold_depth == 0:
            self.cur.append('**')
        self.bold_depth += 1

    def _close_bold(self):
        if self.bold_depth <= 0:
            return
        self.bold_depth -= 1
        if self.bold_depth:
            return
        # Move trailing whitespace outside the emphasis, or "<b>term </b>here"
        # stores as "**term **here" — the marker lands past the space and the
        # bold run ends up carrying it.
        tail = ''
        while self.cur:
            last = self.cur[-1]
            if last == '':
                self.cur.pop(); continue
            kept = last.rstrip()
            if kept == last:
                break
            tail = last[len(kept):] + tail
            if kept:
                self.cur[-1] = kept
                break
            self.cur.pop()
        if self.cur and self.cur[-1] == '**':
            self.cur.pop()                 # empty <b></b> — never opened anything
        else:
            self.cur.append('**')
        if tail:
            self.cur.append(tail)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in BOLD_TAGS and not self.in_table:
            self._open_bold()
            if tag not in BLOCK_TAGS:
                return
        if tag == 'img':
            self._flush()
            self.blocks.append({"type": "image", "src": norm_src(a.get('src', '')),
                                "caption": a.get('alt', '') or ''})
            return
        if tag == 'table':
            self._flush()
            self.in_table = True
            self.table_rows = []
            return
        if self.in_table:
            if tag == 'tr':
                self.row = []
            elif tag in ('td', 'th'):
                self.cell = []
                self.cell_attrs = a
            return
        if tag == 'br':
            self.cur.append(' ')

    def handle_endtag(self, tag):
        if self.in_table:
            if tag in ('td', 'th') and self.row is not None:
                txt = re.sub(r'\s+', ' ', ''.join(self.cell or [])).strip()
                cs = int(self.cell_attrs.get('colspan', '1') or 1)
                self.row.append({"text": txt, "colspan": cs})
                self.cell = None
            elif tag == 'tr' and self.row is not None:
                self.table_rows.append(self.row)
                self.row = None
            elif tag == 'table':
                self.in_table = False
                self.blocks.append(finalize_table(self.table_rows))
                self.table_rows = None
            return
        if tag in BOLD_TAGS:
            self._close_bold()          # close before the flush below
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data):
        if self.in_table:
            if self.cell is not None:
                self.cell.append(data)
        else:
            self.cur.append(data)

    def result(self):
        if self.in_table and self.table_rows:
            self.blocks.append(finalize_table(self.table_rows))
        while self.bold_depth > 0:      # unclosed <strong> in the source
            self._close_bold()
        self._flush()
        return self.blocks


def finalize_table(rows):
    rows = [r for r in rows if any(c["text"] for c in r)]
    title, i = "", 0
    if rows and len(rows[0]) == 1 and rows[0][0]["colspan"] > 1:
        title = rows[0][0]["text"]; i = 1
    data = rows[i:]
    flat = lambda r: [c["text"] for c in r]
    headers, body = [], [flat(r) for r in data]
    # first data row is a header if every cell is short (<= 4 words) and there
    # are longer rows beneath it
    if len(data) >= 2:
        first = flat(data[0])
        if len(first) >= 2 and all(0 < len(x.split()) <= 4 for x in first):
            headers, body = first, [flat(r) for r in data[1:]]
    w = max([len(r) for r in body] + [len(headers)]) if (body or headers) else 0
    if headers and len(headers) < w:
        headers += [""] * (w - len(headers))
    body = [r + [""] * (w - len(r)) for r in body]
    return {"type": "table", "title": title, "headers": headers, "rows": body}


DATAURI_RE = re.compile(r'^data:(image/[a-z0-9.+-]+);base64,(.*)$', re.I)
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg",
       "image/gif": ".gif", "image/webp": ".webp", "image/svg+xml": ".svg"}

# ---------------------------------------------------------------------------
# Image hosting. By default the converter uploads each embedded figure straight
# to the Supabase "question-images" Storage bucket and writes the permanent
# public URL into the admin file, so a converted file's photos work as soon as
# it's imported through the website — no separate upload_images.py run. Pass
# --local to keep the old behaviour (decode to assets/imported/ + relative path)
# for fully offline runs.
# ---------------------------------------------------------------------------
PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
SUPA_URL = "https://%s.supabase.co" % PROJECT_REF
BUCKET = "question-images"
PUBLIC_BASE = "%s/storage/v1/object/public/%s/" % (SUPA_URL, BUCKET)
EXT_CT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
          ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}


def _supa_req(method, path, key, data=None, headers=None):
    r = urllib.request.Request(SUPA_URL + path, data=data, method=method)
    r.add_header("apikey", key)
    r.add_header("Authorization", "Bearer " + key)
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', (s or '').lower()).strip('-') or 'misc'


def make_storage_host(key, topic):
    """Return host(raw, ext) -> permanent Storage URL. Content-addressed
    (<topic-slug>/<sha1_16><ext>); skips the upload if the object already
    exists. Ensures the bucket exists (public) up front."""
    # ensure the bucket exists and is public (idempotent)
    st, _ = _supa_req("POST", "/storage/v1/bucket", key,
                      data=json.dumps({"id": BUCKET, "name": BUCKET, "public": True}).encode(),
                      headers={"Content-Type": "application/json"})
    if st not in (200, 201):
        _supa_req("PUT", "/storage/v1/bucket/" + BUCKET, key,
                  data=json.dumps({"public": True}).encode(),
                  headers={"Content-Type": "application/json"})
    slug = _slug(topic)
    seen = set()

    def host(raw, ext):
        objkey = "%s/%s%s" % (slug, hashlib.sha1(raw).hexdigest()[:16], ext)
        url = PUBLIC_BASE + objkey
        if objkey in seen:
            return url
        seen.add(objkey)
        # skip if already hosted (HEAD the public object)
        hst, _ = _supa_req("HEAD", "/storage/v1/object/public/%s/%s" % (BUCKET, objkey), key)
        if hst != 200:
            ct = EXT_CT.get(ext.lower(), "application/octet-stream")
            ust, body = _supa_req("POST", "/storage/v1/object/%s/%s" % (BUCKET, objkey), key,
                                  data=raw, headers={"Content-Type": ct, "x-upsert": "true"})
            if ust not in (200, 201):
                raise RuntimeError("Storage upload failed for %s: %s %s" % (objkey, ust, body[:120]))
        return url
    return host


def make_local_host(assets_dir, asset_prefix):
    """Old behaviour: write the decoded bytes to a local file and return the
    relative path stored in the admin file."""
    def host(raw, ext):
        name = hashlib.sha1(raw).hexdigest()[:16] + ext
        if assets_dir:
            os.makedirs(assets_dir, exist_ok=True)
            with open(os.path.join(assets_dir, name), "wb") as f:
                f.write(raw)
        return (asset_prefix.rstrip("/") + "/" + name) if asset_prefix else name
    return host


def save_embedded_images(exp, images, missing, host):
    """Resolve each image block: if the browser embedded its bytes (base64),
    hand them to `host` (Storage upload or local write) and store the returned
    src; else flag it as not embedded."""
    if not images:
        for b in exp:
            if b["type"] == "image":
                missing.append(b["src"])
        return
    for b in exp:
        if b["type"] != "image":
            continue
        uri = images.get(b["src"])
        m = DATAURI_RE.match(uri or "")
        if not m:
            missing.append(b["src"]); continue
        raw = base64.b64decode(m.group(2))
        ext = EXT.get(m.group(1).lower(), ".png")
        b["src"] = host(raw, ext)


CORRECT_HDR_RE = re.compile(r'correct\s+answer', re.I)
LETTER_TEXT_RE = re.compile(r'([A-Fa-f])\)\s*([^\n]*)')


def match_score(a, b):
    aw, bw = set(re.findall(r'[a-z0-9]+', a.lower())), set(re.findall(r'[a-z0-9]+', b.lower()))
    if not aw or not bw:
        return 0.0
    return len(aw & bw) / len(aw | bw)


def fallback_correct_from_explanation(explanation_html, ordered):
    """When no option carries is_correct (site hadn't tracked/reset it), fall
    back to the explanation's own explicit 'Correct Answer: X) ...' statement
    -- the site's stated answer, not a guess -- and cross-check the quoted
    text actually matches that option before trusting it."""
    if not explanation_html or not ordered:
        return ""
    m = CORRECT_HDR_RE.search(explanation_html)
    if not m:
        return ""
    window = html_to_text(explanation_html[m.end():m.end() + 400])
    lm = LETTER_TEXT_RE.search(window)
    if not lm:
        return ""
    letter = lm.group(1).upper()
    quoted = lm.group(2).strip()
    opt = next((o for o in ordered if o["letter"] == letter), None)
    if not opt:
        return ""
    if quoted and match_score(quoted, opt["text"]) < 0.3:
        return ""  # stated letter's text doesn't match that option -- don't trust it
    return letter


def convert(q, subject, topic, images, missing, host):
    opts = q.get("options", [])
    ordered = [{"letter": LETTERS[i], "text": html_to_text(o.get("text", ""))}
               for i, o in enumerate(opts)]
    correct = ""
    for i, o in enumerate(opts):
        if o.get("is_correct"):
            correct = LETTERS[i]; break
    if not correct:
        correct = fallback_correct_from_explanation(q.get("explanation", ""), ordered)
    blocks = ExplParser()
    try:
        blocks.feed(q.get("explanation", "") or "")
    except Exception:
        pass
    exp = blocks.result() or [{"type": "text", "value": ""}]
    save_embedded_images(exp, images, missing, host)
    return {
        "id": "mcq-" + str(q.get("id")),
        "subject": subject, "topic": topic, "status": "Draft",
        "stem": html_to_text(q.get("content", "")) or html_to_text(q.get("question", "")),
        "choices": ordered, "correct": correct, "image": "",
        "explanationBlocks": exp, "wrongWhy": {},
        "_src_id": q.get("id"), "_year": q.get("year"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+", help="session JSON page files (page1, page2, …)")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--topic", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--assets", default="", help="[--local] dir to write decoded figure files")
    ap.add_argument("--asset-prefix", default="", help="[--local] path prefix stored in image blocks")
    ap.add_argument("--local", action="store_true",
                    help="offline mode: write figures to --assets and store relative paths "
                         "instead of uploading to Supabase Storage (the default)")
    args = ap.parse_args()

    # Choose where embedded figures go. Default: upload to Supabase Storage and
    # store the permanent public URL (one-step convert->import). --local keeps
    # the old assets/imported/ behaviour for fully offline runs.
    if args.local:
        host = make_local_host(args.assets, args.asset_prefix)
        where = "local files (%s)" % (args.assets or "not written")
    else:
        key = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
        if not key:
            sys.exit("SUPABASE_SERVICE_KEY not set. Export your service_role key to host "
                     "figures on Storage, or pass --local for an offline run.")
        host = make_storage_host(key, args.topic)
        where = "Supabase Storage bucket '%s'" % BUCKET

    data, images, total = [], {}, None
    for p in args.pages:
        j = json.load(open(p, encoding="utf-8"))
        data.extend(j.get("data", []))
        images.update(j.get("images", {}) or {})
        total = (j.get("meta") or {}).get("total", total)

    missing = []
    out = [convert(q, args.subject, args.topic, images, missing, host)
           for q in data]
    # de-dupe by source id, preserve first-seen order, but when the same
    # question appears in multiple files (e.g. exported before vs after the
    # student answered it), prefer whichever copy actually has a correct
    # answer over a blank one -- never silently keep an unanswered duplicate
    # when an answered one exists.
    by_id, order = {}, []
    for r in out:
        sid = r["_src_id"]
        if sid not in by_id:
            by_id[sid] = r; order.append(sid)
        elif not by_id[sid]["correct"] and r["correct"]:
            by_id[sid] = r
    uniq = [by_id[sid] for sid in order]

    json.dump(uniq, open(args.out, "w"), ensure_ascii=False, indent=2)
    n_tab = sum(1 for r in uniq for b in r["explanationBlocks"] if b["type"] == "table")
    n_img = sum(1 for r in uniq for b in r["explanationBlocks"] if b["type"] == "image")
    no_correct = [r["_src_id"] for r in uniq if not r["correct"]]
    print(f"questions: {len(uniq)}" + (f" / {total} in session" if total else ""))
    print(f"figures hosted on: {where}")
    print(f"table blocks: {n_tab} | image blocks: {n_img} "
          f"(figures embedded & hosted: {n_img - len(missing)}, not embedded: {len(missing)})")
    print(f"missing correct answer: {no_correct if no_correct else 'none'}")
    if missing:
        print("figures NOT embedded (need the browser export to include them):")
        for u in missing[:10]:
            print("  -", u)


if __name__ == "__main__":
    main()

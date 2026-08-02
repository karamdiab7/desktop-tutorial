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


# Two markers, one vocabulary, used in prose and inside table cells alike:
#   **bold**        the key term
#   ==highlight==   a shaded run or a shaded table cell
BOLD, HL = '**', '=='
# Italic {i}…{/i} and colour {c:name}…{/c} come from the console's formatting
# toolbar rather than from MCQology, so nothing here ever writes them — but
# unmark() has to know them, because it is what decides whether a re-converted
# question still matches the one already stored. An admin who italicises a term
# has not changed the words, and a comparison that disagrees would report a
# false change and overwrite console work.
MARKS = (BOLD, HL, '{i}', '{/i}', '{/c}')
MARKED_RE = re.compile(r'(\*\*|==)(.+?)\1', re.S)
COLOUR_OPEN_RE = re.compile(r'\{c:[a-z]+\}')

# A figure that lives INSIDE a table cell, carried in the cell's own string.
#
# Cells are plain strings everywhere in this pipeline — the canonical ordering,
# restore_bold, repair_tables and both renderers all assume it — so a figure
# travels the same way emphasis does, as a marker, rather than by turning the
# cell into an object and breaking all of them.
#
# It matters because these figures ARE the row. In a pedigree legend the symbol
# is the whole left column; hoisting it out leaves 22 blank cells and 22 loose
# images that no longer say which is which.
IMG_RE = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')


def img_marker(src, caption=""):
    """`![caption](src)` — markdown's image syntax, chosen because it is already
    unambiguous and nothing in medical prose looks like it. Brackets and
    parentheses are stripped from the caption so the marker cannot be broken by
    its own contents."""
    cap = re.sub(r'[\[\]()\r\n]+', ' ', caption or '').strip()
    return "![%s](%s)" % (cap, (src or '').strip())


def map_figure_srcs(exp, fn):
    """Apply `fn` to the src of every figure in an explanation, storing whatever
    it returns (None = leave this one alone).

    Two shapes of figure, one walk. A figure is usually its own block, but a
    figure inside a table cell rides in the cell's string as ![caption](src).
    Every pass that hosts, re-hosts or audits a figure has to see both — a pass
    that only knows about blocks leaves in-cell figures pointing at whatever URL
    MCQology served them from, and reports success while doing it.
    """
    def in_cell(m):
        new = fn(m.group(2))
        return img_marker(new, m.group(1)) if new else m.group(0)

    for b in exp:
        if not isinstance(b, dict):
            continue
        if b.get("type") == "image":
            new = fn(b.get("src", ""))
            if new:
                b["src"] = new
        elif b.get("type") == "table":
            for r in b.get("rows") or []:
                for i, c in enumerate(r):
                    if isinstance(c, str) and IMG_RE.search(c):
                        r[i] = IMG_RE.sub(in_cell, c)


def unmark(s):
    """Drop emphasis markers. Used wherever the text is matched or compared —
    markers are presentation, never content."""
    s = MARKED_RE.sub(r'\2', s or '')
    s = COLOUR_OPEN_RE.sub('', s)
    for m in MARKS:
        s = s.replace(m, '')
    return s


def _tighten(mo):
    """Push padding whitespace outside the emphasis: '** term **' -> ' **term** '."""
    mark, inner = mo.group(1), mo.group(2)
    if not inner.strip():
        return inner
    return (inner[:len(inner) - len(inner.lstrip())] + mark + inner.strip()
            + mark + inner[len(inner.rstrip()):])


def tidy_markers(s):
    """Normalise the markers a tag walk produces: merge '**a** **b**' into one
    phrase, drop empty pairs, keep whitespace out of the emphasis, and strip any
    marker that came out unpaired — a visible '**' or '==' on a student's screen
    is worse than lost emphasis."""
    s = s or ''
    for m in MARKS:
        s = re.sub(re.escape(m) + r'(\s*)' + re.escape(m), r'\1', s)
        if s.count(m) % 2:
            s = s.replace(m, '')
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

# A highlight is a background the author chose. White / transparent / "none"
# is just the default paper, and MCQology's tables set it on plain cells too —
# treating that as emphasis would highlight the entire table.
BG_RE = re.compile(r'background(?:-color)?\s*:\s*([^;]+)', re.I)
BLANK_BG = {'', 'none', 'transparent', 'inherit', 'initial', 'unset',
            '#fff', '#ffffff', 'white', 'rgb(255,255,255)', 'rgba(0,0,0,0)'}


def has_highlight(attrs):
    vals = []
    if attrs.get('bgcolor'):
        vals.append(attrs['bgcolor'])
    m = BG_RE.search(attrs.get('style') or '')
    if m:
        vals.append(m.group(1))
    for v in vals:
        v = re.sub(r'\s+', '', (v or '').strip().lower())
        if v and v not in BLANK_BG:
            return True
    return False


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
        self.depth = {BOLD: 0, HL: 0}
        self.mark_stack = []
        self.carry = {}                 # column -> [rows_left, cell] for rowspan

    def _mark_for(self, tag, attrs):
        """Which marker, if any, this tag opens."""
        if tag in BOLD_TAGS:
            return BOLD
        if tag == 'mark':
            return HL
        if tag in ('span', 'font', 'div', 'p') and has_highlight(attrs):
            return HL
        return None                     # td/th highlight is opened once the
                                        # cell buffer exists (see handle_starttag)

    def _flush(self):
        t = re.sub(r'\s+', ' ', ''.join(self.cur)).strip()
        t = tidy_markers(t)
        if t:
            self.blocks.append({"type": "text", "value": t})
        self.cur = []

    def _buf(self):
        """The text buffer emphasis should land in — a table cell while one is
        open, otherwise the running paragraph. Bold inside a table cell used to
        be dropped on the floor because it had nowhere to go."""
        if self.in_table:
            return self.cell            # None between cells -> emphasis ignored
        return self.cur

    def _open(self, mark):
        buf = self._buf()
        if buf is None:
            return
        # only opens once for nested <strong><b>…</b></strong>
        if self.depth[mark] == 0:
            buf.append(mark)
        self.depth[mark] += 1

    def _close(self, mark):
        buf = self._buf()
        if buf is None or self.depth[mark] <= 0:
            return
        self.depth[mark] -= 1
        if self.depth[mark]:
            return
        # Move trailing whitespace outside the emphasis, or "<b>term </b>here"
        # stores as "**term **here" — the marker lands past the space and the
        # emphasised run ends up carrying it.
        tail = ''
        while buf:
            last = buf[-1]
            if last == '':
                buf.pop(); continue
            kept = last.rstrip()
            if kept == last:
                break
            tail = last[len(kept):] + tail
            if kept:
                buf[-1] = kept
                break
            buf.pop()
        if buf and buf[-1] == mark:
            buf.pop()                   # empty <b></b> — never opened anything
        else:
            buf.append(mark)
        if tail:
            buf.append(tail)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        mark = self._mark_for(tag, a)
        if mark:
            self._open(mark)
            self.mark_stack.append((tag, mark))
            if tag not in BLOCK_TAGS:
                return
        if tag == 'img':
            src, cap = norm_src(a.get('src', '')), a.get('alt', '') or ''
            if self.in_table and self.cell is not None:
                # Keep it in the row it illustrates. This check has to come
                # before the hoist below: without it every figure inside a <td>
                # was flushed out as a top-level block, which emptied the cell
                # and left the images in a heap beside the table with nothing
                # tying them back to their rows.
                self.cell.append(img_marker(src, cap))
                return
            self._flush()
            self.blocks.append({"type": "image", "src": src, "caption": cap})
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
                if has_highlight(a):    # a shaded cell — now that the buffer
                    self._open(HL)      # exists the marker has somewhere to go
                    self.mark_stack.append((tag, HL))
            return
        if tag == 'br':
            self.cur.append(' ')

    def _pop_mark(self, tag):
        """Close the marker this tag opened, if it opened one. Matching by tag
        rather than by position keeps a sloppily-nested source from stranding a
        marker open for the rest of the table."""
        for i in range(len(self.mark_stack) - 1, -1, -1):
            if self.mark_stack[i][0] == tag:
                _, mark = self.mark_stack.pop(i)
                self._close(mark)
                return

    def _int_attr(self, name):
        try:
            return max(1, int(self.cell_attrs.get(name, '1') or 1))
        except (TypeError, ValueError):
            return 1

    def _emit_row(self):
        """Lay this <tr>'s cells out at their real column positions, repeating
        any cell still spanning down from an earlier row.

        Without this, `rowspan` was ignored: every row underneath a spanning
        cell shifted one column left, so in the HIV table "EBV" landed under
        "CD4+ Cell Count" instead of "Pathogen". That is not a cosmetic bug —
        it teaches a student a fact the source never stated."""
        row, out, ci, i = self.row or [], [], 0, 0
        pending = lambda c: [k for k, v in self.carry.items() if v[0] > 0 and k >= c]
        while i < len(row) or pending(ci):
            held = self.carry.get(ci)
            if held and held[0] > 0:
                held[0] -= 1
                out.append(dict(held[1], carried=True))
                ci += held[1].get("colspan", 1)
                continue
            if i >= len(row):
                ci = min(pending(ci))       # gap before the next held column
                continue
            c = row[i]; i += 1
            out.append(c)
            if c.get("rowspan", 1) > 1:
                self.carry[ci] = [c["rowspan"] - 1, c]
            ci += c.get("colspan", 1)
        return out

    def handle_endtag(self, tag):
        if self.in_table:
            if tag in ('td', 'th') and self.row is not None:
                self._pop_mark(tag)                 # close a shaded-cell marker
                txt = re.sub(r'\s+', ' ', ''.join(self.cell or [])).strip()
                self.row.append({"text": tidy_markers(txt),
                                 "colspan": self._int_attr('colspan'),
                                 "rowspan": self._int_attr('rowspan')})
                self.cell = None
            elif tag == 'tr' and self.row is not None:
                self.table_rows.append(self._emit_row())
                self.row = None
            elif tag == 'table':
                self.in_table = False
                self.blocks.append(finalize_table(self.table_rows))
                self.table_rows = None
                self.carry = {}
            else:
                self._pop_mark(tag)
            return
        self._pop_mark(tag)             # close before the flush below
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
        while self.mark_stack:          # unclosed <strong>/<mark> in the source
            self._pop_mark(self.mark_stack[-1][0])
        self._flush()
        return self.blocks


def finalize_table(rows):
    rows = [r for r in rows if any(c["text"] for c in r)]
    title, i = "", 0
    if rows and len(rows[0]) == 1 and rows[0][0]["colspan"] > 1:
        # a full-width first row is the table's caption, not data — it is also
        # usually the one thing MCQology bolds, so keep it as a plain title
        title = unmark(rows[0][0]["text"]); i = 1
    data = rows[i:]
    flat = lambda r: [c["text"] for c in r]
    headers, body = [], [flat(r) for r in data]
    # first data row is a header if every cell is short (<= 4 words) and there
    # are longer rows beneath it
    if len(data) >= 2:
        first = flat(data[0])
        # A cell holding only a figure is not a short header cell — measuring the
        # marker as a word would call a row of symbols a header and eat it.
        if (len(first) >= 2 and not any(IMG_RE.search(x or '') for x in first)
                and all(0 < len(unmark(x).split()) <= 4 for x in first)):
            # the header row already renders bold — markers there would only
            # double up, so it is stored plain
            headers, body = [unmark(x) for x in first], [flat(r) for r in data[1:]]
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


def img_key(src):
    """Loose key for matching a figure to its captured bytes. The userscript
    keys `images` by the URL it saw in the page; norm_src() rebuilds that URL
    from a hard-coded www origin. Those agree on www.mcqology.com and disagreed
    on the bare mcqology.com domain — which silently reported every figure as
    "not embedded". Compare on scheme-less, www-less, query-less path."""
    s = re.sub(r'^https?://', '', (src or '').strip(), flags=re.I)
    s = re.sub(r'^www\.', '', s, flags=re.I)
    return s.split('?')[0].rstrip('/').lower()


def save_embedded_images(exp, images, missing, host):
    """Resolve every figure — its own block, or one inside a table cell: if the
    browser embedded its bytes (base64), hand them to `host` (Storage upload or
    local write) and store the returned src; else flag it as not embedded."""
    if not images:
        def unembedded(src):
            missing.append(src)
            return None
        map_figure_srcs(exp, unembedded)
        return
    loose = {}
    for k, v in images.items():
        loose.setdefault(img_key(k), v)

    def hosted(src):
        uri = images.get(src) or loose.get(img_key(src))
        m = DATAURI_RE.match(uri or "")
        if not m:
            missing.append(src)
            return None
        raw = base64.b64decode(m.group(2))
        return host(raw, EXT.get(m.group(1).lower(), ".png"))

    map_figure_srcs(exp, hosted)


IMG_TAG_RE = re.compile(r'<img[^>]*>', re.I)
IMG_SRC_RE = re.compile(r'src\s*=\s*["\']([^"\']+)["\']', re.I)
IMG_ALT_RE = re.compile(r'alt\s*=\s*["\']([^"\']*)["\']', re.I)


def stem_image_blocks(html):
    """The question's OWN figures — the ones a student must see before answering.

    MCQology puts them inside the stem HTML as ordinary <img> tags, and the stem
    is built with html_to_text(), which strips every tag. So these were being
    thrown away wholesale: 172 questions imported reading "What do you see in
    this image?" with no image, the picture surfacing only in the explanation,
    after the answer. Explanation figures survived because they go through
    ExplParser instead.

    Returned in the same shape as explanation image blocks so that
    save_embedded_images() can host them by exactly the same path.
    """
    out = []
    for tag in IMG_TAG_RE.findall(html or ""):
        m = IMG_SRC_RE.search(tag)
        if not m:
            continue
        alt = IMG_ALT_RE.search(tag)
        out.append({"type": "image", "src": norm_src(m.group(1)),
                    "caption": (alt.group(1).strip() if alt else "")})
    return out


CORRECT_HDR_RE = re.compile(r'correct\s+answer', re.I)
# Some sessions print "A) text", others "B. text", so both separators are
# accepted -- but the letter MUST start a token and be followed by whitespace.
# The obvious widening, ([A-Fa-f])[).]\s*(...), reads the E of "e.g." as the
# answer, which is how a wrong answer reaches a paid question bank. Rejects
# "e.g.", "Fig. 2", "approx. 5cm", "vitamin B.12"; accepts "A)", "B.", "<p>E.".
LETTER_TEXT_RE = re.compile(r'(?:^|[\s>])([A-Fa-f])[).]\s+(\S[^\n]*)')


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
    # Search the TEXT, not the markup. Sessions that write the heading as
    # "Correct&nbsp;Answer" defeat \s+ on raw HTML -- the entity is six literal
    # characters there -- so the header was silently never found and the answer
    # was dropped even though the explanation stated it plainly.
    text = html_to_text(explanation_html)
    m = CORRECT_HDR_RE.search(text)
    if not m:
        return ""
    window = text[m.end():m.end() + 400]
    lm = LETTER_TEXT_RE.search(window)
    if not lm:
        return ""
    letter = lm.group(1).upper()
    quoted = lm.group(2).strip()
    if LETTERS.index(letter) >= len(ordered):
        return ""  # names a letter this question doesn't have -- stale explanation
    opt = next((o for o in ordered if o["letter"] == letter), None)
    if not opt:
        return ""
    if quoted and match_score(quoted, opt["text"]) < 0.3:
        return ""  # stated letter's text doesn't match that option -- don't trust it
    return letter


def validate_row(row, blocks, n_missing_figures, accepted_blank=False):
    """What the conversion itself can vouch for. `confidence` is "fail" only for
    things that make a question unusable, "review" for a human-eyeball pass, and
    "high" for a clean one. Nothing here changes what publishes -- every row
    still lands as Draft -- it exists so validate_mcq.py has something real to
    judge instead of treating absent metadata as failure."""
    notes, conf = [], "high"
    letters = {c["letter"] for c in row["choices"]}
    if not row["stem"]:
        notes.append("empty stem"); conf = "fail"
    if len(row["choices"]) < 2 and not accepted_blank:
        notes.append("only %d choice(s)" % len(row["choices"])); conf = "fail"
    if not row["correct"] and accepted_blank:
        # Reviewed: this one is meant to have no answer.
        notes.append("no answer, accepted on review — the explanation makes the "
                     "point without naming an option")
        if conf == "high": conf = "review"
    elif not row["correct"]:
        notes.append("no correct answer in source (is_correct unset, and the "
                     "explanation did not state one)"); conf = "fail"
    elif row["correct"] not in letters:
        notes.append("correct letter %s not among choices" % row["correct"]); conf = "fail"

    if not [b for b in blocks if b["type"] == "text" and (b.get("value") or "").strip()]:
        notes.append("no explanation text")
        if conf == "high": conf = "review"
    if [b for b in blocks if b["type"] == "table"]:
        notes.append("table present — check the columns line up")
        if conf == "high": conf = "review"
    if n_missing_figures:
        notes.append("%d figure(s) not embedded — will render broken" % n_missing_figures)
        if conf == "high": conf = "review"
    return {"confidence": conf, "notes": notes, "figures_missing": n_missing_figures}


def convert(q, subject, topic, images, missing, host, overrides=None):
    opts = q.get("options", [])
    ordered = [{"letter": LETTERS[i], "text": html_to_text(o.get("text", ""))}
               for i, o in enumerate(opts)]
    correct = ""
    for i, o in enumerate(opts):
        if o.get("is_correct"):
            correct = LETTERS[i]; break
    if not correct:
        correct = fallback_correct_from_explanation(q.get("explanation", ""), ordered)
    # A reviewed answer read out of the explanation by a person, for the cases
    # the fallback refuses (stale letter, letter outside the option list, no
    # wording to corroborate). It only ever fills a blank -- an answer already
    # found above wins -- so this can never change a correct answer.
    answer_from, accepted_blank = "", False
    if not correct and overrides:
        ov = overrides.get(str(q.get("id")))
        if ov and ov.get("letter") in [c["letter"] for c in ordered]:
            correct = ov["letter"]
            answer_from = "reviewed override — " + (ov.get("why") or "")
        elif ov and ov.get("letter") is None:
            # Reviewed and deliberately left unanswered: some captured items
            # are not really multiple-choice, and their explanation makes the
            # point without naming an option. Recorded so the question stops
            # being reported as a defect on every future run.
            accepted_blank = True
            answer_from = "accepted blank — " + (ov.get("why") or "")
    blocks = ExplParser()
    try:
        blocks.feed(q.get("explanation", "") or "")
    except Exception:
        pass
    exp = blocks.result() or [{"type": "text", "value": ""}]
    # The stem's own figures, hosted by the same path as the explanation's.
    stem_html = q.get("content", "") or q.get("question", "")
    qimgs = stem_image_blocks(stem_html)
    before = len(missing)
    save_embedded_images(exp, images, missing, host)
    save_embedded_images(qimgs, images, missing, host)
    n_missing_figures = len(missing) - before
    row = {
        "id": "mcq-" + str(q.get("id")),
        "subject": subject, "topic": topic, "status": "Draft",
        "stem": html_to_text(q.get("content", "")) or html_to_text(q.get("question", "")),
        "choices": ordered, "correct": correct,
        # `image` keeps the first figure so anything still reading a single
        # image keeps working; `images` carries all of them, in order.
        "image": qimgs[0]["src"] if qimgs else "",
        "images": [{"src": b["src"], "caption": b["caption"]} for b in qimgs],
        "explanationBlocks": exp, "wrongWhy": {},
        "_src_id": q.get("id"), "_year": q.get("year"),
    }
    if answer_from:
        row["_answer_from"] = answer_from
    row["_validation"] = validate_row(row, exp, n_missing_figures, accepted_blank)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+", help="session JSON page files (page1, page2, …)")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--topic", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--answers", default="",
                    help="JSON of reviewed answers for questions the fallback "
                         "refuses: {\"<src_id>\": {\"letter\": \"B\", \"why\": \"...\"}}. "
                         "Only ever fills a blank; never changes an answer.")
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
            # Same git-ignored keyfile the data/imports scripts read. Without
            # this the convert step was the one stage of the pipeline that still
            # demanded an exported variable, which stops a run halfway for no
            # reason the operator can see from the other nine stages working.
            kf = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "..", "..", "..", "..", "data", "imports", "keyfile.txt")
            kf = os.path.normpath(kf)
            if os.path.isfile(kf):
                with open(kf) as f:
                    key = f.read().strip()
        if not key:
            sys.exit("SUPABASE_SERVICE_KEY not set and no data/imports/keyfile.txt. "
                     "Export your service_role key to host figures on Storage, "
                     "or pass --local for an offline run.")
        host = make_storage_host(key, args.topic)
        where = "Supabase Storage bucket '%s'" % BUCKET

    data, images, total = [], {}, None
    for p in args.pages:
        j = json.load(open(p, encoding="utf-8"))
        data.extend(j.get("data", []))
        images.update(j.get("images", {}) or {})
        total = (j.get("meta") or {}).get("total", total)

    overrides = {}
    if args.answers:
        overrides = {k: v for k, v in
                     json.load(open(args.answers, encoding="utf-8")).items()
                     if not k.startswith("_") and isinstance(v, dict)}

    missing = []
    out = [convert(q, args.subject, args.topic, images, missing, host, overrides)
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

    # encoding="utf-8" is not optional: with ensure_ascii=False the explanations
    # keep their real characters, and every reader downstream (load_questions.py,
    # rebuild_course_manifests.py) opens with encoding="utf-8". Letting this fall
    # back to the platform default writes cp1252 on Windows -- which crashes on
    # the first character outside Latin-1 after the figures are already uploaded.
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(uniq, f, ensure_ascii=False, indent=2)
    n_tab = sum(1 for r in uniq for b in r["explanationBlocks"] if b["type"] == "table")
    n_img = sum(1 for r in uniq for b in r["explanationBlocks"] if b["type"] == "image")
    # figures living in a table cell are hosted like any other, so the run has to
    # count them or the "embedded & hosted" line silently understates the import
    n_cell = sum(len(IMG_RE.findall(c)) for r in uniq for b in r["explanationBlocks"]
                 if b["type"] == "table" for row in (b.get("rows") or []) for c in row
                 if isinstance(c, str))
    no_correct = [r["_src_id"] for r in uniq if not r["correct"]]
    print(f"questions: {len(uniq)}" + (f" / {total} in session" if total else ""))
    print(f"figures hosted on: {where}")
    n_qimg = sum(len(r.get("images") or []) for r in uniq)
    n_qwith = sum(1 for r in uniq if r.get("images"))
    print(f"table blocks: {n_tab} | image blocks: {n_img}"
          + (f" | figures in table cells: {n_cell}" if n_cell else "")
          + f" (figures embedded & hosted: {n_img + n_cell - len(missing)}, "
            f"not embedded: {len(missing)})")
    print(f"question figures (shown with the stem): {n_qimg} across {n_qwith} question(s)")
    conf = {}
    for r in uniq:
        c = r["_validation"]["confidence"]
        conf[c] = conf.get(c, 0) + 1
    print("confidence: " + " | ".join("%s %d" % (k, conf.get(k, 0))
                                      for k in ("high", "review", "fail")))
    n_ov = sum(1 for r in uniq if str(r.get("_answer_from", "")).startswith("reviewed override"))
    if n_ov:
        print(f"answers from reviewed overrides: {n_ov}")
    print(f"missing correct answer: {no_correct if no_correct else 'none'}")
    if missing:
        print("figures NOT embedded (need the browser export to include them):")
        for u in missing[:10]:
            print("  -", u)


if __name__ == "__main__":
    main()

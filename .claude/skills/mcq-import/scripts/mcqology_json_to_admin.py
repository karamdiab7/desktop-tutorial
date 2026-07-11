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
import html as _html
from html.parser import HTMLParser

LETTERS = "ABCDEFGH"
STORAGE = "https://www.mcqology.com"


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

    def _flush(self):
        t = re.sub(r'\s+', ' ', ''.join(self.cur)).strip()
        if t:
            self.blocks.append({"type": "text", "value": t})
        self.cur = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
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


def save_embedded_images(exp, images, assets_dir, asset_prefix, missing):
    """Resolve each image block: if the browser embedded its bytes (base64),
    write a real file and point the block at the local asset; else flag it."""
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
        name = hashlib.sha1(raw).hexdigest()[:16] + ext
        if assets_dir:
            os.makedirs(assets_dir, exist_ok=True)
            with open(os.path.join(assets_dir, name), "wb") as f:
                f.write(raw)
        b["src"] = (asset_prefix.rstrip("/") + "/" + name) if asset_prefix else name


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


def convert(q, subject, topic, images, assets_dir, asset_prefix, missing):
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
    save_embedded_images(exp, images, assets_dir, asset_prefix, missing)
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
    ap.add_argument("--assets", default="", help="dir to write decoded figure files")
    ap.add_argument("--asset-prefix", default="", help="path prefix stored in image blocks")
    args = ap.parse_args()

    data, images, total = [], {}, None
    for p in args.pages:
        j = json.load(open(p, encoding="utf-8"))
        data.extend(j.get("data", []))
        images.update(j.get("images", {}) or {})
        total = (j.get("meta") or {}).get("total", total)

    missing = []
    out = [convert(q, args.subject, args.topic, images, args.assets, args.asset_prefix, missing)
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
    print(f"table blocks: {n_tab} | image blocks: {n_img} "
          f"(figures embedded & saved: {n_img - len(missing)}, not embedded: {len(missing)})")
    print(f"missing correct answer: {no_correct if no_correct else 'none'}")
    if missing:
        print("figures NOT embedded (need the browser export to include them):")
        for u in missing[:10]:
            print("  -", u)


if __name__ == "__main__":
    main()

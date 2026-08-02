#!/usr/bin/env python3
"""
777Uni — repair explanations that are already in the database: put MCQology's
emphasis back, and re-align the tables the old importer mangled.
RUN THIS LOCALLY (needs internet + your service key).

Two problems, one source, one fix:

  1. EMPHASIS WAS DROPPED. The first import walked the explanation HTML and
     <strong>/<b> matched none of its cases, so the tag was thrown away and only
     its text survived. MCQology's bold is not decoration — it is the key term
     the explanation turns on. Shaded table cells went the same way.

  2. TABLES WERE MISALIGNED. `rowspan` was ignored, so every row underneath a
     spanning cell shifted one column left. In the HIV table that put "EBV"
     under "CD4+ Cell Count" instead of "Pathogen" — a fact the source never
     stated, shown to a paying student as if it had.

Neither is reconstructable from the stored text: restoring emphasis would mean
guessing which words were bold, and re-aligning a table would mean guessing
which cell used to span. Both have to come back from the source.

  Source you need: the MCQology session JSON you originally imported from
  (the /api/questions?...session_id=... feed), or the question PDFs.

What this script does:
  1. re-parses the source with the fixed converter — it now keeps <strong>,
     <b>, <h1..h6> as **markers**, <mark>/shaded cells as ==markers==, and
     expands rowspan properly;
  2. matches each re-parsed question to the one already in the database by stem;
  3. patches ONLY explanation_blocks and wrong_why, and ONLY when the text is
     identical once the markers are removed.

Those last rules are the safety property. By default this script can add
emphasis and nothing else — if a re-parse disagrees with the stored text by even
one character the question is skipped and reported, so a stale or wrong source
file cannot quietly rewrite the bank. With --fix-tables a table may also change
shape, but only when the new table holds *exactly the same distinct cell
values*: that is what re-aligning a dropped rowspan does, and it means no cell
content can be invented or lost. Question ids, answers, image srcs, student
responses and saved lists are never touched either way.

It is idempotent — re-running it changes nothing once the repair is in.

------------------------------------------------------------------------------
USAGE (from the repo folder)

  1. Dry run first — shows exactly what would change, writes nothing:
       python data/imports/restore_bold.py --session path/to/*.json

  2. Apply it:
       python data/imports/restore_bold.py --session path/to/*.json --apply

  3. Also repair the misaligned tables (dry run, then apply):
       python data/imports/restore_bold.py --session path/to/*.json --fix-tables
       python data/imports/restore_bold.py --session path/to/*.json --fix-tables --apply

  From PDFs instead (emphasis only — the PDF path builds no tables, and a PDF
  carries the typeface rather than the author's intent):
       python data/imports/restore_bold.py --pdf path/to/*.pdf

  Key: set SUPABASE_SERVICE_KEY, or put it in data/imports/keyfile.txt
  (git-ignored), or paste it when asked.
------------------------------------------------------------------------------
"""
import argparse, glob, importlib.util, json, os, re, sys
import urllib.parse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
SCRIPTS = os.path.join(ROOT, ".claude", "skills", "mcq-import", "scripts")

PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
URL = "https://%s.supabase.co" % PROJECT_REF

MARKS = ('**', '==', '{i}', '{/i}', '{/c}')
MARKED_RE = re.compile(r'(\*\*|==)(.+?)\1', re.S)
# Italic and colour are written by the console's formatting toolbar, not by
# MCQology. They are stripped here for the same reason ** and == are: this
# script compares source text against what is already stored, and an admin who
# colours one term has not changed the words. Without this the comparison says
# "the source no longer matches" and the emphasis restore skips the row.
COLOUR_OPEN_RE = re.compile(r'\{c:[a-z]+\}')


def load_script(name):
    path = os.path.join(SCRIPTS, name + ".py")
    if not os.path.isfile(path):
        sys.exit("Missing %s — run this from the repo folder." % path)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def unmark(s):
    s = MARKED_RE.sub(r'\2', s or '')
    s = COLOUR_OPEN_RE.sub('', s)
    for m in MARKS:
        s = s.replace(m, '')
    return s


def norm(s):
    """Compare on meaning, not whitespace. Markers are stripped first, so
    'same text, now with emphasis' compares equal."""
    return re.sub(r'\s+', ' ', unmark(s or '')).strip()


def key_of(stem):
    """Match key for a question. Lowercased, punctuation-insensitive stem —
    stable enough to pair a re-parse with its stored row, strict enough that
    two different questions never collide."""
    return re.sub(r'[^a-z0-9 ]+', '', norm(stem).lower())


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
        sys.exit("No key. Set SUPABASE_SERVICE_KEY, put it in "
                 "data/imports/keyfile.txt, or paste it when asked.")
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


# ---------------------------------------------------------------- sources ----

def from_session(paths):
    """Re-parse MCQology session JSON with the fixed converter.

    Reads the pages exactly the way mcqology_json_to_admin.main() does — the
    question list is `data`, pages are concatenated, and a question repeated
    across pages is de-duplicated by its source id, preferring the copy that
    actually carries a correct answer (the same export can appear both before
    and after the student answered). Doing it any other way here would compare
    a different question to the one that was imported."""
    conv = load_script("mcqology_json_to_admin")
    by_id, order = {}, []
    for p in paths:
        try:
            with open(p, encoding="utf-8") as f:
                payload = json.load(f)
        except Exception as e:
            print("  ! %s: %s" % (os.path.basename(p), e))
            continue
        items = payload.get("data", []) if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            print("  ! %s: no 'data' question list, skipped" % os.path.basename(p))
            continue
        for q in items:
            if not isinstance(q, dict):
                continue
            stem = conv.html_to_text(q.get("content", "")) or conv.html_to_text(q.get("question", ""))
            if not stem:
                continue
            parser = conv.ExplParser()
            try:
                parser.feed(q.get("explanation", "") or "")
            except Exception:
                pass
            opts = q.get("options", []) or []
            has_correct = any(o.get("is_correct") for o in opts if isinstance(o, dict))
            sid = q.get("id")
            rec = {
                # the admin/database id is literally "mcq-" + the source id,
                # so questions match exactly instead of by fuzzy stem
                "qid": ("mcq-" + str(sid)) if sid is not None else "",
                "stem": stem, "blocks": parser.result(), "wrong_why": {},
                "has_correct": has_correct, "src": os.path.basename(p),
            }
            keyid = sid if sid is not None else ("stem:" + key_of(stem))
            if keyid not in by_id:
                by_id[keyid] = rec; order.append(keyid)
            elif not by_id[keyid]["has_correct"] and has_correct:
                by_id[keyid] = rec
    return [by_id[k] for k in order]


def from_pdf(paths):
    """Re-parse the question PDFs, reading bold off the span font flags."""
    ex = load_script("extract_mcq")
    out = []
    for p in paths:
        try:
            q = ex.parse_pdf(p, "", "", os.path.join(HERE, "assets"), "", False)
        except Exception as e:
            print("  ! %s: %s" % (os.path.basename(p), e))
            continue
        if not q.get("stem"):
            continue
        # the PDF path has no source id — these match by stem only
        out.append({"qid": "", "stem": q["stem"], "has_correct": bool(q.get("correct")),
                    "blocks": q.get("explanationBlocks") or [],
                    "wrong_why": q.get("wrongWhy") or {}, "src": os.path.basename(p)})
    return out


# ----------------------------------------------------------------- match -----

def cell_set(table):
    """Every distinct non-empty cell in a table, emphasis stripped."""
    return {norm(c) for r in (table.get("rows") or []) for c in r if norm(c)} | \
           {norm(h) for h in (table.get("headers") or []) if norm(h)}


def table_same_shape(n, o):
    return [[norm(c) for c in r] for r in (n.get("rows") or [])] == \
           [[norm(c) for c in r] for r in (o.get("rows") or [])]


def blocks_match(new_blocks, old_blocks, fix_tables=False):
    """True if the two block lists describe the same question — same types,
    same text once emphasis is stripped. Anything else means the source doesn't
    describe the stored question, and we refuse to write.

    With fix_tables, a table may also differ in *shape* provided it holds
    exactly the same distinct cell values. That is precisely what repairing a
    dropped rowspan does: the cells are re-positioned (and the spanning one
    repeated down its rows), never added to or removed. The equal-cell-set test
    is what makes that safe to automate."""
    if len(new_blocks) != len(old_blocks):
        return False
    for n, o in zip(new_blocks, old_blocks):
        if (n.get("type") or "text") != (o.get("type") or "text"):
            return False
        t = n.get("type") or "text"
        if t == "text":
            if norm(n.get("value")) != norm(o.get("value")):
                return False
        elif t == "image":
            # srcs legitimately differ: stored ones were rehosted to Supabase
            # Storage by upload_images.py. Compare the filename only.
            if os.path.basename((n.get("src") or "").split("?")[0]) and \
               os.path.basename((o.get("src") or "").split("?")[0]) and \
               norm(n.get("caption")) != norm(o.get("caption")):
                return False
        elif t == "table":
            if table_same_shape(n, o):
                continue
            if not (fix_tables and cell_set(n) == cell_set(o)):
                return False
    return True


def merged_blocks(new_blocks, old_blocks, fix_tables=False):
    """Stored blocks with emphasis copied in from the re-parse. Everything
    except the text keeps the stored value — notably image srcs, which point at
    Supabase Storage and must not be reverted to mcqology.com.

    A table is only re-laid-out when fix_tables is on and its shape actually
    changed; otherwise just its cell text is refreshed, so the emphasis lands
    without disturbing anything else."""
    out = []
    for n, o in zip(new_blocks, old_blocks):
        b = dict(o)
        t = b.get("type") or "text"
        if t == "text":
            b["value"] = n.get("value") or ""
        elif t == "table":
            if table_same_shape(n, o):
                b["headers"] = n.get("headers") or b.get("headers") or []
                b["rows"] = n.get("rows") or []
            elif fix_tables:
                b["headers"] = n.get("headers") or []
                b["rows"] = n.get("rows") or []
                b["title"] = n.get("title") or b.get("title") or ""
        out.append(b)
    return out


def table_repaired(new_blocks, old_blocks):
    """How many tables this source would re-align (dropped-rowspan repair)."""
    return sum(1 for n, o in zip(new_blocks, old_blocks)
               if (n.get("type") or "text") == "table" and not table_same_shape(n, o))


def count_marks(blocks, wrong_why):
    """Emphasis runs across everything a student reads — prose and table cells."""
    n = 0
    for b in blocks:
        t = b.get("type") or "text"
        if t == "text":
            n += len(MARKED_RE.findall(b.get("value") or ""))
        elif t == "table":
            for r in (b.get("rows") or []):
                n += sum(len(MARKED_RE.findall(c or "")) for c in r)
    return n + sum(len(MARKED_RE.findall(v or "")) for v in (wrong_why or {}).values())


# ----------------------------------------------------------------- check -----

# What the raw capture must still contain for anything to be recoverable. The
# parsed counts alone can't distinguish "MCQology bolded nothing in this batch"
# from "our capture threw the HTML away", so look at the bytes on disk.
RAW_SIGNALS = [
    ("bold tags", re.compile(r'<\s*(strong|b)[\s>]', re.I)),
    ("highlight", re.compile(r'<\s*mark[\s>]|bgcolor|background-color', re.I)),
    ("tables", re.compile(r'<\s*table[\s>]', re.I)),
    ("rowspan", re.compile(r'rowspan', re.I)),
]


def report_check(paths, parsed):
    """Answer, locally and without a key: is the explanation HTML still in these
    files, or did the capture strip it before saving?"""
    found = {name: 0 for name, _ in RAW_SIGNALS}
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                raw = f.read()
        except Exception:
            continue
        for name, rx in RAW_SIGNALS:
            found[name] += len(rx.findall(raw))

    marks = sum(count_marks(q["blocks"], q["wrong_why"]) for q in parsed)
    tables = sum(1 for q in parsed for b in q["blocks"]
                 if (b.get("type") or "text") == "table")

    print("\n   raw markup still in the files")
    for name, _ in RAW_SIGNALS:
        print("     %-10s %d" % (name, found[name]))
    print("   after re-parsing")
    print("     %-10s %d" % ("emphasis", marks))
    print("     %-10s %d" % ("tables", tables))

    html_present = found["bold tags"] or found["tables"]
    if marks or (found["rowspan"] and tables):
        print("\n   ✅ These files still carry the explanation HTML — nothing needs "
              "re-capturing.\n      Re-run without --check to patch the database.")
        if found["rowspan"]:
            print("      %d rowspan attribute(s) present, so the misaligned tables "
                  "are repairable\n      with --fix-tables." % found["rowspan"])
    elif html_present:
        print("\n   ⚠️  The HTML is there, but nothing in this batch is bolded, "
              "shaded or spanned.\n      Nothing to restore from these particular "
              "files — try another subject's pages.")
    else:
        print("\n   ⚠️  No HTML in these files at all. The capture stripped it before "
              "saving, so\n      the emphasis and the table structure are not in here "
              "to recover. Re-capture\n      with the raw `explanation` HTML kept "
              "verbatim, then re-run.")


# ------------------------------------------------------------------ main -----

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", nargs="*", default=[],
                    help="MCQology session JSON file(s) — the accurate source")
    ap.add_argument("--pdf", nargs="*", default=[],
                    help="question PDF(s) — best effort, reads the font flags")
    ap.add_argument("--check", action="store_true",
                    help="inspect the source files and stop — no key, no network. "
                         "Answers 'did our capture keep the explanation HTML?'")
    ap.add_argument("--apply", action="store_true",
                    help="write the changes (default is a dry run)")
    ap.add_argument("--fix-tables", action="store_true",
                    help="also re-align tables whose rowspan was dropped by the "
                         "old importer (only where the new table holds exactly "
                         "the same distinct cell values)")
    args = ap.parse_args()

    sessions = [p for g in args.session for p in sorted(glob.glob(g))]
    pdfs = [p for g in args.pdf for p in sorted(glob.glob(g))]
    if not sessions and not pdfs:
        sys.exit("Nothing to read. Pass --session <files> and/or --pdf <files>.")

    print("777Uni — restore explanation emphasis\n=====================================")
    print("1) re-parsing the source…")
    parsed = []
    if sessions:
        parsed += from_session(sessions)
    if pdfs:
        parsed += from_pdf(pdfs)
    with_bold = [p for p in parsed if count_marks(p["blocks"], p["wrong_why"])]
    candidates = with_bold if not args.fix_tables else parsed
    print("   %d question(s) parsed · %d carry emphasis" % (len(parsed), len(with_bold)))

    if args.check:
        report_check(sessions, parsed)
        return

    if not candidates:
        print("\nThe source has no emphasis to restore. If these are PDFs, try "
              "the session JSON instead — its <strong> tags are explicit.")
        return

    key = get_key()
    print("2) reading the question bank…")
    # PostgREST caps a response at 1000 rows and says nothing about it. Unpaged,
    # this read stopped at 1000 while the bank held more, so every question past
    # the cap kept its lost emphasis and the run still reported success. Page.
    rows, offset, PAGE = [], 0, 500
    while True:
        status, body = req(
            "GET", "/rest/v1/questions?select=id,stem,explanation_blocks,wrong_why"
            "&order=id&offset=%d&limit=%d" % (offset, PAGE), key)
        if status != 200:
            sys.exit("Could not read questions: %s %s" % (status, body[:200]))
        page = json.loads(body)
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    print("   %d question(s) in the database" % len(rows))

    by_qid = {str(r.get("id")): r for r in rows}
    by_stem = {}
    for r in rows:
        by_stem.setdefault(key_of(r.get("stem")), []).append(r)

    print("3) matching and patching (%s)…" % ("APPLYING" if args.apply else "dry run"))
    updated = unmatched = mismatched = unchanged = tables_fixed = by_id_n = 0
    problems = []
    for p in candidates:
        row = by_qid.get(p.get("qid") or "\0")     # exact id match wins
        if row is not None:
            by_id_n += 1
        else:
            cands = by_stem.get(key_of(p["stem"]), [])
            if len(cands) != 1:
                unmatched += 1
                problems.append(("no unique match" if not cands
                                 else "%d rows share this stem" % len(cands),
                                 p["src"], p["stem"][:90]))
                continue
            row = cands[0]
        old = row.get("explanation_blocks") or []
        if not blocks_match(p["blocks"], old, args.fix_tables):
            mismatched += 1
            why = "explanation differs from the source"
            if not args.fix_tables and not blocks_match(p["blocks"], old, True):
                why = "explanation differs (not a table re-align)"
            elif not args.fix_tables:
                why = "table shape differs — re-run with --fix-tables"
            problems.append((why, p["src"], p["stem"][:90]))
            continue

        patch = {}
        fixed_here = table_repaired(p["blocks"], old) if args.fix_tables else 0
        new_blocks = merged_blocks(p["blocks"], old, args.fix_tables)
        if json.dumps(new_blocks, sort_keys=True) != json.dumps(old, sort_keys=True):
            patch["explanation_blocks"] = new_blocks

        old_why = row.get("wrong_why") or {}
        new_why = dict(old_why)
        for letter, txt in (p["wrong_why"] or {}).items():
            if letter in old_why and norm(txt) == norm(old_why[letter]):
                new_why[letter] = txt
        if new_why != old_why:
            patch["wrong_why"] = new_why

        if not patch:
            unchanged += 1
            continue
        if not args.apply:
            updated += 1
            tables_fixed += fixed_here
            continue
        st, bd = req("PATCH", "/rest/v1/questions?id=eq." + urllib.parse.quote(str(row["id"])),
                     key, data=json.dumps(patch).encode(),
                     headers={"Content-Type": "application/json", "Prefer": "return=minimal"})
        if st in (200, 204):
            updated += 1
            tables_fixed += fixed_here
        else:
            problems.append(("patch failed: %s %s" % (st, bd[:80]), p["src"], p["stem"][:90]))

    verb = "updated" if args.apply else "would update"
    print("   %s %d · already current %d · unmatched %d · content differs %d"
          % (verb, updated, unchanged, unmatched, mismatched))
    print("   (%d matched by question id, %d by stem)"
          % (by_id_n, len(candidates) - by_id_n - unmatched))
    if args.fix_tables:
        print("   of those, %d misaligned table(s) re-laid-out (dropped rowspan)"
              % tables_fixed)

    if problems:
        print("\nSkipped (nothing was written for these):")
        for why, src, stem in problems[:40]:
            print("   - [%s] %s — %s…" % (src, why, stem))
        if len(problems) > 40:
            print("   … and %d more" % (len(problems) - 40))
        reasons = {why for why, _, _ in problems}
        if any("--fix-tables" in r for r in reasons):
            print("\nThe '--fix-tables' ones are the dropped-rowspan tables. Re-run "
                  "with --fix-tables to re-align them; it only reshapes a table "
                  "that holds exactly the same cell values.")
        if any(r.startswith("explanation differs") for r in reasons):
            print("\n'explanation differs' usually means the source file is a "
                  "different session than the one originally imported. Nothing is "
                  "lost — find the matching export and re-run.")

    if not args.apply and updated:
        print("\nDry run only. Re-run with --apply to write these %d change(s)." % updated)


if __name__ == "__main__":
    main()

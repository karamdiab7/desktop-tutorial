#!/usr/bin/env python3
"""
777Uni — re-align the explanation tables that the old importer mangled, WITHOUT
needing the original MCQology export.

Why this exists: restore_bold.py repairs tables by re-parsing the source session
JSON. That is the better route — it recovers the emphasis at the same time. This
script is for when the source is not reachable, and it recovers alignment only.

--------------------------------------------------------------------------------
THE CORRUPTION, AND WHY IT IS REVERSIBLE

The importer ignored `rowspan`. Where a cell spanned N rows, the rows underneath
it lost their first cell, shifted one column LEFT, and were padded with an empty
cell on the right:

    ['< 500/mm3', 'Candida albicans', 'Oral thrush']      <- carrier row, intact
    ['EBV',       'Oral hairy leukoplakia', '']           <- shifted left

Nothing was deleted. The spanning value still exists in the carrier row above,
and the shift is exactly one column. So the inverse is mechanical: shift right,
and refill column 0 from the last full row. This is reconstruction, not
guesswork — but see the guards.

GUARDS (a table is REFUSED, not guessed at, unless all hold)
  - the table is at least 2 columns wide;
  - a short row's ONLY empty cell is the last one. Any other blank pattern means
    something other than a dropped rowspan, so we stop;
  - a carrier row exists above every short row;
  - after repair no cell is empty. If one is, the model didn't fit — refuse.

One extra case: where EVERY data row under the first was shifted, the header
heuristic promoted the real first data row into `headers`. That is detectable —
`rows[0]` being short means the carrier can only be the header row — so those
tables are repaired by demoting `headers` back into a data row.

WHAT THIS DOES NOT DO
  Emphasis. Bold and highlight are not in the database to recover; only the
  original export has them. Alignment is a separate, worse problem, and this
  fixes that one.

--------------------------------------------------------------------------------
USAGE

  # 1. See what it would do, reading the repo's import files (no key, no network)
  python data/imports/repair_tables_inplace.py --from-imports

  # 2. Same, but emit SQL you can paste into the Supabase SQL editor
  python data/imports/repair_tables_inplace.py --from-imports --sql /tmp/fix.sql

  # 3. Read the live bank instead of the repo files (needs the service key)
  python data/imports/repair_tables_inplace.py --from-db --sql /tmp/fix.sql

The generated SQL is guarded: each UPDATE matches on the question id AND on the
current value of explanation_blocks. If a row has changed since the report was
generated, that statement simply affects nothing rather than overwriting newer
content. Applying it twice is harmless.
--------------------------------------------------------------------------------
"""
import argparse, glob, json, os, sys
import urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_REF = "ylvioepdnlzkmhnsvnxs"
URL = "https://%s.supabase.co" % PROJECT_REF


def blank(c):
    return not (c or "").strip()


def looks_corrupted(rows):
    """The signature: same-width rows where some fill the last column and others
    leave it empty."""
    if len(rows) < 2:
        return False
    w = max(len(r) for r in rows)
    if w < 2:
        return False
    full = any(len(r) == w and not blank(r[-1]) for r in rows)
    short = any(len(r) == w and blank(r[-1]) for r in rows)
    return full and short


def repair(headers, rows):
    """Return (headers, rows, note) repaired, or (None, None, reason) if refused."""
    w = max(len(r) for r in rows)
    rows = [list(r) + [""] * (w - len(r)) for r in rows]
    headers = list(headers or [])
    note = ""

    # Case: the first data row was shifted too, which means its carrier is the
    # only thing above it — the row the header heuristic promoted.
    if any(blank(c) for c in rows[0]):
        if len(headers) == w and not any(blank(h) for h in headers):
            rows.insert(0, headers)
            headers = []
            note = "header row demoted (it was really the first data row)"
        else:
            return None, None, "first row is short and no header row to fall back on"

    if any(blank(c) for c in rows[0]):
        return None, None, "first row is not full"

    out, carrier = [], None
    for r in rows:
        blanks = [i for i in range(w) if blank(r[i])]
        if not blanks:
            carrier = r[0]
            out.append(r)
            continue
        if blanks != [w - 1]:
            return None, None, "blank pattern %s is not a dropped rowspan" % blanks
        if carrier is None:
            return None, None, "no carrier row above"
        out.append([carrier] + r[:w - 1])

    if any(blank(c) for r in out for c in r):
        return None, None, "still blank after repair"
    return headers, out, note


# ------------------------------------------------------------------ sources ---

def from_imports():
    """The repo's *.admin.json files — what was loaded into the bank."""
    out = []
    pattern = os.path.join(HERE, "..", "courses", "*", "*", "questions.admin.json")
    for f in sorted(glob.glob(os.path.normpath(pattern))):
        for q in json.load(open(f, encoding="utf-8")):
            out.append({"id": q.get("id"), "blocks": q.get("explanationBlocks") or [],
                        "src": os.path.basename(f)})
    return out


def from_db():
    key = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not key:
        kf = os.path.join(HERE, "keyfile.txt")
        if os.path.isfile(kf):
            key = open(kf).read().strip()
    if not key:
        try:
            key = input("Paste your Supabase service_role key: ").strip()
        except EOFError:
            pass
    if not key:
        sys.exit("No key. Set SUPABASE_SERVICE_KEY or use --from-imports.")
    # PostgREST caps a response at 1000 rows silently, so an unpaged read left
    # every question past the cap with its misaligned table while the run still
    # printed a clean summary. A repair that quietly skips most of the bank is
    # worse than no repair: it reports the problem solved.
    rows, offset, PAGE = [], 0, 500
    while True:
        r = urllib.request.Request(
            URL + "/rest/v1/questions?select=id,explanation_blocks&order=id"
            "&offset=%d&limit=%d" % (offset, PAGE), method="GET")
        r.add_header("apikey", key)
        r.add_header("Authorization", "Bearer " + key)
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                page = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            sys.exit("Read failed: %s %s" % (e.code, e.read()[:200]))
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    return [{"id": x["id"], "blocks": x.get("explanation_blocks") or [], "src": "database"}
            for x in rows]


# --------------------------------------------------------------------- main ---

def sql_json(obj):
    return "'" + json.dumps(obj, ensure_ascii=False).replace("'", "''") + "'::jsonb"


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--from-imports", action="store_true",
                   help="read data/courses/*/*/questions.admin.json (no key, no network)")
    g.add_argument("--from-db", action="store_true",
                   help="read the live question bank (needs the service key)")
    ap.add_argument("--sql", help="write guarded UPDATE statements here")
    ap.add_argument("--write-files", action="store_true",
                    help="with --from-imports: fix the question files in place, so "
                         "a future re-import cannot reintroduce the corruption")
    ap.add_argument("--verbose", action="store_true", help="show every repaired table")
    args = ap.parse_args()

    questions = from_imports() if args.from_imports else from_db()
    print("read %d question(s) from %s\n" % (len(questions), questions[0]["src"] if questions else "?"))

    stmts, fixed_q, fixed_t, refused = [], 0, 0, []
    for q in questions:
        blocks = json.loads(json.dumps(q["blocks"]))     # deep copy
        touched = False
        for b in blocks:
            if (b.get("type") or "text") != "table":
                continue
            rows = b.get("rows") or []
            if not looks_corrupted(rows):
                continue
            h, r, note = repair(b.get("headers") or [], rows)
            if r is None:
                refused.append((q["id"], note))
                continue
            b["headers"], b["rows"] = h, r
            touched = True
            fixed_t += 1
            if args.verbose:
                print("  %s: %d row(s) re-aligned%s" % (q["id"], len(r), " — " + note if note else ""))
        if touched:
            fixed_q += 1
            stmts.append(
                "update public.questions set explanation_blocks = %s, updated_at = now()\n"
                " where id = %s and explanation_blocks = %s;"
                % (sql_json(blocks), "'" + str(q["id"]).replace("'", "''") + "'",
                   sql_json(q["blocks"])))

    print("re-aligned %d table(s) across %d question(s)" % (fixed_t, fixed_q))
    if refused:
        print("\nrefused %d table(s) — these need the original export or a manual fix:" % len(refused))
        for qid, why in refused:
            print("   - %s: %s" % (qid, why))

    if args.write_files:
        if not args.from_imports:
            sys.exit("--write-files only applies to --from-imports.")
        pattern = os.path.join(HERE, "..", "courses", "*", "*", "questions.admin.json")
        touched = 0
        for path in sorted(glob.glob(os.path.normpath(pattern))):
            rows = json.load(open(path, encoding="utf-8"))
            changed = False
            for q in rows:
                for b in (q.get("explanationBlocks") or []):
                    if (b.get("type") or "text") != "table":
                        continue
                    if not looks_corrupted(b.get("rows") or []):
                        continue
                    h, r, _ = repair(b.get("headers") or [], b.get("rows") or [])
                    if r is None:
                        continue
                    b["headers"], b["rows"] = h, r
                    changed = True
            if changed:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(rows, f, ensure_ascii=False, indent=2)
                    f.write("\n")
                touched += 1
        print("\nrewrote %d question file(s) — a re-import can no longer "
              "reintroduce the corruption" % touched)

    if args.sql and stmts:
        with open(args.sql, "w", encoding="utf-8") as f:
            f.write("-- 777Uni — re-align explanation tables mangled by the dropped\n"
                    "-- rowspan. Generated by data/imports/repair_tables_inplace.py.\n"
                    "--\n"
                    "-- Each UPDATE is guarded on the CURRENT value of explanation_blocks,\n"
                    "-- so a row edited since this file was generated is left alone rather\n"
                    "-- than overwritten. Re-running is harmless.\n"
                    "--\n"
                    "-- Alignment only. Bold/highlight are not recoverable from the\n"
                    "-- database — that needs the original MCQology export.\n\n"
                    "begin;\n\n" + "\n\n".join(stmts) + "\n\ncommit;\n")
        print("\nwrote %d guarded UPDATE(s) -> %s" % (len(stmts), args.sql))


if __name__ == "__main__":
    main()

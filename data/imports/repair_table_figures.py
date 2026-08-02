#!/usr/bin/env python3
"""
777Uni — put table figures back in the rows they belong to.

THE DAMAGE

The converter checked for <img> before it checked whether it was inside a <td>,
so every figure in a table cell was flushed out as a top-level image block. The
cell was left empty and the figures ended up in a heap beside the table with
nothing tying them back to their rows.

In a pedigree legend that is the whole table: column one is the symbol, column
two is what it means. mcq-21410 lost 22 symbols out of 22 rows and kept 22 empty
cells.

WHAT IT REPAIRS, AND WHAT IT REFUSES TO

Only where the mapping is certain: the table has a column that is blank in every
row, and there are exactly as many hoisted figures as rows. Then figure N is
row N's missing cell — the order they were flushed out is the order the rows
were parsed.

Anything else is left alone and reported. A figure against the wrong row states
a fact the source never made, which is worse than a figure sitting below the
table, so nothing here guesses.

WHY THE DATABASE AND NOT THE FILES

The console is authoritative and load_questions.py holds back any question whose
stored version differs from the file. Repairing the files first would therefore
be refused by the very guard that protects console work. So this repairs the
database, and pull_course_edits.py brings the files back in line afterwards.

USAGE
    python data/imports/repair_table_figures.py            # dry run
    python data/imports/repair_table_figures.py --apply
    then: python data/imports/pull_course_edits.py <course> --apply
"""
import argparse, json, os, re, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify_hosting as VH

PAGE = 500
IMG_RE = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')


def img_marker(src, caption=""):
    cap = re.sub(r'[\[\]()\r\n]+', ' ', caption or '').strip()
    return "![%s](%s)" % (cap, (src or '').strip())


def read_all(key):
    rows, offset = [], 0
    while True:
        st, body = VH.req("GET", "/rest/v1/questions?select=id,explanation_blocks"
                          "&order=id&offset=%d&limit=%d" % (offset, PAGE), key)
        if st != 200:
            sys.exit("Could not read questions: %s %s" % (st, body[:200]))
        page = json.loads(body)
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    return rows


STOP = {"the", "and", "with", "from", "that", "this", "sign", "signs", "image",
        "images", "figure", "chart", "project", "blood", "standard", "typical"}


def cap_tokens(caption):
    """The words in a caption distinctive enough to name a row. Short words match
    too much ("cyst" is in half a surgery table) and the junk a stock-image
    caption drags along ("— The Blood Project") names nothing."""
    words = re.findall(r"[a-z]{5,}", (caption or "").lower())
    return [w for w in words if w not in STOP]


def match_by_caption(run, rows, col):
    """Map figures to rows by what their captions say, for the tables position
    cannot map — 4 figures against 12 rows, where the source left an Image
    column blank and only some rows have a picture.

    A figure is placed only when one of its distinctive words appears in exactly
    one row, and no two figures claim the same row. Anything less certain fails
    the whole table: a figure against the wrong row states a fact the source
    never made, and in a signs-of-anemia legend that is a wrong answer with a
    picture next to it.
    """
    text = [" ".join(c or "" for c in r).lower() for r in rows]
    taken, pairs = set(), []
    for im in run:
        toks = cap_tokens(im.get("caption", ""))
        if not toks:
            return None
        hits = {ri for ri, t in enumerate(text) for w in toks if w in t}
        if len(hits) != 1:
            return None
        ri = hits.pop()
        if ri in taken:
            return None
        taken.add(ri)
        pairs.append((ri, im))
    return pairs


def plan_for(blocks):
    """Return (new_blocks, notes) — notes describe what was and was not done."""
    out, notes, i, changed = [], [], 0, False
    while i < len(blocks):
        b = blocks[i]
        if b.get("type") != "image":
            out.append(b); i += 1
            continue
        # collect the run of images, and see whether a table follows it
        run, j = [], i
        while j < len(blocks) and blocks[j].get("type") == "image":
            run.append(blocks[j]); j += 1
        tbl = blocks[j] if j < len(blocks) and blocks[j].get("type") == "table" else None
        rows = (tbl or {}).get("rows") or []
        if not tbl or not rows:
            out.extend(run); i = j
            continue

        ncol = max(len(r) for r in rows)
        blank = [c for c in range(ncol)
                 if all(len(r) > c and not (r[c] or "").strip() for r in rows)]
        if not blank:
            notes.append("no blank column — %d figure(s) left beside the table" % len(run))
            out.extend(run); i = j
            continue
        col = blank[0]
        if len(run) == len(rows):
            # figure N is row N — the order they were flushed out is the order
            # the rows were parsed
            pairs, how = list(enumerate(run)), "by position"
        else:
            pairs = match_by_caption(run, rows, col)
            how = "by caption"
        if not pairs:
            notes.append("%d figure(s) for %d row(s) — mapping unclear, left alone"
                         % (len(run), len(rows)))
            out.extend(run); i = j
            continue

        new_rows = [list(r) for r in rows]
        for n, im in pairs:
            while len(new_rows[n]) <= col:
                new_rows[n].append("")
            new_rows[n][col] = img_marker(im.get("src", ""), im.get("caption", ""))
        out.append(dict(tbl, rows=new_rows))
        notes.append("moved %d figure(s) into column %d %s" % (len(run), col, how))
        if how == "by caption":
            # a caption match is a judgement about meaning, so show its working:
            # every pairing is printed for a human to read before --apply
            for n, im in pairs:
                other = " | ".join(c for ci, c in enumerate(rows[n])
                                   if ci != col and (c or "").strip())
                notes.append('      "%s"  ->  %s' % ((im.get("caption") or "?")[:44],
                                                     (other or "?")[:60]))
        changed = True
        i = j + 1
    return (out if changed else None), notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write the changes")
    args = ap.parse_args()

    key = VH.get_key()
    print("777Uni table-figure repair\n==========================")
    rows = read_all(key)
    print("%d question(s) read\n" % len(rows))

    fixed, skipped = [], []
    for q in rows:
        blocks = q.get("explanation_blocks") or []
        if not any(b.get("type") == "table" for b in blocks):
            continue
        new, notes = plan_for(blocks)
        if new:
            fixed.append((q["id"], new, notes))
        elif notes:
            skipped.append((q["id"], notes))

    print("repairable (figures map to rows exactly) : %d" % len(fixed))
    print("left alone (mapping not certain)         : %d\n" % len(skipped))
    for qid, _, notes in fixed[:25]:
        # the per-pairing lines are indented; they get a line each so a human can
        # actually read a caption against the row it would land on
        head = [n for n in notes if not n.startswith(" ")]
        print("   + %-14s %s" % (qid, "; ".join(head)))
        for n in notes:
            if n.startswith(" "):
                print("     %s" % n.strip())
    if len(fixed) > 25:
        print("   … and %d more" % (len(fixed) - 25))
    if skipped:
        print("\n   left for a human:")
        for qid, notes in skipped[:12]:
            print("   ~ %-14s %s" % (qid, "; ".join(notes)))
        if len(skipped) > 12:
            print("   … and %d more" % (len(skipped) - 12))

    if not args.apply:
        print("\ndry run — pass --apply to write")
        return 0

    ok = 0
    for qid, new, _ in fixed:
        st, bd = VH.req("PATCH", "/rest/v1/questions?id=eq." + urllib.parse.quote(qid), key,
                        data=json.dumps({"explanation_blocks": new}).encode(),
                        headers={"Content-Type": "application/json"})
        if st in (200, 204):
            ok += 1
        else:
            print("   ! %s failed: %s %s" % (qid, st, bd[:100]))
    print("\npatched %d/%d question(s)." % (ok, len(fixed)))
    print("Now bring the files back in line, or the next import undoes this:")
    print("   python data/imports/pull_course_edits.py <course> --apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())

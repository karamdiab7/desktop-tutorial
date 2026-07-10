#!/usr/bin/env python3
"""
Split a COMBINED MCQology PDF (many questions in one file) into individual
questions, run the per-question extractor on each, and run whole-batch checks:
number sequence (1..N, no gaps/dupes), cropped-figure / broken-text flags,
content coverage, and within-file duplicates.

Usage:
  python split_extract.py --subject "Internal Medicine" --topic "Infectious Disease" \
      --assets assets/imported --asset-prefix assets/imported \
      --out out.admin.json  combined.pdf

Reuses extract_mcq.parse_pdf on each single-question slice, so extraction/
validation behaviour is identical to the single-PDF path.
"""
import argparse, json, os, re, sys, tempfile, difflib

try:
    import fitz
except ImportError:
    sys.exit("PyMuPDF required: pip install pymupdf")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_mcq as E


def find_question_starts(doc):
    """Each question begins on a page containing 'Finish & review'."""
    starts = [i for i in range(doc.page_count) if 'Finish & review' in doc[i].get_text()]
    return starts


def session_total(doc, starts):
    """The 'N/T' marker on start pages shares one big T = questions in the session."""
    from collections import Counter
    tots = Counter()
    for i in starts:
        for m in re.finditer(r'(?<!\d)(\d{1,3})/(\d{2,3})(?!\d)', doc[i].get_text()):
            a, b = int(m.group(1)), int(m.group(2))
            if b >= 10 and a <= b:
                tots[b] += 1
    return tots.most_common(1)[0][0] if tots else None


def question_number(doc, page_i, total):
    for m in re.finditer(r'(?<!\d)(\d{1,3})/(\d{2,3})(?!\d)', doc[page_i].get_text()):
        a, b = int(m.group(1)), int(m.group(2))
        if b == total and a <= b:
            return a
    return None


def crop_flags(subdoc, min_side=140):
    """Flag figures that run off the page edge (a strong 'cropped' signal)."""
    notes = []
    for pno in range(subdoc.page_count):
        page = subdoc[pno]
        pr = page.rect
        for img in page.get_images(full=True):
            xref = img[0]
            try:
                rects = page.get_image_rects(xref)
            except Exception:
                rects = []
            for r in rects:
                if min(r.width, r.height) < min_side:
                    continue
                eps = 1.5
                off_page = (r.x0 < pr.x0 - eps or r.y0 < pr.y0 - eps
                            or r.x1 > pr.x1 + eps or r.y1 > pr.y1 + eps)
                if off_page:
                    notes.append(f"figure runs off the page edge (possible crop) on page {pno+1}")
    return notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--topic", required=True)
    ap.add_argument("--assets", default="assets/imported")
    ap.add_argument("--asset-prefix", default="assets/imported")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    doc = fitz.open(args.pdf)
    starts = find_question_starts(doc)
    if not starts:
        sys.exit("No 'Finish & review' markers found — is this a MCQology export?")
    total = session_total(doc, starts)

    out = []
    tmpdir = tempfile.mkdtemp(prefix="mcqsplit_")
    for qi, start in enumerate(starts):
        end = starts[qi + 1] if qi + 1 < len(starts) else doc.page_count
        qnum = question_number(doc, start, total)
        # write this question's pages to a temp single-question PDF
        sub = fitz.open()
        sub.insert_pdf(doc, from_page=start, to_page=end - 1)
        tmp = os.path.join(tmpdir, f"q{(qnum or qi+1):03d}.pdf")
        sub.save(tmp)
        # reuse the tested single-question extractor
        rec = E.parse_pdf(tmp, args.subject, args.topic, args.assets, args.asset_prefix)
        rec["_qnum"] = qnum
        rec["_pages"] = [start + 1, end]  # 1-indexed page span in the combined file
        # cropped-figure check on the slice
        cf = crop_flags(sub)
        if cf:
            rec.setdefault("_validation", {}).setdefault("notes", []).extend(cf)
            v = rec["_validation"]
            if v.get("confidence") == "high":
                v["confidence"] = "review"
        rec["id"] = f"mcq-{re.sub(r'[^a-z0-9]+','-',args.topic.lower())}-{(qnum or qi+1):03d}"
        out.append(rec)
        sub.close()

    # ---- number sequence check ----
    nums = [r["_qnum"] for r in out if r.get("_qnum")]
    seq = {"session_total": total, "extracted": len(out), "numbers_found": sorted(nums)}
    if total:
        expected = set(range(1, total + 1))
        got = [n for n in nums]
        seq["missing"] = sorted(expected - set(got))
        from collections import Counter
        seq["duplicates"] = sorted([n for n, c in Counter(got).items() if c > 1])
        seq["ok"] = (len(out) == total and not seq["missing"] and not seq["duplicates"])
    else:
        seq["ok"] = None

    # ---- within-file duplicate questions (same stem+options) ----
    def sig(q):
        stem = E.norm(q.get("stem", ""))
        ch = " | ".join(sorted(E.norm(c.get("text", "")) for c in q.get("choices", [])))
        return stem, ch
    dups = []
    for a in range(len(out)):
        for b in range(a + 1, len(out)):
            (sa, ca), (sb, cb) = sig(out[a]), sig(out[b])
            if not sa or not sb:
                continue
            s = 0.7 * (1.0 if sa == sb else difflib.SequenceMatcher(None, sa, sb).ratio()) \
                + 0.3 * (1.0 if ca == cb else difflib.SequenceMatcher(None, ca, cb).ratio())
            if s >= 0.9:
                dups.append((out[a].get("_qnum"), out[b].get("_qnum"), round(s, 3)))

    with open(args.out, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # ---- report ----
    print(f"\n{'='*66}\n  COMBINED IMPORT REPORT — {os.path.basename(args.pdf)}\n{'='*66}")
    print(f"  session total (from PDF)   : {total}")
    print(f"  questions extracted        : {len(out)}")
    if seq["ok"] is True:
        print(f"  numbering 1..{total}          : ✅ complete, no gaps, no duplicates")
    else:
        print(f"  numbering                  : ⚠ missing={seq.get('missing')} duplicates={seq.get('duplicates')}")
    covs = [r["_validation"]["coverage"] for r in out if r.get("_validation", {}).get("coverage") is not None]
    print(f"  avg content coverage       : {(sum(covs)/len(covs)*100 if covs else 100):.1f}%")
    figs = sum(r["_validation"].get("figures_found", 0) for r in out if r.get("_validation"))
    print(f"  figures found              : {figs}")
    print(f"  within-file duplicates     : {len(dups)}")

    # Separate genuine defects (content at risk) from media-formatting TODOs
    # (content fully captured; a table or figure just needs a human polish before
    # publishing). Lumping them together makes a clean import look alarming.
    MEDIA_HINTS = ("comparison table present", "figure candidate",
                   "no why-wrong section in source", "why-wrong present as prose")
    def is_media_only(notes):
        return notes and all(any(h in n for h in MEDIA_HINTS) for n in notes)

    defects, media = [], []
    for r in out:
        notes = r.get("_validation", {}).get("notes", [])
        if not notes:
            continue
        (media if is_media_only(notes) else defects).append(r)

    if defects:
        print(f"\n-- {len(defects)} question(s) need a real look (content) --")
        for r in defects:
            n = r.get("_qnum", "?")
            print(f"  Q{n} (ans {r.get('correct')}): " + "; ".join(r["_validation"].get("notes", [])))
    if media:
        print(f"\n-- {len(media)} question(s) need a media formatting pass (content is safe) --")
        for r in media:
            n = r.get("_qnum", "?")
            print(f"  Q{n}: " + "; ".join(r["_validation"].get("notes", [])))
    if dups:
        print("\n-- possible duplicate questions --")
        for a, b, s in dups:
            print(f"  Q{a} ~ Q{b}  ({s:.0%})")
    print(f"\n  wrote {len(out)} questions -> {args.out}\n")


if __name__ == "__main__":
    main()

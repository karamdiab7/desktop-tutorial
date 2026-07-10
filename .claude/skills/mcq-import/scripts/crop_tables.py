import fitz, json, os, argparse

ap = argparse.ArgumentParser(description="Render tight crops of every detected table region for human transcription.")
ap.add_argument("pdf", help="the combined MCQology PDF")
ap.add_argument("--admin", required=True, help="admin JSON (for _qnum / _pages spans)")
ap.add_argument("--out", default="tblshots", help="output dir for crop PNGs")
args = ap.parse_args()

doc = fitz.open(args.pdf)
d = json.load(open(args.admin))
OUT = args.out
os.makedirs(OUT, exist_ok=True)

def table_pages(p0, p1):
    """pages (0-indexed) in [p0-1, p1) that hold a real multi-row table."""
    out = []
    for pi in range(p0 - 1, p1):
        page = doc[pi]
        try:
            tabs = page.find_tables().tables
        except Exception:
            tabs = []
        big = None
        for t in tabs:
            rows = t.extract()
            flat = " ".join(" ".join((c or "") for c in r) for r in rows)
            if "%" in flat:            # choice grid, skip
                continue
            multiword = sum(1 for r in rows for c in r if len((c or "").split()) >= 2)
            if len(rows) >= 2 and multiword >= 3:
                r = t.bbox
                big = r if big is None else (min(big[0], r[0]), min(big[1], r[1]),
                                             max(big[2], r[2]), max(big[3], r[3]))
        if big:
            out.append((pi, big))
    return out

manifest = []
for r in d:
    if not r.get("_media", {}).get("has_table"):
        continue
    qn = r["_qnum"]; p0, p1 = r["_pages"]
    tp = table_pages(p0, p1)
    for k, (pi, bbox) in enumerate(tp):
        page = doc[pi]
        pr = page.rect
        # pad bbox: include a little above (title) and margins, clamp to page
        x0 = max(pr.x0, bbox[0] - 12); y0 = max(pr.y0, bbox[1] - 60)
        x1 = min(pr.x1, bbox[2] + 12); y1 = min(pr.y1, bbox[3] + 12)
        clip = fitz.Rect(x0, y0, x1, y1)
        pix = page.get_pixmap(matrix=fitz.Matrix(2.4, 2.4), clip=clip)
        fn = f"q{qn:02d}_{k+1}.png"
        pix.save(os.path.join(OUT, fn))
        manifest.append({"q": qn, "page": pi + 1, "file": fn})

json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w"), indent=2)
print(f"wrote {len(manifest)} table crops for {len(set(m['q'] for m in manifest))} questions")
for m in manifest:
    print(f"  Q{m['q']:>2}  page {m['page']}  -> {m['file']}")

#!/usr/bin/env python3
"""Pre-load QA gate for staged 777Uni admin.json question files.

Run this before upserting a batch into public.questions. It is a COMPLETENESS /
CONSISTENCY check across every *.admin.json in a directory -- it never answers or
grades a question, only verifies the answer each file already carries is present
and coherent.

Usage:
  python pre_load_qa.py [IMPORTS_DIR]     # defaults to data/imports

Exit code is non-zero if any HIGH or ERROR finding is present, so it can gate a
load step in a script / CI.
"""
import json, os, re, sys, glob
from collections import defaultdict

def norm(s): return re.sub(r"\s+", " ", (s or "")).strip().lower()

def main():
    imports = sys.argv[1] if len(sys.argv) > 1 else "data/imports"
    files = sorted(glob.glob(os.path.join(imports, "*.admin.json")))
    # skip obvious samples
    files = [f for f in files if "sample" not in os.path.basename(f).lower()]
    if not files:
        print(f"No *.admin.json files in {imports!r}"); return 2

    issues = defaultdict(list)
    stem_index = defaultdict(list)
    per_file, total = {}, 0

    for path in files:
        base = os.path.basename(path)[:-len(".admin.json")]
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception as e:
            issues["ERROR"].append(f"{base}: cannot parse ({e})"); continue
        per_file[base] = len(data); total += len(data)
        for q in data:
            tag = f"{base}:{q.get('id','?')}"
            letters = [c.get("letter") for c in q.get("choices", [])]
            texts = {c.get("letter"): (c.get("text") or "").strip() for c in q.get("choices", [])}

            correct = (q.get("correct") or "").strip()
            if not correct:
                issues["HIGH"].append(f"{tag}: no correct answer set")
            elif correct not in letters:
                issues["HIGH"].append(f"{tag}: correct='{correct}' not in {letters}")
            elif not texts.get(correct):
                issues["HIGH"].append(f"{tag}: correct='{correct}' points to an empty choice")

            if len([t for t in texts.values() if t]) < 2:
                issues["HIGH"].append(f"{tag}: fewer than 2 non-empty choices")
            if len(letters) != len(set(letters)):
                issues["MED"].append(f"{tag}: duplicate choice letters {letters}")
            seen = {}
            for l, t in texts.items():
                n = norm(t)
                if n and n in seen: issues["LOW"].append(f"{tag}: choices {seen[n]} & {l} identical")
                elif n: seen[n] = l

            if not (q.get("stem") or "").strip():
                issues["HIGH"].append(f"{tag}: empty stem")
            else:
                stem_index[norm(q["stem"])].append(tag)

            blocks = q.get("explanationBlocks") or []
            if not any(b.get("type") == "text" and (b.get("value") or "").strip() for b in blocks):
                issues["MED"].append(f"{tag}: no non-empty explanation text")
            for bi, b in enumerate(blocks):
                bt = b.get("type")
                if bt == "table":
                    headers, rows = b.get("headers") or [], b.get("rows") or []
                    if not rows:
                        issues["MED"].append(f"{tag}: table #{bi} has no rows"); continue
                    widths = set(len(r) for r in rows)
                    if headers and any(h for h in headers) and len(headers) not in widths:
                        issues["MED"].append(f"{tag}: table #{bi} header {len(headers)} cols vs rows {sorted(widths)}")
                    if len(widths) > 1:
                        issues["LOW"].append(f"{tag}: table #{bi} ragged rows {sorted(widths)}")
                elif bt == "image" and not (b.get("src") or "").strip():
                    issues["MED"].append(f"{tag}: image #{bi} empty src")
                elif bt not in ("text", "image", "table"):
                    issues["LOW"].append(f"{tag}: unknown block type '{bt}' at #{bi}")

            for k in (q.get("wrongWhy") or {}):
                if k not in letters: issues["LOW"].append(f"{tag}: wrongWhy key '{k}' not a choice")
                elif k == correct: issues["LOW"].append(f"{tag}: wrongWhy explains the correct letter")

    for n, occ in stem_index.items():
        if len(occ) > 1:
            issues["LOW"].append(f"duplicate stem across {len(occ)}: {', '.join(occ)}")

    print("=" * 60)
    print(f"Pre-load QA  —  {total} questions across {len(per_file)} files")
    print("=" * 60)
    for f, n in per_file.items(): print(f"  {f:22s} {n:4d}")
    print("-" * 60)
    order = ["ERROR", "HIGH", "MED", "LOW"]
    counts = {k: len(issues.get(k, [])) for k in order}
    print("Findings: " + " | ".join(f"{k} {counts[k]}" for k in order))
    print("-" * 60)
    for sev in order:
        for msg in issues.get(sev, []):
            print(f"[{sev}] {msg}")
    if sum(counts.values()) == 0:
        print("No defects. Safe to load.")
    blocking = counts["ERROR"] + counts["HIGH"]
    return 1 if blocking else 0

if __name__ == "__main__":
    sys.exit(main())

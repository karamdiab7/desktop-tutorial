#!/usr/bin/env python3
"""
Flag duplicate / near-duplicate questions.

Usage:
  python dedupe_mcq.py batch.admin.json [--existing existing.json] [--threshold 0.9]

Detects:
  - within the batch: the same question appearing twice;
  - against --existing: questions that match ones already imported (e.g. an
    export of public.questions as [{"id","stem","choices"}...]).

Matching uses the normalized stem plus the set of option texts, so wording/space
differences and reordered options still match. Reports duplicate groups; it does
NOT delete anything — you decide what to drop.
"""
import argparse, json, re, difflib


def norm(s):
    return re.sub(r'\s+', ' ', (s or '')).strip().lower()


def sig(q):
    stem = norm(q.get("stem", ""))
    choices = " | ".join(sorted(norm(c.get("text", "")) for c in q.get("choices", [])))
    return stem, choices


def score(a, b):
    """Blend stem similarity with option-set similarity."""
    (sa, ca), (sb, cb) = a, b
    if not sa or not sb:
        return 0.0
    stem_r = 1.0 if sa == sb else difflib.SequenceMatcher(None, sa, sb).ratio()
    ch_r = 1.0 if ca == cb else difflib.SequenceMatcher(None, ca, cb).ratio()
    return 0.7 * stem_r + 0.3 * ch_r


def label(q):
    return q.get("_source") or q.get("id") or "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("--existing")
    ap.add_argument("--threshold", type=float, default=0.9)
    args = ap.parse_args()

    batch = json.load(open(args.json))
    sigs = [(label(q), sig(q), q) for q in batch]

    within = []
    for a in range(len(sigs)):
        for b in range(a + 1, len(sigs)):
            s = score(sigs[a][1], sigs[b][1])
            if s >= args.threshold:
                within.append((sigs[a][0], sigs[b][0], round(s, 3)))

    against = []
    if args.existing:
        ex = json.load(open(args.existing))
        ex_sigs = [(e.get("id", "?"), sig(e)) for e in ex]
        for lbl, sg, _ in sigs:
            for eid, esg in ex_sigs:
                s = score(sg, esg)
                if s >= args.threshold:
                    against.append((lbl, eid, round(s, 3)))

    print(f"\n{'='*60}\n  DUPLICATE CHECK  ({len(batch)} in batch)\n{'='*60}")
    print(f"  within-batch duplicate pairs : {len(within)}")
    if args.existing:
        print(f"  already-in-database matches  : {len(against)}")

    if within:
        print("\n-- WITHIN THIS BATCH (same question twice) --")
        for a, b, s in within:
            print(f"  {a}  ==  {b}   (similarity {s:.0%})")
    if against:
        print("\n-- ALREADY IN DATABASE (skip these) --")
        for lbl, eid, s in against:
            print(f"  {lbl}  ==  db:{eid}   (similarity {s:.0%})")
    if not within and not against:
        print("\n  No duplicates found.")
    print()


if __name__ == "__main__":
    main()

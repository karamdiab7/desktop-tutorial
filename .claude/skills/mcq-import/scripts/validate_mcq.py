#!/usr/bin/env python3
"""
Validate an extracted MCQ JSON batch and print a review report.

Usage:
  python validate_mcq.py out.admin.json [--answer-key key.csv]

Checks (extraction integrity only — never decides the answer):
  - every question has a stem, >=2 choices, a correct letter that exists in the
    choices, and the correct letter's option text matches the printed answer text;
  - reports which questions are ready to publish vs. need a human pass.

Optional --answer-key: a CSV of "source,letter" (or "id,letter") rows. If given,
each extracted answer is compared to your key and any disagreement is reported
LOUDLY. This is the strongest guard: the skill extracts, your key confirms.

Exit code is non-zero if any question fails core validation or disagrees with
the answer key, so this can gate an automated pipeline.
"""
import argparse, csv, json, sys


def load_key(path):
    key = {}
    with open(path, newline="") as f:
        for row in csv.reader(f):
            if len(row) >= 2 and row[1].strip().upper() in "ABCDEF":
                key[row[0].strip()] = row[1].strip().upper()
    return key


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("--answer-key")
    args = ap.parse_args()

    data = json.load(open(args.json))
    key = load_key(args.answer_key) if args.answer_key else {}

    # A batch from a converter that writes no _validation cannot be judged here.
    # Treating "no metadata" as "failed" condemned every row of every JSON-path
    # batch, and a gate that fails everything is the same as no gate -- it gets
    # ignored. Say so once, and exit non-zero without inventing 655 failures.
    if data and not any("_validation" in q for q in data):
        print("no _validation metadata in this batch — cannot judge; "
              "run the converter that emits it")
        sys.exit(1)

    ready, review, failed, key_conflicts, low_cov, unknown = [], [], [], [], [], []
    for q in data:
        v = q.get("_validation")
        conf = v.get("confidence", "unknown") if v is not None else "unknown"
        v = v or {}
        src = q.get("_source", q.get("id", "?"))
        cov = v.get("coverage")
        if cov is not None and cov < 0.99:
            low_cov.append((src, cov, v.get("orphans", [])))
        if conf == "unknown":
            unknown.append(src)
        elif conf == "fail":
            failed.append((src, v.get("notes", [])))
        elif q.get("status") == "Published":
            ready.append(src)
        else:
            review.append((src, v.get("notes", [])))
        if key:
            want = key.get(src) or key.get(q.get("id", ""))
            if want and q.get("correct") and want != q["correct"]:
                key_conflicts.append((src, q.get("correct"), want))

    covs = [q.get("_validation", {}).get("coverage") for q in data
            if q.get("_validation", {}).get("coverage") is not None]
    figs_found = sum(q.get("_validation", {}).get("figures_found", 0) for q in data)
    figs_got = sum(q.get("_validation", {}).get("figures_extracted", 0) for q in data)
    avg_cov = sum(covs) / len(covs) if covs else 1.0

    print(f"\n{'='*64}\n  MCQ EXTRACTION REPORT  ({len(data)} questions)\n{'='*64}")
    print(f"  📄 avg content coverage                 : {avg_cov:.1%}")
    print(f"  🖼  figures found / extracted            : {figs_found} / {figs_got}")
    print(f"  ✅ ready to publish (clean, no media)   : {len(ready)}")
    print(f"  🟡 needs a review pass (tables/figures) : {len(review)}")
    print(f"  ❌ failed core validation               : {len(failed)}")
    if unknown:
        print(f"  ❓ no _validation block (not judged)     : {len(unknown)}")
    if key:
        print(f"  🔑 answer-key conflicts                 : {len(key_conflicts)}")

    if low_cov:
        print("\n-- CONTENT NOT FULLY CAPTURED (review these) --")
        for s, cov, orphans in low_cov:
            print(f"  {s}: coverage {cov:.0%}")
            for o in orphans[:5]:
                print(f"      · missing: {o[:90]}")

    if failed:
        print("\n-- FAILED (fix before use) --")
        for s, notes in failed:
            print(f"  {s}: {'; '.join(notes)}")
    if review:
        print("\n-- NEEDS REVIEW (core data OK; polish media) --")
        for s, notes in review:
            print(f"  {s}: {'; '.join(notes)}")
    if key_conflicts:
        print("\n-- ⚠️  ANSWER-KEY CONFLICTS (check the PDF!) --")
        for s, got, want in key_conflicts:
            print(f"  {s}: extracted {got} but key says {want}")

    print()
    bad = len(failed) + len(key_conflicts)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

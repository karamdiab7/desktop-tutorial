#!/usr/bin/env python3
"""Keep one copy of any question that was captured under more than one topic.

Question ids are "mcq-" + the MCQology source id, and id is the primary key in
public.questions. The same question appearing in two topic sessions therefore
does not collide loudly on import -- the second row overwrites the first, and
whichever topic imported earlier loses the question with no error at all.

Suffixing the id per topic would "fix" the overwrite by putting the same
question in the bank twice: counted twice in coverage, allocated twice by Create
Test, and shown twice to a student working both topics. So one copy is kept.

Which copy, in order:
  1. the one whose `correct` is non-empty, if exactly one has it;
  2. else the one with more explanation blocks;
  3. else the one with the longer explanation text;
  4. else report it and stop -- do not guess.

Dry run by default; pass --apply to rewrite the files.
"""
import argparse, json, os, sys

COURSES = os.path.join("data", "courses")
FILENAME = "questions.admin.json"


def expl_len(q):
    return sum(len((b.get("value") or "") + (b.get("caption") or ""))
               for b in q.get("explanationBlocks", []))


def pick(copies, prefer=()):
    """copies: list of (topic_slug, question). Returns (winner_slug, reason).

    `prefer` is a topic-slug priority order used only as a LAST resort, after
    the content rules below have all tied. It exists because copies of the same
    question are usually byte-identical apart from the topic folder their figure
    was uploaded into, so no content rule can separate them and the choice is
    editorial: which topic should list the question.
    """
    answered = [c for c in copies if (c[1].get("correct") or "").strip()]
    if len(answered) == 1:
        return answered[0][0], "only copy with a correct answer"

    pool = answered or copies
    by_blocks = sorted(pool, key=lambda c: len(c[1].get("explanationBlocks", [])),
                       reverse=True)
    if (len(by_blocks) > 1 and
            len(by_blocks[0][1].get("explanationBlocks", [])) >
            len(by_blocks[1][1].get("explanationBlocks", []))):
        return by_blocks[0][0], "most explanation blocks (%d vs %d)" % (
            len(by_blocks[0][1].get("explanationBlocks", [])),
            len(by_blocks[1][1].get("explanationBlocks", [])))

    by_text = sorted(pool, key=lambda c: expl_len(c[1]), reverse=True)
    if len(by_text) > 1 and expl_len(by_text[0][1]) > expl_len(by_text[1][1]):
        return by_text[0][0], "longest explanation (%d vs %d chars)" % (
            expl_len(by_text[0][1]), expl_len(by_text[1][1]))

    if prefer:
        ranked = sorted(pool, key=lambda c: prefer.index(c[0])
                        if c[0] in prefer else len(prefer))
        if len(ranked) == 1 or ranked[0][0] != ranked[1][0]:
            return ranked[0][0], "identical copies; topic priority"

    return None, "tied on every rule"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course", help="course slug under data/courses")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--prefer", default="",
                    help="comma-separated topic slugs, highest priority first; "
                         "used only to break a tie the content rules cannot")
    args = ap.parse_args()
    prefer = tuple(s.strip() for s in args.prefer.split(",") if s.strip())

    cdir = os.path.join(COURSES, args.course)
    if not os.path.isdir(cdir):
        sys.exit("No such course: " + cdir)

    files, where = {}, {}
    for slug in sorted(os.listdir(cdir)):
        p = os.path.join(cdir, slug, FILENAME)
        if not os.path.isfile(p):
            continue
        files[slug] = json.load(open(p, encoding="utf-8"))
        for q in files[slug]:
            where.setdefault(q["id"], []).append((slug, q))

    dupes = {qid: c for qid, c in where.items() if len(c) > 1}
    if not dupes:
        print("no question id appears in more than one topic")
        return

    print("%-10s | %-32s | %-32s | %-38s | %s"
          % ("id", "kept in", "removed from", "reason", "stem"))
    print("-" * 190)
    drop, stuck = {}, []
    for qid in sorted(dupes):
        copies = dupes[qid]
        winner, reason = pick(copies, prefer)
        stem = (copies[0][1].get("stem") or "").replace("\n", " ")[:80]
        if winner is None:
            stuck.append(qid)
            print("%-10s | %-32s | %-32s | %-38s | %s"
                  % (qid, "-- STOPPED --", ", ".join(s for s, _ in copies), reason, stem))
            continue
        losers = [s for s, _ in copies if s != winner]
        for s in losers:
            drop.setdefault(s, set()).add(qid)
        print("%-10s | %-32s | %-32s | %-38s | %s"
              % (qid, winner, ", ".join(losers), reason, stem))

    if stuck:
        sys.exit("\n%d id(s) tied on every rule — resolve by hand, nothing written."
                 % len(stuck))

    print("\n%d duplicate id(s); %d row(s) would be removed"
          % (len(dupes), sum(len(v) for v in drop.values())))
    for slug, ids in sorted(drop.items()):
        print("   %-34s -%d" % (slug, len(ids)))

    if not args.apply:
        print("\ndry run — pass --apply to write")
        return

    for slug, ids in drop.items():
        rows = [q for q in files[slug] if q["id"] not in ids]
        with open(os.path.join(cdir, slug, FILENAME), "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
    total = sum(len(json.load(open(os.path.join(cdir, s, FILENAME), encoding="utf-8")))
                for s in files)
    print("\nwritten. course now holds %d question(s)" % total)


if __name__ == "__main__":
    main()

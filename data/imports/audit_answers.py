#!/usr/bin/env python3
"""Audit every stored answer that did NOT come from options[].is_correct.

Where the source set is_correct, that is the site's own answer and is left
alone. Everywhere else the answer was derived from the explanation, so it is
worth re-deriving independently and comparing:

  LETTER  - the letter printed after "Correct Answer"
  WORDING - the text printed after that letter, matched back to the option list
            by checking which option's exact wording it begins with

Reports:
  AGREE        stored answer == letter == wording        (nothing to do)
  BLANK        no answer stored; what the explanation offers
  LETTER-STALE stored == letter, but the wording names a DIFFERENT option
  MISMATCH     stored disagrees with both signals
"""
import json, os, re, sys
sys.path.insert(0, os.path.join(".claude", "skills", "mcq-import", "scripts"))
import mcqology_json_to_admin as m

src_dir, root = sys.argv[1], sys.argv[2]

stored = {}
for slug in sorted(os.listdir(root)):
    p = os.path.join(root, slug, "questions.admin.json")
    if not os.path.isfile(p):
        continue
    for q in json.load(open(p, encoding="utf-8")):
        stored[str(q["_src_id"])] = (slug, q)

HDR = re.compile(r"correct\s+answer", re.I)


def toks(s):
    return re.findall(r"[a-z0-9]+", (s or "").lower())


rows, seen = [], set()
for f in sorted(os.listdir(src_dir)):
    if not f.lower().endswith(".json"):
        continue
    for q in json.load(open(os.path.join(src_dir, f), encoding="utf-8")).get("data", []):
        sid = str(q.get("id"))
        if sid in seen or sid not in stored:
            continue
        seen.add(sid)
        opts = q.get("options", [])
        if any(o.get("is_correct") for o in opts):
            continue                      # the site's own answer — authoritative
        slug, row = stored[sid]
        choices = row["choices"]
        letters = [c["letter"] for c in choices]

        text = m.html_to_text(q.get("explanation", "") or "")
        hit = HDR.search(text)
        letter, after = None, []
        if hit:
            window = text[hit.end():hit.end() + 400]
            lm = m.LETTER_TEXT_RE.search(window)
            if lm:
                letter = lm.group(1).upper()
                after = toks(lm.group(2))

        wording, best = None, 0
        for c in choices:
            ct = toks(c["text"])
            if ct and after[:len(ct)] == ct and len(ct) > best:
                wording, best = c["letter"], len(ct)

        cur = (row.get("correct") or "").strip()
        if not cur:
            verdict = "BLANK"
        elif letter == cur and (wording is None or wording == cur):
            verdict = "AGREE"
        elif wording and wording != cur:
            verdict = "LETTER-STALE" if letter == cur else "MISMATCH"
        elif letter and letter != cur:
            verdict = "MISMATCH"
        else:
            verdict = "AGREE"

        rows.append((verdict, slug, row["id"], cur, letter, wording,
                     len(letters), (row.get("stem") or "").replace("\n", " ")[:52],
                     row.get("_answer_from", "")))

from collections import Counter
print("questions whose answer did NOT come from is_correct:", len(rows))
for k, v in Counter(r[0] for r in rows).most_common():
    print("  %-13s %d" % (k, v))

for want in ("MISMATCH", "LETTER-STALE", "BLANK"):
    hits = [r for r in rows if r[0] == want]
    if not hits:
        continue
    print("\n" + "=" * 78 + "\n%s (%d)\n" % (want, len(hits)) + "=" * 78)
    for v, slug, qid, cur, letter, wording, n, stem, src in hits:
        print("%-11s %-26s stored=%-3s expl-letter=%-3s wording->%-3s  (%d choices)"
              % (qid, slug, cur or "-", letter or "-", wording or "-", n))
        print("      %s" % stem)
        if src:
            print("      from: %s" % src[:96])

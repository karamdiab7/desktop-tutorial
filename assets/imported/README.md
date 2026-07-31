# `assets/imported/` — question figures, one folder per course

Mirrors [`data/courses/`](../../data/courses/README.md): course, then topic.

```
assets/imported/
  storage-keys.json                     ← read this before renaming anything
  internal-medicine/
    cardiology/            54
    gastrointestinal/      44
    infectious-disease/    20
    nephrology/            22
    others/                 7
    respiratory/           36
    rheumatology/          47
  _work/                    2            figures for the archived sample set
```

## `storage-keys.json` — why it exists, and why it must not be deleted

These figures are already hosted on Supabase Storage, and every question in the
live database points at those URLs. The object keys were minted from the **old
flat layout** — `cardiology/x.png`, `infectious_v2/y.png` — before this folder
had a course level or consistent slugs.

So a file's path here no longer matches its object key. `storage-keys.json` maps
the two:

```json
"internal-medicine/cardiology/0a3ff95c09b553d7.png": "cardiology/0a3ff95c09b553d7.png"
```

`upload_images.py` resolves through it. Without it, a re-run would upload ~230
duplicate objects under the new paths while every question kept pointing at the
originals — no error, just a silently doubled bucket and a growing bill.

**A figure that is not listed takes a key matching its path.** That is the rule
for everything new, so the map only ever covers the pre-existing set and stops
growing.

If you move a file inside this folder, update its entry. If you add one, do
nothing.

## What changed, and what did not

- Topic folders were renamed to match the `data/courses/` slugs: `gi` →
  `gastrointestinal`, `infectious` + `infectious_v2` → `infectious-disease`
  (merged; no filename collisions). Every `src` in the question files was
  rewritten to match, and all 199 references were verified to resolve.
- **`data/imports/assets/` was deleted.** It held a byte-identical duplicate of
  228 of these files. Two copies with "one wins on collision" resolution is a
  bug waiting to happen, and it doubled the repo's binary weight for nothing.
- Object keys in Supabase Storage were **not** touched, which is the whole point
  of the map above.

## Are these files still needed?

They are the archive. The live site serves figures from Storage, and new imports
embed their figures in the session JSON and upload directly — so nothing here is
on the serving path. Keep them as the record of what was uploaded and the means
to rebuild the bucket if it is ever lost.

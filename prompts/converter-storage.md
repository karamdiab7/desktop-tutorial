# Converter one-step — emit Supabase Storage URLs

Make the raw→admin converter host photos itself, so the convert→upload flow
carries images in one step (no separate `upload_images.py` run). Self-contained.

## Why
The browser-side image upload + the one-time migration are already done
(commit 3081bbd): the `question-images` Storage bucket exists (public-read,
admin-only write), `RecallAuth.uploadImage()` works, and the Admin Console +
Question Import pages upload base64/local images at edit/publish time. The one
remaining gap is the **Python converter** (`mcqology_json_to_admin.py`, the
`mcq-import` skill): it still decodes base64 to files and writes RELATIVE
`assets/imported/...` paths into the admin file. So a freshly converted admin
file's photos only work if you also run `upload_images.py` afterward.

## What to change
In `mcqology_json_to_admin.py` (mcq-import skill), instead of writing each
decoded image to `assets/imported/` and emitting a relative path:
- upload the decoded image bytes to the `question-images` bucket
  (path `<topic>/<sha>.<ext>`, skip if it already exists), and
- write the resulting Storage PUBLIC URL into the admin file as the image src
  (both `questions.image` and `explanation_blocks` image blocks).
Base64 still gets stripped (keeps the admin file small) — the pointer just
becomes a real hosted URL instead of a local path. Read Supabase creds
(service role key) from env (`SUPABASE_SERVICE_KEY`), never hard-code. Keep a
`--local` fallback flag that preserves the old `assets/imported/` behavior for
offline runs, but default to Storage.

## Verify
Convert a small raw JSON with the updated converter and confirm the admin file
it produces contains Storage URLs (no relative paths, no base64), and the photos
are actually in the bucket. Then uploading that admin file through the website
shows the photos immediately with no separate step. Commit + push.

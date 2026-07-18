# Prompt files — how to use

These are ready-to-run task briefs for a Claude Code session, saved as files so
you never have to paste long multi-line prompts into the terminal (newlines get
treated as Enter and break the paste). To run one, just say:

```
Read prompts/<name>.md and do everything in it.
```

## Not-yet-done (in suggested order)
- **fixes.md** — three live-testing fixes: Question Bank resume-grading + Save-to-list
  bugs, admin enrollment (grant/revoke a subject to a user), and a full
  Course/Subject manager (info + manual sort order).
- **converter-storage.md** — make the raw→admin converter emit Supabase Storage
  URLs, so convert→upload carries photos in one step.
- **graph-figures.md** — add the ~230 question figures to the graphify graph via a
  vision pass (do the 3-image cost test first; low priority).

## Also outstanding (no prompt file needed)
- 7 external question images can't be auto-rehosted (osmosis/AHA/Facebook 403).
  Fix by hand in the Admin Console via ID search: mcq-8013, mcq-11376, mcq-6450,
  mcq-53232 (Facebook, likely gone), mcq-6370, mcq-8029, mcq-53259. Consider
  replacing with owned/licensed figures (copyright).
- Rotate the Supabase service_role key (it was shown on screen).

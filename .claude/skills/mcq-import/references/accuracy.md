# Accuracy contract

The skill **extracts** what the PDF already states. It never answers, scores, or
infers a correct option. Everything below is about *faithful extraction*, not
about deciding medicine.

## What is fully automated (and validated)
- **Stem** — the vignette + lead-in question.
- **Choices** — options A–E, exactly as printed.
- **Correct answer** — read **verbatim** from the PDF's own `Correct Answer:` line.
- **Explanation text** — the prose paragraphs.
- **Why-wrong** — the per-option items under "Why the other options are incorrect".

## Extraction-integrity checks (never re-answer)
For every question the extractor confirms:
1. a non-empty stem exists;
2. at least 2 choices were parsed, letters contiguous from A;
3. a correct letter was found on the explicit `Correct Answer:` line;
4. that letter exists among the parsed choices;
5. the letter's **option text lines up with the answer text printed after it**
   (tolerant of abbreviations, e.g. choice "SLE" vs answer "SLE (Systemic Lupus
   Erythematosus)").

If any of 1–5 fails, the question is marked `status: "Draft"` with a note. The
skill never overrides the PDF's stated answer — a failure just means "a human
should look", never "the skill picked a different answer".

## Completeness / coverage check (the main validation)
"Validate" here means **prove nothing from the PDF was dropped** — not judge the
answer. After extraction the skill:
- builds a normalized blob of everything it captured (stem + choices + answer +
  every explanation paragraph + table text + why-wrong);
- walks every meaningful line of the source PDF (excluding site chrome, the
  echoed answer line, and section headers) and checks it is represented;
- reports a **content-coverage %** and lists any **orphan lines** it could not
  account for, so a leftover paragraph or table row is caught immediately;
- counts **figures found vs figures extracted** and fails if any image did not
  come out.

On the 5 reference PDFs this reports **100% coverage, 6/6 figures**. Any question
below 100% is listed with its missing lines for review.

## Strongest guard: your answer key
If you provide a CSV answer key (`source,letter` or `id,letter`),
`validate_mcq.py --answer-key key.csv` compares every extracted answer to your
key and reports conflicts loudly, exiting non-zero. Extract + your key = double
confirmation.

## What is flagged for a human pass (not auto-published)
These are extras that make a question look nice but are error-prone to
reconstruct automatically, so the skill **detects and preserves** them but does
not fabricate structure:
- **Comparison tables** — their text is kept inside the explanation so nothing is
  lost; a `table present` flag tells you to format it as a `{type:"table"}` block.
- **Figures** — every embedded image above the site-chrome size threshold
  (min side ≥ 160 px) is saved as a *candidate* and listed under `_media.figure_candidates`
  for you to verify relevance and attach with a caption.

Any question with a detected table or figure stays `status: "Draft"` until
reviewed (pass `--publish-media` to override once you trust the batch).

## Known limitations
- Tuned to the **MCQology "Finish & review"** export layout. A different export
  style or a **scanned/image-only** question (no selectable text) will parse
  poorly — those come back as `Draft` with notes, never silently wrong.
- Table structure is intentionally **not** auto-built (PyMuPDF over-detects the
  choice grid and prose as "tables" on these pages).
- Multi-question single PDFs are not split automatically; export one question per
  PDF, or the whole session as one PDF and tell me it's multi so I can split it.

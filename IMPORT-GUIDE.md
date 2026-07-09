# 777Uni — Bulk Question Import Guide

Two things this covers: (1) how to turn your screenshots into a precise, bulk-importable
question set, and (2) what it takes to make this a fully functional website.

---

## 1. Bulk-importing questions from screenshots

Screenshots are images — they can't be imported as data. The reliable pipeline is:

**Screenshot → structured JSON (one object per question) → upload to the import screen → map → publish.**

### 1a. The exact question schema

Every question must become one JSON object in this exact shape (this matches what the
Question Bank and Saved reader already render, so imported questions behave identically):

```json
{
  "id": "auto-or-your-code",
  "subject": "Cardiovascular System",
  "topic": "Arrhythmias",
  "stem": "A 67-year-old man presents with ... (the clinical vignette)",
  "question": "Which of the following is the most likely rhythm?",
  "choices": [
    { "text": "Atrial fibrillation", "correct": true },
    { "text": "Atrial flutter", "correct": false },
    { "text": "Sinus arrhythmia", "correct": false },
    { "text": "Ventricular tachycardia", "correct": false }
  ],
  "explanation": [
    "First paragraph of the explanation.",
    "Second paragraph (optional — use an array so long explanations stay readable)."
  ],
  "whyNot": "Atrial flutter shows sawtooth waves; sinus arrhythmia has normal P waves; VT is broad-complex.",
  "stemImage": "https://.../ecg-strip.png",
  "explanationImages": ["https://.../labelled-ecg.png"],
  "source": "2023 Final · Paper II · Q17"
}
```

Field rules:
- **exactly one** choice has `"correct": true`.
- `explanation` is an **array of paragraphs** (can be one item).
- `whyNot` is the "why the other options are wrong" text (shown as its own section).
- `stemImage` / `explanationImages` are **URLs** — see 1c about images.
- `subject` + `topic` decide where the question files. Use the same subject names as the
  Admin Console (Cardiovascular System, Respiratory System, …) so mapping is automatic.

A full import file is just an array: `[ {question1}, {question2}, ... ]`.

### 1b. Turning a screenshot into that JSON (the actual workflow)

For each screenshot (or batch), give an AI vision model (e.g. Claude) this instruction:

> "Read this exam-question screenshot and output ONE JSON object in this schema: {paste the
> schema above}. Put the vignette in `stem`, the lead-in line in `question`, every option in
> `choices` with the correct one marked `correct:true`, the explanation split into paragraphs
> in `explanation`, the 'why other choices are wrong' text in `whyNot`. If a figure is present,
> leave `stemImage` as an empty string and I'll add the URL. Subject: Cardiovascular System."

Then collect all the objects into one `[...]` array file. Do it in batches (20–50 at a time)
so you can eyeball the output before it goes near the bank. **Always spot-check the
`correct` flag** — that's the one field an OCR/vision pass can get wrong, and it's the field
that matters most.

Tip: keep a plain-text "answer key" column in your source if you have one, and paste it
alongside the screenshot — it lets the model cross-check the correct answer instead of
inferring it from the explanation.

### 1c. The images that support explanations

This is the part people miss. The image *inside* a screenshot is pixels — to show it in the
app it must live at a real URL. Two options:

1. **Host the figures** (recommended for a real site): crop each figure out, upload to image
   storage (Supabase Storage / Cloudflare R2 / S3), and paste the resulting URL into
   `stemImage` / `explanationImages`. Multiple images per explanation are supported —
   `explanationImages` is an array.
2. **Embed as base64** (fine for a quick demo, bad at scale): a data URI works as the URL but
   bloats the file — don't do this for thousands of questions.

The Admin Console question editor already lets you place multiple explanation images and
reorder them, so after import you can fine-tune image placement per question by hand.

### 1d. Loading the file

On the **Import questions** screen: Source → "Upload a file" (accepts JSON/CSV) → drop your
array file → **Map categories** (confirm each group's subject/topic) → **Review & publish**.
Right now the screen is a front-end demo (it doesn't yet parse a real file — see section 2),
but the flow and the schema above are exactly what the backend will consume.

---

## 2. Making this a fully functional website

Today the whole site is a **front-end prototype**: every "save" writes to the browser's
`localStorage` under `recall-*` keys. That's why it works on your machine but nothing is
shared between users and nothing survives a different device. To make it a real product you
add three things — a database, authentication, and file storage — plus payments.

### The path (in order)

1. **Backend-as-a-service: Supabase** (easiest first backend). Gives you a Postgres database,
   user accounts with roles (student / creator / admin), and file storage for lecture videos
   and question images — all without writing a server.
2. **Create the tables.** `HANDOFF.md` in this project already lists the full schema
   (questions, subjects, topics, enrollments, attempts, saved_questions, users, lectures…).
   The `questions` table columns map 1:1 to the JSON schema in section 1a.
3. **Swap localStorage for real queries.** Everywhere the app currently does
   `localStorage.getItem('recall-…')`, it instead reads/writes Supabase. `HANDOFF.md`
   documents every key and its data shape so this is mechanical, not guesswork.
4. **Real bulk import.** The import screen calls a small server function that parses your
   uploaded JSON array and inserts each object as a `questions` row — the schema in 1a is
   what it expects.
5. **Image hosting** for `stemImage` / `explanationImages` → Supabase Storage bucket.
6. **Payments: Stripe** for the per-subject subscriptions the Payment page already designs
   (monthly/weekly, bundle discount).
7. **Video protection** for lectures → Mux or Cloudflare Stream (watermarking, expiring
   links, device limits — already designed into the player).

### Who does the wiring

This build environment produces the front-end (the `.dc.html` files). The backend wiring is
a coding job best done in **Claude Code** (or by a developer): open this project there, hand
it `HANDOFF.md` + this guide, and ask it to "set up Supabase with the schema in HANDOFF.md,
add auth with student/creator/admin roles, and wire the import screen to insert questions
from an uploaded JSON array." That's a realistic first milestone.

### Security note
Client-side role checks (`recall-role`) are demo-only — anyone can edit them in devtools.
Admin/creator gating and the free-question trial limit **must** be enforced server-side
(Supabase Row-Level-Security policies) before launch. This is called out in `HANDOFF.md` too.

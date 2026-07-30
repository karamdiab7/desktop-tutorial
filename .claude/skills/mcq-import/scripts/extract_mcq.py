#!/usr/bin/env python3
"""
Extract MCQology "Finish & review" question PDFs into the 777Uni admin question
schema, with built-in accuracy validation.

Usage:
  python extract_mcq.py --subject "Internal Medicine" --topic "Rheumatology" \
      --assets assets/imported --out out.admin.json PDF [PDF ...]

Design goal: HIGH ACCURACY on the exam-critical fields, never guessing.
  Fully automated + validated:  stem, choices, correct answer, explanation text,
                                per-option "why wrong".
  Flagged for a human polish (NOT auto-published):  comparison tables and figures
                                — their text is preserved so nothing is lost, but
                                structure/relevance is left to a quick review.

Accuracy rules (see references/accuracy.md):
  - correct answer is read ONLY from the PDF's explicit "Correct Answer:" line;
  - it is independently cross-checked against the printed option text;
  - any core failure (no stem / <2 choices / no correct letter / letter not in
    choices / answer-text points at a different option) -> status="Draft";
  - questions with detected tables/figures -> status="Draft" (needs formatting),
    unless --publish-media is passed.
"""
import argparse, json, os, re, sys, difflib

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF is required:  pip install pymupdf")

LETTERS = "ABCDEF"
PERCENT_RE = re.compile(r'^\d{1,3}(?:\.\d+)?%$')
TIMER_RE = re.compile(r'^\d{1,2}:\d{2}$')
PROGRESS_RE = re.compile(r'^\d+\s*/\s*\d+$')
DATESTAMP_RE = re.compile(r'^\d{1,2}/\d{1,2}/\d{2,4},?\s')
URL_RE = re.compile(r'^https?://')
INT_RE = re.compile(r'^-?\d+$')
ANSWER_LINE_RE = re.compile(r'^\(?([A-Fa-f])\)?[\.\):]\s*(.*)$')
WHYNOT_HDR_RE = re.compile(r'why\s+(the\s+)?other\s+(options?|answers?|choices?)\s+are\s+incorrect', re.I)
WHYNOT_ITEM_RE = re.compile(r'^\(?([A-Fa-f])[\.\)]\s+(.*)$')  # "A) ...", "(A) ...", or "A. ..."

# ---- bold capture -----------------------------------------------------------
# MCQology prints the key term of an explanation in BOLD, and that emphasis is
# teaching content: it is what the student's eye is meant to land on. PyMuPDF's
# plain get_text() throws the font away, so we walk the span dict as well and
# re-attach the emphasis as Markdown-style **markers** inside the stored string.
# shell.js (RecallText.runs) turns those markers back into weighted text.
#
# The markers are attached ONLY to explanation prose. Every structural rule
# below (choice letters, "Correct Answer:", percentages) keeps reading the
# plain lines, so parsing behaviour is byte-for-byte what it was before.
BOLD_FLAG = 1 << 4          # PyMuPDF span flag bit 4 == bold
BOLD_FONT_RE = re.compile(r'bold|black|heavy|semibold', re.I)
MARKED_RE = re.compile(r'\*\*([^*]+)\*\*')


def span_is_bold(span):
    if span.get("flags", 0) & BOLD_FLAG:
        return True
    return bool(BOLD_FONT_RE.search(span.get("font") or ""))


def unmark(s):
    # second pass: a stray, unpaired '**' is emphasis noise, not content —
    # it must never reach a student's screen
    return MARKED_RE.sub(r'\1', s or '').replace('**', '')


def balanced(s):
    """Guard: never emit a half-open marker. If the count of '**' is odd the
    string came out of an edge case (bold spanning a line break, a stray
    asterisk in the source), so we drop the emphasis rather than ship text
    with a visible '**' in it."""
    return (s or '').count('**') % 2 == 0


def rich_lines(page):
    """The page's lines twice over: (plain, marked). Same length, same order.

    The dict walk yields the same lines as get_text() minus the blank
    separators plain text inserts between blocks, so we align by content and
    fall back to the plain line whenever the two disagree. Bold is a bonus —
    it must never be able to change what text gets extracted."""
    plain = page.get_text().split("\n")
    marked = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:            # 0 == text block
            continue
        for line in block.get("lines", []):
            buf = []
            for sp in line.get("spans", []):
                t = sp.get("text", "")
                if not t:
                    continue
                if span_is_bold(sp) and t.strip() and "*" not in t:
                    lead = t[:len(t) - len(t.lstrip())]
                    trail = t[len(t.rstrip()):]
                    buf.append(lead + "**" + t.strip() + "**" + trail)
                else:
                    buf.append(t)
            marked.append("".join(buf))

    out, j = [], 0
    for p in plain:
        if not p.strip():
            out.append(p)
            continue
        while j < len(marked) and not marked[j].strip():
            j += 1
        if j < len(marked) and unmark(marked[j]).strip() == p.strip() and balanced(marked[j]):
            out.append(marked[j])
        else:
            out.append(p)                      # disagreement -> plain wins
        j += 1
    return plain, out


def _tighten(mo):
    """Push padding whitespace outside the emphasis: '** term **' -> ' **term** '."""
    inner = mo.group(1)
    if not inner.strip():
        return inner
    return (inner[:len(inner) - len(inner.lstrip())] + '**' + inner.strip()
            + '**' + inner[len(inner.rstrip()):])


def tidy_markers(s):
    """Merge '**a** **b**' into '**a b**', drop empty pairs and keep whitespace
    outside the emphasis, so a phrase typeset as several bold spans reads as one
    bold phrase."""
    s = re.sub(r'\*\*(\s*)\*\*', r'\1', s or '')
    if not balanced(s):
        return s.replace('**', '')
    return re.sub(r'[ \t]{2,}', ' ', MARKED_RE.sub(_tighten, s)).strip()


CHROME_EXACT = {
    "finish & review", "auto", "aa", "tutor", "explanation", "ask the tutor",
    "discuss", "improve", "save as flashcard", "next question", "note",
    "write your note here…", "write your note here...", "navigator",
    "correct", "incorrect", "unanswered", "flagged", "k",
}
CHROME_CONTAINS = ("majors bundle", "question session", "mcqology.com")


DISCUSS_RE = re.compile(r'^discuss\s*\(\d+\)$', re.I)   # "Discuss (0)" comment-count button


def is_chrome(line):
    s = line.strip()
    if not s:
        return True
    low = s.lower()
    if low in CHROME_EXACT or any(c in low for c in CHROME_CONTAINS):
        return True
    if DISCUSS_RE.match(s):
        return True
    if (PERCENT_RE.match(s) or TIMER_RE.match(s) or PROGRESS_RE.match(s)
            or DATESTAMP_RE.match(s) or URL_RE.match(s) or INT_RE.match(s)):
        return True
    if re.match(r'^\d+\s+questions$', low):
        return True
    return False


def norm(s):
    return re.sub(r'\s+', ' ', (s or '')).strip().lower()


def match_score(choice, answer):
    """Robust similarity that tolerates abbreviations (e.g. 'SLE' vs
    'SLE (Systemic Lupus Erythematosus)')."""
    nc, na = norm(choice), norm(answer)
    if not nc or not na:
        return 0.0
    if nc in na or na in nc:
        return 1.0
    tc, ta = set(nc.split()), set(na.split())
    jac = len(tc & ta) / len(tc | ta) if (tc | ta) else 0.0
    return max(difflib.SequenceMatcher(None, nc, na).ratio(), jac)


def detect_media(doc, ca_page, explanation_text):
    """Return (has_table, figure_candidates). Conservative: we only report
    presence for a human to confirm, never trust the extracted structure."""
    expl_norm = norm(explanation_text)
    has_table = False
    for pi in range(max(ca_page, 0), doc.page_count):
        page = doc[pi]
        try:
            found = page.find_tables()
        except Exception:
            found = None
        for t in (getattr(found, "tables", []) if found else []):
            rows = [[(c or "").strip() for c in r] for r in t.extract()
                    if any((c or "").strip() for c in r)]
            if len(rows) < 2 or len(rows[0]) < 2:
                continue
            flat = " ".join(" ".join(r) for r in rows)
            if "%" in flat:                       # choice grid / stats
                continue
            # skip "tables" that are really the explanation prose re-detected
            if norm(flat)[:80] and norm(flat)[:80] in expl_norm:
                continue
            multiword = sum(1 for r in rows for c in r if len(c.split()) >= 2)
            if multiword >= max(3, len(rows)):    # real comparison table
                has_table = True
                break
        if has_table:
            break

    figs = []
    seen = set()
    for page in doc:
        for img in page.get_images(full=True):
            xref = img[0]
            if xref in seen:
                continue
            seen.add(xref)
            try:
                pix = fitz.Pixmap(doc, xref)
            except Exception:
                continue
            if min(pix.width, pix.height) >= 160:
                figs.append((xref, pix.width, pix.height))
    return has_table, figs


def save_figures(doc, figs, out_dir, stem_id):
    paths = []
    for n, (xref, w, h) in enumerate(figs, 1):
        try:
            pix = fitz.Pixmap(doc, xref)
            if pix.n > 4:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            os.makedirs(out_dir, exist_ok=True)
            fname = f"{stem_id}-fig{n}.png"
            pix.save(os.path.join(out_dir, fname))
            paths.append(os.path.join(out_dir, fname))
        except Exception:
            pass
    return paths


def parse_pdf(path, subject, topic, assets_dir, asset_prefix, publish_media=False):
    doc = fitz.open(path)
    # `lines` drives every parsing rule (unchanged); `rich` is the same text
    # with **bold** markers, used only where prose is stored for the student.
    lines, rich = [], []
    for page in doc:
        pl, rl = rich_lines(page)
        lines.extend(l.rstrip() for l in pl)
        rich.extend(l.rstrip() for l in rl)
    # drop the account-name line (a short line sitting right before "Ask the tutor")
    cleaned, cleaned_rich = [], []
    for i, l in enumerate(lines):
        nxt = next((lines[j].strip() for j in range(i + 1, len(lines)) if lines[j].strip()), "")
        if l.strip() and nxt.lower() == "ask the tutor" and len(l.split()) <= 3:
            continue
        cleaned.append(l)
        cleaned_rich.append(rich[i] if i < len(rich) else l)
    lines, rich = cleaned, cleaned_rich

    correct_idx = next((i for i, l in enumerate(lines)
                        if l.strip().lower().startswith("correct answer")), None)
    whynot_idx = next((i for i, l in enumerate(lines) if WHYNOT_HDR_RE.search(l)), None)
    ca_page = 0
    if correct_idx is not None:
        acc = 0
        for pi, page in enumerate(doc):
            acc += len(page.get_text().split("\n"))
            if acc > correct_idx:
                ca_page = pi
                break

    val = {"confidence": "high", "notes": []}

    # ---- choices (letter ... percentage groups before Correct Answer) ----
    limit = correct_idx if correct_idx is not None else len(lines)
    pct_idxs = [i for i in range(limit) if PERCENT_RE.match(lines[i].strip())]
    choices, prev = {}, -1
    for p in pct_idxs:
        letter_i = next((j for j in range(p - 1, prev, -1)
                         if lines[j].strip() in LETTERS), None)
        if letter_i is None:
            continue
        text = " ".join(x.strip() for x in lines[letter_i + 1:p]
                        if x.strip() and not is_chrome(x))
        if text:
            choices[lines[letter_i].strip()] = text
        prev = p
    ordered = [{"letter": L, "text": choices[L]} for L in LETTERS if L in choices]

    first_choice_i = None
    if ordered:
        first_choice_i = next((i for i in range(limit)
                               if lines[i].strip() == ordered[0]["letter"]), None)

    # ---- stem ----
    stem_end = first_choice_i if first_choice_i is not None else (correct_idx or len(lines))
    parts, blank = [], False
    for l in lines[:stem_end]:
        if l.strip() == "":
            blank = True; continue
        if is_chrome(l):
            continue
        if blank and parts:
            parts.append("\n\n")
        blank = False
        parts.append(l.strip())
    stem = re.sub(r'\s*\n\n\s*', '\n\n', " ".join(parts)).strip()

    # ---- correct answer (explicit line only) ----
    correct, answer_text, answer_line_idx = "", "", None
    if correct_idx is not None:
        for k in range(correct_idx + 1, min(correct_idx + 4, len(lines))):
            m = ANSWER_LINE_RE.match(lines[k].strip())
            if m:
                correct, answer_text, answer_line_idx = m.group(1).upper(), m.group(2).strip(), k
                break

    # ---- explanation paragraphs (table text preserved, not fabricated) ----
    expl_start = (answer_line_idx + 1) if answer_line_idx is not None \
        else ((correct_idx + 1) if correct_idx is not None else stem_end)
    expl_end = whynot_idx if whynot_idx is not None else len(lines)
    paras, buf = [], []
    def flush():
        if buf:
            paras.append(tidy_markers(" ".join(buf).strip())); buf.clear()
    for i in range(expl_start, expl_end):
        s = lines[i].strip()
        if s == "":
            flush(); continue
        if is_chrome(s) or s == answer_text:
            continue
        buf.append((rich[i] if i < len(rich) else lines[i]).strip())
    flush()
    paras = [p for p in paras if len(unmark(p)) > 2]

    # ---- why-not ----
    wrong_why, cur = {}, None
    wrongnot_leftover = []
    if whynot_idx is not None:
        for i in range(whynot_idx + 1, len(lines)):
            s = lines[i].strip()
            if not s or is_chrome(s):
                continue
            r = (rich[i] if i < len(rich) else lines[i]).strip()
            m = WHYNOT_ITEM_RE.match(s)
            if m and m.group(1).upper() in LETTERS:
                cur = m.group(1).upper()
                # take the marked text if the option label survived intact,
                # otherwise keep the plain text — emphasis is never worth a
                # mangled sentence
                rm = WHYNOT_ITEM_RE.match(unmark(r))
                body = m.group(2).strip()
                if rm and rm.group(1).upper() == cur:
                    cand = r[len(r) - len(r.lstrip()):]
                    cand = re.sub(r'^\*{0,2}\(?[A-Fa-f][\.\)]\*{0,2}\s*', '', cand)
                    if balanced(cand) and unmark(cand).strip() == body:
                        body = tidy_markers(cand.strip())
                wrong_why[cur] = body
            elif cur:
                add = r if balanced(r) and unmark(r).strip() == s else s
                wrong_why[cur] = tidy_markers((wrong_why[cur] + " " + add.strip()).strip())
            else:
                # why-wrong written as unlabeled prose (no "A)"/"A." marker) — keep it
                wrongnot_leftover.append(s)
    if wrongnot_leftover:
        # preserve as extra explanation text so nothing is lost (flagged for review)
        paras.append("Why the other options are incorrect: " + " ".join(wrongnot_leftover))

    # ---- media detection (flag, don't fabricate) ----
    has_table, fig_cands = detect_media(doc, ca_page, " ".join(unmark(p) for p in paras))
    stem_id = re.sub(r'[^a-z0-9]+', '-',
                     os.path.splitext(os.path.basename(path))[0].lower())[:24].strip('-')
    fig_paths = save_figures(doc, fig_cands, assets_dir, stem_id) if fig_cands else []
    fig_rel = [os.path.join(asset_prefix, os.path.basename(p)) if asset_prefix else p
               for p in fig_paths]

    blocks = [{"type": "text", "value": p} for p in paras] or [{"type": "text", "value": ""}]
    if publish_media:
        for r in fig_rel:
            blocks.append({"type": "image", "src": r, "caption": ""})

    # ---- COVERAGE: prove every piece of PDF content was captured ----
    # Build a normalized blob of everything we extracted, then check that each
    # meaningful PDF line is represented. Anything left over is an "orphan"
    # (content we may have dropped) and is reported for review.
    # markers are presentation, not content — strip them before comparing
    blob = norm(" ".join([stem] + [c["text"] for c in ordered] + [answer_text]
                         + [unmark(p) for p in paras]
                         + [unmark(w) for w in wrong_why.values()]))
    cov_total, orphans = 0, []
    for l in lines:
        s = l.strip()
        if not s or is_chrome(s):
            continue
        low = s.lower()
        if low.startswith("correct answer") or low == "explanation" or WHYNOT_HDR_RE.search(s):
            continue
        m2 = ANSWER_LINE_RE.match(s)          # the echoed "X. <answer>" line — captured as the answer
        if m2 and m2.group(1).upper() == correct:
            continue
        ns = norm(s)
        if len(ns) < 3:
            continue
        cov_total += 1
        if ns in blob:
            continue
        toks = ns.split()
        if len(toks) >= 3 and sum(1 for t in toks if t in blob) / len(toks) >= 0.8:
            continue
        orphans.append(s)
    coverage = (cov_total - len(orphans)) / cov_total if cov_total else 1.0
    val["coverage"] = round(coverage, 3)
    val["bold_phrases"] = sum(len(MARKED_RE.findall(x))
                              for x in paras + list(wrong_why.values()))
    val["figures_found"] = len(fig_cands)
    val["figures_extracted"] = len(fig_paths)

    # ---------------- VALIDATION ----------------
    if not stem:
        val["notes"].append("empty stem"); val["confidence"] = "fail"
    if len(ordered) < 2:
        val["notes"].append(f"only {len(ordered)} choices parsed"); val["confidence"] = "fail"
    if not correct:
        val["notes"].append("no 'Correct Answer:' letter"); val["confidence"] = "fail"
    elif correct not in choices:
        val["notes"].append(f"correct letter {correct} not among choices"); val["confidence"] = "fail"
    elif answer_text:
        sc = {L: match_score(choices[L], answer_text) for L in choices}
        best = max(sc, key=sc.get)
        if best != correct and sc[best] - sc[correct] > 0.2:
            val["notes"].append(f"answer text matches option {best}, not stated {correct}")
            val["confidence"] = "fail"
        elif sc[correct] < 0.34:
            val["notes"].append(f"weak answer/option match ({sc[correct]:.2f})")
            if val["confidence"] == "high":
                val["confidence"] = "review"

    if not paras:
        val["notes"].append("no explanation text")
        if val["confidence"] == "high":
            val["confidence"] = "review"
    missing = [L for L in choices if L != correct and not wrong_why.get(L)]
    if missing:
        if whynot_idx is None:
            # the source PDF simply has no "why the other options are incorrect"
            # section for this question — nothing was lost, so don't flag it as
            # a defect; note it so the admin knows it's absent by design.
            val["notes"].append("no why-wrong section in source (all options)")
        elif wrongnot_leftover:
            # the section exists but is written as prose that names each option
            # instead of "A)/B)" labels — the text was preserved in the
            # explanation, so it's a formatting note, not lost content.
            val["notes"].append("why-wrong present as prose (not per-option) — preserved in explanation")
        else:
            val["notes"].append("missing why-wrong: " + ",".join(missing))
            if val["confidence"] == "high":
                val["confidence"] = "review"

    # coverage: did anything from the PDF get left behind?
    if orphans:
        val["orphans"] = orphans[:8]
        val["notes"].append(f"{len(orphans)} PDF line(s) not captured (coverage {coverage:.0%})")
        if val["confidence"] == "high":
            val["confidence"] = "review"
    if len(fig_paths) < len(fig_cands):
        val["notes"].append(
            f"only {len(fig_paths)}/{len(fig_cands)} figures extracted")
        val["confidence"] = "fail"

    needs_media_review = bool(has_table or fig_rel)
    if has_table:
        val["notes"].append("comparison table present — needs formatting")
    if fig_rel:
        val["notes"].append(f"{len(fig_rel)} figure candidate(s) — verify & attach")

    core_ok = val["confidence"] != "fail"
    if not core_ok:
        status = "Draft"
    elif needs_media_review and not publish_media:
        status = "Draft"
        if val["confidence"] == "high":
            val["confidence"] = "review"
    else:
        status = "Published"

    return {
        "id": "mcq-" + stem_id,
        "subject": subject, "topic": topic, "status": status,
        "stem": stem, "choices": ordered, "correct": correct, "image": "",
        "explanationBlocks": blocks, "wrongWhy": wrong_why,
        "_validation": val,
        "_media": {"has_table": has_table, "figure_candidates": fig_rel},
        "_source": os.path.basename(path),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdfs", nargs="+")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--topic", required=True)
    ap.add_argument("--assets", default="assets/imported")
    ap.add_argument("--asset-prefix", default="assets/imported")
    ap.add_argument("--out", required=True)
    ap.add_argument("--publish-media", action="store_true",
                    help="attach extracted figures and allow media questions to publish "
                         "(only after you've reviewed them)")
    args = ap.parse_args()

    out = []
    for pdf in args.pdfs:
        try:
            out.append(parse_pdf(pdf, args.subject, args.topic, args.assets,
                                 args.asset_prefix, args.publish_media))
        except Exception as e:
            out.append({"id": "ERROR", "_source": os.path.basename(pdf), "status": "Draft",
                        "_validation": {"confidence": "fail", "notes": [f"parse error: {e}"]}})

    with open(args.out, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(out)} question(s) -> {args.out}")


if __name__ == "__main__":
    main()

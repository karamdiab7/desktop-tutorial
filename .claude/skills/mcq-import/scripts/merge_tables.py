#!/usr/bin/env python3
"""
Merge human-verified table transcriptions (tables.json) into the extracted
admin JSON:
  * inject {type:'table'} blocks (rendered as real tables by the frontend);
  * remove the flattened run-on table text the extractor left in the
    explanation (cut each text block at the table's ALL-CAPS caption so real
    intro prose before it is kept, table text after it is dropped);
  * drop any remaining text block that is entirely table content;
  * clear the false-positive "comparison table present" flag on questions that
    turned out to have no real table (PyMuPDF mis-read their bulleted
    why-wrong list as a table).
Nothing is auto-published: every question stays Draft for the owner's review.
"""
import json, re, os, argparse

ap = argparse.ArgumentParser(description="Merge verified table transcriptions into an admin JSON.")
ap.add_argument("--admin", required=True, help="admin JSON produced by split_extract/extract_mcq")
ap.add_argument("--tables", required=True, help="tables.json: {qnum: table|[tables]} transcriptions")
ap.add_argument("--out", help="output path (default: overwrite --admin)")
args = ap.parse_args()
ADMIN = args.admin
TABLES = args.tables
OUT = args.out or ADMIN

d = json.load(open(ADMIN))
T = json.load(open(TABLES))

PUA = re.compile('[\uE000-\uF8FF]')   # private-use icon glyphs (thumbs, etc.)
def norm(s): return re.sub(r'\s+', ' ', (s or '')).strip().lower()
def toks(s): return set(re.findall(r'[a-z0-9]+', norm(s)))

# a run of >=3 consecutive ALL-CAPS words (incl. parenthetical acronyms like
# "(TB)") = a flattened table caption. Words stay all-caps so Title-case prose
# ("Rifampin is ...") never matches.
CAPS_RUN = re.compile(r"(?:\(?[A-Z][A-Z0-9()\-/&'.]*\)?\s+){2,}\(?[A-Z][A-Z0-9()\-/&'.]*\)?")

def caption_cut(txt, table_tokens):
    """Index where this block's flattened table starts, or None. Located by an
    all-caps run whose words overlap the table's content, so it works even when
    the transcribed caption differs slightly from the source (INDICATION vs
    Indications)."""
    for m in CAPS_RUN.finditer(txt):
        rt = toks(m.group(0))
        if rt and len(rt & table_tokens) / len(rt) >= 0.5:
            return m.start()
    return None

def clean_text(s):
    s = PUA.sub(' ', s)
    s = re.sub(r'(?i)\bdiscuss\s*\(\d+\)', ' ', s)
    s = re.sub(r'(?i)\b(improve|save as flashcard|next question|explanation|correct answer:?)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip(" -•\t")

changed = 0
for r in d:
    qn = str(r["_qnum"])
    v = r.get("_validation", {})
    notes = v.get("notes", [])

    # strip leftover icon glyphs / button chrome from every text block
    for b in r["explanationBlocks"]:
        if b.get("type") == "text":
            b["value"] = clean_text(b.get("value", "") or "")

    if qn not in T:
        # false-positive table flag? clear it, content was never a table.
        if any("comparison table present" in n for n in notes):
            v["notes"] = [n for n in notes if "comparison table present" not in n]
            r["_media"]["has_table"] = False
            changed += 1
        r["status"] = "Draft"
        continue

    entry = T[qn]
    tabs = entry if isinstance(entry, list) else [entry]
    table_tokens = set()
    for tb in tabs:
        table_tokens |= toks(tb["title"])
        for h in tb["headers"]:
            table_tokens |= toks(h)
        for row in tb["rows"]:
            for cell in row:
                table_tokens |= toks(cell)

    new_blocks = []
    for b in r["explanationBlocks"]:
        if b.get("type") != "text":
            new_blocks.append(b); continue
        txt = b.get("value", "") or ""
        cut = caption_cut(txt, table_tokens)
        if cut is not None:
            prefix = clean_text(txt[:cut])          # real prose before the table
            if len(prefix) >= 3:
                new_blocks.append({"type": "text", "value": prefix})
            # text from the caption onward is the flattened table -> dropped
        else:
            bt = toks(txt)
            overlap = len(bt & table_tokens) / len(bt) if bt else 0
            if overlap < 0.6 and len(txt) >= 3:     # keep real prose, drop table remainder
                new_blocks.append({"type": "text", "value": txt})

    # 2) append the structured tables after the prose
    for tb in tabs:
        new_blocks.append({
            "type": "table",
            "title": tb["title"],
            "headers": list(tb["headers"]),
            "rows": [list(row) for row in tb["rows"]],
        })

    if not any(b["type"] == "text" for b in new_blocks):
        new_blocks.insert(0, {"type": "text", "value": ""})
    r["explanationBlocks"] = new_blocks

    # 3) update flags: table is now structured, just needs a glance
    v["notes"] = [n for n in notes if "comparison table present" not in n]
    v["notes"].append(f"{len(tabs)} table(s) structured from PDF — please verify")
    r["_media"]["has_table"] = True
    r["_media"]["tables_structured"] = len(tabs)
    r["status"] = "Draft"
    changed += 1

json.dump(d, open(OUT, "w"), ensure_ascii=False, indent=2)
print(f"updated {changed} questions -> {os.path.basename(OUT)}")

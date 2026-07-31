-- =============================================================
-- 777Uni — re-align the explanation tables mangled by a dropped `rowspan`.
--
-- RUN THIS IN THE SUPABASE SQL EDITOR (Dashboard → SQL Editor → paste → Run).
-- It needs no local tooling, so it can be applied from a phone.
--
-- ---------------------------------------------------------------------------
-- WHAT WENT WRONG
--
-- The importer ignored `rowspan`. Where a cell spanned N rows, the rows beneath
-- it lost their first cell, shifted one column LEFT, and were padded with an
-- empty cell on the right:
--
--   ["< 500/mm3", "Candida albicans",       "Oral thrush"]   <- carrier, intact
--   ["EBV",       "Oral hairy leukoplakia", ""          ]    <- shifted left
--
-- So "EBV" — a pathogen — renders under the "CD4+ Cell Count" heading. The
-- table looks authoritative while stating something the source never said.
--
-- WHY THIS IS REVERSIBLE
--
-- Nothing was deleted. The spanning value is still in the carrier row above and
-- the shift is exactly one column, so the inverse is mechanical: shift right,
-- refill column 0 from the last full row. Reconstruction, not a guess.
--
-- WHY IT IS COMPUTED HERE RATHER THAN PASTED IN
--
-- An earlier draft embedded the finished rows and guarded each UPDATE on the
-- exact stored value. That would have silently matched nothing: upload_images.py
-- has since rewritten every image `src` to a Supabase Storage URL, so no stored
-- block still equals what the import files hold. Running the algorithm against
-- whatever is actually in the row removes that dependency.
--
-- SAFETY
--   * only `explanation_blocks` is written; ids, answers, images, wrong_why,
--     student responses and saved lists are untouched;
--   * a table is skipped unless the corruption signature is unambiguous — a
--     short row's ONLY empty cell is the last one, a carrier row exists above
--     it, and no cell is left empty afterwards. Anything else is returned as-is;
--   * idempotent: a repaired table no longer matches the signature, so a second
--     run changes nothing;
--   * one transaction, and it prints the rows it is about to touch.
--
-- NOT COVERED
--   Bold and highlight. Those are not in the database to recover — they need
--   the original MCQology export, via data/imports/restore_bold.py.
-- =============================================================

begin;

-- Re-align one table block. Returns it unchanged when the signature does not
-- hold, so the caller can apply it blindly to every block.
create or replace function pg_temp.realign_table(blk jsonb)
returns jsonb
language plpgsql
as $fn$
declare
  rows_in    jsonb := coalesce(blk->'rows', '[]'::jsonb);
  hdrs       jsonb := coalesce(blk->'headers', '[]'::jsonb);
  n          int   := jsonb_array_length(coalesce(blk->'rows', '[]'::jsonb));
  w          int   := 0;
  r          jsonb;
  cell       text;
  i          int;
  j          int;
  blanks     int;
  last_blank boolean;
  has_full   boolean := false;
  has_short  boolean := false;
  carrier    text := null;
  out_rows   jsonb := '[]'::jsonb;
  new_row    jsonb;
begin
  if n < 2 then
    return blk;
  end if;

  -- width = widest row
  for i in 0 .. n - 1 loop
    w := greatest(w, jsonb_array_length(rows_in->i));
  end loop;
  if w < 2 then
    return blk;
  end if;

  -- signature: some rows fill the last column, others leave it empty
  for i in 0 .. n - 1 loop
    if jsonb_array_length(rows_in->i) = w then
      cell := btrim(coalesce(rows_in->i->>(w - 1), ''));
      if cell = '' then has_short := true; else has_full := true; end if;
    end if;
  end loop;
  if not (has_full and has_short) then
    return blk;
  end if;

  -- pad every row to full width so indexing is uniform
  for i in 0 .. n - 1 loop
    r := rows_in->i;
    while jsonb_array_length(r) < w loop
      r := r || jsonb_build_array('');
    end loop;
    rows_in := jsonb_set(rows_in, array[i::text], r);
  end loop;

  -- If the FIRST row is itself short, its carrier can only be the row above —
  -- and the only thing above it is the header row. That means the header
  -- heuristic promoted a real data row; demote it back.
  blanks := 0;
  for j in 0 .. w - 1 loop
    if btrim(coalesce(rows_in->0->>j, '')) = '' then blanks := blanks + 1; end if;
  end loop;
  if blanks > 0 then
    if jsonb_array_length(hdrs) <> w then
      return blk;
    end if;
    for j in 0 .. w - 1 loop
      if btrim(coalesce(hdrs->>j, '')) = '' then
        return blk;                        -- header row isn't full either
      end if;
    end loop;
    rows_in := jsonb_build_array(hdrs) || rows_in;
    hdrs := '[]'::jsonb;
    n := n + 1;
  end if;

  -- walk the rows: a full row sets the carrier, a short row shifts right
  for i in 0 .. n - 1 loop
    r := rows_in->i;
    blanks := 0;
    last_blank := false;
    for j in 0 .. w - 1 loop
      if btrim(coalesce(r->>j, '')) = '' then
        blanks := blanks + 1;
        if j = w - 1 then last_blank := true; end if;
      end if;
    end loop;

    if blanks = 0 then
      carrier  := r->>0;
      out_rows := out_rows || jsonb_build_array(r);
    elsif blanks = 1 and last_blank and carrier is not null then
      new_row := jsonb_build_array(carrier);
      for j in 0 .. w - 2 loop
        new_row := new_row || jsonb_build_array(coalesce(r->>j, ''));
      end loop;
      out_rows := out_rows || jsonb_build_array(new_row);
    else
      return blk;                          -- not a dropped rowspan — leave it
    end if;
  end loop;

  -- nothing may be left empty; if it is, the model did not fit
  for i in 0 .. jsonb_array_length(out_rows) - 1 loop
    for j in 0 .. w - 1 loop
      if btrim(coalesce(out_rows->i->>j, '')) = '' then
        return blk;
      end if;
    end loop;
  end loop;

  return jsonb_set(jsonb_set(blk, '{rows}', out_rows), '{headers}', hdrs);
end;
$fn$;

-- Apply it to every table block of a question, preserving block order.
create or replace function pg_temp.realign_blocks(blocks jsonb)
returns jsonb
language sql
as $fn$
  select coalesce(
    (select jsonb_agg(
              case when b->>'type' = 'table' then pg_temp.realign_table(b) else b end
              order by ord)
       from jsonb_array_elements(coalesce(blocks, '[]'::jsonb)) with ordinality as t(b, ord)),
    coalesce(blocks, '[]'::jsonb));
$fn$;

-- Preview: exactly which questions this will touch.
select q.id, q.subject, q.topic
  from public.questions q
 where pg_temp.realign_blocks(q.explanation_blocks) is distinct from q.explanation_blocks
 order by q.id;

update public.questions q
   set explanation_blocks = pg_temp.realign_blocks(q.explanation_blocks),
       updated_at = now()
 where pg_temp.realign_blocks(q.explanation_blocks) is distinct from q.explanation_blocks;

commit;

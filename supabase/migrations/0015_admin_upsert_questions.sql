-- Bulk admin write path for public.questions.
--
-- Postgres requires SELECT privilege on a table to do INSERT ... ON CONFLICT
-- DO UPDATE (it must be able to detect/read the conflicting row), even though
-- the caller already has INSERT/UPDATE rights. Since 0009_column_lockdown
-- revoked SELECT on correct/explanation_blocks/wrong_why for anon/authenticated
-- (anti-cheat), any client-side upsert touching those columns fails with
-- "permission denied for table questions" -- even for a real admin, because
-- the admin's session still runs as the shared `authenticated` Postgres role.
--
-- Same fix pattern as admin_list_questions (0012): a SECURITY DEFINER function
-- that runs with the function owner's privileges, gated by an explicit admin
-- check inside the function body. This is what the bulk Question Import page
-- calls instead of upserting the table directly.
create or replace function public.admin_upsert_questions(p_rows jsonb)
returns int
language plpgsql
security definer
set search_path to ''
as $$
declare
  n int;
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;

  with rows as (
    select *
    from jsonb_to_recordset(p_rows) as r(
      id text, subject text, topic text, status text, stem text,
      choices jsonb, correct text, image text, difficulty text,
      explanation_blocks jsonb, wrong_why jsonb,
      subject_id uuid, topic_id uuid
    )
  )
  insert into public.questions (
    id, subject, topic, status, stem, choices, correct, image, difficulty,
    explanation_blocks, wrong_why, subject_id, topic_id
  )
  select
    id, subject, topic, coalesce(status, 'Draft'), stem,
    coalesce(choices, '[]'::jsonb), correct, coalesce(image, ''), difficulty,
    coalesce(explanation_blocks, '[]'::jsonb), coalesce(wrong_why, '{}'::jsonb),
    subject_id, topic_id
  from rows
  on conflict (id) do update set
    subject = excluded.subject, topic = excluded.topic, status = excluded.status,
    stem = excluded.stem, choices = excluded.choices, correct = excluded.correct,
    image = excluded.image, difficulty = excluded.difficulty,
    explanation_blocks = excluded.explanation_blocks, wrong_why = excluded.wrong_why,
    subject_id = excluded.subject_id, topic_id = excluded.topic_id, updated_at = now();

  get diagnostics n = row_count;
  return n;
end;
$$;

grant execute on function public.admin_upsert_questions(jsonb) to authenticated;

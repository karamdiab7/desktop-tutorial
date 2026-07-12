-- Bulk admin read path for public.questions.
--
-- 0009_column_lockdown revoked SELECT on questions.correct/.explanation_blocks/
-- .wrong_why from authenticated/anon (anti-cheat: students must not be able to
-- read the answer key via a direct REST select). That lockdown is enforced
-- before RLS, so it also blocks the admin app role even though the existing
-- "questions read" RLS policy allows admin to see every row.
--
-- get_question_full(p_id) already works around this for a single row. The
-- admin console's list view needs the whole catalogue at once (it's a few
-- hundred rows, not paginated), so this is the same pattern applied in bulk.
create or replace function public.admin_list_questions()
returns jsonb
language plpgsql
security definer
set search_path to ''
as $$
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;
  return (
    select coalesce(jsonb_agg(jsonb_build_object(
      'id', q.id, 'subject', q.subject, 'topic', q.topic, 'status', q.status,
      'stem', q.stem, 'choices', q.choices, 'correct', q.correct, 'image', q.image,
      'explanationBlocks', q.explanation_blocks, 'wrongWhy', q.wrong_why,
      'difficulty', q.difficulty, 'subjectId', q.subject_id, 'topicId', q.topic_id,
      'updated', floor(extract(epoch from q.updated_at) * 1000)
    ) order by q.updated_at desc), '[]'::jsonb)
    from public.questions q
  );
end;
$$;

grant execute on function public.admin_list_questions() to authenticated;

-- =============================================================
-- 777Uni — let a student read back a question they have EARNED.
--
-- Problem: `correct`, `explanation_blocks` and `wrong_why` are content-protected
-- columns (0008/0009) a student can never SELECT. That is right for unseen
-- questions, but it also means the Saved & flagged page cannot show the
-- explanation for a question the student saved or already answered — the reader
-- UI exists but has nothing to fill it with. `get_question_full` (0008) is
-- admin-only, so it cannot serve this.
--
-- This RPC returns the FULL question, but only for a question the caller has
-- personally earned access to:
--   * it is in their `saved_questions`, OR
--   * they have answered it (a `question_responses` row exists), OR
--   * it appears in one of their finished sets (`attempt_items`), for history
--     recorded before 0030.
-- Anything else returns NULL — a crafted question_id cannot leak an answer.
--
-- Deliberately NOT gated on enrolment: if a student answered a question during
-- the free trial and saved it, they keep the right to review it. Access to NEW
-- questions is still enforced by RLS + submit_answer's trial gate.
-- =============================================================

create or replace function public.get_saved_question_full(p_question_id text)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $$
declare
  uid uuid := (select auth.uid());
  q   public.questions;
  earned boolean;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;

  select exists (
    select 1 from public.saved_questions s
     where s.user_id = uid and s.question_id = p_question_id
    union all
    select 1 from public.question_responses r
     where r.user_id = uid and r.question_id = p_question_id
    union all
    select 1
      from public.attempt_items ai
      join public.attempts a on a.id = ai.attempt_id
     where a.user_id = uid
       and ai.question_id = p_question_id
       and ai.status <> 'unanswered'
  ) into earned;

  -- not saved, not answered → no content, and no hint that the id exists
  if not earned then
    return null;
  end if;

  select * into q from public.questions where id = p_question_id;
  if not found then
    return null;                    -- question was deleted since it was saved
  end if;

  return jsonb_build_object(
    'id',                q.id,
    'subject',           q.subject,
    'subjectId',         q.subject_id,
    'topic',             q.topic,
    'status',            q.status,   -- so the page can flag "no longer published"
    'stem',              q.stem,
    'choices',           q.choices,
    'image',             q.image,
    'correct',           q.correct,
    'explanationBlocks', q.explanation_blocks,
    'wrongWhy',          q.wrong_why,
    'difficulty',        q.difficulty
  );
end;
$$;

revoke execute on function public.get_saved_question_full(text) from public, anon;
grant  execute on function public.get_saved_question_full(text) to authenticated;

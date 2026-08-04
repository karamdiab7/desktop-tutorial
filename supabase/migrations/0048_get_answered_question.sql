-- =============================================================
-- 777Uni — read back a question you already answered, without answering it again.
--
-- The runner now marks questions answered from question_responses, so a lost or
-- reordered snapshot no longer hides progress. But the explanation, the correct
-- letter and the wrong-why come from submit_answer, and calling that again would
-- record a SECOND answer — inflating the attempt counts, moving the spaced
-- repetition schedule, and polluting the cohort statistics, all because a
-- student opened a question to re-read it.
--
-- get_question_full is admins only. get_saved_question_full requires the
-- question to be flagged. This is the third case, and the commonest: you have
-- earned this content because you have already answered it, and the row in
-- question_responses is the proof. A question the caller has never answered
-- returns null.
-- =============================================================
create or replace function public.get_answered_question(p_question_id text)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $function$
declare
  uid uuid := (select auth.uid());
  q public.questions;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;
  if not exists (
    select 1 from public.question_responses r
    where r.user_id = uid and r.question_id = p_question_id
  ) then
    return null;      -- not answered by this student: nothing to read back
  end if;
  select * into q from public.questions where id = p_question_id;
  if not found then return null; end if;
  return jsonb_build_object(
    'id', q.id,
    'correctLetter', q.correct,
    'explanationBlocks', q.explanation_blocks,
    'wrongWhy', q.wrong_why
  );
end;
$function$;

revoke execute on function public.get_answered_question(text) from public;
grant execute on function public.get_answered_question(text) to authenticated;

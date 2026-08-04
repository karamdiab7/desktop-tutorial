-- =============================================================
-- 777Uni — remember WHICH option the student picked, once.
--
-- submit_answer has always received p_letter and thrown it away, and
-- attempt_items (which does have selected_letter) is only written when a set is
-- finished — it holds 0 rows. So we had no per-choice data of our own at all,
-- which is why the choice bars in the runner have shown a hardcoded 0 since the
-- day they were written.
--
-- first_letter is written on the FIRST answer and never touched again. It is
-- deliberately absent from the ON CONFLICT update: the whole point is what the
-- student picked when they met the question cold, which is the same rule
-- question_cohort uses for `correct` (times_answered = 1). Overwriting it on a
-- re-answer would make it drift the way `correct` does, and a distribution built
-- on it would slowly become a record of what people pick once they know.
--
-- Everything else in this function is byte-identical to the deployed definition,
-- read back with pg_get_functiondef rather than copied from an older migration —
-- working from a stale file is how the trial gate or the enrollment check gets
-- silently dropped.
--
-- This does not switch the choice bars on. It makes them possible.
-- =============================================================
alter table public.question_responses
  add column if not exists first_letter text;

create or replace function public.submit_answer(p_question_id text, p_letter text)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare
  uid uuid := (select auth.uid());
  q public.questions;
  enrolled boolean;
  already boolean;
  used int;
  is_correct boolean;
  next_step int;
  next_due timestamptz;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;
  select * into q from public.questions where id = p_question_id and status = 'Published';
  if not found then
    raise exception 'Question not available.' using errcode = 'P0002';
  end if;
  select exists (
    select 1 from public.enrollments e
    where e.user_id = uid and e.product = 'qbank'
      and e.subject_id = q.subject_id
      and (e.expires_at is null or e.expires_at > now())
  ) into enrolled;
  if not enrolled then
    select exists (
      select 1 from public.trial_seen t
      where t.user_id = uid and t.subject = q.subject and t.question_id = q.id
    ) into already;
    if not already then
      select count(*) into used from public.trial_seen t
      where t.user_id = uid and t.subject = q.subject;
      if used >= 30 then
        raise exception 'Free trial limit reached for this subject.' using errcode = 'P0001';
      end if;
      insert into public.trial_seen(user_id, subject, question_id)
        values (uid, q.subject, q.id) on conflict do nothing;
      insert into public.trial_usage(user_id, subject_id, subject, questions_used)
        values (uid, q.subject_id, q.subject, used + 1)
        on conflict (user_id, subject) do update set questions_used = excluded.questions_used;
    end if;
  end if;

  is_correct := upper(p_letter) = upper(coalesce(q.correct, ''));

  select case
           when is_correct then least(coalesce(qr.srs_step, 0) + 1, 7)
           else 1
         end
    into next_step
    from public.question_responses qr
   where qr.user_id = uid and qr.question_id = q.id;

  next_step := coalesce(next_step, case when is_correct then 1 else 1 end);
  next_due  := now() + make_interval(days => public.srs_gap_days(next_step));

  -- first_letter is set HERE and never in the update below: what the student
  -- picked when they met the question cold is the thing worth keeping.
  insert into public.question_responses as qr
    (user_id, question_id, subject_id, subject, topic, correct, ever_correct,
     times_answered, times_correct, srs_step, due_at, first_letter)
  values
    (uid, q.id, q.subject_id, q.subject, q.topic, is_correct, is_correct, 1,
     case when is_correct then 1 else 0 end, next_step, next_due, upper(p_letter))
  on conflict (user_id, question_id) do update set
    correct          = excluded.correct,
    ever_correct     = qr.ever_correct or excluded.correct,
    times_answered   = qr.times_answered + 1,
    times_correct    = qr.times_correct + case when excluded.correct then 1 else 0 end,
    last_answered_at = now(),
    srs_step         = excluded.srs_step,
    due_at           = excluded.due_at,
    subject_id       = excluded.subject_id,
    subject          = excluded.subject,
    topic            = excluded.topic;

  if not is_correct then
    insert into public.question_mistakes as m
      (user_id, question_id, subject_id, subject, topic)
    values (uid, q.id, q.subject_id, q.subject, q.topic)
    on conflict (user_id, question_id) do update set
      times_wrong   = m.times_wrong + 1,
      last_wrong_at = now(),
      subject_id    = excluded.subject_id,
      subject       = excluded.subject,
      topic         = excluded.topic;
  end if;

  insert into public.user_daily_answers (user_id, day, answered)
  values (uid, (now() at time zone 'utc')::date, 1)
  on conflict (user_id, day) do update set answered = public.user_daily_answers.answered + 1;

  return jsonb_build_object(
    'questionId', q.id,
    'correct', is_correct,
    'correctLetter', q.correct,
    'explanationBlocks', q.explanation_blocks,
    'wrongWhy', q.wrong_why,
    'nextDue', next_due
  );
end;
$function$;

revoke execute on function public.submit_answer(text, text) from public;
grant execute on function public.submit_answer(text, text) to authenticated;

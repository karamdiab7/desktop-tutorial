-- =============================================================
-- 777Uni — progress is recorded per ANSWER, not per finished set.
--
-- The bug this fixes: `attempts` / `attempt_items` are written only by
-- Question Bank's finishSet(), i.e. only when a student presses "End test".
-- submit_answer() graded each answer but persisted nothing for an enrolled
-- student, so answering questions and navigating away recorded NOTHING. Both
-- tables were empty for every user, so every progress number on Dashboard,
-- Practice and Performance read 0 while the resume strip (which reads the
-- session_progress autosave) correctly showed answers in flight.
--
-- Fix: submit_answer — already SECURITY DEFINER, and already holding the user,
-- the question, its topic and the computed correctness — now records every
-- graded answer. Two tiny tables, both written by that one function:
--
--   question_responses  one row per (user, question). The source of truth for
--                       "questions done / correct", DISTINCT by construction,
--                       so re-answering can never inflate progress.
--   user_daily_answers  one row per (user, UTC day) so the streak stays exact
--                       (question_responses only keeps the latest timestamp,
--                       which cannot reconstruct a day-by-day history).
--
-- The 0026 views keep their exact column names and are repointed at these
-- tables. `sets_finished` and `total_time_sec` still come from `attempts`,
-- because a "set" still means a set the student actually finished.
-- =============================================================

-- ---------- per (user, question) ----------
create table if not exists public.question_responses (
  user_id           uuid        not null references auth.users(id)     on delete cascade,
  question_id       text        not null references public.questions(id) on delete cascade,
  subject_id        uuid        references public.subjects(id) on delete set null,
  subject           text,
  topic             text,
  correct           boolean     not null,             -- most recent answer
  ever_correct      boolean     not null,             -- monotone: "mastered at least once"
  times_answered    int         not null default 1,
  times_correct     int         not null default 0,
  first_answered_at timestamptz not null default now(),
  last_answered_at  timestamptz not null default now(),
  primary key (user_id, question_id)
);

create index if not exists question_responses_user_subject_idx
  on public.question_responses (user_id, subject_id);
create index if not exists question_responses_user_topic_idx
  on public.question_responses (user_id, subject_id, topic);

alter table public.question_responses enable row level security;

drop policy if exists "question_responses own" on public.question_responses;
create policy "question_responses own" on public.question_responses
  for all using (user_id = (select auth.uid()))
          with check (user_id = (select auth.uid()));

-- ---------- per (user, UTC day) ----------
create table if not exists public.user_daily_answers (
  user_id  uuid not null references auth.users(id) on delete cascade,
  day      date not null,
  answered int  not null default 0,
  primary key (user_id, day)
);

alter table public.user_daily_answers enable row level security;

drop policy if exists "user_daily_answers own" on public.user_daily_answers;
create policy "user_daily_answers own" on public.user_daily_answers
  for all using (user_id = (select auth.uid()))
          with check (user_id = (select auth.uid()));

-- ---------- record every graded answer ----------
-- Same signature, same return shape — the Question Bank needs no change to
-- start recording. The trial gate is untouched.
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

  -- the progress write: one row per (user, question), so DISTINCT-by-construction
  insert into public.question_responses as qr
    (user_id, question_id, subject_id, subject, topic, correct, ever_correct, times_answered, times_correct)
  values
    (uid, q.id, q.subject_id, q.subject, q.topic, is_correct, is_correct, 1, case when is_correct then 1 else 0 end)
  on conflict (user_id, question_id) do update set
    correct          = excluded.correct,
    ever_correct     = qr.ever_correct or excluded.correct,
    times_answered   = qr.times_answered + 1,
    times_correct    = qr.times_correct + case when excluded.correct then 1 else 0 end,
    last_answered_at = now(),
    -- keep the denormalised labels fresh if a subject/topic was renamed
    subject_id       = excluded.subject_id,
    subject          = excluded.subject,
    topic            = excluded.topic;

  insert into public.user_daily_answers (user_id, day, answered)
  values (uid, (now() at time zone 'utc')::date, 1)
  on conflict (user_id, day) do update set answered = public.user_daily_answers.answered + 1;

  return jsonb_build_object(
    'questionId', q.id,
    'correct', is_correct,
    'correctLetter', q.correct,
    'explanationBlocks', q.explanation_blocks,
    'wrongWhy', q.wrong_why
  );
end;
$function$;

-- ---------- backfill from whatever finished sets already exist ----------
-- (attempt_items is the only prior record of an answer; empty today, but this
--  keeps the migration correct for any environment that does have rows.)
insert into public.question_responses
  (user_id, question_id, subject_id, subject, topic, correct, ever_correct,
   times_answered, times_correct, first_answered_at, last_answered_at)
select
  a.user_id,
  ai.question_id,
  max(a.subject_id::text)::uuid                                    as subject_id,
  max(a.subject)                                                   as subject,
  max(ai.topic)                                                    as topic,
  (array_agg(ai.status order by a.created_at desc))[1] = 'correct' as correct,
  bool_or(ai.status = 'correct')                                   as ever_correct,
  count(*)::int                                                    as times_answered,
  count(*) filter (where ai.status = 'correct')::int               as times_correct,
  min(a.created_at)                                                as first_answered_at,
  max(a.created_at)                                                as last_answered_at
from public.attempt_items ai
join public.attempts a on a.id = ai.attempt_id
where ai.status <> 'unanswered'
group by a.user_id, ai.question_id
on conflict (user_id, question_id) do nothing;

insert into public.user_daily_answers (user_id, day, answered)
select a.user_id, (a.created_at at time zone 'utc')::date, coalesce(sum(a.answered), 0)::int
from public.attempts a
group by a.user_id, (a.created_at at time zone 'utc')::date
on conflict (user_id, day) do nothing;

-- ---------- repoint the 0026 views (same column names) ----------
-- questions_done / questions_correct now count every answered question, not
-- only those inside a finished set.
create or replace view public.user_topic_progress
  with (security_invoker = true) as
select
  qr.user_id,
  qr.subject_id,
  qr.subject,
  qr.topic,
  count(*)::int                                    as questions_done,
  count(*) filter (where qr.ever_correct)::int     as questions_correct,
  coalesce(sum(qr.times_answered), 0)::int         as items_answered,
  coalesce(sum(qr.times_correct), 0)::int          as items_correct,
  max(qr.last_answered_at)                         as last_activity
from public.question_responses qr
group by qr.user_id, qr.subject_id, qr.subject, qr.topic;

-- sets_finished / total_time_sec stay attempt-based: a "set" is still a set the
-- student finished. Everything question-level comes from question_responses,
-- so a student who never presses End test still sees real progress.
create or replace view public.user_subject_stats
  with (security_invoker = true) as
select
  coalesce(att.user_id, itm.user_id)                     as user_id,
  coalesce(att.subject_id, itm.subject_id)               as subject_id,
  coalesce(att.subject, itm.subject)                     as subject,
  coalesce(att.sets_finished, 0)                         as sets_finished,
  coalesce(att.total_time_sec, 0)                        as total_time_sec,
  greatest(coalesce(att.last_activity, itm.last_activity),
           coalesce(itm.last_activity, att.last_activity)) as last_activity,
  coalesce(itm.questions_done, 0)                        as questions_done,
  coalesce(itm.questions_correct, 0)                     as questions_correct,
  coalesce(itm.items_answered, 0)                        as items_answered,
  coalesce(itm.items_correct, 0)                         as items_correct
from (
  select user_id, subject_id, subject,
         count(*)::int                       as sets_finished,
         coalesce(sum(duration_sec), 0)::int as total_time_sec,
         max(created_at)                     as last_activity
  from public.attempts
  group by user_id, subject_id, subject
) att
full join (
  select user_id, subject_id, subject,
         count(*)::int                                 as questions_done,
         count(*) filter (where ever_correct)::int     as questions_correct,
         coalesce(sum(times_answered), 0)::int         as items_answered,
         coalesce(sum(times_correct), 0)::int          as items_correct,
         max(last_answered_at)                         as last_activity
  from public.question_responses
  group by user_id, subject_id, subject
) itm on itm.user_id = att.user_id
     and itm.subject_id is not distinct from att.subject_id
     and itm.subject    is not distinct from att.subject;

-- streak/activity now counts any day the student answered anything
create or replace view public.user_daily_activity
  with (security_invoker = true) as
select
  d.user_id,
  d.day,
  coalesce(s.sets_finished, 0)::int as sets_finished,
  d.answered::int                   as questions_answered
from public.user_daily_answers d
left join (
  select user_id, (created_at at time zone 'utc')::date as day, count(*)::int as sets_finished
  from public.attempts
  group by user_id, (created_at at time zone 'utc')::date
) s on s.user_id = d.user_id and s.day = d.day;

grant select on public.user_topic_progress  to authenticated;
grant select on public.user_subject_stats   to authenticated;
grant select on public.user_daily_activity  to authenticated;
grant select, insert, update on public.question_responses to authenticated;
grant select, insert, update on public.user_daily_answers to authenticated;

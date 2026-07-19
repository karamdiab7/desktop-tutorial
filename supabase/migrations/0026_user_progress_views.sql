-- =============================================================
-- 777Uni — Phase 1 of the student-experience plan: correct progress data.
--
-- Every "progress number" a student sees (Practice topic bars, Dashboard
-- stats, streak, Performance) was previously derived client-side from a
-- sliding window of the last 50 attempts, with raw attempt_items row counts
-- (so re-answering the same question inflated "done"). These three views are
-- the single source of truth instead — DISTINCT-question based, unwindowed,
-- and computed in the database.
--
-- All three use security_invoker so the caller's RLS on attempts /
-- attempt_items applies: each signed-in student sees only their own rows
-- ("attempts own" / "attempt_items own" policies from 0004).
--
-- Also: custom_tests learns `completed_at` so a finished test can be told
-- apart from one merely created (the "test status never updates" bug — the
-- Question Bank now writes `done`/`completed_at` back as the student works).
-- =============================================================

alter table public.custom_tests
  add column if not exists completed_at timestamptz;

-- Aggregate scans are per-user in practice; make sure the join paths are indexed.
create index if not exists idx_attempt_items_attempt on public.attempt_items (attempt_id);
create index if not exists idx_attempts_user_subject on public.attempts (user_id, subject_id);

-- ---------- per (user, subject, topic) ----------
-- questions_done  = DISTINCT questions ever answered (re-answering never inflates)
-- questions_correct = DISTINCT questions ever answered correctly ("mastered at
--                     least once" — stable and monotone, the honest progress bar)
-- items_answered / items_correct = raw per-answer counts (attempt accuracy)
create or replace view public.user_topic_progress
  with (security_invoker = true) as
select
  a.user_id,
  a.subject_id,
  a.subject,
  ai.topic,
  count(distinct ai.question_id) filter (where ai.status <> 'unanswered')::int as questions_done,
  count(distinct ai.question_id) filter (where ai.status = 'correct')::int     as questions_correct,
  count(*) filter (where ai.status <> 'unanswered')::int                       as items_answered,
  count(*) filter (where ai.status = 'correct')::int                           as items_correct,
  max(a.created_at)                                                            as last_activity
from public.attempt_items ai
join public.attempts a on a.id = ai.attempt_id
group by a.user_id, a.subject_id, a.subject, ai.topic;

-- ---------- per (user, subject) ----------
-- Attempt-level aggregates (sets finished, time) come from attempts alone;
-- question-level aggregates come from the items join — kept as separate
-- subqueries so the join can't double-count durations.
create or replace view public.user_subject_stats
  with (security_invoker = true) as
select
  att.user_id,
  att.subject_id,
  att.subject,
  att.sets_finished,
  att.total_time_sec,
  att.last_activity,
  coalesce(itm.questions_done, 0)    as questions_done,
  coalesce(itm.questions_correct, 0) as questions_correct,
  coalesce(itm.items_answered, 0)    as items_answered,
  coalesce(itm.items_correct, 0)     as items_correct
from (
  select user_id, subject_id, subject,
         count(*)::int                     as sets_finished,
         coalesce(sum(duration_sec), 0)::int as total_time_sec,
         max(created_at)                   as last_activity
  from public.attempts
  group by user_id, subject_id, subject
) att
left join (
  select a.user_id, a.subject_id, a.subject,
         count(distinct ai.question_id) filter (where ai.status <> 'unanswered')::int as questions_done,
         count(distinct ai.question_id) filter (where ai.status = 'correct')::int     as questions_correct,
         count(*) filter (where ai.status <> 'unanswered')::int                       as items_answered,
         count(*) filter (where ai.status = 'correct')::int                           as items_correct
  from public.attempt_items ai
  join public.attempts a on a.id = ai.attempt_id
  group by a.user_id, a.subject_id, a.subject
) itm on itm.user_id = att.user_id
     and itm.subject_id is not distinct from att.subject_id
     and itm.subject    is not distinct from att.subject;

-- ---------- per (user, day) ----------
-- Powers a correct streak / activity calendar with no attempt-count window.
-- Days are UTC dates; the client only needs "which days had activity".
create or replace view public.user_daily_activity
  with (security_invoker = true) as
select
  a.user_id,
  (a.created_at)::date        as day,
  count(*)::int               as sets_finished,
  coalesce(sum(a.answered), 0)::int as questions_answered
from public.attempts a
group by a.user_id, (a.created_at)::date;

grant select on public.user_topic_progress  to authenticated;
grant select on public.user_subject_stats   to authenticated;
grant select on public.user_daily_activity  to authenticated;

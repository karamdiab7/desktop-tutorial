-- =============================================================
-- 777Uni — make every progress number live.  [APPLIED 2026-08-02]
--
-- THE BUG
-- submit_answer writes public.question_responses on EVERY answer (0030 calls it
-- the source of truth). But user_topic_progress and user_subject_stats were
-- built from attempts / attempt_items, which are only written when an attempt
-- is FINALISED. So Dashboard, Practice and Performance lagged behind reality —
-- a student answered twenty questions, pressed nothing, and their progress bars
-- did not move. Create Test read question_responses directly, which is why it
-- alone was correct.
--
-- Measured on the live data before applying: one account was showing
-- 21 questions done when the true figure was 30. Nine answers invisible.
--
-- THE FIX
-- Redefine the views in place rather than adding parallel "_live" ones. Same
-- view names, same column names, same types — so every existing query keeps
-- working and no call site can be missed. Only the source changes.
--
-- Question-level columns now come from question_responses (one row per
-- (user, question), so DISTINCT is by construction rather than by aggregate).
-- Attempt-level facts — sets finished, time spent — still come from attempts,
-- because those genuinely are per-session and are not stale for that purpose.
--
-- EXPECTED EFFECT: coverage and accuracy move on first load, because they
-- finally count answers from sessions that were never formally ended. That is
-- the correction, not a regression. Shipped without a notice, by decision.
--
-- KNOCK-ON, handled in the same change: the Practice reset cleared
-- session_progress and custom_tests but never question_responses or attempts.
-- Against these views that reset would have left every number untouched, so it
-- now deletes the answers and the finished sets too.
--
-- security_invoker = true throughout, so the caller's own RLS applies —
-- "question_responses own" and "user_daily_answers own" (0030), "attempts own"
-- (0004). A student still sees only their own rows.
-- =============================================================

-- ---------- per (user, subject, topic) ----------
create or replace view public.user_topic_progress
  with (security_invoker = true) as
select
  r.user_id,
  r.subject_id,
  r.subject,
  r.topic,
  count(*)::int                                   as questions_done,
  count(*) filter (where r.ever_correct)::int     as questions_correct,
  coalesce(sum(r.times_answered), 0)::int         as items_answered,
  coalesce(sum(r.times_correct), 0)::int          as items_correct,
  max(r.last_answered_at)                         as last_activity
from public.question_responses r
group by r.user_id, r.subject_id, r.subject, r.topic;

-- ---------- per (user, subject) ----------
-- sets_finished / total_time_sec stay attempt-derived: they describe sessions,
-- not questions. Everything question-shaped comes from the live table.
create or replace view public.user_subject_stats
  with (security_invoker = true) as
select
  coalesce(att.user_id, itm.user_id)       as user_id,
  coalesce(att.subject_id, itm.subject_id) as subject_id,
  coalesce(att.subject, itm.subject)       as subject,
  coalesce(att.sets_finished, 0)           as sets_finished,
  coalesce(att.total_time_sec, 0)          as total_time_sec,
  greatest(coalesce(att.last_activity, itm.last_activity),
           coalesce(itm.last_activity, att.last_activity)) as last_activity,
  coalesce(itm.questions_done, 0)          as questions_done,
  coalesce(itm.questions_correct, 0)       as questions_correct,
  coalesce(itm.items_answered, 0)          as items_answered,
  coalesce(itm.items_correct, 0)           as items_correct
from (
  select user_id, subject_id, subject,
         count(*)::int                       as sets_finished,
         coalesce(sum(duration_sec), 0)::int as total_time_sec,
         max(created_at)                     as last_activity
  from public.attempts
  group by user_id, subject_id, subject
) att
-- FULL join: a student who has answered but never finished a set must still
-- appear. An inner or left join from attempts would hide them entirely, which
-- is the same class of bug this migration exists to fix.
full outer join (
  select user_id, subject_id, subject,
         count(*)::int                               as questions_done,
         count(*) filter (where ever_correct)::int   as questions_correct,
         coalesce(sum(times_answered), 0)::int       as items_answered,
         coalesce(sum(times_correct), 0)::int        as items_correct,
         max(last_answered_at)                       as last_activity
  from public.question_responses
  group by user_id, subject_id, subject
) itm on itm.user_id    = att.user_id
     and itm.subject_id is not distinct from att.subject_id
     and itm.subject    is not distinct from att.subject;

-- ---------- per (user, day) ----------
-- questions_answered now comes from user_daily_answers, which submit_answer
-- increments live; sets_finished stays attempt-derived. A streak that only
-- counted finished sets was wrong for anyone who studies without ending a set.
create or replace view public.user_daily_activity
  with (security_invoker = true) as
select
  coalesce(s.user_id, d.user_id)   as user_id,
  coalesce(s.day, d.day)           as day,
  coalesce(s.sets_finished, 0)     as sets_finished,
  coalesce(d.answered, 0)          as questions_answered
from (
  select user_id, (created_at)::date as day, count(*)::int as sets_finished
  from public.attempts group by user_id, (created_at)::date
) s
full outer join public.user_daily_answers d
  on d.user_id = s.user_id and d.day = s.day;

grant select on public.user_topic_progress  to authenticated;
grant select on public.user_subject_stats   to authenticated;
grant select on public.user_daily_activity  to authenticated;

-- The views scan question_responses per user; make sure that path is indexed.
create index if not exists question_responses_user_topic_idx
  on public.question_responses (user_id, subject_id, topic);

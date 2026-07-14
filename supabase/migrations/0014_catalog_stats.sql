-- Real catalogue counts for every "numbers" surface (Browse, Create Test,
-- Search, Dashboard). These are aggregate COUNTS only — never answers — so they
-- are safe to expose to any signed-in user, unlike the answer columns locked
-- down in 0009.
--
-- Two views:
--   subject_stats — one row per subject: total + published question counts,
--                   topic count, and the subject's price/active flags.
--   topic_stats   — one row per (subject, topic): total + published counts.
-- Both read from public.questions, so they stay correct automatically as
-- questions are added, moved, or published.

create or replace view public.topic_stats as
select
  q.subject_id,
  q.subject,
  q.topic_id,
  q.topic,
  count(*)::int                                            as question_count,
  count(*) filter (where q.status = 'Published')::int      as published_count
from public.questions q
group by q.subject_id, q.subject, q.topic_id, q.topic;

create or replace view public.subject_stats as
select
  s.id                                                     as subject_id,
  s.name                                                   as subject,
  s.discipline,
  s.year,
  s.price_cents_monthly,
  s.price_cents_weekly,
  s.active,
  coalesce(cnt.question_count, 0)                          as question_count,
  coalesce(cnt.published_count, 0)                         as published_count,
  coalesce(cnt.topic_count, 0)                             as topic_count
from public.subjects s
left join (
  select subject_id,
         count(*)::int                                       as question_count,
         count(*) filter (where status = 'Published')::int   as published_count,
         count(distinct topic)::int                          as topic_count
  from public.questions
  group by subject_id
) cnt on cnt.subject_id = s.id;

-- Counts are non-sensitive; expose them to the app roles.
grant select on public.topic_stats   to anon, authenticated;
grant select on public.subject_stats to anon, authenticated;

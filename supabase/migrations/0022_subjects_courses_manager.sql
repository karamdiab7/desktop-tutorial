-- Course/Subject manager (FIX 3): richer subject metadata + manual ordering.
--
-- Adds two columns to subjects:
--   description — free-text blurb shown on Browse/Payment (was not editable).
--   sort_order — manual catalogue order; student-facing lists sort by this
--                first, then year, then name (0 = default, lower shows first).
-- Admins already have UPDATE on subjects (the Pricing tab PATCHes it directly),
-- so no new write RPC is needed.
--
-- subject_stats is refreshed to expose description, sort_order, and a
-- lecture_count. CREATE OR REPLACE VIEW only allows APPENDING columns (existing
-- ones keep their name/type/position), so the three new fields go at the end.

alter table public.subjects add column if not exists description text;
alter table public.subjects add column if not exists sort_order int not null default 0;

create index if not exists subjects_sort_order_idx on public.subjects(sort_order);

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
  coalesce(cnt.topic_count, 0)                             as topic_count,
  -- appended (CREATE OR REPLACE VIEW cannot reorder existing columns):
  s.description,
  s.sort_order,
  coalesce(lec.lecture_count, 0)                           as lecture_count
from public.subjects s
left join (
  select subject_id,
         count(*)::int                                       as question_count,
         count(*) filter (where status = 'Published')::int   as published_count,
         count(distinct topic)::int                          as topic_count
  from public.questions
  group by subject_id
) cnt on cnt.subject_id = s.id
left join (
  select subject_id, count(*)::int as lecture_count
  from public.lectures
  group by subject_id
) lec on lec.subject_id = s.id;

grant select on public.subject_stats to anon, authenticated;

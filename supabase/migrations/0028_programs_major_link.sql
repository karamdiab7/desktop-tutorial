-- =============================================================
-- 777Uni — Phase 3 of the student-experience plan: funnel-linked courses.
-- Resolves the deferred §8.1 decision (REALDATA-PLAN): subjects can now belong
-- to a specific major.
--
--   subjects.major_id — NULLABLE. null = shared across all majors (today's
--   global-by-year behaviour stays the default, so the existing Medicine
--   catalogue keeps working untouched). The funnel's "major" step becomes
--   real the moment a subject is assigned to one: student-facing queries
--   filter `major_id is null or major_id = <student's major>`.
--
-- universities/majors were previously managed only by SQL migrations (0016) —
-- public read policies existed but no write path. Admins get direct RLS write
-- policies (same pattern as "subjects manage" in 0004), so the new Programs
-- section can CRUD them over REST without new RPCs.
--
-- subject_stats is refreshed to expose major_id (appended — CREATE OR REPLACE
-- VIEW cannot reorder existing columns).
-- =============================================================

alter table public.subjects
  add column if not exists major_id uuid references public.majors(id) on delete set null;

create index if not exists subjects_major_idx on public.subjects(major_id);

drop policy if exists "universities admin manage" on public.universities;
create policy "universities admin manage" on public.universities
  for all using (public.current_app_role() = 'admin')
          with check (public.current_app_role() = 'admin');

drop policy if exists "majors admin manage" on public.majors;
create policy "majors admin manage" on public.majors
  for all using (public.current_app_role() = 'admin')
          with check (public.current_app_role() = 'admin');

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
  s.description,
  s.sort_order,
  coalesce(lec.lecture_count, 0)                           as lecture_count,
  -- appended (CREATE OR REPLACE VIEW cannot reorder existing columns):
  s.major_id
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

-- =============================================================
-- 777Uni — Student-IA rebuild, Phase A: per-university courses + logos.
-- Extends 0028 (major_id + Programs admin write policies). Locked product
-- decision: each university is INDEPENDENT — a course belongs to ONE
-- university (its own catalogue). major_id stays as an OPTIONAL finer scope.
--
-- Safe / idempotent per the data-integrity gate. Pre-flight on the live DB
-- (2026-07-24): JUST exists; 11 subjects, 404 questions, 1 enrollment; ZERO
-- duplicate subject names (so the unique(university_id,name) swap can't fail).
-- questions + enrollments follow subject_id, so the backfill only LINKS rows —
-- it creates/drops nothing; the totals must reconcile before ↔ after.
--
-- Logos reuse the existing public 'question-images' bucket (0019: public-read,
-- admin-write) under a 'universities/' prefix via RecallAuth.uploadImage — no
-- new bucket or storage policy needed. universities.logo_url stores the
-- returned public URL.
-- =============================================================

-- 1. University logo (public-read Storage URL; only admins write the row — the
--    "universities admin manage" policy from 0028 already covers this column).
alter table public.universities
  add column if not exists logo_url text;

-- 2. course -> university. Nullable in the DB so this migration and any future
--    insert are safe; the Courses editor requires it going forward. on delete
--    restrict protects content — you cannot delete a university that still
--    owns courses (the admin UI guards this with a clear message).
alter table public.subjects
  add column if not exists university_id uuid references public.universities(id) on delete restrict;

create index if not exists subjects_university_idx on public.subjects(university_id);

-- 3. Backfill every existing course to JUST (owner-confirmed). Abort LOUDLY if
--    JUST is missing rather than guess a target. Idempotent: only touches rows
--    not yet linked, so re-running is a no-op.
do $$
declare
  just_id     uuid;
  before_null int;
  after_null  int;
begin
  select id into just_id
  from public.universities
  where name = 'Jordan University of Science and Technology';

  if just_id is null then
    raise exception 'Phase A abort: JUST (Jordan University of Science and Technology) not found — cannot backfill subjects.university_id.';
  end if;

  select count(*) into before_null from public.subjects where university_id is null;
  update public.subjects set university_id = just_id where university_id is null;
  select count(*) into after_null from public.subjects where university_id is null;

  raise notice 'Phase A backfill: % course(s) linked to JUST; % remain unlinked (expected 0).', before_null, after_null;
end $$;

-- 4. Swap the global unique(name) for per-university uniqueness. Pre-flight
--    confirmed no duplicate names block this; if a dup is ever present, the
--    ADD CONSTRAINT fails loudly instead of silently merging catalogues.
alter table public.subjects drop constraint if exists subjects_name_key;

do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'subjects_university_name_key') then
    alter table public.subjects
      add constraint subjects_university_name_key unique (university_id, name);
  end if;
end $$;

-- 5. Expose university_id on subject_stats (APPENDED — CREATE OR REPLACE VIEW
--    cannot reorder existing columns; every prior column stays identical).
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
  s.major_id,
  -- appended in Phase A:
  s.university_id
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

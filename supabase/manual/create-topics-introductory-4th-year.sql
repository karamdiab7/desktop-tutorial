-- =============================================================
-- 777Uni — create the topics for the "Introductory Course 4th year" course,
-- with the names cleaned up.
--
-- RUN THIS IN THE SUPABASE SQL EDITOR (Dashboard → SQL Editor → paste → Run).
-- No local tooling; it works from a phone.
--
-- ---------------------------------------------------------------------------
-- WHY THE NAMES CHANGE
--
-- The capture filenames are shorthand and inconsistent — `derma`, `ortho`,
-- `INTERNAL MED`, `SURGARY` (misspelt), `PEDIATRIC1`. Topic names are shown to
-- students on the course page, in every block title, on Performance and in
-- search, so they get written properly here:
--
--   derma                            -> Dermatology
--   GENERAL HISTORY AND EXAMINATION  -> General History and Examination
--   gynecology1 + gynecology2        -> Gynecology
--   INTERNAL MED                     -> Internal Medicine
--   neurology                        -> Neurology
--   ortho                            -> Orthopedics
--   others                           -> Others
--   PEDIATRIC1 + 2 + 3               -> Pediatrics
--   SURGARY1 + SURGARY2              -> Surgery
--
-- NINE topics, from thirteen files. Gynecology, Pediatrics and Surgery were
-- each captured across several files; they are ONE topic each, and their files
-- must go through a single converter run so the extra parts don't import as a
-- duplicate set.
--
-- These exact strings are what `--topic` must be given at import. The importer
-- matches on the name, so a mismatch here loads questions with no topic_id and
-- they never appear under the course.
--
-- SAFETY
--   * idempotent — `on conflict (subject_id, name) do nothing`, so re-running
--     adds nothing and cannot duplicate a topic;
--   * touches only public.topics. No questions, no enrolments, no other course;
--   * aborts with a clear message if the course is missing or ambiguous, rather
--     than guessing which subject you meant.
-- =============================================================

-- 1) What the course is actually called. Check this list first — the name in
--    the database is what matters, not the folder name on your PC.
select id, name, year, active, created_at
  from public.subjects
 order by created_at desc
 limit 10;

-- 2) Create the topics.
do $$
declare
  sid   uuid;
  hits  int;
  added int;
begin
  select count(*) into hits
    from public.subjects
   where name ilike '%introductor%';

  if hits = 0 then
    raise exception
      'No course whose name contains "introductor". Create it in Admin Console '
      '→ Courses first, or replace the match below with the exact name.';
  elsif hits > 1 then
    raise exception
      '% courses match "introductor" — ambiguous. Replace the match below with '
      'the exact name.', hits;
  end if;

  select id into sid
    from public.subjects
   where name ilike '%introductor%';

  insert into public.topics (subject_id, name) values
    (sid, 'General History and Examination'),
    (sid, 'Internal Medicine'),
    (sid, 'Surgery'),
    (sid, 'Pediatrics'),
    (sid, 'Gynecology'),
    (sid, 'Neurology'),
    (sid, 'Orthopedics'),
    (sid, 'Dermatology'),
    (sid, 'Others')
  on conflict (subject_id, name) do nothing;

  get diagnostics added = row_count;
  raise notice 'course %, topics added: % (of 9; anything already there was left alone)', sid, added;
end $$;

-- 3) Confirm. Expect exactly these nine, spelled as shown.
select t.name as topic,
       (select count(*) from public.questions q where q.topic_id = t.id) as questions
  from public.topics t
  join public.subjects s on s.id = t.subject_id
 where s.name ilike '%introductor%'
 order by t.created_at;

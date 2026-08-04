-- =============================================================
-- 777Uni — what everyone else did with this question.
--
-- Two roadmap items (B2 peer percentages, B3 automatic wrong-key detection) are
-- the same number read two ways: of the students who answered this question,
-- how many got it right.
--
--   Low, with enough answers, shown to an ADMIN  -> the key is probably wrong.
--   Any value, with enough answers, shown to a STUDENT -> "68% got this right".
--
-- So it is computed once, here, and read by both. Building it twice would let
-- the console and the runner disagree about the same question, which is the
-- exact failure the shared RecallBlock/RecallBrand helpers exist to prevent.
--
-- THE THRESHOLD IS THE WHOLE DESIGN. A percentage over three answers is noise
-- dressed as data: it would show a student "33% of peers got this right" on the
-- strength of one person's bad morning, and it would send an admin to rewrite a
-- correct answer key. Below MIN_N nothing is returned at all — not zero, not a
-- guess. The runner already hides its peer tile when there is no figure, which
-- is why that tile has been sitting empty rather than lying since A1.
--
-- Correctness is measured on the FIRST answer, not the latest. question_responses
-- keeps a running record that improves as a student re-answers, so "correct"
-- drifts upward over time; a key-detection signal built on it would quietly heal
-- itself while the key stayed wrong. first_correct is what actually happened the
-- first time a human met the question cold.
-- =============================================================

-- Cohort size below which nothing is reported, for either audience.
create or replace function public.cohort_min_n()
returns int language sql immutable set search_path to '' as $$ select 10 $$;

-- ---------- the shared aggregate ----------
-- The cohort is students who have seen the question EXACTLY ONCE. For those
-- rows, and only those, `correct` is still the first answer — nobody has had a
-- second go at it. Anyone who has re-answered is excluded from both the
-- numerator and the denominator rather than counted with a drifted value, so
-- the figure means one clean thing: of the people who met this question cold,
-- this many got it right. It is a smaller n than "all answers"; that is the
-- price of it being true, and the threshold below is what protects it.
create or replace view public.question_cohort as
  select r.question_id,
         count(*) filter (where r.times_answered = 1)::int              as answers,
         count(*) filter (where r.times_answered = 1 and r.correct)::int as first_right
  from public.question_responses r
  group by r.question_id
  having count(*) filter (where r.times_answered = 1) > 0;

-- The view aggregates other people's rows, so it must not be readable directly.
revoke all on public.question_cohort from anon, authenticated;

-- ---------- B2: what a student may see ----------
-- Percentage only, never counts, and never below the threshold. Returning the
-- cohort size would let a student work out how many people are on the course.
create or replace function public.question_peer_pct(p_question_id text)
returns int
language sql
stable
security definer
set search_path to ''
as $function$
  select case
           when c.answers >= public.cohort_min_n()
           then round((c.first_right::numeric / c.answers) * 100)::int
           else null
         end
  from public.question_cohort c
  where c.question_id = p_question_id;
$function$;

revoke execute on function public.question_peer_pct(text) from anon;
grant execute on function public.question_peer_pct(text) to authenticated;

-- ---------- B3: what an admin needs to see ----------
-- A question most people get wrong is usually a wrong key, not a hard question.
-- 20% on a five-option MCQ is chance: at or below that, the students are not
-- failing to know the answer, they are being marked against the wrong one.
create or replace function public.admin_suspect_keys()
returns table (question_id text, answers int, pct_correct int)
language sql
stable
security definer
set search_path to ''
as $function$
  select c.question_id, c.answers,
         round((c.first_right::numeric / c.answers) * 100)::int
  from public.question_cohort c
  where public.current_app_role() = 'admin'
    and c.answers >= public.cohort_min_n()
    and (c.first_right::numeric / c.answers) <= 0.20
  order by (c.first_right::numeric / c.answers), c.answers desc
  limit 500;
$function$;

revoke execute on function public.admin_suspect_keys() from anon;
grant execute on function public.admin_suspect_keys() to authenticated;

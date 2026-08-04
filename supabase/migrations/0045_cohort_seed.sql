-- =============================================================
-- 777Uni — one pool: the imported answer distribution plus our own students.
--
-- 0043 built question_cohort from question_responses alone, which meant the peer
-- percentage and the wrong-key detector were both correct and both silent: one
-- student is not a cohort, and they stay dark until ten people have answered a
-- question cold.
--
-- The import sources carry an answer distribution per question — the share of
-- people who picked each option — and it was being discarded at import. 499 of
-- them survive the sizing rules in data/imports/cohort_seed.py, with cohorts
-- from 10 to 444, median 206. Loaded here as a SEED, they make both features
-- real immediately for the courses that have them.
--
-- THE SEED AND OUR OWN ANSWERS STAY IN SEPARATE TABLES and are summed in the
-- view. Not for display — nothing student-facing distinguishes them, and nothing
-- names a source — but because they have opposite lifecycles. The seed is
-- immutable historical fact loaded by a script; our counts change every time
-- somebody answers. Merging them into one mutable table would make it impossible
-- to reload a seed, or to answer "how much of this is ours yet?".
--
-- n IS A LOWER BOUND, not a measurement. Every multiple of a fitting denominator
-- also fits the percentages, so the loader takes the smallest and the true cohort
-- is at least that. Understating the seed's weight is the safe direction: it can
-- only ever make our own students count for relatively more.
-- =============================================================

create table if not exists public.question_cohort_seed (
  question_id    text        primary key references public.questions(id) on delete cascade,
  n              int         not null check (n > 0),
  correct_count  int         not null check (correct_count >= 0),
  correct_letter text        not null,
  -- letter -> count, so the per-choice bars have a source when they are built.
  -- The runner's `pct` has always been a hardcoded 0 because question_responses
  -- records whether you were right, not what you picked.
  by_letter      jsonb       not null,
  source         text,                      -- which capture session it came from
  loaded_at      timestamptz not null default now(),
  check (correct_count <= n)
);

-- It aggregates other people's answers, so it is never read directly by a
-- client — only through the SECURITY DEFINER functions from 0043.
alter table public.question_cohort_seed enable row level security;
revoke all on public.question_cohort_seed from anon, authenticated;

-- ---------- the blended pool ----------
-- Replaces the 0043 view. Same name, same columns, same meaning — so
-- question_peer_pct(), admin_suspect_keys() and cohort_min_n() are untouched.
--
-- Our side keeps the cold-cohort rule 0043 established: only rows where
-- times_answered = 1, because `correct` drifts upward as a student re-answers
-- and a wrong-key signal built on it would quietly heal itself while the key
-- stayed wrong. The seed is first-answers by construction.
create or replace view public.question_cohort as
  with ours as (
    select r.question_id,
           count(*) filter (where r.times_answered = 1)::int              as answers,
           count(*) filter (where r.times_answered = 1 and r.correct)::int as first_right
    from public.question_responses r
    group by r.question_id
  )
  select coalesce(s.question_id, o.question_id)              as question_id,
         (coalesce(s.n, 0) + coalesce(o.answers, 0))::int    as answers,
         (coalesce(s.correct_count, 0)
          + coalesce(o.first_right, 0))::int                 as first_right
  from public.question_cohort_seed s
  full outer join ours o on o.question_id = s.question_id
  where coalesce(s.n, 0) + coalesce(o.answers, 0) > 0;

revoke all on public.question_cohort from anon, authenticated;

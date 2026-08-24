-- =============================================================
-- 777Uni — what everyone else PICKED, not just whether they were right.
--
-- The bars under each choice in the runner have shown a hardcoded 0 since the
-- day they were written, because there was nothing to put in them. There is
-- now, and both halves were built for exactly this:
--
--   question_cohort_seed.by_letter (0045) — the imported distribution. Its own
--     header says it is stored "so the per-choice bars have a source when they
--     are built". 499 questions, cohorts 10 to 444.
--   question_responses.first_letter (0047) — ours. Written on the FIRST answer
--     and deliberately absent from the ON CONFLICT update, so it records what
--     the student picked meeting the question cold. Its header ends: "This does
--     not switch the choice bars on. It makes them possible."
--
-- This switches them on.
--
-- THE DISTRIBUTION CARRIES ITS OWN DENOMINATOR, and that is the one thing here
-- that is easy to get wrong. first_letter was added in 0047 and CANNOT be
-- backfilled — the data was never recorded — so every answer given before that
-- migration contributes to question_cohort.answers but not to this. Gating on
-- the cohort's n would show a five-bar breakdown of two people's choices under
-- a question forty people have answered. It is gated on its own total instead,
-- against the same cohort_min_n() threshold, for the same reason 0043 gives:
-- a percentage over three answers is noise dressed as data.
--
-- ONLY FOR A QUESTION YOU HAVE ALREADY ANSWERED. This is a stronger rule than
-- question_peer_pct needs, and it is not symmetry for its own sake. "82% got
-- this right" tells you nothing about WHICH option is right. "63% picked C"
-- usually does. Handing that out for an unanswered question would be a hint
-- machine, and it would undo the column locks in 0008/0009 through the side
-- door. The rule and its proof are the same ones get_answered_question (0048)
-- uses: the row in question_responses is the evidence you earned it.
--
-- Counts are never returned, only percentages — 0043's rule, because a cohort
-- size lets a student work out how many people are on the course.
-- =============================================================

-- ---------- the blended per-letter pool ----------
-- Same shape of union as the 0045 question_cohort view, and the same cold-answer
-- rule on our side: times_answered = 1 only. A student who re-answers has been
-- shown the correct letter, so what they pick the second time is a memory test,
-- not a distribution.
create or replace view public.question_choice_cohort as
  with ours as (
    select r.question_id, r.first_letter as letter, count(*)::int as n
    from public.question_responses r
    where r.times_answered = 1
      and r.first_letter is not null
    group by r.question_id, r.first_letter
  ),
  seeded as (
    select s.question_id, kv.key as letter, kv.value::int as n
    from public.question_cohort_seed s,
         lateral jsonb_each_text(s.by_letter) kv
  ),
  pooled as (
    select question_id, letter, sum(n)::int as n
    from (select * from ours union all select * from seeded) u
    group by question_id, letter
  )
  select question_id,
         letter,
         n,
         sum(n) over (partition by question_id)::int as total
  from pooled;

-- It aggregates other people's answers, so no client ever reads it directly.
revoke all on public.question_choice_cohort from anon, authenticated;

-- ---------- what a student may see ----------
-- LARGEST REMAINDER, so the bars sum to 100. Rounding each letter independently
-- gives 99 or 101 often enough that a student would notice, and a set of
-- percentages that does not add up undermines every other number on the page.
create or replace function public.question_choice_pct(p_question_id text)
returns jsonb
language plpgsql
stable
security definer
set search_path to ''
as $function$
declare
  uid uuid := (select auth.uid());
  out jsonb;
begin
  if uid is null then
    return null;
  end if;

  -- earned it, or nothing. See the header.
  if not exists (
    select 1 from public.question_responses r
    where r.user_id = uid and r.question_id = p_question_id
  ) then
    return null;
  end if;

  with c as (
    select letter, n, total
    from public.question_choice_cohort
    where question_id = p_question_id
      and total >= public.cohort_min_n()
  ),
  base as (
    select letter,
           floor(n * 100.0 / total)::int as floor_pct,
           (n * 100.0 / total) - floor(n * 100.0 / total) as remainder
    from c
  ),
  ranked as (
    select letter,
           floor_pct,
           row_number() over (order by remainder desc, letter) as rn,
           (100 - sum(floor_pct) over ())::int as short
    from base
  )
  select jsonb_object_agg(letter, floor_pct + case when rn <= short then 1 else 0 end)
  into out
  from ranked;

  return out;   -- null when the cohort is too small: the bars stay hidden
end;
$function$;

-- anon inherits EXECUTE from PUBLIC, so revoking from anon succeeds, changes
-- nothing, and looks like a fix. Revoke from PUBLIC and grant to authenticated
-- — the correction 0044 applied across the rest of the surface.
revoke execute on function public.question_choice_pct(text) from public;
revoke execute on function public.question_choice_pct(text) from anon;
grant execute on function public.question_choice_pct(text) to authenticated;

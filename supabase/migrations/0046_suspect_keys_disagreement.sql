-- =============================================================
-- 777Uni — a wrong key looks like disagreement, not like a low score.
--
-- The "<=20% correct" rule from 0043 flags nothing across 289 seeded questions,
-- and a detector that never fires is not earning its place. That rule was the
-- only one available at the time, when the pool held a correct/total count and
-- nothing else.
--
-- The seed carries the whole distribution, so a sharper signal is possible now:
-- the crowd picking a DIFFERENT option than the key, by a clear margin. A low
-- score on its own is just a hard question; the crowd converging somewhere else
-- is what a mis-keyed answer actually looks like. mcq-51901 is the case in
-- point — 34% chose our key, 60% chose something else, out of 146.
--
-- Both rules stand: a question at or below chance is worth a look whatever the
-- shape of its distribution.
--
-- Dropped rather than replaced because the return type gains a `reason` column,
-- and create-or-replace cannot change a signature.
-- =============================================================
drop function if exists public.admin_suspect_keys();

create function public.admin_suspect_keys()
returns table (question_id text, answers int, pct_correct int, reason text)
language sql
stable
security definer
set search_path to ''
as $function$
  with seed_top as (
    select s.question_id, s.n, s.correct_count, s.correct_letter,
           (select key from jsonb_each_text(s.by_letter)
             order by value::int desc limit 1)   as top_letter,
           (select max(value::int) from jsonb_each_text(s.by_letter)) as top_count
    from public.question_cohort_seed s
  )
  select c.question_id, c.answers,
         round((c.first_right::numeric / c.answers) * 100)::int,
         case
           when t.question_id is not null
                and t.top_letter is distinct from t.correct_letter
                and t.top_count - t.correct_count >= 0.10 * t.n
             then 'most picked ' || t.top_letter || ', key says ' || t.correct_letter
           else 'at or below chance'
         end
  from public.question_cohort c
  left join seed_top t on t.question_id = c.question_id
  where public.current_app_role() = 'admin'
    and c.answers >= public.cohort_min_n()
    and (
      (c.first_right::numeric / c.answers) <= 0.20
      or (t.question_id is not null
          and t.top_letter is distinct from t.correct_letter
          and t.top_count - t.correct_count >= 0.10 * t.n)
    )
  order by (c.first_right::numeric / c.answers), c.answers desc
  limit 500;
$function$;

revoke execute on function public.admin_suspect_keys() from public;
grant execute on function public.admin_suspect_keys() to authenticated;

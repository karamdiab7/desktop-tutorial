-- Analytics aggregates for the admin console's Analytics section (M2,
-- admin-dashboard plan Phase 4). Same shape as admin_dashboard_stats (0023)
-- but windowed: p_days picks the date range (7 / 30 / 90 from the UI, clamped
-- 7..365). Admin-gated SECURITY DEFINER, day boundaries in Asia/Amman.
create or replace function public.admin_analytics(p_days int default 30)
returns jsonb
language plpgsql
stable
security definer
set search_path to ''
as $$
declare
  tz constant text := 'Asia/Amman';
  days int;
  today date;
  start_day date;
  result jsonb;
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;

  days := least(greatest(coalesce(p_days, 30), 7), 365);
  today := (now() at time zone tz)::date;
  start_day := today - (days - 1);

  select jsonb_build_object(
    'days', days,

    'totals', (
      select jsonb_build_object(
        'students_total', (select count(*) from public.profiles where role <> 'admin'),
        'new_students', (select count(*) from public.profiles
                         where role <> 'admin' and (created_at at time zone tz)::date >= start_day),
        'attempts', count(*),
        'answered', coalesce(sum(coalesce(answered, 0)), 0),
        'correct',  coalesce(sum(coalesce(correct,  0)), 0)
      ) from public.attempts where (created_at at time zone tz)::date >= start_day
    ),

    'signups_by_day', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'day', to_char(d.day, 'YYYY-MM-DD'), 'n', coalesce(p.n, 0)
             ) order by d.day), '[]'::jsonb)
      from (select generate_series(start_day, today, interval '1 day')::date as day) d
      left join (
        select (created_at at time zone tz)::date as day, count(*)::int as n
        from public.profiles
        where role <> 'admin' and (created_at at time zone tz)::date >= start_day
        group by 1
      ) p using (day)
    ),

    'attempts_by_day', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'day',      to_char(d.day, 'YYYY-MM-DD'),
               'attempts', coalesce(a.n, 0),
               'answered', coalesce(a.answered, 0),
               'correct',  coalesce(a.correct, 0)
             ) order by d.day), '[]'::jsonb)
      from (select generate_series(start_day, today, interval '1 day')::date as day) d
      left join (
        select (created_at at time zone tz)::date as day,
               count(*)::int as n,
               sum(coalesce(answered, 0))::int as answered,
               sum(coalesce(correct,  0))::int as correct
        from public.attempts
        where (created_at at time zone tz)::date >= start_day
        group by 1
      ) a using (day)
    ),

    -- Whole catalogue, windowed attempt stats + all-time active enrollments.
    'per_subject', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'subject', nm,
               'attempts', coalesce(att, 0), 'answered', coalesce(ans, 0),
               'correct', coalesce(corr, 0), 'active_enrollments', coalesce(enr, 0)
             ) order by coalesce(ans, 0) desc, coalesce(enr, 0) desc, nm), '[]'::jsonb)
      from (
        select coalesce(a.subject, 'Unknown') as nm,
               count(*)::int as att,
               sum(coalesce(a.answered, 0))::int as ans,
               sum(coalesce(a.correct,  0))::int as corr
        from public.attempts a
        where (a.created_at at time zone tz)::date >= start_day
        group by 1
      ) at_
      full join (
        select s.name as nm, count(e.id)::int as enr
        from public.subjects s
        left join public.enrollments e
          on e.subject_id = s.id and e.product = 'qbank' and e.status = 'active'
         and (e.expires_at is null or e.expires_at > now())
        group by s.name
      ) en using (nm)
    ),

    'per_topic', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'subject', subj, 'topic', top, 'answered', ans, 'correct', corr
             ) order by ans desc), '[]'::jsonb)
      from (
        select coalesce(q.subject, 'Unknown') as subj,
               coalesce(ai.topic, q.topic, 'General') as top,
               count(*) filter (where ai.status in ('correct','incorrect'))::int as ans,
               count(*) filter (where ai.status = 'correct')::int as corr
        from public.attempt_items ai
        join public.attempts a on a.id = ai.attempt_id
        left join public.questions q on q.id = ai.question_id
        where (a.created_at at time zone tz)::date >= start_day
        group by 1, 2
        having count(*) filter (where ai.status in ('correct','incorrect')) > 0
        order by ans desc
        limit 20
      ) t
    ),

    -- Ranked by miss RATE (then volume), not raw miss count.
    'hardest', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'question_id', qid, 'stem', stem, 'subject', subj,
               'answered', ans, 'misses', mis
             ) order by rate desc, ans desc), '[]'::jsonb)
      from (
        select ai.question_id as qid,
               left(min(q.stem), 140) as stem,
               min(q.subject) as subj,
               count(*) filter (where ai.status in ('correct','incorrect'))::int as ans,
               count(*) filter (where ai.status = 'incorrect')::int as mis,
               (count(*) filter (where ai.status = 'incorrect'))::numeric
                 / nullif(count(*) filter (where ai.status in ('correct','incorrect')), 0) as rate
        from public.attempt_items ai
        join public.attempts a on a.id = ai.attempt_id
        join public.questions q on q.id = ai.question_id
        where (a.created_at at time zone tz)::date >= start_day
        group by ai.question_id
        having count(*) filter (where ai.status = 'incorrect') > 0
        order by rate desc, ans desc
        limit 10
      ) h
    )

  ) into result;

  return result;
end;
$$;

revoke execute on function public.admin_analytics(int) from public, anon;
grant execute on function public.admin_analytics(int) to authenticated;

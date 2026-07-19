-- Admin dashboard aggregates for the console Overview (M2, admin-dashboard plan
-- Phase 2). One SECURITY DEFINER RPC returns every cross-user metric in a single
-- round trip, because RLS (correctly) hides other users' profiles / attempts /
-- enrollments / trial_usage rows from the admin's browser session. Explicit
-- admin check inside the body — same pattern as admin_list_questions (0012) /
-- admin_upsert_questions (0015) / admin_set_enrollment (0021).
--
-- Day boundaries use Asia/Amman: the audience is Jordanian universities, so
-- "attempts today" should match the owner's calendar day, not UTC.
create or replace function public.admin_dashboard_stats()
returns jsonb
language plpgsql
stable
security definer
set search_path to ''
as $$
declare
  tz constant text := 'Asia/Amman';
  today date;
  result jsonb;
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;

  today := (now() at time zone tz)::date;

  select jsonb_build_object(

    -- Everyone who isn't the owner: students + creators.
    'students', (
      select jsonb_build_object(
        'total',     count(*),
        'new_7d',    count(*) filter (where created_at >= now() - interval '7 days'),
        'suspended', count(*) filter (where coalesce(suspended, false))
      ) from public.profiles where role <> 'admin'
    ),

    'enrollments', (
      select jsonb_build_object(
        'active', count(*) filter (where status = 'active'
                                     and (expires_at is null or expires_at > now())),
        'new_7d', count(*) filter (where created_at >= now() - interval '7 days')
      ) from public.enrollments where product = 'qbank'
    ),

    'attempts', (
      select jsonb_build_object(
        'today', count(*) filter (where (created_at at time zone tz)::date = today),
        'week',  count(*) filter (where created_at >= now() - interval '7 days'),
        'total', count(*)
      ) from public.attempts
    ),

    -- Trial→paid: users who burned trial questions vs. those of them who now
    -- hold an active qbank enrollment.
    'trial', (
      select jsonb_build_object(
        'trial_users', (
          select count(distinct user_id) from public.trial_usage
          where questions_used > 0
        ),
        'converted_users', (
          select count(distinct t.user_id)
          from public.trial_usage t
          where t.questions_used > 0
            and exists (
              select 1 from public.enrollments e
              where e.user_id = t.user_id and e.product = 'qbank'
                and e.status = 'active'
                and (e.expires_at is null or e.expires_at > now())
            )
        )
      )
    ),

    -- Content health: questions a student can hit that we can't fully serve.
    'content', (
      select jsonb_build_object(
        'no_explanation', count(*) filter (where jsonb_array_length(explanation_blocks) = 0),
        'no_correct',     count(*) filter (where coalesce(correct, '') = '')
      ) from public.questions
    ),

    -- Dense 30-day series (zero-filled) for the Overview chart.
    'attempts_by_day', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'day',      to_char(d.day, 'YYYY-MM-DD'),
               'attempts', coalesce(a.n, 0),
               'answered', coalesce(a.answered, 0),
               'correct',  coalesce(a.correct, 0)
             ) order by d.day), '[]'::jsonb)
      from (select generate_series(today - 29, today, interval '1 day')::date as day) d
      left join (
        select (created_at at time zone tz)::date as day,
               count(*)::int                 as n,
               sum(coalesce(answered, 0))::int as answered,
               sum(coalesce(correct,  0))::int as correct
        from public.attempts
        where (created_at at time zone tz)::date >= today - 29
        group by 1
      ) a using (day)
    ),

    'accuracy_by_subject', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'subject', subject, 'answered', answered, 'correct', correct
             ) order by answered desc), '[]'::jsonb)
      from (
        select coalesce(subject, 'Unknown')     as subject,
               sum(coalesce(answered, 0))::int  as answered,
               sum(coalesce(correct,  0))::int  as correct
        from public.attempts
        group by 1
        having sum(coalesce(answered, 0)) > 0
      ) x
    ),

    'most_missed', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'question_id', question_id, 'stem', stem, 'subject', subject,
               'misses', misses, 'answered', answered
             ) order by misses desc), '[]'::jsonb)
      from (
        select ai.question_id,
               left(min(q.stem), 140) as stem,
               min(q.subject)         as subject,
               count(*) filter (where ai.status = 'incorrect')::int              as misses,
               count(*) filter (where ai.status in ('correct','incorrect'))::int as answered
        from public.attempt_items ai
        join public.questions q on q.id = ai.question_id
        group by ai.question_id
        having count(*) filter (where ai.status = 'incorrect') > 0
        order by count(*) filter (where ai.status = 'incorrect') desc
        limit 10
      ) m
    ),

    -- Activity feed sources (the client merges these with its local
    -- recently-edited questions list).
    'recent_signups', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'name', coalesce(nullif(name, ''), email, 'Unnamed'),
               'role', role, 'at', created_at
             ) order by created_at desc), '[]'::jsonb)
      from (
        select name, email, role, created_at
        from public.profiles order by created_at desc limit 6
      ) p
    ),

    'recent_enrollments', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'name',    coalesce(nullif(p.name, ''), p.email, 'Unnamed'),
               'subject', coalesce(s.name, 'Unknown subject'),
               'at',      e.created_at
             ) order by e.created_at desc), '[]'::jsonb)
      from (
        select user_id, subject_id, created_at
        from public.enrollments where product = 'qbank'
        order by created_at desc limit 6
      ) e
      join public.profiles p on p.id = e.user_id
      left join public.subjects s on s.id = e.subject_id
    )

  ) into result;

  return result;
end;
$$;

-- Callable only by signed-in users; the body enforces admin. Functions get
-- EXECUTE to PUBLIC by default (see 0005), so revoke explicitly.
revoke execute on function public.admin_dashboard_stats() from public, anon;
grant execute on function public.admin_dashboard_stats() to authenticated;

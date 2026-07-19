-- Per-subject active-enrollment counts for the admin console's Monetization
-- section (M2, admin-dashboard plan Phase 5). Enrollment rows are RLS-scoped
-- to their owner, so the cross-user counts need an admin-gated SECURITY
-- DEFINER RPC (0021/0023/0024 pattern). List prices stay client-side
-- (subject_stats) — no payments table exists yet, so no revenue is reported.
create or replace function public.admin_enrollment_summary()
returns jsonb
language plpgsql
stable
security definer
set search_path to ''
as $$
declare
  result jsonb;
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;

  select jsonb_build_object(
    'by_subject', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'subject_id', s.id, 'subject', s.name, 'active', coalesce(e.n, 0)
             ) order by s.sort_order nulls last, s.year, s.name), '[]'::jsonb)
      from public.subjects s
      left join (
        select subject_id, count(*)::int as n
        from public.enrollments
        where product = 'qbank' and status = 'active'
          and (expires_at is null or expires_at > now())
        group by 1
      ) e on e.subject_id = s.id
    )
  ) into result;

  return result;
end;
$$;

revoke execute on function public.admin_enrollment_summary() from public, anon;
grant execute on function public.admin_enrollment_summary() to authenticated;

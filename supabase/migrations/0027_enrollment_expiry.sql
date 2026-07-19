-- =============================================================
-- 777Uni — Phase 2 of the student-experience plan: subscription-driven access.
--
-- 0021's admin_set_enrollment always wrote expires_at = null, so every manual
-- grant was a lifetime grant. The RPC now takes an optional expiry:
--   p_expires_at = null  -> lifetime (unchanged default, old 3-arg calls keep
--                           working via the parameter default)
--   p_expires_at = date  -> access until then; RLS already enforces expiry
--                           everywhere (0004/0007/0008/0010), so granting with
--                           a date is all it takes.
-- "Extend" and "Renew" are the same upsert with a later date. Revoke still
-- deletes the row; an EXPIRED row is deliberately kept as history so the
-- console can offer one-click renew.
--
-- admin_expiring_enrollments powers the Overview "expiring this week" list:
-- active qbank enrollments expiring in the next 7 days, plus ones that
-- expired in the last 7 days (so a missed renewal doesn't vanish silently).
-- Admin-only via the same explicit role check as 0015/0021.
-- =============================================================

drop function if exists public.admin_set_enrollment(uuid, uuid, text);

create or replace function public.admin_set_enrollment(
  p_user_id uuid, p_subject_id uuid, p_status text, p_expires_at timestamptz default null
) returns void
language plpgsql
security definer
set search_path to ''
as $$
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;

  if p_status = 'revoked' then
    delete from public.enrollments
     where user_id = p_user_id and subject_id = p_subject_id and product = 'qbank';
  else
    insert into public.enrollments (user_id, subject_id, product, status, expires_at)
    values (p_user_id, p_subject_id, 'qbank', 'active', p_expires_at)
    on conflict (user_id, subject_id, product)
      do update set status = 'active', expires_at = excluded.expires_at;
  end if;
end;
$$;

grant execute on function public.admin_set_enrollment(uuid, uuid, text, timestamptz) to authenticated;

create or replace function public.admin_expiring_enrollments()
returns table (
  user_id    uuid,
  name       text,
  email      text,
  subject_id uuid,
  subject    text,
  expires_at timestamptz,
  expired    boolean
)
language sql
security definer
set search_path to ''
as $$
  select e.user_id,
         p.name,
         p.email,
         e.subject_id,
         s.name as subject,
         e.expires_at,
         (e.expires_at <= now()) as expired
  from public.enrollments e
  join public.profiles p on p.id = e.user_id
  left join public.subjects s on s.id = e.subject_id
  where public.current_app_role() = 'admin'
    and e.product = 'qbank'
    and e.status = 'active'
    and e.expires_at is not null
    and e.expires_at between now() - interval '7 days' and now() + interval '7 days'
  order by e.expires_at;
$$;

grant execute on function public.admin_expiring_enrollments() to authenticated;

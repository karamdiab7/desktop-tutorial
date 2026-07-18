-- Admin course-access control.
--
-- The Payment page tells students "send us your selection, we activate it
-- manually," but there was no way for the owner to actually grant/revoke a
-- subject: enrollments is READ everywhere, and student RLS ("enroll own")
-- blocks writing another user's rows. This SECURITY DEFINER RPC lets an admin
-- set a student's qbank enrollment, gated by an explicit admin check inside the
-- body — same pattern as admin_upsert_questions (0015) / admin_list_questions.
--
-- p_status:
--   'active'  -> grant (upsert an active enrollments row, clear any expiry)
--   'revoked' -> revoke (delete the enrollments row)
-- Only the 'qbank' product is managed here (lectures are deferred, M6).
create or replace function public.admin_set_enrollment(
  p_user_id uuid, p_subject_id uuid, p_status text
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
    values (p_user_id, p_subject_id, 'qbank', 'active', null)
    on conflict (user_id, subject_id, product)
      do update set status = 'active', expires_at = null;
  end if;
end;
$$;

grant execute on function public.admin_set_enrollment(uuid, uuid, text) to authenticated;

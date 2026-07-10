-- =============================================================
-- 777Uni — fix a NULL-logic hole in get_lecture_playback()
--
-- Bug found in live testing: `ok := (l.creator_id = uid) or ...`. When a
-- lecture has creator_id = NULL, that comparison is NULL, and in SQL
-- `NULL OR false OR false` = NULL (not false). The guard `if not ok` then
-- evaluated `not NULL` = NULL, which is NOT true, so the RAISE was skipped and
-- the video was returned to an unauthorized user. Fix: coalesce the access
-- check to a hard boolean so anything other than an explicit TRUE denies.
-- =============================================================

create or replace function public.get_lecture_playback(p_lecture_id uuid)
returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare l public.lectures; uid uuid := (select auth.uid()); ok boolean;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;
  select * into l from public.lectures where id = p_lecture_id;
  if not found then
    raise exception 'Lecture not found.' using errcode = 'P0002';
  end if;

  ok := coalesce(l.creator_id = uid, false)
     or (public.current_app_role() = 'admin')
     or exists (
        select 1 from public.enrollments e
        where e.user_id = uid and e.product = 'lectures'
          and e.subject_id = l.subject_id
          and (e.expires_at is null or e.expires_at > now()));

  if coalesce(ok, false) is not true then
    raise exception 'You are not enrolled for these lectures.' using errcode = 'P0001';
  end if;

  return jsonb_build_object('lectureId', l.id, 'title', l.title, 'videoId', l.video_id);
end;
$$;
revoke execute on function public.get_lecture_playback(uuid) from public, anon;
grant execute on function public.get_lecture_playback(uuid) to authenticated;

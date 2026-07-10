-- =============================================================
-- 777Uni — let signup record "I'm joining as Creator" safely
--
-- The Auth screen lets a new user pick Student or Creator. Picking Creator
-- must NOT grant the 'creator' role directly (that would be the same
-- self-escalation hole M2 closed) — it should land them as
-- 'creator-pending' (HANDOFF.md's documented status: "applied, awaiting
-- owner approval"). An admin promotes creator-pending -> creator by hand.
--
-- This only changes what handle_new_user() writes on INSERT (server-side,
-- SECURITY DEFINER trigger — never a value the client can set on an update).
-- Any wants_role value other than 'creator' is ignored; 'admin' can never be
-- requested this way.
-- =============================================================

create or replace function public.handle_new_user()
returns trigger
language plpgsql security definer set search_path = ''
as $$
declare
  wants text := new.raw_user_meta_data->>'wants_role';
  assigned text := case when wants = 'creator' then 'creator-pending' else 'student' end;
begin
  insert into public.profiles (id, email, name, role)
  values (new.id, new.email,
          coalesce(new.raw_user_meta_data->>'name', ''), assigned)
  on conflict (id) do nothing;
  return new;
end;
$$;

revoke execute on function public.handle_new_user() from public;

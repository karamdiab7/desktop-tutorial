-- Security: guard_profile_role only protected `role`, but the UPDATE column
-- grant + "profiles self update" RLS also let a user change their own
-- `suspended` flag — i.e. a suspended student could un-suspend themselves.
-- Same bug class as the migration-0015 lockdown. Extend the guard so only
-- admins may change `suspended` (role stays guarded exactly as before).

create or replace function public.guard_profile_role()
returns trigger
language plpgsql
security definer
set search_path to ''
as $function$
begin
  if auth.uid() is not null and public.current_app_role() <> 'admin' then
    if new.role is distinct from old.role then
      new.role := old.role;
    end if;
    if new.suspended is distinct from old.suspended then
      new.suspended := old.suspended;
    end if;
  end if;
  return new;
end; $function$;

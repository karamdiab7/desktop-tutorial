-- Accounts management needs a way to suspend/restore a user without deleting
-- their profile. The M1 profiles table had no such flag, so the admin console's
-- Suspend/Restore action had nowhere to persist. Add a boolean, default false
-- (everyone active). RLS already lets an admin update any profile row
-- (see "profiles self update" in 0004), and the guard_profile_role trigger only
-- guards the role column, so toggling suspended by an admin is allowed.
alter table public.profiles
  add column if not exists suspended boolean not null default false;

-- =============================================================
-- 777Uni — security hardening: lock down internal helper/trigger functions
--
-- Supabase's advisor flagged that current_app_role(), handle_new_user(), and
-- guard_profile_role() were publicly callable via the REST RPC endpoint
-- (e.g. /rest/v1/rpc/current_app_role) because Postgres grants EXECUTE to
-- PUBLIC by default when a function is created.
--
-- handle_new_user() and guard_profile_role() are pure TRIGGER functions —
-- they only ever run via the trigger mechanism, never as a policy expression
-- or a direct call, so they can be locked down completely.
--
-- current_app_role() is different: it is called INSIDE several RLS policy
-- USING/WITH CHECK expressions (e.g. "questions admin all", "profiles self
-- read"). The querying role (anon/authenticated) needs EXECUTE on it or every
-- policy that references it fails with "permission denied for function".
-- Verified live: revoking it entirely broke `select ... from questions` for
-- the authenticated role. It stays grantable to anon/authenticated — this is
-- safe because it only returns the CALLER'S OWN role (keyed off auth.uid()),
-- which the caller could already see by reading their own profile row.
-- =============================================================

revoke execute on function public.current_app_role()  from public;
revoke execute on function public.handle_new_user()    from public;
revoke execute on function public.guard_profile_role() from public;

grant execute on function public.current_app_role() to anon, authenticated;

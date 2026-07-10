-- =============================================================
-- 777Uni — M2: authentication wiring + role-based access rules (RLS)
--
-- What this does, in plain terms:
--   1. When someone signs up, automatically give them a profile row
--      (role = 'student' by default).
--   2. Stop anyone from making themselves an admin.
--   3. Add per-role rules ("policies") so each person can only touch the
--      data they're allowed to:
--        - students: only their own attempts/saved/tests/enrollments/profile,
--          and only read questions for subjects they've unlocked;
--        - creators: manage their own lectures/subjects;
--        - admins: full control of questions/subjects/lectures/accounts.
--
-- NOTE: the free-trial (30 questions) gate is added later in M5 (paywall) via a
-- SECURITY DEFINER function; here students see questions only for subjects they
-- are enrolled in.
-- =============================================================

-- ---------- helper: the current user's role (bypasses RLS safely) ----------
create or replace function public.current_app_role()
returns text
language sql stable security definer set search_path = ''
as $$
  select coalesce((select role from public.profiles where id = auth.uid()), 'guest');
$$;

-- ---------- auto-create a profile on sign-up ----------
create or replace function public.handle_new_user()
returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.profiles (id, email, name, role)
  values (new.id, new.email,
          coalesce(new.raw_user_meta_data->>'name', ''), 'student')
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------- prevent privilege escalation (self-promoting to admin) ----------
create or replace function public.guard_profile_role()
returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  -- Block a logged-in end-user from changing their own role (e.g. self-promoting
  -- to admin). Server-side / service-role actions (no auth.uid(), used for
  -- bootstrapping the first admin and Stripe/webhook updates) and existing
  -- admins are allowed through.
  if new.role is distinct from old.role
     and auth.uid() is not null
     and public.current_app_role() <> 'admin' then
    new.role := old.role;
  end if;
  return new;
end;
$$;

drop trigger if exists profiles_guard_role on public.profiles;
create trigger profiles_guard_role
  before update on public.profiles
  for each row execute function public.guard_profile_role();

-- =============================================================
-- Policies
-- =============================================================

-- ---------- profiles ----------
drop policy if exists "profiles self read"   on public.profiles;
drop policy if exists "profiles admin read"  on public.profiles;
drop policy if exists "profiles self insert" on public.profiles;
drop policy if exists "profiles self update" on public.profiles;

create policy "profiles self read" on public.profiles
  for select using (id = auth.uid() or public.current_app_role() = 'admin');
create policy "profiles self insert" on public.profiles
  for insert with check (id = auth.uid());
create policy "profiles self update" on public.profiles
  for update using (id = auth.uid() or public.current_app_role() = 'admin')
              with check (id = auth.uid() or public.current_app_role() = 'admin');

-- ---------- questions ----------
-- admins: everything; students: read Published questions for subjects they own.
drop policy if exists "questions admin all"     on public.questions;
drop policy if exists "questions enrolled read" on public.questions;

create policy "questions admin all" on public.questions
  for all using (public.current_app_role() = 'admin')
          with check (public.current_app_role() = 'admin');

create policy "questions enrolled read" on public.questions
  for select using (
    status = 'Published' and exists (
      select 1 from public.enrollments e
      where e.user_id = auth.uid()
        and e.product = 'qbank'
        and e.subject_id = questions.subject_id
        and (e.expires_at is null or e.expires_at > now())
    )
  );

-- ---------- subjects / topics (public read already exists in M1) ----------
drop policy if exists "subjects manage" on public.subjects;
drop policy if exists "topics manage"   on public.topics;

create policy "subjects manage" on public.subjects
  for all using (public.current_app_role() = 'admin' or creator_id = auth.uid())
          with check (public.current_app_role() in ('admin', 'creator') or creator_id = auth.uid());

create policy "topics manage" on public.topics
  for all using (public.current_app_role() in ('admin', 'creator'))
          with check (public.current_app_role() in ('admin', 'creator'));

-- ---------- lectures ----------
drop policy if exists "lectures published read" on public.lectures;
drop policy if exists "lectures creator manage" on public.lectures;

create policy "lectures published read" on public.lectures
  for select using (status = 'published' or creator_id = auth.uid()
                    or public.current_app_role() = 'admin');
create policy "lectures creator manage" on public.lectures
  for all using (creator_id = auth.uid() or public.current_app_role() = 'admin')
          with check (creator_id = auth.uid() or public.current_app_role() in ('creator', 'admin'));

-- ---------- enrollments (read own; writes come from the server/Stripe) ----------
drop policy if exists "enrollments own read" on public.enrollments;
drop policy if exists "enrollments admin all" on public.enrollments;

create policy "enrollments own read" on public.enrollments
  for select using (user_id = auth.uid() or public.current_app_role() = 'admin');
create policy "enrollments admin all" on public.enrollments
  for all using (public.current_app_role() = 'admin')
          with check (public.current_app_role() = 'admin');

-- ---------- a student's own study data ----------
-- attempts, attempt_items, saved_questions, custom_tests, trial_usage
drop policy if exists "attempts own" on public.attempts;
create policy "attempts own" on public.attempts
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists "attempt_items own" on public.attempt_items;
create policy "attempt_items own" on public.attempt_items
  for all using (exists (select 1 from public.attempts a
                         where a.id = attempt_items.attempt_id and a.user_id = auth.uid()))
          with check (exists (select 1 from public.attempts a
                              where a.id = attempt_items.attempt_id and a.user_id = auth.uid()));

drop policy if exists "saved own" on public.saved_questions;
create policy "saved own" on public.saved_questions
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists "custom_tests own" on public.custom_tests;
create policy "custom_tests own" on public.custom_tests
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists "trial_usage own" on public.trial_usage;
create policy "trial_usage own" on public.trial_usage
  for all using (user_id = auth.uid()) with check (user_id = auth.uid());

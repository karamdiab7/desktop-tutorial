-- =============================================================
-- 777Uni — continuous progress autosave (so students never lose their place)
--
-- A lightweight per-student, per-set snapshot that the Question Bank upserts on
-- every answer / flag / navigation. If a student's connection drops, phone
-- dies, or they close the tab, their next visit restores exactly where they
-- were. On "Finish set" the row is deleted (the finished set becomes a normal
-- attempts summary elsewhere). This is deliberately a single JSONB blob per set
-- — robust, decoupled from the question source, and safe to write very often.
--
-- It is the student's OWN private data, so RLS restricts every row to its owner.
-- =============================================================

create table if not exists public.session_progress (
  user_id    uuid not null references public.profiles(id) on delete cascade,
  set_key    text not null,                 -- e.g. 'qbank:<subject>'
  snapshot   jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  primary key (user_id, set_key)
);

alter table public.session_progress enable row level security;

drop policy if exists "session_progress own" on public.session_progress;
create policy "session_progress own" on public.session_progress
  for all using (user_id = (select auth.uid()))
          with check (user_id = (select auth.uid()));

grant select, insert, update, delete on public.session_progress to authenticated;

drop trigger if exists trg_session_progress_updated on public.session_progress;
create trigger trg_session_progress_updated
  before update on public.session_progress
  for each row execute function public.set_updated_at();

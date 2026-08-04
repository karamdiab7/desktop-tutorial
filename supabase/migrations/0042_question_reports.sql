-- =============================================================
-- 777Uni — a student who spots a wrong answer can finally say so.
--
-- Until now the only route from "this question is wrong" to the person who can
-- fix it was the student giving up and telling nobody. The Admin Console's
-- "Needs attention" filter catches structural faults — no stem, no answer, an
-- answer that is not one of the choices, an offsite figure — because those are
-- computable from the row. It cannot catch the ones that matter most: a
-- plausible-looking answer key that is simply wrong, an explanation that
-- contradicts itself, a figure showing the wrong side. Those need a human, and
-- the humans are already reading every question.
--
-- One row per report, not per question: two students reporting the same item is
-- a stronger signal than one, and collapsing them would throw that away. A
-- student may report the same question more than once — they may spot a second
-- problem later — so there is no unique constraint punishing them for it.
-- =============================================================

create table if not exists public.question_reports (
  id           uuid        primary key default gen_random_uuid(),
  user_id      uuid        not null references auth.users(id)       on delete cascade,
  question_id  text        not null references public.questions(id) on delete cascade,
  -- constrained, because free text alone is unsortable and the whole point is
  -- for an admin to be able to triage a list. 'other' keeps the escape hatch.
  reason       text        not null check (reason in
                 ('wrong_answer', 'unclear', 'figure', 'explanation', 'typo', 'other')),
  note         text,
  -- open -> resolved | dismissed. Kept on the report rather than the question,
  -- because two reports on one question can have different outcomes.
  status       text        not null default 'open'
                 check (status in ('open', 'resolved', 'dismissed')),
  created_at   timestamptz not null default now(),
  resolved_at  timestamptz,
  resolved_by  uuid        references auth.users(id) on delete set null
);

-- the admin list is "open reports, newest first"; the student check is "have I
-- already reported this one", which is by (user, question)
create index if not exists question_reports_open_idx
  on public.question_reports (status, created_at desc);
create index if not exists question_reports_user_question_idx
  on public.question_reports (user_id, question_id);

alter table public.question_reports enable row level security;

-- A student writes and reads their OWN reports. Deliberately not "for all":
-- nobody may edit a report after filing it, because the triage state on it
-- belongs to the admin, and nobody may delete one — a report that can be
-- withdrawn silently is a report an admin cannot rely on having seen.
drop policy if exists "question_reports insert own" on public.question_reports;
create policy "question_reports insert own" on public.question_reports
  for insert with check (user_id = (select auth.uid()));

drop policy if exists "question_reports read own" on public.question_reports;
create policy "question_reports read own" on public.question_reports
  for select using (user_id = (select auth.uid())
                    or public.current_app_role() = 'admin');

-- Only an admin moves a report out of 'open'.
drop policy if exists "question_reports admin update" on public.question_reports;
create policy "question_reports admin update" on public.question_reports
  for update using (public.current_app_role() = 'admin')
          with check (public.current_app_role() = 'admin');

grant select, insert on public.question_reports to authenticated;
grant update (status, resolved_at, resolved_by) on public.question_reports to authenticated;

-- ---------- what the admin list needs, in one call ----------
-- The console cannot join questions to reports in PostgREST without exposing
-- the protected answer columns, so the shape is assembled here. SECURITY
-- DEFINER with the role check inside, matching every other admin_* function.
create or replace function public.admin_question_reports()
returns table (
  id           uuid,
  question_id  text,
  subject      text,
  topic        text,
  stem         text,
  reason       text,
  note         text,
  status       text,
  created_at   timestamptz,
  reports_open bigint
)
language sql
security definer
set search_path to ''
as $function$
  select r.id, r.question_id, q.subject, q.topic, q.stem,
         r.reason, r.note, r.status, r.created_at,
         count(*) filter (where r.status = 'open') over (partition by r.question_id)
  from public.question_reports r
  join public.questions q on q.id = r.question_id
  where public.current_app_role() = 'admin'
  order by (r.status = 'open') desc, r.created_at desc
  limit 500;
$function$;

revoke execute on function public.admin_question_reports() from anon;
grant execute on function public.admin_question_reports() to authenticated;

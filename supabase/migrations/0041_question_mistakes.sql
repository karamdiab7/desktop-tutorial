-- =============================================================
-- 777Uni — a mistake is learning data, not block data.
--
-- Until now "you got this wrong" lived only in question_responses.correct, and
-- reset_progress deletes those rows. So resetting a course to start it again —
-- the normal thing to do before an exam — also erased the record of every
-- question the student had ever got wrong. The Incorrect pool emptied, the
-- "You got this wrong before" label disappeared, and the single most useful
-- thing the app knows about a student was destroyed by a button labelled
-- "reset my progress".
--
-- Those are two different ideas and they now live in two places:
--
--   question_responses   where you are in this course. Answers, coverage,
--                        accuracy, the spaced-repetition schedule. Reset clears
--                        it, because that is what reset means.
--   question_mistakes    what you have got wrong, ever. Monotone: written on
--                        every wrong answer, never rewritten by a right one.
--                        Reset LEAVES IT ALONE unless the student explicitly
--                        asks for it, via its own tick-box in the reset sheet.
--
-- A right answer does not delete the row. "I used to get this wrong" stays true
-- after you learn it, and it is what lets the runner say "you got this wrong
-- before" on a question you have since mastered — which is the moment that
-- sentence is worth reading.
-- =============================================================

create table if not exists public.question_mistakes (
  user_id       uuid        not null references auth.users(id)       on delete cascade,
  question_id   text        not null references public.questions(id) on delete cascade,
  subject_id    uuid        references public.subjects(id) on delete set null,
  subject       text,
  topic         text,
  times_wrong   int         not null default 1,
  first_wrong_at timestamptz not null default now(),
  last_wrong_at  timestamptz not null default now(),
  primary key (user_id, question_id)
);

create index if not exists question_mistakes_user_subject_idx
  on public.question_mistakes (user_id, subject_id);

alter table public.question_mistakes enable row level security;

drop policy if exists "question_mistakes own" on public.question_mistakes;
create policy "question_mistakes own" on public.question_mistakes
  for all using (user_id = (select auth.uid()))
          with check (user_id = (select auth.uid()));

grant select, insert, update, delete on public.question_mistakes to authenticated;

-- Seed from what is already known, so the history does not start empty for a
-- student who has been using the app. Anyone whose current answer is wrong, or
-- who has never got a question right, has demonstrably got it wrong at least
-- once.
insert into public.question_mistakes
  (user_id, question_id, subject_id, subject, topic, times_wrong, first_wrong_at, last_wrong_at)
select qr.user_id, qr.question_id, qr.subject_id, qr.subject, qr.topic,
       greatest(1, qr.times_answered - qr.times_correct),
       qr.first_answered_at, qr.last_answered_at
from public.question_responses qr
where qr.correct = false or qr.ever_correct = false
on conflict (user_id, question_id) do nothing;

-- ---------- submit_answer also records the mistake ----------
-- Extended from the DEPLOYED definition (pg_get_functiondef), not from an older
-- migration file — working from a stale copy is how the trial gate or the
-- enrollment check gets silently dropped. Everything above the new block is
-- byte-identical to what was already running; only the mistake write is added.
--
-- The full text lives in the database. Re-generate with:
--   select pg_get_functiondef(oid) from pg_proc
--    where proname = 'submit_answer' and pronamespace = 'public'::regnamespace;
--
--   if not is_correct then
--     insert into public.question_mistakes as m
--       (user_id, question_id, subject_id, subject, topic)
--     values (uid, q.id, q.subject_id, q.subject, q.topic)
--     on conflict (user_id, question_id) do update set
--       times_wrong   = m.times_wrong + 1,
--       last_wrong_at = now(),
--       subject_id    = excluded.subject_id,
--       subject       = excluded.subject,
--       topic         = excluded.topic;
--   end if;

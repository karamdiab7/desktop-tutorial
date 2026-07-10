-- =============================================================
-- 777Uni — content protection for questions & lectures (IP protection)
--
-- Problem: even with RLS, an enrolled student could read the answer columns
-- (correct / wrong_why / explanation_blocks) straight off the questions table
-- and dump the whole answer key; and video_id was readable off any published
-- lecture. This locks both down.
--
-- Approach (works today, no external service required):
--   * Revoke SELECT on the sensitive columns from anon/authenticated, so no
--     direct API read can ever return them (not even `select *`).
--   * Serve answers only via submit_answer(): the student sends their chosen
--     letter; the server grades, LOGS the reveal per-user (scraping becomes
--     traceable + rate-limitable later), enforces the 30-question free trial
--     server-side, and only then returns the explanation.
--   * Admins read answers for editing via get_question_full() (role-checked).
--   * Same shape for lectures: hide video_id, hand it out only through
--     get_lecture_playback() after an enrollment check — the hook where a
--     signed/expiring Mux/Cloudflare URL gets plugged in later.
--
-- IMPORTANT for the frontend wiring (M4/M6): because the sensitive columns are
-- revoked, `select=*` on questions/lectures will now fail. The app must select
-- explicit safe columns, reveal answers via submit_answer(), read the admin
-- editor via get_question_full(), and get video via get_lecture_playback().
-- =============================================================

-- ---------- distinct free-trial tracking (server-enforced) ----------
create table if not exists public.trial_seen (
  user_id     uuid not null references public.profiles(id) on delete cascade,
  subject     text not null,
  question_id text not null references public.questions(id) on delete cascade,
  seen_at     timestamptz not null default now(),
  primary key (user_id, subject, question_id)
);
alter table public.trial_seen enable row level security;
create index if not exists trial_seen_user_subject_idx on public.trial_seen(user_id, subject);
-- users may see their own trial rows; only the SECURITY DEFINER RPC writes them
drop policy if exists "trial_seen own read" on public.trial_seen;
create policy "trial_seen own read" on public.trial_seen
  for select using (user_id = (select auth.uid()));

-- ---------- hide the sensitive columns from all direct client reads ----------
revoke select (correct, wrong_why, explanation_blocks) on public.questions from anon, authenticated;
revoke select (video_id) on public.lectures from anon, authenticated;

-- ---------- submit_answer(): the only student path to an answer ----------
-- Records the reveal, enforces the 30-question trial on locked subjects,
-- returns the verdict + explanation. 30-question cap counts DISTINCT questions.
create or replace function public.submit_answer(p_question_id text, p_letter text)
returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  uid uuid := (select auth.uid());
  q public.questions;
  enrolled boolean;
  already boolean;
  used int;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;

  select * into q from public.questions where id = p_question_id and status = 'Published';
  if not found then
    raise exception 'Question not available.' using errcode = 'P0002';
  end if;

  select exists (
    select 1 from public.enrollments e
    where e.user_id = uid and e.product = 'qbank'
      and e.subject_id = q.subject_id
      and (e.expires_at is null or e.expires_at > now())
  ) into enrolled;

  if not enrolled then
    -- free-trial path: cap at 30 DISTINCT questions per locked subject
    select exists (
      select 1 from public.trial_seen t
      where t.user_id = uid and t.subject = q.subject and t.question_id = q.id
    ) into already;

    if not already then
      select count(*) into used from public.trial_seen t
      where t.user_id = uid and t.subject = q.subject;

      if used >= 30 then
        raise exception 'Free trial limit reached for this subject.' using errcode = 'P0001';
      end if;

      insert into public.trial_seen(user_id, subject, question_id)
        values (uid, q.subject, q.id) on conflict do nothing;

      insert into public.trial_usage(user_id, subject_id, subject, questions_used)
        values (uid, q.subject_id, q.subject, used + 1)
        on conflict (user_id, subject) do update set questions_used = excluded.questions_used;
    end if;
  end if;

  return jsonb_build_object(
    'questionId', q.id,
    'correct', upper(p_letter) = upper(coalesce(q.correct, '')),
    'correctLetter', q.correct,
    'explanationBlocks', q.explanation_blocks,
    'wrongWhy', q.wrong_why
  );
end;
$$;
revoke execute on function public.submit_answer(text, text) from public, anon;
grant execute on function public.submit_answer(text, text) to authenticated;

-- ---------- get_question_full(): admin-only read of answers (for the editor) ----------
create or replace function public.get_question_full(p_id text)
returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare q public.questions;
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;
  select * into q from public.questions where id = p_id;
  if not found then return null; end if;
  return jsonb_build_object(
    'id', q.id, 'subject', q.subject, 'topic', q.topic, 'status', q.status,
    'stem', q.stem, 'choices', q.choices, 'correct', q.correct, 'image', q.image,
    'explanationBlocks', q.explanation_blocks, 'wrongWhy', q.wrong_why,
    'difficulty', q.difficulty
  );
end;
$$;
revoke execute on function public.get_question_full(text) from public, anon;
grant execute on function public.get_question_full(text) to authenticated;

-- ---------- get_lecture_playback(): enrollment-gated video access ----------
-- Returns the video pointer only to an enrolled student / the owning creator /
-- an admin. This is where a signed, short-lived Mux/Cloudflare/Storage URL will
-- be generated later instead of returning the raw video_id.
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

  ok := (l.creator_id = uid)
     or (public.current_app_role() = 'admin')
     or exists (
        select 1 from public.enrollments e
        where e.user_id = uid and e.product = 'lectures'
          and e.subject_id = l.subject_id
          and (e.expires_at is null or e.expires_at > now()));

  if not ok then
    raise exception 'You are not enrolled for these lectures.' using errcode = 'P0001';
  end if;

  return jsonb_build_object('lectureId', l.id, 'title', l.title, 'videoId', l.video_id);
end;
$$;
revoke execute on function public.get_lecture_playback(uuid) from public, anon;
grant execute on function public.get_lecture_playback(uuid) to authenticated;

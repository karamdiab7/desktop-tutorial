-- =============================================================
-- 777Uni — spaced repetition.  [APPLIED 2026-08-02]
--
-- A question bank tells you what you got wrong. This makes the app bring it
-- back when you are about to forget it, which is the difference between
-- "I did 400 questions" and "I remember 400 questions".
--
-- THE SCHEDULE, and why these numbers
--   step:   1     2     3     4      5      6
--   gap:    1d    3d    7d    16d    35d    90d      (cap 180d)
--
-- * The spacing effect is about as settled as psychology gets (Ebbinghaus 1885;
--   Cepeda et al., Psychological Bulletin 2006 — a meta-analysis over 254
--   studies): spaced review beats massed review, reliably and by a lot.
-- * Gap size should scale to how far away the test is (Cepeda et al.,
--   Psychological Science 2008): the best gap is roughly 10-20% of the
--   retention interval. For an exam weeks-to-months out, that puts the useful
--   gaps at days-to-weeks, which is what the table above is.
-- * Expanding vs fixed gaps is genuinely unsettled — Karpicke & Roediger (2007)
--   found equal intervals can match or beat expanding ones. Expanding is chosen
--   here because it costs far fewer reviews for comparable retention, and a
--   student with 1000+ questions has a fixed number of evenings.
-- * A lapse returns to 1 day, NOT to zero. Relearning is faster than learning
--   (Leitner 1972; SM-2, Wozniak 1990), and dropping a nearly-known question
--   all the way back wastes the student's time on something they almost have.
--
-- Confidence tagging ("how sure were you?") was considered and dropped, so the
-- only signal is right/wrong. That is exactly what a stepped Leitner-style
-- schedule is built for, so nothing is lost by its absence.
--
-- Revisit when exam dates exist: if a student says their exam is in six weeks,
-- the gaps should compress to fit. That is the single biggest improvement
-- available here and it needs one date field.
-- =============================================================

alter table public.question_responses
  add column if not exists srs_step   int not null default 0,
  add column if not exists due_at     timestamptz;

comment on column public.question_responses.srs_step is
  'Position in the spaced-repetition ladder: 0 = never scheduled, 1..6 = the gap table in migration 0036.';
comment on column public.question_responses.due_at is
  'When this question should next be shown. NULL = not scheduled.';

create index if not exists question_responses_due_idx
  on public.question_responses (user_id, due_at)
  where due_at is not null;

create or replace function public.srs_gap_days(p_step int)
returns int language sql immutable as $$
  select case
    when p_step <= 1 then 1
    when p_step = 2  then 3
    when p_step = 3  then 7
    when p_step = 4  then 16
    when p_step = 5  then 35
    when p_step = 6  then 90
    else 180
  end;
$$;

-- Backfill, so the feature works on day one rather than only for questions
-- answered from now on. Never-correct -> due immediately; correct -> step 1,
-- spaced from when it was last answered.
update public.question_responses
   set srs_step = case when ever_correct then 1 else 0 end,
       due_at   = case when ever_correct then last_answered_at + interval '1 day'
                       else now() end
 where due_at is null;

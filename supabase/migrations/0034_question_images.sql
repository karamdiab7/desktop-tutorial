-- =============================================================
-- 777Uni — let a question show more than one figure with its stem.
--
-- WHY
--
-- A question's own figures — the ones a student must see BEFORE answering —
-- had one column, `image`, and the MCQology converter never populated it: the
-- figures live inside the stem HTML as <img>, and the stem is built with
-- html_to_text(), which strips every tag. 172 of the 640 imported 4th-year
-- questions therefore read "What do you see in this image?" with no image, the
-- picture surfacing only in the explanation, after the answer.
--
-- Recovering them exposed the second problem: 29 of those 172 carry more than
-- one figure. The growth-chart and dysmorphology items ask "which of these
-- charts represents macrocephaly" with up to five charts side by side, and a
-- single `image` column makes them unanswerable rather than merely incomplete.
--
-- WHAT
--
--   1. `images jsonb` — [{src, caption}], in display order.
--   2. A column-level SELECT grant. public.questions keeps the paid content
--      (correct, explanation_blocks, wrong_why) unreadable by a direct REST
--      select — those only come back from submit_answer. `images` is the
--      opposite kind of column: it is shown with the stem, before answering,
--      exactly like `image`. Without this grant the runner selects a column it
--      cannot read and every question silently renders with no figure.
--   3. admin_list_questions() — the admin console reads the catalogue through
--      this SECURITY DEFINER RPC rather than selecting the table, so a new
--      column is invisible to it until named here. Left out, the editor would
--      load a question, show no figures, and wipe them on the next save.
--   4. get_saved_question_full() — same shape, same omission: it builds a fixed
--      JSON object, so a saved multi-figure question came back with only its
--      first figure.
--
-- Every one of these three read paths had to be named explicitly. That is the
-- lesson worth keeping: adding the column is the easy part; each RPC and grant
-- that does not know about it fails SILENTLY, rendering an empty figure rather
-- than an error.
--
-- SAFETY
--   * additive — `image` is kept and still holds the first figure, so anything
--     reading a single image keeps working;
--   * every existing row had image = '' at the time of writing, so there was
--     nothing to migrate;
--   * idempotent: add column if not exists, grant is repeatable, RPC is
--     create or replace.
--
-- Verified live after applying: 172 questions carry figures (214 in total, 29
-- with more than one); the admin RPC returns them; a student-role REST select
-- returns all five figures for mcq-21428; correct/explanation_blocks remain
-- unreadable.
-- =============================================================

alter table public.questions
  add column if not exists images jsonb not null default '[]'::jsonb;

comment on column public.questions.images is
  'Question figures shown with the stem, before answering: [{src, caption}]. '
  'The first entry is mirrored into `image` for backward compatibility. '
  'Explanation figures live in explanation_blocks instead.';

grant select (images) on public.questions to anon, authenticated;

create or replace function public.admin_list_questions()
returns jsonb
language plpgsql
security definer
set search_path to ''
as $function$
begin
  if public.current_app_role() <> 'admin' then
    raise exception 'Admins only.' using errcode = '42501';
  end if;
  return (
    select coalesce(jsonb_agg(jsonb_build_object(
      'id', q.id, 'subject', q.subject, 'topic', q.topic, 'status', q.status,
      'stem', q.stem, 'choices', q.choices, 'correct', q.correct, 'image', q.image,
      'images', q.images,
      'explanationBlocks', q.explanation_blocks, 'wrongWhy', q.wrong_why,
      'difficulty', q.difficulty, 'subjectId', q.subject_id, 'topicId', q.topic_id,
      'updated', floor(extract(epoch from q.updated_at) * 1000)
    ) order by q.updated_at desc), '[]'::jsonb)
    from public.questions q
  );
end;
$function$;

create or replace function public.get_saved_question_full(p_question_id text)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $function$
declare
  uid    uuid := (select auth.uid());
  q      public.questions;
  earned boolean;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;

  select * into q from public.questions where id = p_question_id;
  if not found or q.status <> 'Published' then
    return null;
  end if;

  select
       exists (select 1 from public.saved_questions sq
                where sq.user_id = uid and sq.question_id = q.id)
    or exists (select 1 from public.question_responses qr
                where qr.user_id = uid and qr.question_id = q.id)
    or exists (select 1 from public.attempt_items ai
                 join public.attempts a on a.id = ai.attempt_id
                where a.user_id = uid and ai.question_id = q.id)
  into earned;

  if not earned then
    return null;
  end if;

  return jsonb_build_object(
    'id', q.id, 'subject', q.subject, 'topic', q.topic, 'status', q.status,
    'stem', q.stem, 'choices', q.choices, 'image', q.image, 'images', q.images,
    'difficulty', q.difficulty,
    'correct', q.correct, 'explanationBlocks', q.explanation_blocks, 'wrongWhy', q.wrong_why
  );
end;
$function$;

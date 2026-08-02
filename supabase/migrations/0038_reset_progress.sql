-- =============================================================
-- 777Uni — one reset: scoped to a course or to chosen topics, able to say what
-- it will destroy before it does, and undoable for ten seconds.
--
-- WHY THIS IS AN RPC AND NOT SIX DELETES
--
-- Practice did this from the client: six DELETEs over five tables, fired
-- together. Any one of them can fail on its own — a dropped connection halfway
-- through leaves the answers gone and the finished sets still counted, which is
-- a state nobody can reason about and the student cannot get out of. One
-- function, one transaction: it all happens or none of it does.
--
-- WHY A BACKUP TABLE AND NOT A DELAYED DELETE
--
-- The undo has to survive the tab being closed. Delaying the delete by ten
-- seconds means a student who resets and immediately closes the tab is told the
-- reset happened when it did not. So the rows are copied into backup.reset_undo
-- first, keyed by a token, exactly as backup.questions_pre_realign holds the
-- undo for the rowspan repair.
--
-- SCOPING, AND WHY IT IS FIDDLY
--
-- Only question_responses carries a topic. The rest need a route to one:
--   attempts          none at all — only attempt_items.topic. See RECOMPUTE.
--   session_progress  the snapshot carries subjectId/topic/testId; those are
--                     used rather than parsing set_key, which is a display
--                     string and has three different shapes.
--   custom_tests      topics is a jsonb ARRAY of names.
--   saved_questions   no topic — joined through public.questions.
--
-- BLOCKS THAT SPAN TOPICS are left alone unless every topic in them is in
-- scope, and counted as "skipped" so the sheet can say so. Deleting a
-- Cardiology+Respiratory block because Cardiology was reset would destroy the
-- Respiratory half, which the student did not ask for. The cost is that those
-- Cardiology questions stay allocated and do not return to Unused.
--
-- RECOMPUTE: a topic reset does not drop a finished set that merely touches the
-- topic — it deletes that topic's attempt_items and recomputes the parent's
-- totals, dropping only sets left with nothing in them. Deleting the whole set
-- would silently take the other topics' history with it and drop their
-- accuracy. duration_sec is deliberately NOT recomputed: the set really did
-- take that long.
--
-- Every function is SECURITY DEFINER with search_path '' and keys off
-- auth.uid(), so a student can only ever reset or restore their own rows. RLS
-- is not what protects these tables here — a definer function owned by the
-- superuser bypasses it — so every statement filters on user_id explicitly.
-- =============================================================

create schema if not exists backup;

-- One row per backed-up row. `src` names the table it came from; `payload` is
-- the whole row. Not reachable over the API: the backup schema is not exposed
-- to PostgREST, and only the three functions below touch it.
create table if not exists backup.reset_undo (
  token    uuid        not null,
  user_id  uuid        not null references auth.users(id) on delete cascade,
  taken_at timestamptz not null default now(),
  src      text        not null,
  payload  jsonb       not null
);
create index if not exists reset_undo_token_idx on backup.reset_undo (token);
create index if not exists reset_undo_taken_idx on backup.reset_undo (taken_at);

alter table backup.reset_undo enable row level security;
-- deliberately no policy: nothing but the definer functions may read it

-- ---------- what a reset would clear, without clearing anything ----------
create or replace function public.reset_preview(p_subject_id uuid, p_topics text[])
 returns jsonb
 language plpgsql
 stable
 security definer
 set search_path to ''
as $function$
declare
  uid     uuid    := (select auth.uid());
  v_all   boolean := (p_topics is null or cardinality(p_topics) = 0);
  v_subj  text;
  blocks  uuid[];
  n_ans   int; n_sets int; n_sess int; n_blocks int; n_skipped int; n_saved int;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;
  select s.name into v_subj from public.subjects s where s.id = p_subject_id;

  -- the same set of in-scope blocks reset_progress computes, because their
  -- in-flight sessions are cleared too and the count has to say so. A preview
  -- that promises less than the reset destroys is worse than no preview.
  select coalesce(array_agg(id), '{}') into blocks from (
    select ct.id
    from public.custom_tests ct
    where ct.user_id = uid and ct.subject_id = p_subject_id
      and (v_all or coalesce((select bool_and(e = any(p_topics))
                              from jsonb_array_elements_text(ct.topics) e), false))
  ) x;

  select count(*) into n_ans
  from public.question_responses qr
  where qr.user_id = uid and qr.subject_id = p_subject_id
    and (v_all or qr.topic = any(p_topics));

  -- sets that lose at least one item (the recompute may still leave them alive)
  select count(*) into n_sets
  from public.attempts a
  where a.user_id = uid and a.subject_id = p_subject_id
    and (v_all or exists (
      select 1 from public.attempt_items ai
      where ai.attempt_id = a.id and ai.topic = any(p_topics)));

  select
    count(*) filter (where all_in or v_all),
    count(*) filter (where any_in and not all_in and not v_all)
  into n_blocks, n_skipped
  from (
    select
      coalesce((select bool_and(e = any(p_topics))
                from jsonb_array_elements_text(ct.topics) e), false) as all_in,
      coalesce((select bool_or (e = any(p_topics))
                from jsonb_array_elements_text(ct.topics) e), false) as any_in
    from public.custom_tests ct
    where ct.user_id = uid and ct.subject_id = p_subject_id
  ) b;

  select count(*) into n_sess
  from public.session_progress sp
  where sp.user_id = uid
    and (sp.snapshot->>'subjectId' = p_subject_id::text
         or sp.set_key = 'qbank:' || coalesce(v_subj, '')
         or sp.set_key like 'qbank:' || coalesce(v_subj, '') || ':topic:%')
    and (v_all
         or sp.snapshot->>'topic' = any(p_topics)
         -- the course-wide session spans the reset topic, so it goes too:
         -- resuming it would hand back the answers just cleared
         or (sp.snapshot->>'topic' is null and sp.snapshot->>'testId' is null)
         or (sp.snapshot->>'testId')::uuid = any(blocks));

  select count(*) into n_saved
  from public.saved_questions sq
  join public.questions q on q.id = sq.question_id
  where sq.user_id = uid and q.subject_id = p_subject_id
    and (v_all or q.topic = any(p_topics));

  return jsonb_build_object(
    'answers', n_ans, 'sets', n_sets, 'sessions', n_sess,
    'blocks', n_blocks, 'blocksSkipped', n_skipped, 'saved', n_saved,
    'wholeCourse', v_all,
    'topics', coalesce(to_jsonb(p_topics), '[]'::jsonb)
  );
end;
$function$;

-- ---------- do it ----------
create or replace function public.reset_progress(
  p_subject_id    uuid,
  p_topics        text[],
  p_include_tests boolean default false,
  p_include_saved boolean default false)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare
  uid    uuid    := (select auth.uid());
  v_all  boolean := (p_topics is null or cardinality(p_topics) = 0);
  v_subj text;
  tok    uuid    := gen_random_uuid();
  blocks uuid[];
  atts   uuid[];
  n_ans  int := 0; n_sess int := 0; n_saved int := 0; n_dropped int := 0;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;
  if p_subject_id is null then
    raise exception 'Which course?' using errcode = '22023';
  end if;
  select s.name into v_subj from public.subjects s where s.id = p_subject_id;

  -- an undo nobody claimed is not worth keeping; no scheduler needed
  delete from backup.reset_undo where taken_at < now() - interval '24 hours';

  -- blocks entirely inside the scope (partly-overlapping ones are left alone)
  select array_agg(id) into blocks from (
    select ct.id
    from public.custom_tests ct
    where ct.user_id = uid and ct.subject_id = p_subject_id
      and (v_all or coalesce((select bool_and(e = any(p_topics))
                              from jsonb_array_elements_text(ct.topics) e), false))
  ) x;
  blocks := coalesce(blocks, '{}');

  -- ---- the answers ----
  insert into backup.reset_undo (token, user_id, src, payload)
  select tok, uid, 'question_responses', to_jsonb(qr)
  from public.question_responses qr
  where qr.user_id = uid and qr.subject_id = p_subject_id
    and (v_all or qr.topic = any(p_topics));
  get diagnostics n_ans = row_count;

  delete from public.question_responses qr
  where qr.user_id = uid and qr.subject_id = p_subject_id
    and (v_all or qr.topic = any(p_topics));

  -- ---- finished sets ----
  if v_all then
    -- back the items up before the cascade takes them
    insert into backup.reset_undo (token, user_id, src, payload)
    select tok, uid, 'attempt_items', to_jsonb(ai)
    from public.attempt_items ai
    join public.attempts a on a.id = ai.attempt_id
    where a.user_id = uid and a.subject_id = p_subject_id;

    insert into backup.reset_undo (token, user_id, src, payload)
    select tok, uid, 'attempts', to_jsonb(a)
    from public.attempts a
    where a.user_id = uid and a.subject_id = p_subject_id;

    delete from public.attempts a
    where a.user_id = uid and a.subject_id = p_subject_id;
    get diagnostics n_dropped = row_count;
  else
    select array_agg(a.id) into atts
    from public.attempts a
    where a.user_id = uid and a.subject_id = p_subject_id
      and exists (select 1 from public.attempt_items ai
                  where ai.attempt_id = a.id and ai.topic = any(p_topics));
    atts := coalesce(atts, '{}');

    if cardinality(atts) > 0 then
      -- the parent rows are backed up whole, because the recompute below
      -- rewrites them: without this, undo would restore the wrong totals
      insert into backup.reset_undo (token, user_id, src, payload)
      select tok, uid, 'attempts', to_jsonb(a)
      from public.attempts a where a.id = any(atts);

      -- EVERY item of an affected set is backed up, not only the ones being
      -- deleted. Undo restores a set by deleting the recomputed parent and
      -- re-inserting it, and that delete cascades — so any item not in the
      -- backup would be destroyed by the undo itself. Verified: without this,
      -- undoing a Cardiology reset silently dropped the Respiratory items of
      -- the same set.
      insert into backup.reset_undo (token, user_id, src, payload)
      select tok, uid, 'attempt_items', to_jsonb(ai)
      from public.attempt_items ai
      where ai.attempt_id = any(atts);

      delete from public.attempt_items ai
      where ai.attempt_id = any(atts) and ai.topic = any(p_topics);

      update public.attempts a set
        total    = c.total,
        answered = c.answered,
        correct  = c.correct,
        flagged  = c.flagged
      from (
        select ai.attempt_id,
               count(*)::int                                          as total,
               count(*) filter (where ai.status <> 'unanswered')::int  as answered,
               count(*) filter (where ai.status =  'correct')::int     as correct,
               count(*) filter (where ai.flagged)::int                 as flagged
        from public.attempt_items ai
        where ai.attempt_id = any(atts)
        group by ai.attempt_id
      ) c
      where a.id = c.attempt_id;

      -- a set with nothing left in it is not a set
      delete from public.attempts a
      where a.id = any(atts)
        and not exists (select 1 from public.attempt_items ai where ai.attempt_id = a.id);
      get diagnostics n_dropped = row_count;
    end if;
  end if;

  -- ---- in-flight sessions ----
  insert into backup.reset_undo (token, user_id, src, payload)
  select tok, uid, 'session_progress', to_jsonb(sp)
  from public.session_progress sp
  where sp.user_id = uid
    and (sp.snapshot->>'subjectId' = p_subject_id::text
         or sp.set_key = 'qbank:' || coalesce(v_subj, '')
         or sp.set_key like 'qbank:' || coalesce(v_subj, '') || ':topic:%')
    and (v_all
         or sp.snapshot->>'topic' = any(p_topics)
         or (sp.snapshot->>'topic' is null and sp.snapshot->>'testId' is null)
         or (sp.snapshot->>'testId')::uuid = any(blocks));
  get diagnostics n_sess = row_count;

  delete from public.session_progress sp
  where sp.user_id = uid
    and (sp.snapshot->>'subjectId' = p_subject_id::text
         or sp.set_key = 'qbank:' || coalesce(v_subj, '')
         or sp.set_key like 'qbank:' || coalesce(v_subj, '') || ':topic:%')
    and (v_all
         or sp.snapshot->>'topic' = any(p_topics)
         or (sp.snapshot->>'topic' is null and sp.snapshot->>'testId' is null)
         or (sp.snapshot->>'testId')::uuid = any(blocks));

  -- ---- the blocks themselves ----
  -- deleting the block (rather than zeroing it) is what frees its questions
  -- back into Unused: a question is "used" because it is allocated to a block
  if p_include_tests and cardinality(blocks) > 0 then
    insert into backup.reset_undo (token, user_id, src, payload)
    select tok, uid, 'custom_tests', to_jsonb(ct)
    from public.custom_tests ct where ct.id = any(blocks);

    delete from public.custom_tests ct where ct.id = any(blocks);
  end if;

  -- ---- saved & flagged: only if asked ----
  if p_include_saved then
    insert into backup.reset_undo (token, user_id, src, payload)
    select tok, uid, 'saved_questions', to_jsonb(sq)
    from public.saved_questions sq
    join public.questions q on q.id = sq.question_id
    where sq.user_id = uid and q.subject_id = p_subject_id
      and (v_all or q.topic = any(p_topics));
    get diagnostics n_saved = row_count;

    delete from public.saved_questions sq
    using public.questions q
    where q.id = sq.question_id and sq.user_id = uid and q.subject_id = p_subject_id
      and (v_all or q.topic = any(p_topics));
  end if;

  return jsonb_build_object(
    'token', tok,
    'answers', n_ans, 'setsDropped', n_dropped, 'sessions', n_sess,
    'blocks', case when p_include_tests then cardinality(blocks) else 0 end,
    'saved', n_saved,
    -- the caller clears the matching localStorage progress keys, and it can
    -- only do that precisely if it knows which blocks were in scope
    'blockIds', to_jsonb(blocks)
  );
end;
$function$;

-- ---------- take it back ----------
create or replace function public.reset_undo(p_token uuid)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare
  uid uuid := (select auth.uid());
  n   int  := 0;
  restored int := 0;
begin
  if uid is null then
    raise exception 'You must be signed in.' using errcode = '28000';
  end if;
  -- the token is not a capability on its own: it only restores rows that
  -- belong to the caller, so a leaked token is worth nothing to anyone else
  if not exists (select 1 from backup.reset_undo b
                 where b.token = p_token and b.user_id = uid) then
    return jsonb_build_object('restored', 0, 'found', false);
  end if;

  -- attempts before their items (the FK), and the delete first so a recomputed
  -- parent is replaced rather than colliding
  delete from public.attempts a
  where a.user_id = uid
    and a.id in (select ((b.payload)->>'id')::uuid from backup.reset_undo b
                 where b.token = p_token and b.user_id = uid and b.src = 'attempts');

  insert into public.attempts
  select (jsonb_populate_record(null::public.attempts, b.payload)).*
  from backup.reset_undo b
  where b.token = p_token and b.user_id = uid and b.src = 'attempts';
  get diagnostics n = row_count; restored := restored + n;

  insert into public.attempt_items
  select (jsonb_populate_record(null::public.attempt_items, b.payload)).*
  from backup.reset_undo b
  where b.token = p_token and b.user_id = uid and b.src = 'attempt_items'
  on conflict (id) do nothing;
  get diagnostics n = row_count; restored := restored + n;

  -- the rest may have been written again inside the undo window, so the
  -- backed-up row wins: undo means "put it back as it was"
  insert into public.question_responses
  select (jsonb_populate_record(null::public.question_responses, b.payload)).*
  from backup.reset_undo b
  where b.token = p_token and b.user_id = uid and b.src = 'question_responses'
  on conflict (user_id, question_id) do update set
    subject_id = excluded.subject_id, subject = excluded.subject,
    topic = excluded.topic, correct = excluded.correct,
    ever_correct = excluded.ever_correct, times_answered = excluded.times_answered,
    times_correct = excluded.times_correct,
    first_answered_at = excluded.first_answered_at,
    last_answered_at = excluded.last_answered_at,
    srs_step = excluded.srs_step, due_at = excluded.due_at;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.session_progress
  select (jsonb_populate_record(null::public.session_progress, b.payload)).*
  from backup.reset_undo b
  where b.token = p_token and b.user_id = uid and b.src = 'session_progress'
  on conflict (user_id, set_key) do update set
    snapshot = excluded.snapshot, updated_at = excluded.updated_at;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.custom_tests
  select (jsonb_populate_record(null::public.custom_tests, b.payload)).*
  from backup.reset_undo b
  where b.token = p_token and b.user_id = uid and b.src = 'custom_tests'
  on conflict (id) do nothing;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.saved_questions
  select (jsonb_populate_record(null::public.saved_questions, b.payload)).*
  from backup.reset_undo b
  where b.token = p_token and b.user_id = uid and b.src = 'saved_questions'
  on conflict (id) do nothing;
  get diagnostics n = row_count; restored := restored + n;

  delete from backup.reset_undo b where b.token = p_token and b.user_id = uid;

  return jsonb_build_object('restored', restored, 'found', true);
end;
$function$;

revoke all on function public.reset_preview(uuid, text[])                     from public;
revoke all on function public.reset_progress(uuid, text[], boolean, boolean)  from public;
revoke all on function public.reset_undo(uuid)                                from public;
grant execute on function public.reset_preview(uuid, text[])                    to authenticated;
grant execute on function public.reset_progress(uuid, text[], boolean, boolean) to authenticated;
grant execute on function public.reset_undo(uuid)                               to authenticated;

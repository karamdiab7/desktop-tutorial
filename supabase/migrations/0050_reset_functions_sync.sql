-- =============================================================
-- 777Uni — put the reset functions in the repo back in step with production.
--
-- WHY THIS EXISTS. 0038 declares reset_progress with FOUR arguments. The live
-- database has FIVE — it gained p_include_mistakes at some point and the
-- migration was never updated. shell.js:985 sends all five. So the app works
-- against production and could not work against a database rebuilt from this
-- repo: a clean `supabase db reset` ships the 4-arg function and every reset in
-- the app fails with PGRST202, function-not-found.
--
-- That is the worst shape for drift to take. Nothing is broken today, so
-- nothing complains, and the failure is deferred to whoever next rebuilds — at
-- which point it looks like a bug in the app rather than a gap in the history.
--
-- The bodies below are not reconstructed from the 0038 text. They are the
-- deployed definitions read back out of pg_proc with pg_get_functiondef(), so
-- this migration records what is actually running rather than what someone
-- believes is running. Two behaviours in here appear in NO migration file:
--
--   * reset_progress backs up and deletes question_mistakes, gated on
--     p_include_mistakes, and returns a 'mistakes' count.
--   * reset_preview returns a 'mistakes' key. shell.js:947 reads it.
--   * reset_undo restores question_mistakes.
--
-- Applying this to production is a no-op by construction — CREATE OR REPLACE
-- with the identical source. Applying it to a fresh rebuild is what fixes it.
--
-- NOTE ON HIGHLIGHTS. None of these three functions references
-- question_highlights, so highlights survive every reset today, silently, and
-- the reset sheet never says so. That is a real gap but it is NOT corrected
-- here: this migration's whole job is to make the repo tell the truth about
-- production. Changing behaviour in the same migration would mean the file
-- again describes something other than what is running.
-- =============================================================

-- The 4-arg version only ever exists on a database rebuilt from 0038. Dropping
-- it keeps a rebuilt database identical to production rather than leaving two
-- overloads for PostgREST to choose between.
drop function if exists public.reset_progress(uuid, text[], boolean, boolean);


CREATE OR REPLACE FUNCTION public.reset_preview(p_subject_id uuid, p_topics text[])
 RETURNS jsonb
 LANGUAGE plpgsql
 STABLE SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare
  uid uuid := (select auth.uid());
  v_all boolean := (p_topics is null or cardinality(p_topics) = 0);
  v_subj text; blocks uuid[];
  n_ans int; n_sets int; n_sess int; n_blocks int; n_skipped int; n_saved int; n_mist int;
begin
  if uid is null then raise exception 'You must be signed in.' using errcode='28000'; end if;
  select s.name into v_subj from public.subjects s where s.id = p_subject_id;
  select coalesce(array_agg(id),'{}') into blocks from (
    select ct.id from public.custom_tests ct
    where ct.user_id=uid and ct.subject_id=p_subject_id
      and (v_all or coalesce((select bool_and(e = any(p_topics)) from jsonb_array_elements_text(ct.topics) e), false))) x;
  select count(*) into n_ans from public.question_responses qr
  where qr.user_id=uid and qr.subject_id=p_subject_id and (v_all or qr.topic = any(p_topics));
  select count(*) into n_mist from public.question_mistakes m
  where m.user_id=uid and m.subject_id=p_subject_id and (v_all or m.topic = any(p_topics));
  select count(*) into n_sets from public.attempts a
  where a.user_id=uid and a.subject_id=p_subject_id
    and (v_all or exists (select 1 from public.attempt_items ai where ai.attempt_id=a.id and ai.topic = any(p_topics)));
  select count(*) filter (where all_in or v_all), count(*) filter (where any_in and not all_in and not v_all)
  into n_blocks, n_skipped from (
    select coalesce((select bool_and(e = any(p_topics)) from jsonb_array_elements_text(ct.topics) e), false) as all_in,
           coalesce((select bool_or (e = any(p_topics)) from jsonb_array_elements_text(ct.topics) e), false) as any_in
    from public.custom_tests ct where ct.user_id=uid and ct.subject_id=p_subject_id) b;
  select count(*) into n_sess from public.session_progress sp
  where sp.user_id=uid
    and (sp.snapshot->>'subjectId' = p_subject_id::text or sp.set_key = 'qbank:' || coalesce(v_subj,'')
         or sp.set_key like 'qbank:' || coalesce(v_subj,'') || ':topic:%')
    and (v_all or sp.snapshot->>'topic' = any(p_topics)
         or (sp.snapshot->>'topic' is null and sp.snapshot->>'testId' is null)
         or (sp.snapshot->>'testId')::uuid = any(blocks));
  select count(*) into n_saved from public.saved_questions sq
  join public.questions q on q.id = sq.question_id
  where sq.user_id=uid and q.subject_id=p_subject_id and (v_all or q.topic = any(p_topics));
  return jsonb_build_object('answers',n_ans,'sets',n_sets,'sessions',n_sess,'blocks',n_blocks,
    'blocksSkipped',n_skipped,'saved',n_saved,'mistakes',n_mist,'wholeCourse',v_all,
    'topics',coalesce(to_jsonb(p_topics),'[]'::jsonb));
end; $function$;


CREATE OR REPLACE FUNCTION public.reset_progress(p_subject_id uuid, p_topics text[], p_include_tests boolean DEFAULT false, p_include_saved boolean DEFAULT false, p_include_mistakes boolean DEFAULT false)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare
  uid uuid := (select auth.uid());
  v_all boolean := (p_topics is null or cardinality(p_topics) = 0);
  v_subj text; tok uuid := gen_random_uuid(); blocks uuid[]; atts uuid[];
  n_ans int := 0; n_sess int := 0; n_saved int := 0; n_dropped int := 0; n_mist int := 0;
begin
  if uid is null then raise exception 'You must be signed in.' using errcode='28000'; end if;
  if p_subject_id is null then raise exception 'Which course?' using errcode='22023'; end if;
  select s.name into v_subj from public.subjects s where s.id = p_subject_id;
  delete from backup.reset_undo where taken_at < now() - interval '24 hours';
  select coalesce(array_agg(id),'{}') into blocks from (
    select ct.id from public.custom_tests ct
    where ct.user_id=uid and ct.subject_id=p_subject_id
      and (v_all or coalesce((select bool_and(e = any(p_topics)) from jsonb_array_elements_text(ct.topics) e), false))) x;

  insert into backup.reset_undo (token,user_id,src,payload)
  select tok, uid, 'question_responses', to_jsonb(qr) from public.question_responses qr
  where qr.user_id=uid and qr.subject_id=p_subject_id and (v_all or qr.topic = any(p_topics));
  get diagnostics n_ans = row_count;
  delete from public.question_responses qr
  where qr.user_id=uid and qr.subject_id=p_subject_id and (v_all or qr.topic = any(p_topics));

  -- The mistake history is NOT block data. Resetting a course to study it again
  -- must not erase the record of what you have got wrong — that is the most
  -- useful thing the app knows about you. It goes only when explicitly asked.
  if p_include_mistakes then
    insert into backup.reset_undo (token,user_id,src,payload)
    select tok, uid, 'question_mistakes', to_jsonb(m) from public.question_mistakes m
    where m.user_id=uid and m.subject_id=p_subject_id and (v_all or m.topic = any(p_topics));
    get diagnostics n_mist = row_count;
    delete from public.question_mistakes m
    where m.user_id=uid and m.subject_id=p_subject_id and (v_all or m.topic = any(p_topics));
  end if;

  if v_all then
    insert into backup.reset_undo (token,user_id,src,payload)
    select tok, uid, 'attempt_items', to_jsonb(ai) from public.attempt_items ai
    join public.attempts a on a.id = ai.attempt_id where a.user_id=uid and a.subject_id=p_subject_id;
    insert into backup.reset_undo (token,user_id,src,payload)
    select tok, uid, 'attempts', to_jsonb(a) from public.attempts a
    where a.user_id=uid and a.subject_id=p_subject_id;
    delete from public.attempts a where a.user_id=uid and a.subject_id=p_subject_id;
    get diagnostics n_dropped = row_count;
  else
    select coalesce(array_agg(a.id),'{}') into atts from public.attempts a
    where a.user_id=uid and a.subject_id=p_subject_id
      and exists (select 1 from public.attempt_items ai where ai.attempt_id=a.id and ai.topic = any(p_topics));
    if cardinality(atts) > 0 then
      insert into backup.reset_undo (token,user_id,src,payload)
      select tok, uid, 'attempts', to_jsonb(a) from public.attempts a where a.id = any(atts);
      insert into backup.reset_undo (token,user_id,src,payload)
      select tok, uid, 'attempt_items', to_jsonb(ai) from public.attempt_items ai
      where ai.attempt_id = any(atts);
      delete from public.attempt_items ai where ai.attempt_id = any(atts) and ai.topic = any(p_topics);
      update public.attempts a set total=c.total, answered=c.answered, correct=c.correct, flagged=c.flagged
      from (select ai.attempt_id, count(*)::int total,
                   count(*) filter (where ai.status <> 'unanswered')::int answered,
                   count(*) filter (where ai.status =  'correct')::int correct,
                   count(*) filter (where ai.flagged)::int flagged
            from public.attempt_items ai where ai.attempt_id = any(atts) group by ai.attempt_id) c
      where a.id = c.attempt_id;
      delete from public.attempts a where a.id = any(atts)
        and not exists (select 1 from public.attempt_items ai where ai.attempt_id = a.id);
      get diagnostics n_dropped = row_count;
    end if;
  end if;

  insert into backup.reset_undo (token,user_id,src,payload)
  select tok, uid, 'session_progress', to_jsonb(sp) from public.session_progress sp
  where sp.user_id=uid
    and (sp.snapshot->>'subjectId' = p_subject_id::text or sp.set_key = 'qbank:' || coalesce(v_subj,'')
         or sp.set_key like 'qbank:' || coalesce(v_subj,'') || ':topic:%')
    and (v_all or sp.snapshot->>'topic' = any(p_topics)
         or (sp.snapshot->>'topic' is null and sp.snapshot->>'testId' is null)
         or (sp.snapshot->>'testId')::uuid = any(blocks));
  get diagnostics n_sess = row_count;
  delete from public.session_progress sp
  where sp.user_id=uid
    and (sp.snapshot->>'subjectId' = p_subject_id::text or sp.set_key = 'qbank:' || coalesce(v_subj,'')
         or sp.set_key like 'qbank:' || coalesce(v_subj,'') || ':topic:%')
    and (v_all or sp.snapshot->>'topic' = any(p_topics)
         or (sp.snapshot->>'topic' is null and sp.snapshot->>'testId' is null)
         or (sp.snapshot->>'testId')::uuid = any(blocks));

  if p_include_tests and cardinality(blocks) > 0 then
    insert into backup.reset_undo (token,user_id,src,payload)
    select tok, uid, 'custom_tests', to_jsonb(ct) from public.custom_tests ct where ct.id = any(blocks);
    delete from public.custom_tests ct where ct.id = any(blocks);
  end if;

  if p_include_saved then
    insert into backup.reset_undo (token,user_id,src,payload)
    select tok, uid, 'saved_questions', to_jsonb(sq) from public.saved_questions sq
    join public.questions q on q.id = sq.question_id
    where sq.user_id=uid and q.subject_id=p_subject_id and (v_all or q.topic = any(p_topics));
    get diagnostics n_saved = row_count;
    delete from public.saved_questions sq using public.questions q
    where q.id = sq.question_id and sq.user_id=uid and q.subject_id=p_subject_id
      and (v_all or q.topic = any(p_topics));
  end if;

  return jsonb_build_object('token',tok,'answers',n_ans,'setsDropped',n_dropped,'sessions',n_sess,
    'blocks', case when p_include_tests then cardinality(blocks) else 0 end, 'saved', n_saved,
    'mistakes', n_mist, 'blockIds', to_jsonb(blocks));
end; $function$;


CREATE OR REPLACE FUNCTION public.reset_undo(p_token uuid)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare
  uid uuid := (select auth.uid()); n int := 0; restored int := 0;
begin
  if uid is null then raise exception 'You must be signed in.' using errcode='28000'; end if;
  if not exists (select 1 from backup.reset_undo b where b.token = p_token and b.user_id = uid) then
    return jsonb_build_object('restored', 0, 'found', false);
  end if;

  delete from public.attempts a
  where a.user_id = uid
    and a.id in (select ((b.payload)->>'id')::uuid from backup.reset_undo b
                 where b.token = p_token and b.user_id = uid and b.src = 'attempts');

  insert into public.attempts
  select (jsonb_populate_record(null::public.attempts, b.payload)).*
  from backup.reset_undo b where b.token = p_token and b.user_id = uid and b.src = 'attempts';
  get diagnostics n = row_count; restored := restored + n;

  insert into public.attempt_items
  select (jsonb_populate_record(null::public.attempt_items, b.payload)).*
  from backup.reset_undo b where b.token = p_token and b.user_id = uid and b.src = 'attempt_items'
  on conflict (id) do nothing;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.question_responses
  select (jsonb_populate_record(null::public.question_responses, b.payload)).*
  from backup.reset_undo b where b.token = p_token and b.user_id = uid and b.src = 'question_responses'
  on conflict (user_id, question_id) do update set
    subject_id = excluded.subject_id, subject = excluded.subject, topic = excluded.topic,
    correct = excluded.correct, ever_correct = excluded.ever_correct,
    times_answered = excluded.times_answered, times_correct = excluded.times_correct,
    first_answered_at = excluded.first_answered_at, last_answered_at = excluded.last_answered_at,
    srs_step = excluded.srs_step, due_at = excluded.due_at;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.question_mistakes
  select (jsonb_populate_record(null::public.question_mistakes, b.payload)).*
  from backup.reset_undo b where b.token = p_token and b.user_id = uid and b.src = 'question_mistakes'
  on conflict (user_id, question_id) do update set
    times_wrong = excluded.times_wrong, first_wrong_at = excluded.first_wrong_at,
    last_wrong_at = excluded.last_wrong_at, subject_id = excluded.subject_id,
    subject = excluded.subject, topic = excluded.topic;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.session_progress
  select (jsonb_populate_record(null::public.session_progress, b.payload)).*
  from backup.reset_undo b where b.token = p_token and b.user_id = uid and b.src = 'session_progress'
  on conflict (user_id, set_key) do update set
    snapshot = excluded.snapshot, updated_at = excluded.updated_at;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.custom_tests
  select (jsonb_populate_record(null::public.custom_tests, b.payload)).*
  from backup.reset_undo b where b.token = p_token and b.user_id = uid and b.src = 'custom_tests'
  on conflict (id) do nothing;
  get diagnostics n = row_count; restored := restored + n;

  insert into public.saved_questions
  select (jsonb_populate_record(null::public.saved_questions, b.payload)).*
  from backup.reset_undo b where b.token = p_token and b.user_id = uid and b.src = 'saved_questions'
  on conflict (id) do nothing;
  get diagnostics n = row_count; restored := restored + n;

  delete from backup.reset_undo b where b.token = p_token and b.user_id = uid;
  return jsonb_build_object('restored', restored, 'found', true);
end; $function$;


-- Grants, matching production exactly: authenticated + service_role only.
-- anon inherits EXECUTE from PUBLIC, so revoking from anon alone succeeds,
-- changes nothing, and looks like a fix — the correction 0044 applied across
-- the rest of the surface.
revoke execute on function public.reset_preview(uuid, text[]) from public;
revoke execute on function public.reset_progress(uuid, text[], boolean, boolean, boolean) from public;
revoke execute on function public.reset_undo(uuid) from public;

grant execute on function public.reset_preview(uuid, text[]) to authenticated;
grant execute on function public.reset_progress(uuid, text[], boolean, boolean, boolean) to authenticated;
grant execute on function public.reset_undo(uuid) to authenticated;

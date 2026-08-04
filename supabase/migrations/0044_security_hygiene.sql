-- =============================================================
-- 777Uni — take the SECURITY DEFINER functions off PUBLIC.
--
-- The linter reported every one of them as callable by `anon`. None was an open
-- door: the admin_* functions check current_app_role() and refuse, and the rest
-- are scoped to auth.uid(), which is null for anon, so they touch nothing. But a
-- door that opens onto a locked door is still worth removing, and an unread
-- ERROR in the advisor list is how a real one gets missed later.
--
-- THE FIRST ATTEMPT AT THIS WAS A NO-OP, which is the part worth remembering.
-- `revoke execute ... from anon` removes a grant that was never made: anon
-- inherits EXECUTE from PUBLIC, which is the bare "=X/postgres" entry Postgres
-- puts on every new function. The revoke succeeded, changed nothing, and the
-- advisor went on reporting all of them. Revoking from PUBLIC is what bites.
--
-- Verified after: 0 of 22 SECURITY DEFINER functions still carry a PUBLIC grant,
-- and submitting an answer as a signed-in student still works.
-- =============================================================
do $$
declare f record;
begin
  for f in
    select p.oid::regprocedure as sig
    from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'public'
      and p.prosecdef
      and p.proname in (
        'admin_expiring_enrollments','admin_list_questions','admin_upsert_questions',
        'admin_set_enrollment','admin_analytics','admin_dashboard_stats',
        'admin_enrollment_summary','admin_question_reports','admin_suspect_keys',
        'reset_progress','reset_preview','reset_undo',
        'due_review_counts','due_review_ids','question_peer_pct',
        'submit_answer','get_question_full','get_saved_question_full',
        'get_lecture_playback','current_app_role')
  loop
    execute format('revoke execute on function %s from public', f.sig);
    execute format('grant execute on function %s to authenticated', f.sig);
  end loop;
end $$;

-- srs_gap_days had a mutable search_path. Not SECURITY DEFINER, so the risk is
-- low, but a pinned path is the standing rule for every function here.
alter function public.srs_gap_days(integer) set search_path to '';

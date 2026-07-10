-- =============================================================
-- 777Uni — make the content-protection column hiding actually take effect
--
-- 0008 tried `revoke select (col) ... from authenticated`, but that is a no-op
-- while the role still holds table-wide SELECT (the table grant dominates a
-- single-column revoke). The correct way is: revoke the whole-table SELECT,
-- then grant back ONLY the safe columns. After this, anon/authenticated (which
-- includes admins at the DB-role level) can no longer read the answer key /
-- video pointer via any direct query — those come only through the
-- SECURITY DEFINER functions from 0008 (submit_answer / get_question_full /
-- get_lecture_playback).
--
-- Frontend note: `select=*` on these tables will now fail; select explicit
-- safe columns only.
-- =============================================================

-- ---------- questions: hide correct / wrong_why / explanation_blocks ----------
revoke select on public.questions from anon, authenticated;
grant select (
  id, subject, topic, status, stem, choices, image, difficulty,
  subject_id, topic_id, created_at, updated_at
) on public.questions to anon, authenticated;

-- ---------- lectures: hide video_id ----------
revoke select on public.lectures from anon, authenticated;
grant select (
  id, subject_id, topic_id, creator_id, title, topic, duration_sec,
  status, created_at, updated_at
) on public.lectures to anon, authenticated;

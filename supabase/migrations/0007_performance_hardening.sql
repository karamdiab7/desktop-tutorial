-- =============================================================
-- 777Uni — performance hardening (from the Supabase performance advisor)
--
-- Three real findings, fixed here, none of which change WHO can see or
-- change WHAT — only how cheaply Postgres proves it:
--
-- 1. Unindexed foreign keys: every FK column below had no covering index,
--    meaning any join or cascade check on it forces a full table scan.
--    Add one index per flagged FK.
--
-- 2. "Auth RLS Initialization Plan": policies called auth.uid() /
--    current_app_role() directly, which Postgres was re-evaluating on
--    EVERY ROW of a scan. Wrapping the call as (select auth.uid()) lets
--    Postgres evaluate it once per query and reuse the result — same
--    logic, much cheaper at row counts beyond a few hundred.
--
-- 3. "Multiple Permissive Policies": several tables had two separate
--    SELECT-permissive policies (e.g. "public read subjects" AND
--    "subjects manage"), so Postgres had to evaluate BOTH for every read.
--    Consolidated to exactly one SELECT policy per table (the existing,
--    already-correct broadest condition) and split the old "manage"/"all"
--    policies into explicit INSERT/UPDATE/DELETE policies. This changes
--    nothing about who can do what — verified live afterward with the
--    same RLS behaviour tests used for M2.
-- =============================================================

-- ---------- 1) covering indexes on every flagged foreign key ----------
create index if not exists attempt_items_attempt_id_idx  on public.attempt_items(attempt_id);
create index if not exists attempt_items_question_id_idx on public.attempt_items(question_id);
create index if not exists attempts_custom_test_id_idx   on public.attempts(custom_test_id);
create index if not exists attempts_subject_id_idx       on public.attempts(subject_id);
create index if not exists attempts_user_id_idx          on public.attempts(user_id);
create index if not exists custom_tests_subject_id_idx   on public.custom_tests(subject_id);
create index if not exists custom_tests_user_id_idx      on public.custom_tests(user_id);
create index if not exists enrollments_subject_id_idx    on public.enrollments(subject_id);
create index if not exists lectures_creator_id_idx       on public.lectures(creator_id);
create index if not exists lectures_subject_id_idx       on public.lectures(subject_id);
create index if not exists lectures_topic_id_idx         on public.lectures(topic_id);
create index if not exists majors_university_id_idx      on public.majors(university_id);
create index if not exists profiles_major_id_idx         on public.profiles(major_id);
create index if not exists profiles_university_id_idx    on public.profiles(university_id);
create index if not exists questions_subject_id_idx      on public.questions(subject_id);
create index if not exists questions_topic_id_idx        on public.questions(topic_id);
create index if not exists saved_questions_question_id_idx on public.saved_questions(question_id);
create index if not exists subjects_creator_id_idx       on public.subjects(creator_id);
create index if not exists trial_usage_subject_id_idx    on public.trial_usage(subject_id);
-- also covers the enrollment-gate lookup inside "questions read" (subject_id + product + user_id)
create index if not exists enrollments_lookup_idx on public.enrollments(user_id, subject_id, product);

-- ---------- 2 & 3) profiles: wrap auth calls, no consolidation needed ----------
drop policy if exists "profiles self read"   on public.profiles;
drop policy if exists "profiles self insert" on public.profiles;
drop policy if exists "profiles self update" on public.profiles;

create policy "profiles self read" on public.profiles
  for select using (id = (select auth.uid()) or public.current_app_role() = 'admin');
create policy "profiles self insert" on public.profiles
  for insert with check (id = (select auth.uid()));
create policy "profiles self update" on public.profiles
  for update using (id = (select auth.uid()) or public.current_app_role() = 'admin')
              with check (id = (select auth.uid()) or public.current_app_role() = 'admin');

-- ---------- subjects: one SELECT policy + split writes ----------
drop policy if exists "public read subjects" on public.subjects;
drop policy if exists "subjects manage"      on public.subjects;

create policy "subjects read" on public.subjects for select using (true);
create policy "subjects admin insert" on public.subjects for insert
  with check (public.current_app_role() in ('admin','creator') or creator_id = (select auth.uid()));
create policy "subjects admin update" on public.subjects for update
  using (public.current_app_role() = 'admin' or creator_id = (select auth.uid()))
  with check (public.current_app_role() in ('admin','creator') or creator_id = (select auth.uid()));
create policy "subjects admin delete" on public.subjects for delete
  using (public.current_app_role() = 'admin' or creator_id = (select auth.uid()));

-- ---------- topics: one SELECT policy + split writes ----------
drop policy if exists "public read topics" on public.topics;
drop policy if exists "topics manage"      on public.topics;

create policy "topics read" on public.topics for select using (true);
create policy "topics admin insert" on public.topics for insert
  with check (public.current_app_role() in ('admin','creator'));
create policy "topics admin update" on public.topics for update
  using (public.current_app_role() in ('admin','creator'))
  with check (public.current_app_role() in ('admin','creator'));
create policy "topics admin delete" on public.topics for delete
  using (public.current_app_role() in ('admin','creator'));

-- ---------- questions: one SELECT policy (admin OR enrolled) + split writes ----------
drop policy if exists "questions admin all"     on public.questions;
drop policy if exists "questions enrolled read" on public.questions;

create policy "questions read" on public.questions
  for select using (
    public.current_app_role() = 'admin'
    or (status = 'Published' and exists (
      select 1 from public.enrollments e
      where e.user_id = (select auth.uid())
        and e.product = 'qbank'
        and e.subject_id = questions.subject_id
        and (e.expires_at is null or e.expires_at > now())
    ))
  );
create policy "questions admin insert" on public.questions for insert
  with check (public.current_app_role() = 'admin');
create policy "questions admin update" on public.questions for update
  using (public.current_app_role() = 'admin') with check (public.current_app_role() = 'admin');
create policy "questions admin delete" on public.questions for delete
  using (public.current_app_role() = 'admin');

-- ---------- lectures: one SELECT policy (already broadest) + split writes ----------
drop policy if exists "lectures published read" on public.lectures;
drop policy if exists "lectures creator manage" on public.lectures;

create policy "lectures read" on public.lectures
  for select using (status = 'published' or creator_id = (select auth.uid())
                    or public.current_app_role() = 'admin');
create policy "lectures creator insert" on public.lectures for insert
  with check (creator_id = (select auth.uid()) or public.current_app_role() in ('creator','admin'));
create policy "lectures creator update" on public.lectures for update
  using (creator_id = (select auth.uid()) or public.current_app_role() = 'admin')
  with check (creator_id = (select auth.uid()) or public.current_app_role() in ('creator','admin'));
create policy "lectures creator delete" on public.lectures for delete
  using (creator_id = (select auth.uid()) or public.current_app_role() = 'admin');

-- ---------- enrollments: one SELECT policy (already broadest) + split writes ----------
drop policy if exists "enrollments own read"  on public.enrollments;
drop policy if exists "enrollments admin all" on public.enrollments;

create policy "enrollments read" on public.enrollments
  for select using (user_id = (select auth.uid()) or public.current_app_role() = 'admin');
create policy "enrollments admin insert" on public.enrollments for insert
  with check (public.current_app_role() = 'admin');
create policy "enrollments admin update" on public.enrollments for update
  using (public.current_app_role() = 'admin') with check (public.current_app_role() = 'admin');
create policy "enrollments admin delete" on public.enrollments for delete
  using (public.current_app_role() = 'admin');

-- ---------- own-row tables: wrap auth.uid() (no consolidation needed, single policy each) ----------
drop policy if exists "attempts own" on public.attempts;
create policy "attempts own" on public.attempts
  for all using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

drop policy if exists "attempt_items own" on public.attempt_items;
create policy "attempt_items own" on public.attempt_items
  for all using (exists (select 1 from public.attempts a
                         where a.id = attempt_items.attempt_id and a.user_id = (select auth.uid())))
          with check (exists (select 1 from public.attempts a
                              where a.id = attempt_items.attempt_id and a.user_id = (select auth.uid())));

drop policy if exists "saved own" on public.saved_questions;
create policy "saved own" on public.saved_questions
  for all using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

drop policy if exists "custom_tests own" on public.custom_tests;
create policy "custom_tests own" on public.custom_tests
  for all using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

drop policy if exists "trial_usage own" on public.trial_usage;
create policy "trial_usage own" on public.trial_usage
  for all using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

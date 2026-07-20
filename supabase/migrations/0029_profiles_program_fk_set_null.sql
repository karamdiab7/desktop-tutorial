-- =============================================================
-- 777Uni — Phase 3 follow-up: let admins delete programs students picked.
--
-- profiles.university_id / profiles.major_id were plain FKs (NO ACTION), so
-- deleting a university or major any student had chosen failed with an FK
-- violation — but the new admin Programs section (0028) promises "students
-- keep working — their program just resets in the funnel". ON DELETE SET NULL
-- makes that true: the profile survives, and the funnel re-asks the student.
-- =============================================================

alter table public.profiles
  drop constraint if exists profiles_university_id_fkey;
alter table public.profiles
  add constraint profiles_university_id_fkey
  foreign key (university_id) references public.universities(id) on delete set null;

alter table public.profiles
  drop constraint if exists profiles_major_id_fkey;
alter table public.profiles
  add constraint profiles_major_id_fkey
  foreign key (major_id) references public.majors(id) on delete set null;

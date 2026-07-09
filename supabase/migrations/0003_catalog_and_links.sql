-- =============================================================
-- 777Uni — catalog rows for the seeded questions + FK links + hardening
-- Subject = Internal Medicine, Topic = Rheumatology (owner's taxonomy).
-- Safe to re-run.
-- =============================================================

-- Purchasable subject + its topic
insert into public.subjects (name, discipline, year, active)
values ('Internal Medicine', 'Medicine', 4, true)
on conflict (name) do nothing;

insert into public.topics (subject_id, name)
select id, 'Rheumatology' from public.subjects where name = 'Internal Medicine'
on conflict (subject_id, name) do nothing;

-- Link seeded questions to the catalog rows
update public.questions q
  set subject_id = s.id
  from public.subjects s
  where s.name = 'Internal Medicine' and q.subject = 'Internal Medicine';

update public.questions q
  set topic_id = t.id
  from public.topics t
  join public.subjects s on s.id = t.subject_id
  where s.name = 'Internal Medicine' and t.name = 'Rheumatology' and q.topic = 'Rheumatology';

-- Security hardening (advisor: function_search_path_mutable)
alter function public.set_updated_at() set search_path = '';

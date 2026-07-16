-- Seed initial reference data: Jordan universities + a Medicine major for each.
-- Powers the ProgramFunnel university -> major -> year -> subject picker.
-- Idempotent: guarded so re-running never creates duplicates.

insert into public.universities (name)
select v.name
from (values
  ('University of Jordan'),
  ('Jordan University of Science and Technology')
) as v(name)
where not exists (
  select 1 from public.universities u where u.name = v.name
);

insert into public.majors (university_id, name)
select u.id, 'Medicine'
from public.universities u
where u.name in (
    'University of Jordan',
    'Jordan University of Science and Technology'
  )
  and not exists (
    select 1 from public.majors m
    where m.university_id = u.id and m.name = 'Medicine'
  );

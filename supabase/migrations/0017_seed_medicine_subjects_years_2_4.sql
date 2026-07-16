-- Seed the Medicine subject catalogue for years 2-4 (option (a): global-by-year,
-- per REALDATA-PLAN §8.1). Years 1, 5 and 6 are intentionally left empty for now.
-- Internal Medicine (year 4) already exists from earlier seeding and is untouched.
-- Prices are left NULL for the admin to set in the Console. Idempotent: guarded
-- by the unique subject name so re-running never creates duplicates.

insert into public.subjects (name, discipline, year, active)
select v.name, 'Medicine', v.year, true
from (values
  ('Hematolymphatic System', 2),
  ('Musculoskeletal System', 2),
  ('Respiratory System', 2),
  ('Nervous System', 3),
  ('Urogenital System', 3),
  ('Cardiovascular System', 3),
  ('Gastrointestinal System', 3),
  ('Endocrine System', 3),
  ('Surgery', 4),
  ('Minors', 4)
) as v(name, year)
where not exists (
  select 1 from public.subjects s where s.name = v.name
);

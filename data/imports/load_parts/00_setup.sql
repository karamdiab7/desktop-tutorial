-- STEP 00 — subject + topics (run this first). Idempotent.
insert into public.subjects (id, name) values
  ('7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Internal Medicine')
on conflict do nothing;

insert into public.topics (id, subject_id, name) values
  ('ddba94bf-ef14-4ab1-b5c4-a89d100dac04', '7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Rheumatology'),
  ('996986b3-6fac-4a5f-a59f-164d7d12be02', '7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Nephrology'),
  ('9d64d568-5d19-402a-810d-7144a01363f2', '7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Infectious Disease'),
  ('5e44c4af-c2eb-421d-9b24-4da320c2e4fd', '7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Cardiology'),
  ('b2d3dad8-29aa-4391-9654-4f70c5f3dc7d', '7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Respiratory'),
  ('cc328228-741c-4ca4-969c-34b3dc786556', '7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Gastrointestinal'),
  ('ac5daa47-547a-4a31-99b5-121a2f286411', '7cece2df-7fd8-49e8-87ef-75e56c6ae4fc', 'Others')
on conflict do nothing;

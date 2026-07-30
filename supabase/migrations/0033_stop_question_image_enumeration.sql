-- =============================================================
-- 777Uni — stop anonymous enumeration of the question figures.
--
-- `question-images` is a PUBLIC bucket, so object URLs are served straight
-- from the CDN path (/storage/v1/object/public/...) without consulting RLS.
-- The broad SELECT policy on storage.objects was therefore doing nothing for
-- rendering — but it DID enable the list API, letting anyone enumerate every
-- figure in the bank. For a paid question bank that is content leakage: a
-- scraper could walk the whole set without an account.
--
-- Narrow SELECT to admins (so admin tooling and the integrity check still
-- list normally). Students are unaffected: <img src> keeps working because
-- public-bucket URLs bypass RLS. The service_role key also bypasses RLS, so
-- data/imports/upload_images.py is unaffected.
--
-- Verified live after applying: anon lists 0 objects; bucket still public;
-- all 238 objects intact.
-- =============================================================

drop policy if exists "question-images read" on storage.objects;

create policy "question-images admin list" on storage.objects
  for select
  using (bucket_id = 'question-images' and public.current_app_role() = 'admin');

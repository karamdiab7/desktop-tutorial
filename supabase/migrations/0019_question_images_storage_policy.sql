-- Storage policies for the public question-images bucket.
-- storage.objects previously had NO policies, so browser clients could not
-- upload at all (the original migration script used the service key).
-- Public READ works via the /object/public/ endpoint for a public bucket;
-- these policies add ADMIN-ONLY write so the Admin Console / Question Import
-- pages can upload figures with the signed-in admin's JWT.
-- SHA-named files keep individual URLs impractical to guess; note the
-- tradeoff: anyone holding a URL can fetch that image (explanation figures
-- included). Move to signed URLs if that ever becomes unacceptable.

create policy "question-images admin insert"
  on storage.objects for insert
  with check (bucket_id = 'question-images' and public.current_app_role() = 'admin');

create policy "question-images admin update"
  on storage.objects for update
  using (bucket_id = 'question-images' and public.current_app_role() = 'admin')
  with check (bucket_id = 'question-images' and public.current_app_role() = 'admin');

create policy "question-images admin delete"
  on storage.objects for delete
  using (bucket_id = 'question-images' and public.current_app_role() = 'admin');

-- authenticated read of object metadata for this bucket (harmless — the
-- files themselves are public); lets admin tooling list what it uploaded.
create policy "question-images read"
  on storage.objects for select
  using (bucket_id = 'question-images');

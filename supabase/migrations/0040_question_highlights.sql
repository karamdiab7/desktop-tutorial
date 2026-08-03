-- =============================================================
-- 777Uni — a student's highlights, stored as data instead of as DOM.
--
-- What this replaces: onStemMouseUp() reached into the live page and wrapped
-- the selection in a <mark>. That was never saved anywhere, and React rebuilt
-- the paragraph on the next render and threw it away — so a highlight lasted
-- until the next click. It was also stem-only, had no colour choice, and
-- surroundContents() throws on any selection crossing an element boundary
-- (which is any selection spanning a bold term) into a catch{} that said
-- nothing.
--
-- Highlights now render through RecallText.runs, the same pass that renders
-- **bold** and ==highlight==, so they survive every re-render and every reload
-- by construction rather than by luck.
--
-- WHY OFFSETS ALONE ARE NOT ENOUGH
--
-- start_off/end_off are offsets into plain() output — markers stripped — so
-- emphasis in the source can never shift a highlight. But the Admin Console can
-- now edit stems and explanations, and editing one word early in a stem would
-- slide every later highlight silently onto different words. So the anchor
-- travels with the offsets: `anchor` is the highlighted text itself and
-- `before` is a short run of the text preceding it. The reader checks the text
-- at those offsets still matches, tries to re-locate the anchor once if not,
-- and drops the highlight if that fails. A highlight that disappears is
-- recoverable. One silently attached to the wrong sentence is not.
--
-- target is 'stem' or 'expl:<n>' — n being the paragraph's index within the
-- explanation. Choices are deliberately not highlightable: they are short and
-- already carry correctness colouring a highlight would fight with.
-- =============================================================

create table if not exists public.question_highlights (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid        not null references auth.users(id)      on delete cascade,
  question_id text        not null references public.questions(id) on delete cascade,
  target      text        not null,
  start_off   int         not null,
  end_off     int         not null,
  anchor      text        not null default '',
  before      text        not null default '',
  color       text        not null default 'yellow',
  created_at  timestamptz not null default now(),
  constraint question_highlights_range check (end_off > start_off)
);

create index if not exists question_highlights_user_q_idx
  on public.question_highlights (user_id, question_id);

alter table public.question_highlights enable row level security;

-- same shape as saved_questions and question_responses: your own rows, nothing else
drop policy if exists "question_highlights own" on public.question_highlights;
create policy "question_highlights own" on public.question_highlights
  for all using (user_id = (select auth.uid()))
          with check (user_id = (select auth.uid()));

grant select, insert, update, delete on public.question_highlights to authenticated;

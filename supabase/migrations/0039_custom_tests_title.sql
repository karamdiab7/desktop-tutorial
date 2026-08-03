-- =============================================================
-- 777Uni — a block can say what it is.
--
-- Until now a block was named by inference: Practice read `mode` and `topics`
-- and produced "Cardiology · 92 questions" for a topic block, or the shapeless
-- "40-question tutor test" for everything else. Since Create a Test became
-- Revision that is actively wrong — a block of the questions you keep getting
-- wrong is not "a tutor test", and a student looking at three of them in a list
-- cannot tell which is which.
--
-- WHY A COLUMN AND NOT A FAKE TOPIC
--
-- Performance and Saved already name their blocks by writing a made-up entry
-- into `topics` — ['Mistakes'], ['Flagged']. That was harmless when nothing read
-- the array, and stopped being harmless in 0038: reset_progress decides whether
-- a block is inside a topic-scoped reset by comparing `topics` against real
-- topic names. A block labelled ['Mistakes'] matches no real topic, so it
-- survives every topic reset and is only cleared course-wide.
--
-- So the name goes in its own column and `topics` stays truthful. Nullable, and
-- Practice falls back to the old inference, so every block written before this
-- keeps the name it already had.
-- =============================================================

alter table public.custom_tests add column if not exists title text;

comment on column public.custom_tests.title is
  'Human name for the block ("Incorrect · Cardiology"). Null for blocks written '
  'before 0039, which Practice still names from mode + topics. Never used for '
  'scoping — that is what topics is for.';

-- =============================================================
-- 777Uni — M1: initial database schema
-- Filing cabinet for the whole app. Question shape maps 1:1 to
-- the admin internal shape the frontend already uses.
--
-- Applied to project 777uni (eu-central-1 / Frankfurt).
-- =============================================================

-- Reusable "touch updated_at on every update" helper
create or replace function public.set_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- ---------- Catalog / browse hierarchy ----------
create table public.universities (
  id         uuid primary key default gen_random_uuid(),
  name       text not null,
  city       text,
  country    text,
  created_at timestamptz not null default now()
);

create table public.majors (
  id            uuid primary key default gen_random_uuid(),
  university_id uuid references public.universities(id) on delete cascade,
  name          text not null,
  created_at    timestamptz not null default now()
);

-- A purchasable subject ("playlist"): question bank + lectures + pricing
create table public.subjects (
  id                  uuid primary key default gen_random_uuid(),
  name                text not null unique,
  discipline          text,
  year                int,
  creator_id          uuid,                      -- FK to profiles added below
  price_cents_monthly int  not null default 0,
  price_cents_weekly  int  not null default 0,
  active              boolean not null default true,
  created_at          timestamptz not null default now(),
  updated_at          timestamptz not null default now()
);

create table public.topics (
  id         uuid primary key default gen_random_uuid(),
  subject_id uuid references public.subjects(id) on delete cascade,
  name       text not null,
  created_at timestamptz not null default now(),
  unique (subject_id, name)
);

-- ---------- Users ----------
-- Extends Supabase's built-in auth.users with app profile + role
create table public.profiles (
  id            uuid primary key references auth.users(id) on delete cascade,
  email         text,
  name          text,
  role          text not null default 'student'
                check (role in ('guest','student','creator','creator-pending','admin')),
  university_id uuid references public.universities(id),
  major_id      uuid references public.majors(id),
  year          int,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);

alter table public.subjects
  add constraint subjects_creator_fk
  foreign key (creator_id) references public.profiles(id) on delete set null;

-- ---------- Questions (core table; 1:1 with admin internal shape) ----------
-- Admin shape: { id, subject, topic, status, stem, choices[{letter,text}],
--   correct, image, explanationBlocks[{type,value}], wrongWhy{A:..} }
create table public.questions (
  id                 text primary key default ('q-' || gen_random_uuid()::text),
  subject            text not null,                          -- subject name
  topic              text,                                   -- topic name
  status             text not null default 'Published'
                     check (status in ('Published','Draft','In review')),
  stem               text not null,
  choices            jsonb not null default '[]'::jsonb,     -- [{letter,text}]
  correct            text,                                   -- correct letter e.g. "B"
  image              text default '',
  explanation_blocks jsonb not null default '[]'::jsonb,     -- [{type,value}]
  wrong_why          jsonb not null default '{}'::jsonb,     -- {A:"..",C:".."}
  difficulty         text,
  subject_id         uuid references public.subjects(id) on delete set null,
  topic_id           uuid references public.topics(id) on delete set null,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);
create index questions_subject_idx on public.questions(subject);
create index questions_topic_idx   on public.questions(topic);
create index questions_status_idx  on public.questions(status);

-- ---------- Lectures ----------
create table public.lectures (
  id           uuid primary key default gen_random_uuid(),
  subject_id   uuid references public.subjects(id) on delete cascade,
  topic_id     uuid references public.topics(id) on delete set null,
  creator_id   uuid references public.profiles(id) on delete set null,
  title        text not null,
  topic        text,
  duration_sec int,
  video_id     text,                                          -- Mux/Stream id, never a raw mp4
  status       text not null default 'draft'
               check (status in ('draft','in_review','published')),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

-- ---------- Enrollments (what a student has unlocked) ----------
create table public.enrollments (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.profiles(id) on delete cascade,
  subject_id uuid not null references public.subjects(id) on delete cascade,
  product    text not null check (product in ('qbank','lectures')),
  status     text not null default 'active',
  expires_at timestamptz,
  created_at timestamptz not null default now(),
  unique (user_id, subject_id, product)
);

-- ---------- Manually built tests ----------
create table public.custom_tests (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null references public.profiles(id) on delete cascade,
  subject_id     uuid references public.subjects(id) on delete set null,
  subject        text,
  topics         jsonb not null default '[]'::jsonb,
  question_count int,
  mode           text,
  pool           jsonb,
  done           int not null default 0,
  created_at     timestamptz not null default now()
);

-- ---------- Attempts (one row per finished set) ----------
create table public.attempts (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null references public.profiles(id) on delete cascade,
  subject_id     uuid references public.subjects(id) on delete set null,
  subject        text,
  block_id       text,
  custom_test_id uuid references public.custom_tests(id) on delete set null,
  mode           text,
  total          int,
  answered       int,
  correct        int,
  flagged        int,
  duration_sec   int,
  created_at     timestamptz not null default now()
);

-- One row per question within an attempt (for per-topic breakdown)
create table public.attempt_items (
  id              uuid primary key default gen_random_uuid(),
  attempt_id      uuid not null references public.attempts(id) on delete cascade,
  question_id     text references public.questions(id) on delete set null,
  topic           text,
  status          text check (status in ('correct','incorrect','unanswered')),
  selected_letter text,
  correct_letter  text,
  flagged         boolean not null default false
);

-- ---------- Saved / flagged questions with personal notes ----------
create table public.saved_questions (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.profiles(id) on delete cascade,
  question_id text references public.questions(id) on delete cascade,
  subject     text,
  note        text,
  flagged_at  timestamptz not null default now(),
  unique (user_id, question_id)
);

-- ---------- Free-trial counter (server-enforced later) ----------
create table public.trial_usage (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null references public.profiles(id) on delete cascade,
  subject_id     uuid references public.subjects(id) on delete cascade,
  subject        text,
  questions_used int not null default 0,
  unique (user_id, subject)
);

-- ---------- updated_at triggers ----------
create trigger trg_subjects_updated  before update on public.subjects  for each row execute function public.set_updated_at();
create trigger trg_profiles_updated  before update on public.profiles  for each row execute function public.set_updated_at();
create trigger trg_questions_updated before update on public.questions for each row execute function public.set_updated_at();
create trigger trg_lectures_updated  before update on public.lectures  for each row execute function public.set_updated_at();

-- ---------- Row Level Security ----------
-- Turn the lock ON for every table (secure by default).
-- Detailed per-role policies are added in M2 (auth). For now we only
-- open the truly public catalog so Browse can list it.
alter table public.universities   enable row level security;
alter table public.majors         enable row level security;
alter table public.subjects       enable row level security;
alter table public.topics         enable row level security;
alter table public.profiles       enable row level security;
alter table public.questions      enable row level security;
alter table public.lectures       enable row level security;
alter table public.enrollments    enable row level security;
alter table public.custom_tests   enable row level security;
alter table public.attempts       enable row level security;
alter table public.attempt_items  enable row level security;
alter table public.saved_questions enable row level security;
alter table public.trial_usage    enable row level security;

create policy "public read universities" on public.universities for select using (true);
create policy "public read majors"       on public.majors       for select using (true);
create policy "public read subjects"     on public.subjects     for select using (true);
create policy "public read topics"       on public.topics       for select using (true);

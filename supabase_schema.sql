-- ============================================================================
-- CYBERLEARN — Supabase Tables & Row Level Security (RLS) Setup
-- ============================================================================
-- Run this script in your Supabase Dashboard -> SQL Editor.
-- Safe to run multiple times (idempotent).
--
-- Tables Included:
--   1. public.profiles              (strict RLS: auth.uid() = id)
--   2. public.cybersecurity_modules (public curriculum read)
--   3. public.cybersecurity_lessons (public curriculum read)
--   4. public.lesson_progress       (strict RLS: auth.uid() = user_id)
--   5. public.quiz_questions        (public question prompt read; no service_role exposed)
--   6. public.quiz_attempts         (strict RLS: auth.uid() = user_id)
--   7. public.quiz_answers          (strict RLS: auth.uid() = user_id)
--   8. public.user_badges           (strict RLS: auth.uid() = user_id)
--   9. public.user_xp               (strict RLS: auth.uid() = user_id)
-- ============================================================================

-- 1. PROFILES
create table if not exists public.profiles (
    id uuid primary key references auth.users (id) on delete cascade,
    full_name text not null default '',
    email text not null default '',
    college_name text not null default '',
    department text not null default '',
    year_of_study text not null default '',
    created_at timestamptz not null default timezone('utc', now()),
    updated_at timestamptz not null default timezone('utc', now())
);

alter table public.profiles enable row level security;

drop policy if exists "Users can view their own profile" on public.profiles;
create policy "Users can view their own profile"
    on public.profiles for select to authenticated
    using ((select auth.uid()) = id);

drop policy if exists "Users can insert their own profile" on public.profiles;
create policy "Users can insert their own profile"
    on public.profiles for insert to authenticated
    with check ((select auth.uid()) = id);

drop policy if exists "Users can update their own profile" on public.profiles;
create policy "Users can update their own profile"
    on public.profiles for update to authenticated
    using ((select auth.uid()) = id)
    with check ((select auth.uid()) = id);

revoke all on public.profiles from anon;
grant select, insert, update on public.profiles to authenticated;

create or replace function public.set_profile_updated_at()
returns trigger language plpgsql as $$
begin
    new.updated_at = timezone('utc', now());
    return new;
end;
$$;

drop trigger if exists trg_profiles_updated_at on public.profiles;
create trigger trg_profiles_updated_at
    before update on public.profiles
    for each row execute function public.set_profile_updated_at();

create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
    insert into public.profiles (id, full_name, email, college_name, department, year_of_study)
    values (
        new.id,
        coalesce(new.raw_user_meta_data ->> 'full_name', ''),
        coalesce(new.email, ''),
        coalesce(new.raw_user_meta_data ->> 'college_name', ''),
        coalesce(new.raw_user_meta_data ->> 'department', ''),
        coalesce(new.raw_user_meta_data ->> 'year_of_study', '')
    )
    on conflict (id) do update set
        full_name = case when excluded.full_name <> '' then excluded.full_name else public.profiles.full_name end,
        email = case when excluded.email <> '' then excluded.email else public.profiles.email end;
    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- 2. PUBLIC LEARNING CONTENT (SEPARATE FROM USER RECORDS)
create table if not exists public.cybersecurity_modules (
    id integer primary key,
    module_number integer unique not null,
    slug text unique not null,
    title text not null,
    level text not null,
    learning_path text not null,
    description text not null,
    estimated_minutes integer not null default 90
);

alter table public.cybersecurity_modules enable row level security;
drop policy if exists "Public can read cybersecurity modules" on public.cybersecurity_modules;
create policy "Public can read cybersecurity modules"
    on public.cybersecurity_modules for select to anon, authenticated
    using (true);

create table if not exists public.cybersecurity_lessons (
    id integer primary key,
    module_id integer not null references public.cybersecurity_modules (id) on delete cascade,
    lesson_number integer not null,
    slug text unique not null,
    title text not null,
    level text not null,
    estimated_minutes integer not null default 12,
    content_json jsonb not null default '{}'::jsonb
);

alter table public.cybersecurity_lessons enable row level security;
drop policy if exists "Public can read cybersecurity lessons" on public.cybersecurity_lessons;
create policy "Public can read cybersecurity lessons"
    on public.cybersecurity_lessons for select to anon, authenticated
    using (true);

create table if not exists public.quiz_questions (
    id integer primary key,
    module_id integer not null references public.cybersecurity_modules (id) on delete cascade,
    lesson_id integer references public.cybersecurity_lessons (id) on delete cascade,
    scope text not null default 'lesson',
    question_type text not null default 'mcq',
    question_text text not null,
    options_json jsonb not null default '{}'::jsonb
);

alter table public.quiz_questions enable row level security;
drop policy if exists "Authenticated users can read quiz prompts" on public.quiz_questions;
create policy "Authenticated users can read quiz prompts"
    on public.quiz_questions for select to authenticated
    using (true);

-- 3. PRIVATE USER LEARNING PROGRESS, QUIZ RECORDS, BADGES & XP (STRICT RLS)
create table if not exists public.lesson_progress (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    lesson_slug text not null,
    completed boolean not null default true,
    completed_at timestamptz not null default timezone('utc', now()),
    unique (user_id, lesson_slug)
);

alter table public.lesson_progress enable row level security;
drop policy if exists "Users access own lesson progress" on public.lesson_progress;
create policy "Users access own lesson progress"
    on public.lesson_progress for all to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
revoke all on public.lesson_progress from anon;

create table if not exists public.quiz_attempts (
    id text primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    module_number integer not null,
    lesson_slug text,
    scope text not null default 'lesson',
    score integer not null,
    total_questions integer not null,
    percentage double precision not null,
    passed boolean not null default false,
    attempted_at timestamptz not null default timezone('utc', now())
);

alter table public.quiz_attempts enable row level security;
drop policy if exists "Users access own quiz attempts" on public.quiz_attempts;
create policy "Users access own quiz attempts"
    on public.quiz_attempts for all to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
revoke all on public.quiz_attempts from anon;

create table if not exists public.quiz_answers (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    attempt_id text not null references public.quiz_attempts (id) on delete cascade,
    question_id integer not null,
    student_answer jsonb not null default '""'::jsonb,
    is_correct boolean not null default false
);

alter table public.quiz_answers enable row level security;
drop policy if exists "Users access own quiz answers" on public.quiz_answers;
create policy "Users access own quiz answers"
    on public.quiz_answers for all to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
revoke all on public.quiz_answers from anon;

create table if not exists public.user_badges (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    badge_slug text not null,
    badge_title text not null,
    earned_at timestamptz not null default timezone('utc', now()),
    unique (user_id, badge_slug)
);

alter table public.user_badges enable row level security;
drop policy if exists "Users access own badges" on public.user_badges;
create policy "Users access own badges"
    on public.user_badges for all to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
revoke all on public.user_badges from anon;

create table if not exists public.user_xp (
    user_id uuid primary key references auth.users (id) on delete cascade,
    total_xp integer not null default 0,
    streak_days integer not null default 0,
    last_activity_date text,
    updated_at timestamptz not null default timezone('utc', now())
);

alter table public.user_xp enable row level security;
drop policy if exists "Users access own XP" on public.user_xp;
create policy "Users access own XP"
    on public.user_xp for all to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
revoke all on public.user_xp from anon;

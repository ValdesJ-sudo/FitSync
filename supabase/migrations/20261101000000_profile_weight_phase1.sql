alter table public.profiles
  add column goal_weight_kg numeric(6,2)
    check (goal_weight_kg is null or goal_weight_kg between 0.01 and 1000),
  add column gym_name text
    check (gym_name is null or char_length(gym_name) <= 120);

create table public.weight_entries (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.profiles (id) on delete cascade,
  recorded_on date not null default current_date,
  weight_kg   numeric(6,2) not null check (weight_kg between 0.01 and 1000),
  created_at  timestamptz not null default now()
);

create index weight_entries_user_date_idx
  on public.weight_entries (user_id, recorded_on desc, created_at desc);

alter table public.weight_entries enable row level security;

create policy weight_entries_select_own on public.weight_entries
  for select to authenticated
  using (user_id = (select auth.uid()));

create policy weight_entries_insert_own on public.weight_entries
  for insert to authenticated
  with check (user_id = (select auth.uid()));

revoke all on public.weight_entries from anon;
grant select, insert on public.weight_entries to authenticated;

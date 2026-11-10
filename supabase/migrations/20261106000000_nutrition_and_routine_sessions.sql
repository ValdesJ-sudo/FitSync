create table public.user_foods (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 1 and 120),
  calories_per_100g numeric(7,2) not null check (calories_per_100g between 0 and 900),
  protein_g_per_100g numeric(6,2) not null check (protein_g_per_100g between 0 and 100),
  carbohydrates_g_per_100g numeric(6,2) not null check (carbohydrates_g_per_100g between 0 and 100),
  fat_g_per_100g numeric(6,2) not null check (fat_g_per_100g between 0 and 100),
  created_at timestamptz not null default now()
);

create unique index user_foods_owner_name_idx
  on public.user_foods (user_id, lower(btrim(name)));

create table public.meals (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 1 and 120),
  consumed_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create index meals_owner_consumed_idx
  on public.meals (user_id, consumed_at desc);

create table public.meal_items (
  id uuid primary key default gen_random_uuid(),
  meal_id uuid not null references public.meals (id) on delete cascade,
  food_id uuid not null references public.user_foods (id) on delete restrict,
  quantity_g numeric(7,2) not null check (quantity_g between 0.01 and 5000)
);

create index meal_items_meal_idx on public.meal_items (meal_id);

alter table public.user_foods enable row level security;
alter table public.meals enable row level security;
alter table public.meal_items enable row level security;

create policy user_foods_own on public.user_foods
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

create policy meals_own on public.meals
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

create policy meal_items_own on public.meal_items
  for all to authenticated
  using (
    exists (
      select 1 from public.meals m
      where m.id = meal_items.meal_id
        and m.user_id = (select auth.uid())
    )
  )
  with check (
    exists (
      select 1 from public.meals m
      where m.id = meal_items.meal_id
        and m.user_id = (select auth.uid())
    )
    and exists (
      select 1 from public.user_foods f
      where f.id = meal_items.food_id
        and f.user_id = (select auth.uid())
    )
  );

revoke all on public.user_foods, public.meals, public.meal_items from public, anon;
grant select, insert, update, delete on public.user_foods to authenticated;
grant select, insert, delete on public.meals to authenticated;
grant select, insert, delete on public.meal_items to authenticated;

create or replace function public.save_meal(
  p_name text,
  p_consumed_at timestamptz,
  p_items jsonb
)
returns uuid
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_user_id uuid := auth.uid();
  v_meal_id uuid;
  v_item jsonb;
  v_food_id uuid;
  v_quantity_g numeric;
begin
  if v_user_id is null then
    raise exception using errcode = '42501', message = 'Authentication required';
  end if;

  if p_name is null or char_length(btrim(p_name)) not between 1 and 120 then
    raise exception using errcode = '22023', message = 'Invalid meal name';
  end if;

  if p_consumed_at is null
     or p_items is null
     or jsonb_typeof(p_items) <> 'array' then
    raise exception using errcode = '22023', message = 'Invalid meal items';
  end if;

  if jsonb_array_length(p_items) not between 1 and 100 then
    raise exception using errcode = '22023', message = 'Invalid meal items';
  end if;

  insert into public.meals (user_id, name, consumed_at)
  values (v_user_id, btrim(p_name), p_consumed_at)
  returning id into v_meal_id;

  for v_item in select value from jsonb_array_elements(p_items)
  loop
    v_food_id := (v_item ->> 'food_id')::uuid;
    v_quantity_g := (v_item ->> 'quantity_g')::numeric;

    if not exists (
      select 1 from public.user_foods f
      where f.id = v_food_id and f.user_id = v_user_id
    ) then
      raise exception using errcode = '42501', message = 'Food unavailable';
    end if;

    insert into public.meal_items (meal_id, food_id, quantity_g)
    values (v_meal_id, v_food_id, v_quantity_g);
  end loop;

  return v_meal_id;
end;
$$;

revoke execute on function public.save_meal(text, timestamptz, jsonb) from public, anon;
grant execute on function public.save_meal(text, timestamptz, jsonb) to authenticated;

drop policy workout_sessions_own on public.workout_sessions;
create policy workout_sessions_own on public.workout_sessions
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (
    user_id = (select auth.uid())
    and (
      routine_id is null
      or exists (
        select 1 from public.routines r
        where r.id = workout_sessions.routine_id
          and r.user_id = (select auth.uid())
      )
    )
  );

drop policy workout_sets_own on public.workout_sets;
create policy workout_sets_own on public.workout_sets
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (
    user_id = (select auth.uid())
    and exists (
      select 1 from public.workout_sessions s
      where s.id = workout_sets.session_id
        and s.user_id = (select auth.uid())
    )
    and exists (
      select 1 from public.exercises e
      where e.id = workout_sets.exercise_id
    )
  );

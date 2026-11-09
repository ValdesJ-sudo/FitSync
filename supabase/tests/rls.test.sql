begin;

select plan(17);

select ok(
  (select relrowsecurity from pg_class where oid = 'public.weight_entries'::regclass),
  'weight entries has row-level security enabled'
);

select ok(
  exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'weight_entries'
      and policyname = 'weight_entries_select_own'
      and cmd = 'SELECT'
      and qual ilike '%auth.uid%'
  ),
  'users can select weight entries only through their authenticated identity'
);

select ok(
  exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'weight_entries'
      and policyname = 'weight_entries_insert_own'
      and cmd = 'INSERT'
      and with_check ilike '%auth.uid%'
  ),
  'users can insert weight entries only for their authenticated identity'
);

select ok(
  not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'weight_entries'
      and policyname ilike '%staff%'
  ),
  'weight entries are not exposed to gym staff policies'
);

select ok(
  has_table_privilege('authenticated', 'public.weight_entries', 'SELECT')
    and has_table_privilege('authenticated', 'public.weight_entries', 'INSERT')
    and not has_table_privilege('anon', 'public.weight_entries', 'SELECT'),
  'only authenticated users receive table privileges'
);

select ok(
  (select relrowsecurity from pg_class where oid = 'public.routines'::regclass),
  'routines has row-level security enabled'
);

select ok(
  (select relrowsecurity from pg_class where oid = 'public.routine_exercises'::regclass),
  'routine exercises has row-level security enabled'
);

select ok(
  exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'routines'
      and policyname = 'routines_own'
      and cmd = 'ALL'
      and qual ilike '%auth.uid%'
      and with_check ilike '%auth.uid%'
  ),
  'routine writes require the authenticated owner'
);

select ok(
  exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'routine_exercises'
      and policyname = 'routine_exercises_own'
      and cmd = 'ALL'
      and with_check ilike '%auth.uid%'
      and with_check ilike '%exercises%'
  ),
  'routine exercises require an owned routine and visible exercise'
);

select ok(
  has_table_privilege('authenticated', 'public.routines', 'SELECT')
    and has_table_privilege('authenticated', 'public.routines', 'INSERT')
    and has_table_privilege('authenticated', 'public.routine_exercises', 'SELECT')
    and has_table_privilege('authenticated', 'public.routine_exercises', 'INSERT')
    and not has_table_privilege('anon', 'public.routines', 'SELECT'),
  'routines are available only to authenticated users'
);

insert into auth.users (
  id, instance_id, aud, role, email, encrypted_password, email_confirmed_at,
  raw_app_meta_data, raw_user_meta_data, created_at, updated_at
)
values
  (
    '2e477709-2694-4597-8cb9-5b8086a05001',
    '00000000-0000-0000-0000-000000000000',
    'authenticated', 'authenticated', 'routine-owner-a@fitsync.test', '',
    now(), '{"provider":"email","providers":["email"]}', '{"full_name":"Routine A"}',
    now(), now()
  ),
  (
    '2e477709-2694-4597-8cb9-5b8086a05002',
    '00000000-0000-0000-0000-000000000000',
    'authenticated', 'authenticated', 'routine-owner-b@fitsync.test', '',
    now(), '{"provider":"email","providers":["email"]}', '{"full_name":"Routine B"}',
    now(), now()
  );

insert into public.routines (id, user_id, name)
values
  (
    '2e477709-2694-4597-8cb9-5b8086a05101',
    '2e477709-2694-4597-8cb9-5b8086a05001',
    'Rutina privada A'
  ),
  (
    '2e477709-2694-4597-8cb9-5b8086a05102',
    '2e477709-2694-4597-8cb9-5b8086a05002',
    'Rutina privada B'
  );

insert into public.exercises (
  id, owner_type, owner_user_id, name, muscle_group, equipment
)
values (
  '2e477709-2694-4597-8cb9-5b8086a05201',
  'user',
  '2e477709-2694-4597-8cb9-5b8086a05002',
  'Ejercicio privado de rutina B',
  'full_body',
  'other'
);

insert into public.routine_exercises (
  routine_id, exercise_id, position
)
select
  '2e477709-2694-4597-8cb9-5b8086a05101',
  id,
  0
from public.exercises
where owner_type = 'global'
limit 1;

insert into public.routine_exercises (
  routine_id, exercise_id, position
)
select
  '2e477709-2694-4597-8cb9-5b8086a05102',
  id,
  0
from public.exercises
where owner_type = 'global'
order by id
offset 1
limit 1;

set local role authenticated;
select set_config(
  'request.jwt.claim.sub',
  '2e477709-2694-4597-8cb9-5b8086a05001',
  true
);

select is(
  (select count(*)::integer from public.routines),
  1,
  'user A can read their own routine'
);

select is(
  (select count(*)::integer from public.routines where id = '2e477709-2694-4597-8cb9-5b8086a05102'),
  0,
  'user A cannot read user B routine'
);

update public.routines
set name = 'No autorizado'
where id = '2e477709-2694-4597-8cb9-5b8086a05102';

select throws_ok(
  $$insert into public.routines (user_id, name)
    values ('2e477709-2694-4597-8cb9-5b8086a05002', 'Rutina falsificada')$$,
  '42501',
  null,
  'user A cannot create a routine for user B'
);

select throws_ok(
  $$insert into public.routine_exercises (routine_id, exercise_id, position)
    values (
      '2e477709-2694-4597-8cb9-5b8086a05101',
      '2e477709-2694-4597-8cb9-5b8086a05201',
      1
    )$$,
  '42501',
  null,
  'user A cannot attach user B private exercise to their routine'
);

select set_config(
  'request.jwt.claim.sub',
  '2e477709-2694-4597-8cb9-5b8086a05002',
  true
);

select is(
  (select count(*)::integer from public.routines),
  1,
  'user B can read their own routine'
);

select is(
  (select count(*)::integer from public.routines where id = '2e477709-2694-4597-8cb9-5b8086a05101'),
  0,
  'user B cannot read user A routine'
);

select is(
  (select name from public.routines where id = '2e477709-2694-4597-8cb9-5b8086a05102'),
  'Rutina privada B',
  'user A cannot change user B routine'
);

reset role;

select * from finish();

rollback;
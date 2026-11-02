begin;

select plan(5);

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

select * from finish();

rollback;
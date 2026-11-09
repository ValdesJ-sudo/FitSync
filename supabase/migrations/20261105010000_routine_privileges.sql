revoke all on public.routines, public.routine_exercises from anon;
grant select, insert, update, delete
  on public.routines, public.routine_exercises to authenticated;

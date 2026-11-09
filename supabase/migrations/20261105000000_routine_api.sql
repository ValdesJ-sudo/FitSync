-- Keep routine exercise references within the caller's visible exercise catalog.
alter table public.routine_exercises
  add constraint routine_exercises_notes_length
  check (notes is null or char_length(notes) <= 500);

drop policy routine_exercises_own on public.routine_exercises;
create policy routine_exercises_own on public.routine_exercises
  for all to authenticated
  using (
    exists (
      select 1
      from public.routines r
      where r.id = routine_exercises.routine_id
        and r.user_id = (select auth.uid())
    )
  )
  with check (
    exists (
      select 1
      from public.routines r
      where r.id = routine_exercises.routine_id
        and r.user_id = (select auth.uid())
    )
    and exists (
      select 1
      from public.exercises e
      where e.id = routine_exercises.exercise_id
    )
  );

create or replace function public.save_routine(
  p_routine_id uuid,
  p_name text,
  p_description text,
  p_is_archived boolean,
  p_exercises jsonb
)
returns uuid
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_user_id uuid := auth.uid();
  v_routine_id uuid;
  v_exercise jsonb;
  v_exercise_id uuid;
  v_position integer := 0;
begin
  if v_user_id is null then
    raise exception using errcode = '42501', message = 'Authentication required';
  end if;

  if p_name is null or char_length(btrim(p_name)) not between 1 and 120 then
    raise exception using errcode = '22023', message = 'Invalid routine name';
  end if;

  if p_exercises is null
     or jsonb_typeof(p_exercises) <> 'array'
     or jsonb_array_length(p_exercises) > 100 then
    raise exception using errcode = '22023', message = 'Invalid routine exercises';
  end if;

  if p_routine_id is null then
    insert into public.routines (user_id, name, description, is_archived)
    values (v_user_id, btrim(p_name), nullif(btrim(p_description), ''), coalesce(p_is_archived, false))
    returning id into v_routine_id;
  else
    update public.routines
    set name = btrim(p_name),
        description = nullif(btrim(p_description), ''),
        is_archived = coalesce(p_is_archived, false)
    where id = p_routine_id
      and user_id = v_user_id
    returning id into v_routine_id;

    if v_routine_id is null then
      raise exception using errcode = 'P0002', message = 'Routine not found';
    end if;

    delete from public.routine_exercises
    where routine_id = v_routine_id;
  end if;

  for v_exercise in
    select value from jsonb_array_elements(p_exercises)
  loop
    v_exercise_id := (v_exercise ->> 'exercise_id')::uuid;

    if not exists (
      select 1 from public.exercises e where e.id = v_exercise_id
    ) then
      raise exception using errcode = '42501', message = 'Exercise unavailable';
    end if;

    insert into public.routine_exercises (
      routine_id,
      exercise_id,
      position,
      target_sets,
      target_reps,
      target_weight_kg,
      rest_seconds,
      notes
    )
    values (
      v_routine_id,
      v_exercise_id,
      v_position,
      nullif(v_exercise ->> 'target_sets', '')::smallint,
      nullif(v_exercise ->> 'target_reps', '')::smallint,
      nullif(v_exercise ->> 'target_weight_kg', '')::numeric(6, 2),
      nullif(v_exercise ->> 'rest_seconds', '')::smallint,
      nullif(btrim(v_exercise ->> 'notes'), '')
    );

    v_position := v_position + 1;
  end loop;

  return v_routine_id;
end;
$$;

revoke execute on function public.save_routine(uuid, text, text, boolean, jsonb) from public, anon;
grant execute on function public.save_routine(uuid, text, text, boolean, jsonb) to authenticated;

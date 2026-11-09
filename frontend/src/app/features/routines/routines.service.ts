import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ApiClientAdapter } from '../../core/api/api-client.adapter';

export interface ExerciseCatalogItem {
  id: string;
  name: string;
  muscle_group: string;
  equipment: string;
}

export interface RoutineExerciseInput {
  exercise_id: string;
  target_sets: number | null;
  target_reps: number | null;
  target_weight_kg: number | null;
  rest_seconds: number | null;
  notes: string | null;
}

export interface RoutineExercise extends RoutineExerciseInput {
  id: string;
  exercise_name: string;
  position: number;
}

export interface Routine {
  id: string;
  name: string;
  description: string | null;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  exercises: RoutineExercise[];
}

export interface RoutineInput {
  name: string;
  description: string | null;
  is_archived: boolean;
  exercises: RoutineExerciseInput[];
}

@Injectable({ providedIn: 'root' })
export class RoutinesService {
  private readonly api = inject(ApiClientAdapter);

  list(): Promise<Routine[]> {
    return firstValueFrom(this.api.get<Routine[]>('/account/routines'));
  }

  get(routineId: string): Promise<Routine> {
    return firstValueFrom(
      this.api.get<Routine>(`/account/routines/${encodeURIComponent(routineId)}`),
    );
  }

  listExercises(): Promise<ExerciseCatalogItem[]> {
    return firstValueFrom(this.api.get<ExerciseCatalogItem[]>('/account/exercises'));
  }

  create(routine: RoutineInput): Promise<Routine> {
    return firstValueFrom(this.api.post<Routine>('/account/routines', routine));
  }

  update(routineId: string, routine: RoutineInput): Promise<Routine> {
    return firstValueFrom(
      this.api.put<Routine>(
        `/account/routines/${encodeURIComponent(routineId)}`,
        routine,
      ),
    );
  }

  delete(routineId: string): Promise<void> {
    return firstValueFrom(
      this.api.delete<void>(`/account/routines/${encodeURIComponent(routineId)}`),
    );
  }
}
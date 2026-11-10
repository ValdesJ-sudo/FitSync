export interface WorkoutSet {
  id: string;
  reps: number | null;
  weightKg: number | null;
}

export interface WorkoutExercise {
  id: string;
  exerciseId?: string;
  name: string;
  sets: WorkoutSet[];
}

export type WorkoutSyncStatus = 'local' | 'pending' | 'synced' | 'conflict';

export interface WorkoutConflict {
  local: WorkoutSession;
  account: WorkoutSession;
}

export interface WorkoutSession {
  id: string;
  name: string;
  startedAt: string;
  endedAt: string | null;
  routineId?: string | null;
  notes: string;
  exercises: WorkoutExercise[];
  syncStatus?: WorkoutSyncStatus;
}

export interface StoredWorkoutData {
  version: 1;
  activeWorkout: WorkoutSession | null;
  sessions: WorkoutSession[];
}

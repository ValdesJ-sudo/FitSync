import { isPlatformBrowser } from '@angular/common';
import { inject, Injectable, PLATFORM_ID, signal } from '@angular/core';
import {
  StoredWorkoutData,
  WorkoutExercise,
  WorkoutSession,
  WorkoutSet,
} from './workout.models';

const STORAGE_KEY = 'fitsync.workouts.v1';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isWorkoutSet(value: unknown): value is WorkoutSet {
  if (!isRecord(value)) {
    return false;
  }

  return (
    typeof value['id'] === 'string' &&
    (value['reps'] === null || typeof value['reps'] === 'number') &&
    (value['weightKg'] === null || typeof value['weightKg'] === 'number')
  );
}

function isWorkoutExercise(value: unknown): value is WorkoutExercise {
  if (!isRecord(value)) {
    return false;
  }

  return (
    typeof value['id'] === 'string' &&
    typeof value['name'] === 'string' &&
    Array.isArray(value['sets']) &&
    value['sets'].every(isWorkoutSet)
  );
}

function isWorkoutSession(value: unknown): value is WorkoutSession {
  if (!isRecord(value)) {
    return false;
  }

  return (
    typeof value['id'] === 'string' &&
    typeof value['name'] === 'string' &&
    typeof value['startedAt'] === 'string' &&
    (value['endedAt'] === null || typeof value['endedAt'] === 'string') &&
    typeof value['notes'] === 'string' &&
    Array.isArray(value['exercises']) &&
    value['exercises'].every(isWorkoutExercise)
  );
}

function isStoredWorkoutData(value: unknown): value is StoredWorkoutData {
  if (!isRecord(value)) {
    return false;
  }

  return (
    value['version'] === 1 &&
    (value['activeWorkout'] === null || isWorkoutSession(value['activeWorkout'])) &&
    Array.isArray(value['sessions']) &&
    value['sessions'].every(isWorkoutSession)
  );
}

function createId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function normalizeWorkoutApiSession(value: unknown): WorkoutSession | null {
  if (!isRecord(value)) {
    return null;
  }

  const id = typeof value['id'] === 'string' ? value['id'] : null;
  const name = typeof value['name'] === 'string' ? value['name'] : null;
  const startedAt = typeof value['started_at'] === 'string' ? value['started_at'] : null;
  const endedAt = value['ended_at'] === null || typeof value['ended_at'] === 'string' ? value['ended_at'] : null;
  const notes = typeof value['notes'] === 'string' ? value['notes'] : '';
  const exercises = Array.isArray(value['exercises']) ? value['exercises'] : [];

  if (!id || !name || !startedAt) {
    return null;
  }

  return {
    id,
    name,
    startedAt,
    endedAt: endedAt ?? null,
    notes,
    syncStatus: 'synced',
    exercises: exercises.flatMap((exercise) => {
      if (!isRecord(exercise) || typeof exercise['name'] !== 'string') {
        return [];
      }
      const sets = Array.isArray(exercise['sets']) ? exercise['sets'] : [];
      return [
        {
          id: typeof exercise['id'] === 'string' ? exercise['id'] : createId(),
          name: exercise['name'],
          sets: sets.flatMap((set) => {
            if (!isRecord(set)) {
              return [];
            }
            const reps = typeof set['reps'] === 'number' ? set['reps'] : null;
            const weightKg = typeof set['weight_kg'] === 'number' ? set['weight_kg'] : null;
            return [{
              id: typeof set['id'] === 'string' ? set['id'] : createId(),
              reps,
              weightKg,
            }];
          }),
        },
      ];
    }),
  };
}

function withSyncStatus(session: WorkoutSession | null, syncStatus: WorkoutSession['syncStatus']): WorkoutSession | null {
  if (!session) {
    return session;
  }
  return { ...session, syncStatus };
}

@Injectable({ providedIn: 'root' })
export class WorkoutStorageService {
  private readonly platformId = inject(PLATFORM_ID);
  private readonly activeWorkoutState = signal<WorkoutSession | null>(null);
  private readonly sessionsState = signal<WorkoutSession[]>([]);
  private storage: Storage | null = null;

  readonly activeWorkout = this.activeWorkoutState.asReadonly();
  readonly sessions = this.sessionsState.asReadonly();
  readonly storageError = signal<string | null>(null);
  readonly validationError = signal<string | null>(null);

  constructor() {
    if (!isPlatformBrowser(this.platformId)) {
      return;
    }

    try {
      this.storage = globalThis.localStorage;
      this.load();
      void this.loadRemoteWorkouts();
    } catch {
      this.storageError.set(
        'No se pudo acceder al almacenamiento local del navegador. Revisa la configuración de privacidad.',
      );
    }
  }

  startWorkout(name: string): void {
    const now = new Date();
    const formattedDate = new Intl.DateTimeFormat('es', {
      day: 'numeric',
      month: 'long',
    }).format(now);
    const workout: WorkoutSession = {
      id: createId(),
      name: name.trim() || `Entrenamiento del ${formattedDate}`,
      startedAt: now.toISOString(),
      endedAt: null,
      notes: '',
      exercises: [],
      syncStatus: 'pending',
    };

    this.commit(workout, this.sessionsState());
    void this.syncActiveWorkoutToAccount();
  }

  renameActiveWorkout(name: string): void {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    this.commit({ ...active, name }, this.sessionsState());
    void this.syncActiveWorkoutToAccount();
  }

  updateNotes(notes: string): void {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    this.commit({ ...active, notes }, this.sessionsState());
    void this.syncActiveWorkoutToAccount();
  }

  addExercise(name: string): void {
    const active = this.activeWorkoutState();
    const exerciseName = name.trim();
    if (!active || !exerciseName) {
      return;
    }

    const exercise: WorkoutExercise = {
      id: createId(),
      name: exerciseName,
      sets: [{ id: createId(), reps: null, weightKg: null }],
    };
    this.commit(
      { ...active, exercises: [...active.exercises, exercise] },
      this.sessionsState(),
    );
    void this.syncActiveWorkoutToAccount();
  }

  removeExercise(exerciseId: string): void {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    this.commit(
      {
        ...active,
        exercises: active.exercises.filter((exercise) => exercise.id !== exerciseId),
      },
      this.sessionsState(),
    );
    void this.syncActiveWorkoutToAccount();
  }

  addSet(exerciseId: string): void {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }

    const exercises = active.exercises.map((exercise) => {
      if (exercise.id !== exerciseId) {
        return exercise;
      }

      const previousSet = exercise.sets.at(-1);
      return {
        ...exercise,
        sets: [
          ...exercise.sets,
          {
            id: createId(),
            reps: previousSet?.reps ?? null,
            weightKg: previousSet?.weightKg ?? null,
          },
        ],
      };
    });
    this.commit({ ...active, exercises }, this.sessionsState());
    void this.syncActiveWorkoutToAccount();
  }

  updateSet(
    exerciseId: string,
    setId: string,
    field: 'reps' | 'weightKg',
    value: number | null,
  ): void {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    if (
      value !== null &&
      (!Number.isFinite(value) || value < (field === 'reps' ? 1 : 0))
    ) {
      this.validationError.set(
        field === 'reps'
          ? 'Las repeticiones deben ser un número mayor que cero.'
          : 'El peso debe ser un número igual o mayor que cero.',
      );
      return;
    }

    const exercises = active.exercises.map((exercise) => ({
      ...exercise,
      sets: exercise.sets.map((set) =>
        exercise.id === exerciseId && set.id === setId
          ? { ...set, [field]: value }
          : set,
      ),
    }));
    this.commit({ ...active, exercises }, this.sessionsState());
    void this.syncActiveWorkoutToAccount();
  }

  finishWorkout(): void {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    if (active.exercises.length === 0) {
      this.validationError.set('Añade al menos un ejercicio antes de finalizar.');
      return;
    }
    if (active.exercises.some((exercise) => exercise.sets.some((set) => set.reps === null))) {
      this.validationError.set('Completa las repeticiones de cada serie antes de finalizar.');
      return;
    }

    const finishedWorkout = { ...active, endedAt: new Date().toISOString(), syncStatus: 'pending' as const };
    this.commit(null, [finishedWorkout, ...this.sessionsState()]);
    void this.saveWorkoutToAccount(finishedWorkout);
  }

  discardActiveWorkout(): void {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    this.commit(null, this.sessionsState());
    void this.deleteWorkoutFromAccount(active.id);
  }

  clearLocalData(): void {
    try {
      this.storage?.removeItem(STORAGE_KEY);
      this.activeWorkoutState.set(null);
      this.sessionsState.set([]);
      this.storageError.set(null);
      this.validationError.set(null);
    } catch {
      this.storageError.set(
        'No se pudieron borrar los datos locales. Revisa la configuración del navegador.',
      );
    }
  }

  private load(): void {
    if (!this.storage) {
      this.storageError.set('El almacenamiento local no está disponible en este navegador.');
      return;
    }

    const savedData = this.storage.getItem(STORAGE_KEY);
    if (!savedData) {
      return;
    }

    let parsedData: unknown;
    try {
      parsedData = JSON.parse(savedData);
    } catch {
      this.storageError.set(
        'Los datos guardados no se pudieron leer. Puedes borrarlos para empezar de nuevo.',
      );
      return;
    }

    if (!isStoredWorkoutData(parsedData)) {
      this.storageError.set(
        'Los datos guardados tienen un formato no compatible. Puedes borrarlos para empezar de nuevo.',
      );
      return;
    }

    this.activeWorkoutState.set(parsedData.activeWorkout);
    this.sessionsState.set(parsedData.sessions);
  }

  private async loadRemoteWorkouts(): Promise<void> {
    if (typeof fetch !== 'function') {
      return;
    }

    try {
      const response = await fetch('/api/v1/account/workouts', {
        method: 'GET',
        credentials: 'same-origin',
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) {
        return;
      }
      const payload: unknown = await response.json();
      if (!Array.isArray(payload)) {
        return;
      }
      const remoteSessions = payload
        .map((entry) => normalizeWorkoutApiSession(entry))
        .filter((entry): entry is WorkoutSession => entry !== null)
        .map((entry) => ({ ...entry, syncStatus: 'synced' as const }));
      if (remoteSessions.length === 0) {
        return;
      }
      const remoteActive = remoteSessions.find((session) => session.endedAt === null);
      if (remoteActive && !this.activeWorkoutState()) {
        this.activeWorkoutState.set(remoteActive);
      }
      const localSessions = this.sessionsState().map((session) =>
        remoteSessions.some((remote) => remote.id === session.id)
          ? { ...session, syncStatus: 'conflict' as const }
          : { ...session, syncStatus: 'local' as const },
      );
      const mergedSessions = [
        ...remoteSessions,
        ...localSessions.filter(
          (session) => !remoteSessions.some((remote) => remote.id === session.id),
        ),
      ];
      this.sessionsState.set(mergedSessions);
    } catch {
      // El usuario puede seguir usando la demo local si la sesión no está disponible.
    }
  }

  private async saveWorkoutToAccount(workout: WorkoutSession): Promise<void> {
    if (typeof fetch !== 'function') {
      return;
    }

    const payload = {
      id: workout.id,
      name: workout.name,
      started_at: workout.startedAt,
      ended_at: workout.endedAt,
      notes: workout.notes,
      exercises: workout.exercises.map((exercise) => ({
        id: exercise.id,
        name: exercise.name,
        sets: exercise.sets.map((set) => ({
          id: set.id,
          reps: set.reps,
          weight_kg: set.weightKg,
        })),
      })),
    };

    try {
      const response = await fetch('/api/v1/account/workouts/sync', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        return;
      }
      const responseData: unknown = await response.json();
      const normalized = normalizeWorkoutApiSession(responseData);
      if (!normalized) {
        return;
      }
      const syncedSession = { ...normalized, syncStatus: 'synced' as const };
      const nextSessions = this.sessionsState().map((session) =>
        session.id === workout.id ? syncedSession : session,
      );
      this.sessionsState.set(
        nextSessions.some((session) => session.id === syncedSession.id)
          ? nextSessions
          : [syncedSession, ...nextSessions],
      );
    } catch {
      // Si la cuenta no está disponible, la demo local sigue funcionando y el usuario no pierde datos.
    }
  }

  private async syncActiveWorkoutToAccount(): Promise<void> {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    await this.saveWorkoutToAccount(active);
  }

  private async deleteWorkoutFromAccount(workoutId: string): Promise<void> {
    if (typeof fetch !== 'function') {
      return;
    }

    try {
      await fetch(`/api/v1/account/workouts/${encodeURIComponent(workoutId)}`, {
        method: 'DELETE',
        credentials: 'same-origin',
      });
    } catch {
      // La sesión local ya se eliminó, y el usuario no debe perder flujo si la cuenta no responde.
    }
  }

  private commit(
    activeWorkout: WorkoutSession | null,
    sessions: WorkoutSession[],
  ): void {
    if (!this.storage) {
      this.storageError.set('No se pudieron guardar los cambios en este navegador.');
      return;
    }

    const normalizedActiveWorkout = activeWorkout ? withSyncStatus(activeWorkout, activeWorkout.syncStatus ?? 'pending') : null;
    const normalizedSessions = sessions.map((session) => ({
      ...session,
      syncStatus: session.syncStatus ?? 'local',
    }));

    const data: StoredWorkoutData = {
      version: 1,
      activeWorkout: normalizedActiveWorkout,
      sessions: normalizedSessions,
    };

    try {
      this.storage.setItem(STORAGE_KEY, JSON.stringify(data));
      this.activeWorkoutState.set(normalizedActiveWorkout);
      this.sessionsState.set(normalizedSessions);
      this.storageError.set(null);
      this.validationError.set(null);
    } catch {
      this.storageError.set(
        'No se pudieron guardar los cambios. Comprueba el espacio disponible en el navegador.',
      );
    }
  }
}

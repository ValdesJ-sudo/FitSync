import { isPlatformBrowser } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { DestroyRef, inject, Injectable, PLATFORM_ID, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ApiClientAdapter } from '../api/api-client.adapter';
import {
  StoredWorkoutData,
  WorkoutConflict,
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
    (value['exerciseId'] === undefined || typeof value['exerciseId'] === 'string') &&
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
    (value['routineId'] === undefined || value['routineId'] === null || typeof value['routineId'] === 'string') &&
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
  if (globalThis.crypto?.randomUUID) {
    return globalThis.crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (character) => {
    const random = Math.floor(Math.random() * 16);
    return (character === 'x' ? random : (random & 0x3) | 0x8).toString(16);
  });
}

function normalizeWorkoutApiSession(value: unknown): WorkoutSession | null {
  if (!isRecord(value)) {
    return null;
  }

  const id = typeof value['id'] === 'string' ? value['id'] : null;
  const name = typeof value['name'] === 'string' ? value['name'] : null;
  const startedAt = typeof value['started_at'] === 'string' ? value['started_at'] : null;
  const endedAt = value['ended_at'] === null || typeof value['ended_at'] === 'string' ? value['ended_at'] : null;
  const routineId = value['routine_id'] === null || typeof value['routine_id'] === 'string'
    ? value['routine_id']
    : null;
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
    routineId,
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
          exerciseId: typeof exercise['exercise_id'] === 'string'
            ? exercise['exercise_id']
            : typeof exercise['id'] === 'string' ? exercise['id'] : undefined,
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

function sameWorkoutContent(left: WorkoutSession, right: WorkoutSession): boolean {
  const sameDate = (first: string | null, second: string | null): boolean =>
    first === null || second === null
      ? first === second
      : Date.parse(first) === Date.parse(second);

  return (
    left.name === right.name &&
    left.notes === right.notes &&
    (left.routineId ?? null) === (right.routineId ?? null) &&
    sameDate(left.startedAt, right.startedAt) &&
    sameDate(left.endedAt, right.endedAt) &&
    left.exercises.length === right.exercises.length &&
    left.exercises.every((exercise, index) => {
      const other = right.exercises[index];
      return (
        exercise.name === other?.name &&
        (
          exercise.exerciseId === undefined ||
          other?.exerciseId === undefined ||
          exercise.exerciseId === other.exerciseId
        ) &&
        exercise.sets.length === other.sets.length &&
        exercise.sets.every((set, setIndex) => {
          const otherSet = other.sets[setIndex];
          return set.reps === otherSet?.reps && set.weightKg === otherSet.weightKg;
        })
      );
    })
  );
}

@Injectable({ providedIn: 'root' })
export class WorkoutStorageService {
  private readonly platformId = inject(PLATFORM_ID);
  private readonly destroyRef = inject(DestroyRef);
  private readonly api = inject(ApiClientAdapter);
  private readonly activeWorkoutState = signal<WorkoutSession | null>(null);
  private readonly sessionsState = signal<WorkoutSession[]>([]);
  private readonly accountSessionsState = signal<WorkoutSession[]>([]);
  private readonly conflictsState = signal<WorkoutConflict[]>([]);
  private storage: Storage | null = null;
  private syncTimer: ReturnType<typeof setTimeout> | null = null;
  private syncQueue: Promise<void> = Promise.resolve();

  readonly activeWorkout = this.activeWorkoutState.asReadonly();
  readonly sessions = this.sessionsState.asReadonly();
  readonly accountSessions = this.accountSessionsState.asReadonly();
  readonly conflicts = this.conflictsState.asReadonly();
  readonly storageError = signal<string | null>(null);
  readonly validationError = signal<string | null>(null);
  readonly syncMessage = signal<string | null>(null);
  readonly historyLoading = signal(true);

  constructor() {
    this.destroyRef.onDestroy(() => {
      if (this.syncTimer !== null) {
        clearTimeout(this.syncTimer);
      }
    });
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

  startWorkout(
    name: string,
    exercises: WorkoutExercise[] = [],
    routineId: string | null = null,
  ): boolean {
    if (this.activeWorkoutState()) {
      return false;
    }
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
      routineId,
      notes: '',
      exercises,
      syncStatus: 'pending',
    };

    this.commit(workout, this.sessionsState());
    if (this.activeWorkoutState()?.id !== workout.id) {
      return false;
    }
    void this.syncActiveWorkoutToAccount();
    return true;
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

  async syncSessionToAccount(session: WorkoutSession): Promise<void> {
    if (session.syncStatus === 'conflict') {
      this.syncMessage.set('Resuelve primero el conflicto antes de sincronizar esta sesión.');
      return;
    }
    await this.saveWorkoutToAccount(session);
  }

  async resolveConflict(sessionId: string, keep: 'account' | 'local'): Promise<void> {
    const conflict = this.conflictsState().find((item) => item.local.id === sessionId);
    if (!conflict) {
      return;
    }

    if (keep === 'local') {
      await this.saveWorkoutToAccount(conflict.local);
      if (this.conflictsState().some((item) => item.local.id === sessionId)) {
        return;
      }
      this.syncMessage.set('Se conservó la versión de este dispositivo y se sincronizó con la cuenta.');
      return;
    }

    const accountSession = { ...conflict.account, syncStatus: 'synced' as const };
    if (this.activeWorkoutState()?.id === sessionId) {
      this.activeWorkoutState.set(accountSession.endedAt === null ? accountSession : null);
    }
    this.sessionsState.update((sessions) => {
      const completed = sessions.filter((session) => session.id !== sessionId);
      return accountSession.endedAt === null ? completed : [accountSession, ...completed];
    });
    this.removeConflict(sessionId);
    this.persistCurrentState();
    this.syncMessage.set('Se conservó la versión guardada en la cuenta.');
  }

  dismissSyncMessage(): void {
    this.syncMessage.set(null);
  }

  clearLocalData(): void {
    try {
      this.storage?.removeItem(STORAGE_KEY);
      this.activeWorkoutState.set(null);
      this.sessionsState.set([]);
      this.conflictsState.set([]);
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
    try {
      const payload = await firstValueFrom(this.api.get<unknown>('/account/workouts'));
      if (!Array.isArray(payload)) {
        this.syncMessage.set('El historial de la cuenta devolvió un formato inesperado.');
        return;
      }
      const remoteSessions = payload
        .map((entry) => normalizeWorkoutApiSession(entry))
        .filter((entry): entry is WorkoutSession => entry !== null)
        .map((entry) => ({ ...entry, syncStatus: 'synced' as const }));
      this.accountSessionsState.set(remoteSessions);
      const remoteActive = remoteSessions.find((session) => session.endedAt === null);
      const currentLocalActive = this.activeWorkoutState();
      const conflicts: WorkoutConflict[] = [];

      if (remoteActive && currentLocalActive?.id === remoteActive.id) {
        if (sameWorkoutContent(currentLocalActive, remoteActive)) {
          this.activeWorkoutState.set(remoteActive);
        } else {
          conflicts.push({ local: currentLocalActive, account: remoteActive });
          this.activeWorkoutState.set({ ...currentLocalActive, syncStatus: 'conflict' });
        }
      } else if (remoteActive && !currentLocalActive) {
        this.activeWorkoutState.set(remoteActive);
      } else if (currentLocalActive) {
        this.activeWorkoutState.set({ ...currentLocalActive, syncStatus: 'local' });
      }

      const remoteCompleted: WorkoutSession[] = remoteSessions.filter(
        (session) => session.endedAt !== null,
      );
      const localCompleted = this.sessionsState();
      const mergedSessions = [...remoteCompleted];
      for (const localSession of localCompleted) {
        const accountSession = remoteCompleted.find((session) => session.id === localSession.id);
        if (!accountSession) {
          mergedSessions.push({ ...localSession, syncStatus: 'local' });
        } else if (sameWorkoutContent(localSession, accountSession)) {
          continue;
        } else {
          conflicts.push({ local: localSession, account: accountSession });
          mergedSessions.splice(
            mergedSessions.findIndex((session) => session.id === accountSession.id),
            1,
            { ...localSession, syncStatus: 'conflict' },
          );
        }
      }
      this.sessionsState.set(mergedSessions);
      this.conflictsState.set(conflicts);
      this.persistCurrentState();
      if (conflicts.length > 0) {
        this.syncMessage.set(`${conflicts.length} sesión(es) tienen cambios distintos en la cuenta y en este dispositivo.`);
      }
    } catch (error) {
      this.syncMessage.set(
        error instanceof HttpErrorResponse && error.status === 401
          ? 'Inicia sesión para cargar el historial de tu cuenta. Tus sesiones locales siguen disponibles.'
          : 'No se pudo conectar con la cuenta. Se mantienen los datos guardados en este dispositivo.',
      );
    } finally {
      this.historyLoading.set(false);
    }
  }

  private async saveWorkoutToAccount(workout: WorkoutSession): Promise<void> {
    this.setWorkoutStatus(workout.id, 'pending');
    this.syncMessage.set('Sincronizando entrenamiento con tu cuenta…');
    const queuedSave = this.syncQueue.then(() => this.persistWorkoutToAccount(workout));
    this.syncQueue = queuedSave.then(
      () => undefined,
      () => undefined,
    );
    await queuedSave;
  }

  private async persistWorkoutToAccount(workout: WorkoutSession): Promise<void> {
    const payload = {
      id: workout.id,
      name: workout.name,
      started_at: workout.startedAt,
      ended_at: workout.endedAt,
      routine_id: workout.routineId ?? null,
      notes: workout.notes,
      exercises: workout.exercises.map((exercise) => ({
        id: exercise.id,
        exercise_id: exercise.exerciseId ?? null,
        name: exercise.name,
        sets: exercise.sets.map((set) => ({
          reps: set.reps,
          weight_kg: set.weightKg,
        })),
      })),
    };

    try {
      const responseData = await firstValueFrom(
        this.api.post<unknown>('/account/workouts/sync', payload),
      );
      const normalized = normalizeWorkoutApiSession(responseData);
      if (!normalized) {
        this.setWorkoutStatus(
          workout.id,
          this.hasConflict(workout.id) ? 'conflict' : 'local',
        );
        this.syncMessage.set('La respuesta de sincronización no se pudo validar. La sesión local se conservó.');
        return;
      }
      const syncedSession = { ...normalized, syncStatus: 'synced' as const };
      this.accountSessionsState.update((sessions) => [
        syncedSession,
        ...sessions.filter((session) => session.id !== syncedSession.id),
      ]);
      if (syncedSession.endedAt === null) {
        const currentActive = this.activeWorkoutState();
        if (currentActive?.id === syncedSession.id && sameWorkoutContent(currentActive, workout)) {
          this.activeWorkoutState.set(syncedSession);
        }
      } else {
        this.sessionsState.update((sessions) => [
          syncedSession,
          ...sessions.filter((session) => session.id !== syncedSession.id),
        ]);
      }
      this.removeConflict(syncedSession.id);
      this.persistCurrentState();
      this.syncMessage.set('Entrenamiento sincronizado con tu cuenta.');
    } catch (error) {
      this.setWorkoutStatus(
        workout.id,
        this.hasConflict(workout.id) ? 'conflict' : 'local',
      );
      this.syncMessage.set(
        error instanceof HttpErrorResponse && error.status === 401
          ? 'Inicia sesión para sincronizar. La sesión sigue guardada en este dispositivo.'
          : 'No se pudo conectar con la cuenta. La sesión local se conservó; puedes reintentar desde el historial.',
      );
    }
  }

  private async syncActiveWorkoutToAccount(): Promise<void> {
    const active = this.activeWorkoutState();
    if (!active) {
      return;
    }
    this.activeWorkoutState.set({ ...active, syncStatus: 'pending' });
    this.persistCurrentState();
    if (this.syncTimer !== null) {
      clearTimeout(this.syncTimer);
    }
    this.syncMessage.set('Cambios guardados en este dispositivo; sincronizando…');
    this.syncTimer = setTimeout(() => {
      const latestActive = this.activeWorkoutState();
      if (latestActive) {
        void this.saveWorkoutToAccount(latestActive);
      }
    }, 500);
  }

  private async deleteWorkoutFromAccount(workoutId: string): Promise<void> {
    try {
      await firstValueFrom(
        this.api.delete(`/account/workouts/${encodeURIComponent(workoutId)}`),
      );
    } catch {
      this.syncMessage.set('No se pudo eliminar la sesión de la cuenta. Revisa tu conexión.');
    }
  }

  private setWorkoutStatus(
    workoutId: string,
    status: NonNullable<WorkoutSession['syncStatus']>,
  ): void {
    const active = this.activeWorkoutState();
    if (active?.id === workoutId) {
      this.activeWorkoutState.set({ ...active, syncStatus: status });
    }
    this.sessionsState.update((sessions) =>
      sessions.map((session) =>
        session.id === workoutId ? { ...session, syncStatus: status } : session,
      ),
    );
    this.persistCurrentState();
  }

  private removeConflict(sessionId: string): void {
    this.conflictsState.update((conflicts) =>
      conflicts.filter((conflict) => conflict.local.id !== sessionId),
    );
  }

  private hasConflict(sessionId: string): boolean {
    return this.conflictsState().some((conflict) => conflict.local.id === sessionId);
  }

  private persistCurrentState(): void {
    const active = this.activeWorkoutState();
    this.commit(active, this.sessionsState());
  }

  private commit(
    activeWorkout: WorkoutSession | null,
    sessions: WorkoutSession[],
  ): void {
    if (!this.storage) {
      this.storageError.set('No se pudieron guardar los cambios en este navegador.');
      return;
    }

    const normalizedActiveWorkout = activeWorkout
      ? withSyncStatus(activeWorkout, activeWorkout.syncStatus ?? 'pending')
      : null;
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

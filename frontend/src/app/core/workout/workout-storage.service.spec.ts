import { TestBed } from '@angular/core/testing';
import { afterEach, vi } from 'vitest';
import { of } from 'rxjs';
import { ApiClientAdapter } from '../api/api-client.adapter';
import { WorkoutStorageService } from './workout-storage.service';

describe('WorkoutStorageService', () => {
  let service: WorkoutStorageService;

  function configureService(
    accountWorkouts: unknown[] = [],
    saveResponse: unknown = null,
  ): void {
    TestBed.configureTestingModule({
      providers: [
        WorkoutStorageService,
        {
          provide: ApiClientAdapter,
          useValue: {
            get: vi.fn(() => of(accountWorkouts)),
            post: vi.fn(() => of(saveResponse)),
            delete: vi.fn(() => of({ deleted: true })),
          },
        },
      ],
    });
    service = TestBed.inject(WorkoutStorageService);
  }

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.restoreAllMocks();
  });

  beforeEach(() => {
    localStorage.clear();
    configureService();
  });

  it('persists an active workout, its sets, and the completed session', () => {
    service.startWorkout('Día de piernas');
    const active = service.activeWorkout();
    expect(active?.name).toBe('Día de piernas');

    service.addExercise('Sentadilla con barra');
    const exercise = service.activeWorkout()?.exercises[0];
    expect(exercise?.sets).toHaveLength(1);

    service.updateSet(exercise!.id, exercise!.sets[0].id, 'reps', 10);
    service.updateSet(exercise!.id, exercise!.sets[0].id, 'weightKg', 40);
    service.addSet(exercise!.id);
    service.updateNotes('Buena sesión');
    service.finishWorkout();

    expect(service.activeWorkout()).toBeNull();
    expect(service.sessions()).toHaveLength(1);
    expect(service.sessions()[0].exercises[0].sets).toHaveLength(2);
    expect(service.sessions()[0].exercises[0].sets[0]).toMatchObject({
      reps: 10,
      weightKg: 40,
    });
    expect(service.sessions()[0].notes).toBe('Buena sesión');
    expect(service.storageError()).toBeNull();

    TestBed.resetTestingModule();
    configureService();
    const reloadedService = service;
    expect(reloadedService.sessions()).toEqual(service.sessions());
  });

  it('starts a workout from a routine with planned exercise targets', () => {
    const routine = {
      id: 'routine-id',
      name: 'Día de pecho',
      exerciseId: 'bench-id',
      exerciseName: 'Press de banca',
    };

    expect(
      service.startWorkout(
        routine.name,
        [
          {
            id: 'routine-exercise-id',
            exerciseId: routine.exerciseId,
            name: routine.exerciseName,
            sets: [
              { id: 'set-1', reps: 8, weightKg: 42.5 },
              { id: 'set-2', reps: 8, weightKg: 42.5 },
            ],
          },
        ],
        routine.id,
      ),
    ).toBe(true);

    expect(service.activeWorkout()).toMatchObject({
      name: routine.name,
      routineId: routine.id,
      exercises: [
        {
          exerciseId: routine.exerciseId,
          name: routine.exerciseName,
          sets: [
            { reps: 8, weightKg: 42.5 },
            { reps: 8, weightKg: 42.5 },
          ],
        },
      ],
    });
    expect(service.startWorkout('Otro entrenamiento')).toBe(false);
    expect(service.activeWorkout()?.routineId).toBe(routine.id);
  });

  it('reports malformed saved data and allows the user to clear it', () => {
    localStorage.setItem('fitsync.workouts.v1', '{invalid');
    TestBed.resetTestingModule();
    configureService();

    expect(service.storageError()).toContain('no se pudieron leer');

    service.clearLocalData();
    expect(service.storageError()).toBeNull();
    expect(localStorage.getItem('fitsync.workouts.v1')).toBeNull();
  });

  it('restores an in-progress session after the service is recreated', () => {
    service.startWorkout('Día de espalda');
    service.addExercise('Remo con barra');
    const activeExercise = service.activeWorkout()?.exercises[0];
    expect(activeExercise).toBeDefined();
    if (!activeExercise) {
      return;
    }

    service.updateSet(activeExercise.id, activeExercise.sets[0].id, 'reps', 8);
    TestBed.resetTestingModule();
    configureService();
    const restoredService = service;

    expect(restoredService.activeWorkout()?.name).toBe('Día de espalda');
    expect(restoredService.activeWorkout()?.exercises[0].sets[0].reps).toBe(8);
  });

  it('keeps both versions and exposes an explicit conflict when local and account sessions differ', async () => {
    const sessionId = 'c4b03e76-7939-4bf8-a338-6411b6a44c34';
    const localSession = {
      id: sessionId,
      name: 'Sesión local',
      startedAt: '2026-11-03T09:00:00.000Z',
      endedAt: '2026-11-03T10:00:00.000Z',
      notes: 'Nota local',
      exercises: [],
    };
    localStorage.setItem(
      'fitsync.workouts.v1',
      JSON.stringify({ version: 1, activeWorkout: null, sessions: [localSession] }),
    );
    TestBed.resetTestingModule();
    configureService([
          {
            id: sessionId,
            name: 'Sesión de cuenta',
            started_at: '2026-11-03T09:00:00.000Z',
            ended_at: '2026-11-03T10:00:00.000Z',
            notes: 'Nota de cuenta',
            exercises: [],
          },
        ]);
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(service.historyLoading()).toBe(false);
    expect(service.conflicts()).toHaveLength(1);
    expect(service.sessions()[0]).toMatchObject({
      id: sessionId,
      name: 'Sesión local',
      syncStatus: 'conflict',
    });

    await service.resolveConflict(sessionId, 'account');

    expect(service.conflicts()).toHaveLength(0);
    expect(service.sessions()[0]).toMatchObject({
      id: sessionId,
      name: 'Sesión de cuenta',
      syncStatus: 'synced',
    });
  });

  it('reports a successful manual sync and updates the account history', async () => {
    const sessionId = 'c4b03e76-7939-4bf8-a338-6411b6a44c34';
    const localSession = {
      id: sessionId,
      name: 'Sesión local',
      startedAt: '2026-11-03T09:00:00.000Z',
      endedAt: '2026-11-03T10:00:00.000Z',
      notes: '',
      exercises: [],
    };
    localStorage.setItem(
      'fitsync.workouts.v1',
      JSON.stringify({ version: 1, activeWorkout: null, sessions: [localSession] }),
    );
    TestBed.resetTestingModule();
    configureService([], {
      id: sessionId,
      name: 'Sesión local',
      started_at: localSession.startedAt,
      ended_at: localSession.endedAt,
      notes: '',
      exercises: [],
    });

    await service.syncSessionToAccount(service.sessions()[0]);

    expect(service.sessions()[0].syncStatus).toBe('synced');
    expect(service.accountSessions()[0].id).toBe(sessionId);
    expect(service.syncMessage()).toContain('sincronizado con tu cuenta');
  });
});

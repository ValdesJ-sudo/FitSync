import { TestBed } from '@angular/core/testing';
import { afterEach, vi } from 'vitest';
import { of } from 'rxjs';
import { ApiClientAdapter } from '../../core/api/api-client.adapter';
import { RoutineInput, RoutinesService } from './routines.service';

describe('RoutinesService', () => {
  let service: RoutinesService;
  const api = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  };

  beforeEach(() => {
    api.get.mockReturnValue(of([]));
    api.post.mockReturnValue(of({}));
    api.put.mockReturnValue(of({}));
    api.delete.mockReturnValue(of(undefined));
    TestBed.configureTestingModule({
      providers: [
        RoutinesService,
        { provide: ApiClientAdapter, useValue: api },
      ],
    });
    service = TestBed.inject(RoutinesService);
  });

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.clearAllMocks();
  });

  it('uses the account API and sends canonical weights for create and update', async () => {
    const body: RoutineInput = {
      name: 'Día de pecho',
      description: null,
      is_archived: false,
      exercises: [
        {
          exercise_id: 'exercise-id',
          target_sets: 4,
          target_reps: 8,
          target_weight_kg: 42.5,
          rest_seconds: 90,
          notes: null,
        },
      ],
    };

    await service.create(body);
    await service.update('routine/id', body);

    expect(api.post).toHaveBeenCalledWith('/account/routines', body);
    expect(api.put).toHaveBeenCalledWith('/account/routines/routine%2Fid', body);
  });

  it('loads routines and the account-visible exercise catalog', async () => {
    await service.list();
    await service.listExercises();
    await service.get('routine-id');

    expect(api.get).toHaveBeenNthCalledWith(1, '/account/routines');
    expect(api.get).toHaveBeenNthCalledWith(2, '/account/exercises');
    expect(api.get).toHaveBeenNthCalledWith(3, '/account/routines/routine-id');
  });

  it('deletes only through the authenticated account API', async () => {
    await service.delete('routine-id');

    expect(api.delete).toHaveBeenCalledWith('/account/routines/routine-id');
  });
});

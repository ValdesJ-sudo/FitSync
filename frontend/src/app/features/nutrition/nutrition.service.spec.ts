import { TestBed } from '@angular/core/testing';
import { afterEach, vi } from 'vitest';
import { of } from 'rxjs';
import { ApiClientAdapter } from '../../core/api/api-client.adapter';
import { NutritionService } from './nutrition.service';

describe('NutritionService', () => {
  const api = {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
  };

  beforeEach(() => {
    api.get.mockReturnValue(of([]));
    api.post.mockReturnValue(of({}));
    api.delete.mockReturnValue(of(undefined));
    TestBed.configureTestingModule({
      providers: [
        NutritionService,
        { provide: ApiClientAdapter, useValue: api },
      ],
    });
  });

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.clearAllMocks();
  });

  it('uses the account API for personal foods and meals', async () => {
    const service = TestBed.inject(NutritionService);
    const food = {
      name: 'Avena',
      calories_per_100g: 380,
      protein_g_per_100g: 13,
      carbohydrates_g_per_100g: 68,
      fat_g_per_100g: 7,
    };
    const meal = {
      name: 'Desayuno',
      consumed_at: '2026-11-10T12:00:00.000Z',
      items: [{ food_id: 'food-id', quantity_g: 50 }],
    };

    await service.listFoods();
    await service.createFood(food);
    await service.listMeals('2026-11-10');
    await service.createMeal(meal);
    await service.deleteMeal('meal/id');

    expect(api.get).toHaveBeenNthCalledWith(1, '/account/foods');
    expect(api.post).toHaveBeenNthCalledWith(1, '/account/foods', food);
    expect(api.get).toHaveBeenNthCalledWith(
      2,
      expect.stringMatching(/^\/account\/meals\?from_at=.*&to_at=/),
    );
    expect(api.post).toHaveBeenNthCalledWith(2, '/account/meals', meal);
    expect(api.delete).toHaveBeenCalledWith('/account/meals/meal%2Fid');
  });
});

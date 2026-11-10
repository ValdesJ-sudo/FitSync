import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ApiClientAdapter } from '../../core/api/api-client.adapter';

export interface Food {
  id: string;
  name: string;
  calories_per_100g: number;
  protein_g_per_100g: number;
  carbohydrates_g_per_100g: number;
  fat_g_per_100g: number;
}

export interface FoodInput {
  name: string;
  calories_per_100g: number;
  protein_g_per_100g: number;
  carbohydrates_g_per_100g: number;
  fat_g_per_100g: number;
}

export interface MealItemInput {
  food_id: string;
  quantity_g: number;
}

export interface MealItem extends MealItemInput {
  id: string;
  food: Food;
}

export interface Meal {
  id: string;
  name: string;
  consumed_at: string;
  items: MealItem[];
  calories: number;
  protein_g: number;
  carbohydrates_g: number;
  fat_g: number;
}

export interface MealInput {
  name: string;
  consumed_at: string;
  items: MealItemInput[];
}

function localDayRange(date: string): { from: string; to: string } {
  const from = new Date(`${date}T00:00:00`);
  const to = new Date(from);
  to.setDate(to.getDate() + 1);
  return { from: from.toISOString(), to: to.toISOString() };
}

@Injectable({ providedIn: 'root' })
export class NutritionService {
  private readonly api = inject(ApiClientAdapter);

  listFoods(): Promise<Food[]> {
    return firstValueFrom(this.api.get<Food[]>('/account/foods'));
  }

  createFood(food: FoodInput): Promise<Food> {
    return firstValueFrom(this.api.post<Food>('/account/foods', food));
  }

  listMeals(date: string): Promise<Meal[]> {
    const range = localDayRange(date);
    return firstValueFrom(
      this.api.get<Meal[]>(
        `/account/meals?from_at=${encodeURIComponent(range.from)}&to_at=${encodeURIComponent(range.to)}`,
      ),
    );
  }

  createMeal(meal: MealInput): Promise<Meal> {
    return firstValueFrom(this.api.post<Meal>('/account/meals', meal));
  }

  deleteMeal(mealId: string): Promise<void> {
    return firstValueFrom(
      this.api.delete<void>(`/account/meals/${encodeURIComponent(mealId)}`),
    );
  }
}

import { CommonModule, DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { ProfileService } from '../../core/profile/profile.service';
import { UnitSystem, UnitsService } from '../../core/units/units.service';
import { Food, FoodInput, Meal, NutritionService } from './nutrition.service';

interface DraftMealItem {
  food: Food;
  quantity_g: number;
}

function localDateValue(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

@Component({
  selector: 'app-nutrition-page',
  standalone: true,
  imports: [CommonModule, DatePipe, FormsModule, RouterLink],
  templateUrl: './nutrition-page.html',
  styleUrl: './nutrition-page.css',
})
export class NutritionPage implements OnInit {
  private readonly nutrition = inject(NutritionService);
  private readonly profiles = inject(ProfileService);

  readonly units = inject(UnitsService);
  readonly foods = signal<Food[]>([]);
  readonly meals = signal<Meal[]>([]);
  readonly draftItems = signal<DraftMealItem[]>([]);
  readonly selectedDate = signal(localDateValue(new Date()));
  readonly unitSystem = signal<UnitSystem>('metric');
  readonly loading = signal(true);
  readonly loadingMeals = signal(false);
  readonly savingFood = signal(false);
  readonly savingMeal = signal(false);
  readonly error = signal<string | null>(null);
  readonly notice = signal<string | null>(null);
  readonly foodName = signal('');
  readonly caloriesPer100g = signal<number | null>(null);
  readonly proteinPer100g = signal<number | null>(null);
  readonly carbohydratesPer100g = signal<number | null>(null);
  readonly fatPer100g = signal<number | null>(null);
  readonly mealName = signal('Comida');
  readonly selectedFoodId = signal('');
  readonly quantity = signal<number | null>(null);

  readonly dayTotals = computed(() => {
    const totals = { calories: 0, protein_g: 0, carbohydrates_g: 0, fat_g: 0 };
    for (const meal of this.meals()) {
      totals.calories += meal.calories;
      totals.protein_g += meal.protein_g;
      totals.carbohydrates_g += meal.carbohydrates_g;
      totals.fat_g += meal.fat_g;
    }
    return totals;
  });

  readonly draftTotals = computed(() => {
    const totals = { calories: 0, protein_g: 0, carbohydrates_g: 0, fat_g: 0 };
    for (const item of this.draftItems()) {
      const factor = item.quantity_g / 100;
      totals.calories += item.food.calories_per_100g * factor;
      totals.protein_g += item.food.protein_g_per_100g * factor;
      totals.carbohydrates_g += item.food.carbohydrates_g_per_100g * factor;
      totals.fat_g += item.food.fat_g_per_100g * factor;
    }
    return totals;
  });

  async ngOnInit(): Promise<void> {
    try {
      const [foods, profile] = await Promise.all([
        this.nutrition.listFoods(),
        this.profiles.getProfile(),
      ]);
      this.foods.set(foods);
      this.unitSystem.set(profile.unit_system);
      await this.loadMeals();
    } catch {
      this.error.set('No se pudieron cargar los datos de nutrición. Revisa tu conexión e inténtalo de nuevo.');
    } finally {
      this.loading.set(false);
    }
  }

  async loadMeals(): Promise<void> {
    this.error.set(null);
    this.loadingMeals.set(true);
    try {
      this.meals.set(await this.nutrition.listMeals(this.selectedDate()));
    } catch {
      this.error.set('No se pudieron cargar las comidas de este día.');
    } finally {
      this.loadingMeals.set(false);
    }
  }

  async createFood(): Promise<void> {
    const calories = this.caloriesPer100g();
    const protein = this.proteinPer100g();
    const carbohydrates = this.carbohydratesPer100g();
    const fat = this.fatPer100g();
    if (
      !this.foodName().trim() ||
      calories === null || !Number.isFinite(calories) ||
      protein === null || !Number.isFinite(protein) ||
      carbohydrates === null || !Number.isFinite(carbohydrates) ||
      fat === null || !Number.isFinite(fat)
    ) {
      this.error.set('Completa el nombre y los valores nutricionales del alimento.');
      return;
    }

    const foodInput: FoodInput = {
      name: this.foodName().trim(),
      calories_per_100g: calories,
      protein_g_per_100g: protein,
      carbohydrates_g_per_100g: carbohydrates,
      fat_g_per_100g: fat,
    };

    this.error.set(null);
    this.notice.set(null);
    this.savingFood.set(true);
    try {
      const food = await this.nutrition.createFood(foodInput);
      this.foods.update((foods) => [...foods, food].sort((a, b) => a.name.localeCompare(b.name, 'es')));
      this.selectedFoodId.set(food.id);
      this.foodName.set('');
      this.caloriesPer100g.set(null);
      this.proteinPer100g.set(null);
      this.carbohydratesPer100g.set(null);
      this.fatPer100g.set(null);
      this.notice.set('Alimento guardado en tu catálogo personal.');
    } catch (error) {
      this.error.set(
        error instanceof HttpErrorResponse && error.status === 409
          ? 'Ya tienes un alimento con ese nombre.'
          : 'No se pudo guardar el alimento. Comprueba los valores e inténtalo de nuevo.',
      );
    } finally {
      this.savingFood.set(false);
    }
  }

  addDraftItem(): void {
    const food = this.foods().find((item) => item.id === this.selectedFoodId());
    const quantity = this.quantity();
    if (!food || quantity === null || !Number.isFinite(quantity) || quantity <= 0) {
      this.error.set('Elige un alimento e indica una cantidad mayor que cero.');
      return;
    }

    const quantityG = this.units.roundForInput(
      this.units.toGrams(quantity, this.unitSystem()),
    );
    if (quantityG > 5000) {
      this.error.set('La cantidad no puede superar 5.000 g por alimento.');
      return;
    }

    this.error.set(null);
    this.draftItems.update((items) => [
      ...items,
      { food, quantity_g: quantityG },
    ]);
    this.quantity.set(null);
  }

  removeDraftItem(index: number): void {
    this.draftItems.update((items) => items.filter((_item, itemIndex) => itemIndex !== index));
  }

  async saveMeal(): Promise<void> {
    if (!this.draftItems().length) {
      this.error.set('Añade al menos un alimento a la comida.');
      return;
    }
    const consumedAt = new Date(`${this.selectedDate()}T12:00:00`).toISOString();
    this.error.set(null);
    this.notice.set(null);
    this.savingMeal.set(true);
    try {
      await this.nutrition.createMeal({
        name: this.mealName().trim() || 'Comida',
        consumed_at: consumedAt,
        items: this.draftItems().map((item) => ({
          food_id: item.food.id,
          quantity_g: item.quantity_g,
        })),
      });
      this.draftItems.set([]);
      this.mealName.set('Comida');
      await this.loadMeals();
      this.notice.set('Comida guardada.');
    } catch {
      this.error.set('No se pudo guardar la comida. Tus alimentos siguen en el borrador.');
    } finally {
      this.savingMeal.set(false);
    }
  }

  async deleteMeal(meal: Meal): Promise<void> {
    if (!globalThis.confirm(`¿Eliminar «${meal.name}» y sus alimentos?`)) {
      return;
    }
    this.error.set(null);
    try {
      await this.nutrition.deleteMeal(meal.id);
      this.meals.update((meals) => meals.filter((item) => item.id !== meal.id));
      this.notice.set('Comida eliminada.');
    } catch {
      this.error.set('No se pudo eliminar la comida. Comprueba tu conexión e inténtalo de nuevo.');
    }
  }

  displayQuantity(quantityG: number): string {
    return `${this.units.fromGrams(quantityG, this.unitSystem()).toFixed(1)} ${this.units.foodWeightLabel(this.unitSystem())}`;
  }

  formatNutrient(value: number): string {
    return value.toFixed(1);
  }
}

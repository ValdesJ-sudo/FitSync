import { Injectable } from '@angular/core';

export type UnitSystem = 'metric' | 'imperial';

const KILOGRAMS_PER_POUND = 0.45359237;
const GRAMS_PER_OUNCE = 28.349523125;

@Injectable({ providedIn: 'root' })
export class UnitsService {
  weightLabel(system: UnitSystem): 'kg' | 'lb' {
    return system === 'metric' ? 'kg' : 'lb';
  }

  foodWeightLabel(system: UnitSystem): 'g' | 'oz' {
    return system === 'metric' ? 'g' : 'oz';
  }

  fromKilograms(valueKg: number, system: UnitSystem): number {
    return system === 'metric' ? valueKg : valueKg / KILOGRAMS_PER_POUND;
  }

  toKilograms(value: number, system: UnitSystem): number {
    return system === 'metric' ? value : value * KILOGRAMS_PER_POUND;
  }

  fromGrams(valueGrams: number, system: UnitSystem): number {
    return system === 'metric' ? valueGrams : valueGrams / GRAMS_PER_OUNCE;
  }

  toGrams(value: number, system: UnitSystem): number {
    return system === 'metric' ? value : value * GRAMS_PER_OUNCE;
  }

  roundForInput(value: number): number {
    return Math.round(value * 100) / 100;
  }

  formatWeight(valueKg: number, system: UnitSystem): string {
    return `${this.fromKilograms(valueKg, system).toFixed(1)} ${this.weightLabel(system)}`;
  }
}
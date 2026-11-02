import { UnitsService } from './units.service';

describe('UnitsService', () => {
  const units = new UnitsService();

  it('converts between kilograms and pounds without changing the stored value', () => {
    const pounds = units.fromKilograms(72.5, 'imperial');

    expect(pounds).toBeCloseTo(159.835, 2);
    expect(units.toKilograms(pounds, 'imperial')).toBeCloseTo(72.5, 8);
    expect(units.formatWeight(72.5, 'imperial')).toBe('159.8 lb');
  });

  it('converts food quantities between grams and ounces', () => {
    const ounces = units.fromGrams(100, 'imperial');

    expect(ounces).toBeCloseTo(3.5274, 3);
    expect(units.toGrams(ounces, 'imperial')).toBeCloseTo(100, 8);
  });
});

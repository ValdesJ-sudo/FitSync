import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ApiClientAdapter } from '../api/api-client.adapter';
import { UnitSystem } from '../units/units.service';

export interface UserProfile {
  id: string;
  display_name: string;
  unit_system: UnitSystem;
  goal_weight_kg: number | string | null;
  gym_name: string | null;
  locale: string;
}

export interface WeightEntry {
  id: string;
  recorded_on: string;
  weight_kg: number | string;
}

@Injectable({ providedIn: 'root' })
export class ProfileService {
  private readonly api = inject(ApiClientAdapter);

  getProfile(): Promise<UserProfile> {
    return firstValueFrom(
      this.api.get<UserProfile>('/account/profile'),
    );
  }

  updateProfile(profile: {
    display_name: string;
    unit_system: UnitSystem;
    goal_weight_kg?: number | null;
    gym_name: string | null;
  }): Promise<UserProfile> {
    return firstValueFrom(
      this.api.patch<UserProfile>('/account/profile', profile),
    );
  }

  getWeightEntries(): Promise<WeightEntry[]> {
    return firstValueFrom(this.api.get<WeightEntry[]>('/account/weight-entries'));
  }

  addWeightEntry(recordedOn: string, weightKg: number): Promise<WeightEntry> {
    return firstValueFrom(
      this.api.post<WeightEntry>(
        '/account/weight-entries',
        { recorded_on: recordedOn, weight_kg: weightKg },
      ),
    );
  }
}
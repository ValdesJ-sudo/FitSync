import { CommonModule, DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../../../core/auth/auth.service';
import {
  ProfileService,
  UserProfile,
  WeightEntry,
} from '../../../../core/profile/profile.service';
import {
  UnitSystem,
  UnitsService,
} from '../../../../core/units/units.service';

@Component({
  selector: 'app-profile-page',
  standalone: true,
  imports: [CommonModule, DatePipe, FormsModule, RouterLink],
  templateUrl: './profile-page.html',
  styleUrl: './profile-page.css',
})
export class ProfilePage implements OnInit {
  readonly auth = inject(AuthService);
  readonly units = inject(UnitsService);
  private readonly profiles = inject(ProfileService);
  private readonly router = inject(Router);

  readonly loading = signal(true);
  readonly profileLoaded = signal(false);
  readonly savingProfile = signal(false);
  readonly savingWeight = signal(false);
  readonly error = signal<string | null>(null);
  readonly notice = signal<string | null>(null);
  readonly unitSystem = signal<UnitSystem>('metric');
  readonly entries = signal<WeightEntry[]>([]);
  readonly displayName = signal('');
  readonly gymName = signal('');
  readonly goalWeight = signal('');
  readonly goalWeightKg = signal<number | null>(null);
  readonly goalWeightDirty = signal(false);
  readonly currentWeight = signal('');
  readonly recordedOn = signal(this.todayAsDateInput());

  readonly latestWeightKg = computed(() => {
    const latest = this.entries()[0];
    return latest ? Number(latest.weight_kg) : null;
  });
  readonly goalDifference = computed(() => {
    const current = this.latestWeightKg();
    const goal = this.goalWeightKg();
    if (current === null || goal === null) {
      return null;
    }
    return Math.abs(current - goal);
  });
  readonly goalReached = computed(() => {
    const difference = this.goalDifference();
    return difference !== null && difference < 0.05;
  });

  async ngOnInit(): Promise<void> {
    await this.load();
  }

  async reload(): Promise<void> {
    await this.load();
  }

  async saveProfile(): Promise<void> {
    this.error.set(null);
    this.notice.set(null);
    const name = this.displayName().trim();
    const goalInput = this.goalWeight().trim();
    const parsedGoal = goalInput ? Number(goalInput) : null;
    if (!name) {
      this.error.set('Escribe tu nombre para guardar el perfil.');
      return;
    }
    if (
      this.goalWeightDirty() &&
      parsedGoal !== null &&
      (!Number.isFinite(parsedGoal) || parsedGoal <= 0)
    ) {
      this.error.set('El objetivo de peso debe ser un número mayor que cero.');
      return;
    }

    this.savingProfile.set(true);
    try {
      const updatedProfile = await this.profiles.updateProfile({
        display_name: name,
        unit_system: this.unitSystem(),
        ...(this.goalWeightDirty()
          ? {
              goal_weight_kg:
                parsedGoal === null
                  ? null
                  : this.units.toKilograms(parsedGoal, this.unitSystem()),
            }
          : {}),
        gym_name: this.gymName().trim() || null,
      });
      this.setProfile(updatedProfile);
      this.notice.set('Perfil guardado.');
    } catch {
      this.error.set('No se pudo guardar el perfil. Inténtalo nuevamente.');
    } finally {
      this.savingProfile.set(false);
    }
  }

  async addWeightEntry(): Promise<void> {
    this.error.set(null);
    this.notice.set(null);
    const value = Number(this.currentWeight());
    if (!Number.isFinite(value) || value <= 0) {
      this.error.set('Ingresa un peso válido mayor que cero.');
      return;
    }
    this.savingWeight.set(true);
    try {
      const entry = await this.profiles.addWeightEntry(
        this.recordedOn(),
        this.units.toKilograms(value, this.unitSystem()),
      );
      this.entries.update((entries) =>
        [entry, ...entries].sort((a, b) =>
          b.recorded_on.localeCompare(a.recorded_on),
        ),
      );
      this.currentWeight.set('');
      this.notice.set('Registro de peso guardado.');
    } catch {
      this.error.set('No se pudo guardar el registro de peso. Inténtalo nuevamente.');
    } finally {
      this.savingWeight.set(false);
    }
  }

  changeUnitSystem(next: UnitSystem): void {
    if (next === this.unitSystem()) {
      return;
    }
    const oldSystem = this.unitSystem();
    const convertInput = (value: string): string => {
      const numericValue = Number(value);
      if (!value.trim() || !Number.isFinite(numericValue)) {
        return value;
      }
      const kilograms = this.units.toKilograms(numericValue, oldSystem);
      return String(this.units.roundForInput(this.units.fromKilograms(kilograms, next)));
    };
    this.goalWeight.set(convertInput(this.goalWeight()));
    this.currentWeight.set(convertInput(this.currentWeight()));
    this.unitSystem.set(next);
  }

  updateGoalWeight(value: string): void {
    this.goalWeight.set(value);
    this.goalWeightDirty.set(true);
  }

  displayWeight(valueKg: number | string): string {
    return this.units.formatWeight(Number(valueKg), this.unitSystem());
  }

  localDate(recordedOn: string): Date {
    const [year, month, day] = recordedOn.split('-').map(Number);
    return new Date(year, month - 1, day);
  }

  async signOut(): Promise<void> {
    this.error.set(null);
    try {
      await this.auth.signOut();
      await this.router.navigate(['/']);
    } catch {
      this.error.set('No se pudo cerrar la sesión con el servidor. Vuelve a intentarlo.');
    }
  }

  private async load(): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    try {
      const [profile, entries] = await Promise.all([
        this.profiles.getProfile(),
        this.profiles.getWeightEntries(),
      ]);
      this.setProfile(profile);
      this.entries.set(entries);
      this.profileLoaded.set(true);
    } catch {
      this.profileLoaded.set(false);
      this.error.set('No se pudo cargar tu perfil. Comprueba la conexión e inténtalo nuevamente.');
    } finally {
      this.loading.set(false);
    }
  }

  private setProfile(profile: UserProfile): void {
    this.unitSystem.set(profile.unit_system);
    this.displayName.set(profile.display_name);
    this.gymName.set(profile.gym_name ?? '');
    this.goalWeightKg.set(
      profile.goal_weight_kg === null ? null : Number(profile.goal_weight_kg),
    );
    this.goalWeight.set(
      this.goalWeightKg() === null
        ? ''
        : String(
            this.units.roundForInput(
              this.units.fromKilograms(this.goalWeightKg()!, profile.unit_system),
            ),
          ),
    );
    this.goalWeightDirty.set(false);
  }

  private todayAsDateInput(): string {
    const now = new Date();
    const month = String(now.getMonth() + 1).padStart(2, '0');
    const day = String(now.getDate()).padStart(2, '0');
    return `${now.getFullYear()}-${month}-${day}`;
  }
}
import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ProfileService } from '../../../../core/profile/profile.service';
import {
  UnitSystem,
  UnitsService,
} from '../../../../core/units/units.service';
import {
  ExerciseCatalogItem,
  Routine,
  RoutineExerciseInput,
  RoutineInput,
  RoutinesService,
} from '../../routines.service';

interface EditableRoutineExercise extends RoutineExerciseInput {
  exercise_name: string;
}

@Component({
  selector: 'app-routine-editor-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './routine-editor-page.html',
  styleUrl: './routine-editor-page.css',
})
export class RoutineEditorPage implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly routinesService = inject(RoutinesService);
  private readonly profiles = inject(ProfileService);
  readonly units = inject(UnitsService);

  readonly routineId = this.route.snapshot.paramMap.get('routineId');
  readonly editing = this.routineId !== null;
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly error = signal<string | null>(null);
  readonly name = signal('');
  readonly description = signal('');
  readonly archived = signal(false);
  readonly unitSystem = signal<UnitSystem>('metric');
  readonly exercises = signal<ExerciseCatalogItem[]>([]);
  readonly selectedExerciseId = signal('');
  readonly routineExercises = signal<EditableRoutineExercise[]>([]);

  async ngOnInit(): Promise<void> {
    try {
      const [catalog, profile] = await Promise.all([
        this.routinesService.listExercises(),
        this.profiles.getProfile(),
      ]);
      this.exercises.set(catalog);
      this.unitSystem.set(profile.unit_system);

      if (this.routineId) {
        const routine = await this.routinesService.get(this.routineId);
        this.setRoutine(routine);
      }
    } catch {
      this.error.set(
        this.routineId
          ? 'No se pudo cargar la rutina o el catálogo. Comprueba tu conexión y que tengas acceso a esta rutina.'
          : 'No se pudieron cargar los datos necesarios. Comprueba tu conexión e inténtalo de nuevo.',
      );
    } finally {
      this.loading.set(false);
    }
  }

  addExercise(): void {
    const selected = this.exercises().find(
      (exercise) => exercise.id === this.selectedExerciseId(),
    );
    if (!selected) {
      return;
    }
    if (this.routineExercises().some((exercise) => exercise.exercise_id === selected.id)) {
      this.error.set('Ese ejercicio ya está añadido a la rutina.');
      return;
    }

    this.error.set(null);
    this.routineExercises.update((items) => [
      ...items,
      {
        exercise_id: selected.id,
        exercise_name: selected.name,
        target_sets: 3,
        target_reps: 10,
        target_weight_kg: null,
        rest_seconds: 90,
        notes: null,
      },
    ]);
    this.selectedExerciseId.set('');
  }

  removeExercise(index: number): void {
    this.routineExercises.update((items) => items.filter((_, itemIndex) => itemIndex !== index));
  }

  updateTarget(
    index: number,
    field: 'target_sets' | 'target_reps' | 'rest_seconds',
    value: number | null,
  ): void {
    this.routineExercises.update((items) =>
      items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [field]: value } : item,
      ),
    );
  }

  displayWeight(exercise: EditableRoutineExercise): number | null {
    const weightKg = exercise.target_weight_kg;
    return weightKg === null
      ? null
      : this.units.roundForInput(
          this.units.fromKilograms(weightKg, this.unitSystem()),
        );
  }

  updateWeight(index: number, value: number | null): void {
    const weightKg =
      value === null || !Number.isFinite(value)
        ? null
        : this.units.toKilograms(value, this.unitSystem());
    this.routineExercises.update((items) =>
      items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, target_weight_kg: weightKg } : item,
      ),
    );
  }

  updateNotes(index: number, value: string): void {
    this.routineExercises.update((items) =>
      items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, notes: value || null } : item,
      ),
    );
  }

  async save(): Promise<void> {
    this.error.set(null);
    const routineName = this.name().trim();
    if (!routineName) {
      this.error.set('Escribe un nombre para la rutina.');
      return;
    }

    const body: RoutineInput = {
      name: routineName,
      description: this.description().trim() || null,
      is_archived: this.archived(),
      exercises: this.routineExercises().map(
        (exercise) => ({
          exercise_id: exercise.exercise_id,
          target_sets: exercise.target_sets,
          target_reps: exercise.target_reps,
          target_weight_kg: exercise.target_weight_kg,
          rest_seconds: exercise.rest_seconds,
          notes: exercise.notes?.trim() || null,
        }),
      ),
    };

    this.saving.set(true);
    try {
      const routine = this.routineId
        ? await this.routinesService.update(this.routineId, body)
        : await this.routinesService.create(body);
      await this.router.navigate(['/routines', routine.id]);
    } catch {
      this.error.set(
        'No se pudo guardar la rutina. Tus cambios siguen en esta pantalla; revisa tu conexión e inténtalo de nuevo.',
      );
    } finally {
      this.saving.set(false);
    }
  }

  private setRoutine(routine: Routine): void {
    this.name.set(routine.name);
    this.description.set(routine.description ?? '');
    this.archived.set(routine.is_archived);
    this.routineExercises.set(
      routine.exercises.map((exercise) => ({
        exercise_id: exercise.exercise_id,
        exercise_name: exercise.exercise_name,
        target_sets: exercise.target_sets,
        target_reps: exercise.target_reps,
        target_weight_kg:
          exercise.target_weight_kg === null
            ? null
            : Number(exercise.target_weight_kg),
        rest_seconds: exercise.rest_seconds,
        notes: exercise.notes,
      })),
    );
  }
}
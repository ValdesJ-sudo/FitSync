import { CommonModule, DatePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ProfileService } from '../../../../core/profile/profile.service';
import { UnitSystem, UnitsService } from '../../../../core/units/units.service';
import { WorkoutStorageService } from '../../../../core/workout/workout-storage.service';
import { WorkoutExercise } from '../../../../core/workout/workout.models';
import { Routine, RoutinesService } from '../../routines.service';

@Component({
  selector: 'app-routine-detail-page',
  standalone: true,
  imports: [CommonModule, DatePipe, RouterLink],
  templateUrl: './routine-detail-page.html',
  styleUrl: './routine-detail-page.css',
})
export class RoutineDetailPage implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly routinesService = inject(RoutinesService);
  private readonly profiles = inject(ProfileService);
  readonly workouts = inject(WorkoutStorageService);

  readonly units = inject(UnitsService);
  readonly routineId = this.route.snapshot.paramMap.get('routineId') ?? '';
  readonly routine = signal<Routine | null>(null);
  readonly unitSystem = signal<UnitSystem>('metric');
  readonly loading = signal(true);
  readonly deleting = signal(false);
  readonly starting = signal(false);
  readonly error = signal<string | null>(null);
  readonly notice = signal<string | null>(null);

  async ngOnInit(): Promise<void> {
    try {
      const [routine, profile] = await Promise.all([
        this.routinesService.get(this.routineId),
        this.profiles.getProfile(),
      ]);
      this.routine.set(routine);
      this.unitSystem.set(profile.unit_system);
    } catch {
      this.error.set('No se pudo cargar la rutina. Puede que no exista o que no tengas acceso.');
    } finally {
      this.loading.set(false);
    }
  }

  async deleteRoutine(): Promise<void> {
    const routine = this.routine();
    if (!routine || !globalThis.confirm(`¿Eliminar la rutina «${routine.name}»? Esta acción no se puede deshacer.`)) {
      return;
    }

    this.error.set(null);
    this.deleting.set(true);
    try {
      await this.routinesService.delete(routine.id);
      await this.router.navigate(['/routines']);
    } catch {
      this.error.set('No se pudo eliminar la rutina. Comprueba tu conexión e inténtalo de nuevo.');
    } finally {
      this.deleting.set(false);
    }
  }

  async startWorkout(): Promise<void> {
    const routine = this.routine();
    if (!routine || this.workouts.activeWorkout()) {
      this.notice.set('Ya tienes un entrenamiento activo. Termínalo o descártalo antes de iniciar otro.');
      return;
    }

    this.starting.set(true);
    this.notice.set(null);
    const exercises: WorkoutExercise[] = routine.exercises.map((exercise) => ({
      id: exercise.id,
      exerciseId: exercise.exercise_id,
      name: exercise.exercise_name,
      sets: Array.from({ length: exercise.target_sets ?? 1 }, (_set, index) => ({
        id: `${exercise.id}-set-${index + 1}`,
        reps: exercise.target_reps,
        weightKg: exercise.target_weight_kg === null
          ? null
          : Number(exercise.target_weight_kg),
      })),
    }));

    if (this.workouts.startWorkout(routine.name, exercises, routine.id)) {
      await this.router.navigate(['/app']);
    } else {
      this.notice.set(
        this.workouts.storageError() ??
          'Ya tienes un entrenamiento activo. Termínalo o descártalo antes de iniciar otro.',
      );
    }
    this.starting.set(false);
  }
}
import { CommonModule, DatePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ProfileService } from '../../../../core/profile/profile.service';
import { UnitSystem, UnitsService } from '../../../../core/units/units.service';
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

  readonly units = inject(UnitsService);
  readonly routineId = this.route.snapshot.paramMap.get('routineId') ?? '';
  readonly routine = signal<Routine | null>(null);
  readonly unitSystem = signal<UnitSystem>('metric');
  readonly loading = signal(true);
  readonly deleting = signal(false);
  readonly error = signal<string | null>(null);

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
}
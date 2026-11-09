import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Routine, RoutinesService } from '../../routines.service';

@Component({
  selector: 'app-routine-list-page',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './routine-list-page.html',
  styleUrl: './routine-list-page.css',
})
export class RoutineListPage implements OnInit {
  private readonly routinesService = inject(RoutinesService);

  readonly routines = signal<Routine[]>([]);
  readonly loading = signal(true);
  readonly deletingId = signal<string | null>(null);
  readonly error = signal<string | null>(null);
  readonly notice = signal<string | null>(null);

  async ngOnInit(): Promise<void> {
    await this.load();
  }

  async load(): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    try {
      this.routines.set(await this.routinesService.list());
    } catch {
      this.error.set('No se pudieron cargar tus rutinas. Revisa tu conexión e inténtalo de nuevo.');
    } finally {
      this.loading.set(false);
    }
  }

  async deleteRoutine(routine: Routine): Promise<void> {
    if (!globalThis.confirm(`¿Eliminar la rutina «${routine.name}»? Esta acción no se puede deshacer.`)) {
      return;
    }

    this.error.set(null);
    this.notice.set(null);
    this.deletingId.set(routine.id);
    try {
      await this.routinesService.delete(routine.id);
      this.routines.update((items) => items.filter((item) => item.id !== routine.id));
      this.notice.set('Rutina eliminada.');
    } catch {
      this.error.set('No se pudo eliminar la rutina. Puede que ya no exista; actualiza la lista e inténtalo de nuevo.');
    } finally {
      this.deletingId.set(null);
    }
  }
}
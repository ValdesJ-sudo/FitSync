import { Routes } from '@angular/router';

export const routinesRoutes: Routes = [
  {
    path: '',
    loadComponent: () =>
      import('./pages/routine-list-page/routine-list-page').then(
        (module) => module.RoutineListPage,
      ),
    title: 'Mis rutinas — FitSync',
  },
  {
    path: 'new',
    loadComponent: () =>
      import('./pages/routine-editor-page/routine-editor-page').then(
        (module) => module.RoutineEditorPage,
      ),
    title: 'Crear rutina — FitSync',
  },
  {
    path: ':routineId/edit',
    loadComponent: () =>
      import('./pages/routine-editor-page/routine-editor-page').then(
        (module) => module.RoutineEditorPage,
      ),
    title: 'Editar rutina — FitSync',
  },
  {
    path: ':routineId',
    loadComponent: () =>
      import('./pages/routine-detail-page/routine-detail-page').then(
        (module) => module.RoutineDetailPage,
      ),
    title: 'Detalle de rutina — FitSync',
  },
];
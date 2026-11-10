import { Routes } from '@angular/router';
import { LandingPage } from './landing/landing-page';
import { LoginPage } from './landing/login-page';
import { RegisterPage } from './landing/register-page';
import { ProfilePage } from './features/profile/pages/profile-page/profile-page';
import { authGuard } from './core/auth/auth.guard';
import { guestGuard } from './core/auth/guest.guard';

export const routes: Routes = [
  { path: '', component: LandingPage, title: 'FitSync — Entrena con intención' },
  {
    path: 'app',
    loadComponent: () => import('./dashboard/dashboard-page').then((module) => module.DashboardPage),
    title: 'FitSync — Tu espacio',
  },
  {
    path: 'routines',
    canActivate: [authGuard],
    loadChildren: () =>
      import('./features/routines/routines.routes').then((module) => module.routinesRoutes),
  },
  {
    path: 'nutrition',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/nutrition/nutrition-page').then((module) => module.NutritionPage),
    title: 'Nutrición — FitSync',
  },
  { path: 'login', component: LoginPage, canActivate: [guestGuard], title: 'Iniciar sesión — FitSync' },
  { path: 'register', component: RegisterPage, canActivate: [guestGuard], title: 'Crear cuenta — FitSync' },
  { path: 'profile', component: ProfilePage, canActivate: [authGuard], title: 'Mi perfil — FitSync' },
  { path: '**', redirectTo: '' },
];

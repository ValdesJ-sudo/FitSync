import { Routes } from '@angular/router';
import { DashboardPage } from './dashboard/dashboard-page';
import { LandingPage } from './landing/landing-page';
import { LoginPage } from './landing/login-page';

export const routes: Routes = [
  { path: '', component: LandingPage, title: 'FitSync — Entrena con intención' },
  { path: 'app', component: DashboardPage, title: 'FitSync — Tu espacio' },
  { path: 'login', component: LoginPage, title: 'Iniciar sesión — FitSync' },
  { path: '**', redirectTo: '' },
];

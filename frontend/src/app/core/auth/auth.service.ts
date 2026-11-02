import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ApiClientAdapter } from '../api/api-client.adapter';

export interface AuthenticatedUser {
  id: string;
  email: string | null;
}

interface AuthResponse {
  authenticated: boolean;
  user: AuthenticatedUser | null;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly api = inject(ApiClientAdapter);
  private readonly currentUser = signal<AuthenticatedUser | null>(null);
  private restorePromise: Promise<boolean> | null = null;

  readonly session = this.currentUser.asReadonly();
  readonly isAuthenticated = computed(() => this.currentUser() !== null);
  readonly error = signal<string | null>(null);

  async signIn(email: string, password: string): Promise<void> {
    this.error.set(null);
    const response = await firstValueFrom(
      this.api.post<AuthResponse>('/auth/login', { email, password }),
    );
    if (!response.authenticated || !response.user) {
      throw new Error('El servicio de autenticación no devolvió una sesión válida.');
    }
    this.currentUser.set(response.user);
  }

  async signUp(
    email: string,
    password: string,
    displayName: string,
  ): Promise<boolean> {
    this.error.set(null);
    const response = await firstValueFrom(
      this.api.post<AuthResponse>('/auth/signup', {
        email,
        password,
        display_name: displayName,
      }),
    );
    if (!response.authenticated || !response.user) {
      this.currentUser.set(null);
      return false;
    }
    this.currentUser.set(response.user);
    return true;
  }

  async ensureSession(): Promise<boolean> {
    if (this.currentUser()) {
      return true;
    }
    if (this.restorePromise) {
      return this.restorePromise;
    }
    this.restorePromise = this.restoreSession();
    try {
      return await this.restorePromise;
    } finally {
      this.restorePromise = null;
    }
  }

  async signOut(): Promise<void> {
    this.error.set(null);
    try {
      await firstValueFrom(this.api.post<{ signed_out: boolean }>('/auth/logout', {}));
    } finally {
      this.currentUser.set(null);
    }
  }

  private async restoreSession(): Promise<boolean> {
    this.error.set(null);
    try {
      const response = await firstValueFrom(
        this.api.get<AuthResponse>('/auth/session'),
      );
      if (!response.authenticated || !response.user) {
        this.currentUser.set(null);
        return false;
      }
      this.currentUser.set(response.user);
      return true;
    } catch (error) {
      this.currentUser.set(null);
      if (error instanceof HttpErrorResponse && error.status === 401) {
        return false;
      }
      if (error instanceof HttpErrorResponse) {
        this.error.set(
          error.status === 0 || error.status >= 500
            ? 'No se pudo validar la sesión. Comprueba tu conexión e inténtalo nuevamente.'
            : error.error?.detail ?? 'No se pudo validar la sesión.',
        );
        return false;
      }
      throw error;
    }
  }
}

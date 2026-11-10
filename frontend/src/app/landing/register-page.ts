import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../core/auth/auth.service';

@Component({
  selector: 'app-register-page',
  standalone: true,
  imports: [FormsModule, RouterLink],
  templateUrl: './register-page.html',
  styleUrl: './landing-page.css',
})
export class RegisterPage {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  readonly displayName = signal('');
  readonly email = signal('');
  readonly password = signal('');
  readonly submitting = signal(false);
  readonly error = signal<string | null>(null);
  readonly notice = signal<string | null>(null);

  async submit(): Promise<void> {
    this.error.set(null);
    this.notice.set(null);
    this.submitting.set(true);
    try {
      const hasSession = await this.auth.signUp(
        this.email().trim(),
        this.password(),
        this.displayName().trim(),
      );
      if (hasSession) {
        await this.router.navigate(['/profile']);
      } else {
        this.notice.set(
          'Tu cuenta se creó. Supabase te envió un correo de verificación; confirma tu dirección desde ese mensaje antes de iniciar sesión.',
        );
      }
    } catch (error) {
      this.error.set(
        error instanceof HttpErrorResponse
          ? error.error?.detail ?? 'No se pudo crear la cuenta. Revisa los datos e inténtalo nuevamente.'
          : 'No se pudo crear la cuenta. Inténtalo nuevamente.',
      );
    } finally {
      this.submitting.set(false);
    }
  }
}

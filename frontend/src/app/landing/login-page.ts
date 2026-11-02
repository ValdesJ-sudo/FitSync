import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AuthService } from '../core/auth/auth.service';

@Component({
  selector: 'app-login-page',
  standalone: true,
  imports: [FormsModule, RouterLink],
  templateUrl: './login-page.html',
  styleUrl: './landing-page.css',
})
export class LoginPage {
  readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  readonly email = signal('');
  readonly password = signal('');
  readonly submitting = signal(false);
  readonly error = signal<string | null>(null);

  async submit(): Promise<void> {
    this.error.set(null);
    this.submitting.set(true);
    try {
      await this.auth.signIn(this.email().trim(), this.password());
      const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl');
      const safeReturnUrl =
        returnUrl?.startsWith('/') && !returnUrl.startsWith('//')
          ? returnUrl
          : '/profile';
      await this.router.navigateByUrl(
        safeReturnUrl,
      );
    } catch (error) {
      this.error.set(
        error instanceof HttpErrorResponse
          ? error.status === 401
            ? 'Correo o contraseña incorrectos.'
            : error.error?.detail ?? 'No se pudo iniciar sesión. Comprueba los datos e inténtalo nuevamente.'
          : 'No se pudo iniciar sesión. Comprueba los datos e inténtalo nuevamente.',
      );
    } finally {
      this.submitting.set(false);
    }
  }
}

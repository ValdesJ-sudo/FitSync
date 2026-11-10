import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { AuthService } from './auth.service';

describe('AuthService', () => {
  let service: AuthService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(AuthService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('stores the returned user without exposing session tokens to the browser', async () => {
    const signIn = service.signIn('user@example.com', 'correct-horse');
    const request = http.expectOne('/api/v1/auth/login');

    expect(request.request.method).toBe('POST');
    expect(request.request.withCredentials).toBe(true);
    request.flush({
      authenticated: true,
      user: { id: 'user-id', email: 'user@example.com' },
    });

    await signIn;

    expect(service.session()).toEqual({
      id: 'user-id',
      email: 'user@example.com',
    });
    expect(service.isAuthenticated()).toBe(true);
  });

  it('does not create a browser session when signup requires email confirmation', async () => {
    const signUp = service.signUp(
      'user@example.com',
      'correct-horse',
      'Ada',
    );
    const request = http.expectOne('/api/v1/auth/signup');

    expect(request.request.method).toBe('POST');
    request.flush({
      authenticated: false,
      user: { id: 'user-id', email: 'user@example.com' },
    });

    expect(await signUp).toBe(false);
    expect(service.session()).toBeNull();
  });

  it('restores the session from the HttpOnly cookie', async () => {
    const restoring = service.ensureSession();
    const request = http.expectOne('/api/v1/auth/session');

    expect(request.request.method).toBe('GET');
    expect(request.request.withCredentials).toBe(true);
    request.flush({
      authenticated: true,
      user: { id: 'user-id', email: 'user@example.com' },
    });

    expect(await restoring).toBe(true);
    expect(service.session()?.id).toBe('user-id');
  });

  it('treats an expired cookie session as unauthenticated', async () => {
    const restoring = service.ensureSession();
    http.expectOne('/api/v1/auth/session').flush(
      { detail: 'Unauthenticated' },
      { status: 401, statusText: 'Unauthorized' },
    );

    expect(await restoring).toBe(false);
    expect(service.session()).toBeNull();
    expect(service.error()).toBeNull();
  });
});

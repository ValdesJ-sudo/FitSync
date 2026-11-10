import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../core/auth/auth.service';
import { RegisterPage } from './register-page';

describe('RegisterPage', () => {
  it('shows the email verification notice when signup requires confirmation', async () => {
    await TestBed.configureTestingModule({
      imports: [RegisterPage],
      providers: [
        {
          provide: AuthService,
          useValue: { signUp: async () => false },
        },
        provideRouter([]),
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(RegisterPage);
    fixture.detectChanges();

    await fixture.componentInstance.submit();
    fixture.detectChanges();

    const notice = fixture.nativeElement.querySelector('[role="status"]');
    expect(notice?.textContent).toContain('Supabase te envió un correo de verificación');
  });
});

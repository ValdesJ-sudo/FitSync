import { TestBed } from '@angular/core/testing';
import { ThemeService } from './theme.service';

describe('ThemeService', () => {
  let service: ThemeService;

  beforeEach(() => {
    TestBed.configureTestingModule({});
    service = TestBed.inject(ThemeService);
  });

  afterEach(() => {
    delete document.documentElement.dataset['theme'];
  });

  it('starts in light mode and applies it to the document', () => {
    expect(service.isLight()).toBe(true);
    expect(document.documentElement.dataset['theme']).toBe('light');
  });

  it('updates the shared theme when the user changes it', () => {
    service.setLightMode(false);

    expect(service.isLight()).toBe(false);
    expect(document.documentElement.dataset['theme']).toBe('dark');
  });
});

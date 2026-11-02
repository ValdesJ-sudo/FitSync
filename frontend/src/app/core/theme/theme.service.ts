import { DOCUMENT } from '@angular/common';
import { Injectable, inject, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  private readonly document = inject(DOCUMENT);
  readonly isLight = signal(true);

  constructor() {
    this.applyTheme();
  }

  setLightMode(isLight: boolean): void {
    this.isLight.set(isLight);
    this.applyTheme();
  }

  private applyTheme(): void {
    this.document.documentElement.dataset['theme'] = this.isLight() ? 'light' : 'dark';
  }
}
import { Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatToolbarModule } from '@angular/material/toolbar';
import { Router, RouterLink, RouterOutlet } from '@angular/router';

import { Session } from '../core/services/session';

@Component({
  imports: [RouterOutlet, RouterLink, MatToolbarModule, MatButtonModule, MatIconModule],
  selector: 'app-shell',
  styleUrl: './shell.scss',
  templateUrl: './shell.html',
})
export class Shell {
  protected readonly session = inject(Session);
  private readonly router = inject(Router);

  protected readonly links = [
    { path: '/learn', label: 'Classe', icon: 'school' },
    { path: '/chat', label: 'Discussion', icon: 'forum' },
    { path: '/quiz', label: 'Exercices', icon: 'quiz' },
    { path: '/progress', label: 'Progression', icon: 'monitoring' },
  ];

  protected active(path: string) {
    return (this.router.parseUrl(this.router.url).queryParams['tab'] || 'learn') === path.slice(1);
  }
  constructor() {
    // The stored session may have been closed on the server in the meantime.
    this.session.verify().then((open) => {
      if (!open) this.router.navigateByUrl('/students');
    });
  }

  protected async finish(): Promise<void> {
    await this.session.end();
    await this.router.navigateByUrl('/students');
  }
}

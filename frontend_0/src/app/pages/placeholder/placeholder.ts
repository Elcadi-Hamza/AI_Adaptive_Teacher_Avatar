import { Component, inject } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { ActivatedRoute } from '@angular/router';

import { Session } from '../../core/services/session';

/** Temporary page: replaced one by one by the real screens (classroom, quiz, progress). */
@Component({
  imports: [MatCardModule, MatIconModule],
  selector: 'app-placeholder',
  styleUrl: './placeholder.scss',
  templateUrl: './placeholder.html',
})
export class Placeholder {
  protected readonly session = inject(Session);
  private readonly data = inject(ActivatedRoute).snapshot.data;

  protected readonly title: string = this.data['title'] ?? '';
  protected readonly icon: string = this.data['icon'] ?? 'construction';
}

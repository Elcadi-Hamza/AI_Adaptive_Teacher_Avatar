import { HttpClient } from '@angular/common/http';
import { Component, inject, isDevMode, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import type { AvatarStep } from './avatar/avatar.component';
import { AVATAR_CONFIG } from './avatar/avatar.config';
import { AvatarHostComponent } from './avatar/avatar-host.component';
import { BoardAction, BoardComponent, BoardLine, formatBoardMath } from './board/board.component';
import { FirebaseAuthService } from './core/services/auth';

@Component({
  imports: [FormsModule, AvatarHostComponent, BoardComponent],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App {
  private readonly http = inject(HttpClient);
  readonly auth = inject(FirebaseAuthService);
  readonly studentId = signal('');
  readonly message = signal('');
  readonly replies = signal<string[]>([]);
  readonly state = signal('');
  readonly authEmail = signal('');
  readonly authPassword = signal('');
  readonly authActionError = signal('');
  readonly authBusy = signal(false);
  readonly avatarReady = signal<boolean | null>(null);
  readonly boardLines = signal<BoardLine[]>([]);
  readonly devMode = isDevMode();
  readonly debugGestures = Object.keys(AVATAR_CONFIG.gestures);
  readonly debugMoods = [
    ...new Set([
      AVATAR_CONFIG.defaultMood,
      ...Object.values(AVATAR_CONFIG.emotions),
    ]),
  ];
  private readonly avatar = viewChild(AvatarHostComponent);
  private playbackId = 0;
  playing = false;

  signIn(): Promise<void> {
    return this.runAuthAction((email, password) =>
      this.auth.signIn(email, password),
    );
  }

  createAccount(): Promise<void> {
    return this.runAuthAction((email, password) =>
      this.auth.createAccount(email, password),
    );
  }

  signOut(): Promise<void> {
    this.authActionError.set('');
    return this.auth.signOut().catch((error: unknown) => {
      this.authActionError.set(
        error instanceof Error ? error.message : 'La déconnexion a échoué.',
      );
    });
  }

  send(): void {
    const studentId = this.studentId().trim();
    const text = this.message().trim();
    if (this.playing) return;
    if (!studentId) {
      this.state.set("Saisis l'identifiant de l'élève.");
      return;
    }
    if (!text) return;

    const playbackId = ++this.playbackId;
    this.playing = true;
    this.state.set('Envoi...');
    this.http.post<{
      steps: AvatarStep[];
      warnings?: string[];
    }>('/api/chat', {
      student_id: studentId,
      message: text,
    }).subscribe({
      next: async (response) => {
        if (playbackId !== this.playbackId) return;
        this.message.set('');
        this.replies.set(response.steps.map((step) => step.speech));
        await this.playSteps(response.steps, playbackId);
      },
      error: (error) => {
        if (playbackId !== this.playbackId) return;
        this.playing = false;
        const detail = error?.error?.detail;
        this.state.set(
          typeof detail === 'string'
            ? detail
            : detail?.message ?? 'Le service P3 est indisponible.',
        );
      },
    });
  }

  stop(): void {
    this.playbackId += 1;
    this.avatar()?.stop();
    this.playing = false;
    this.state.set('Arrêté');
  }

  testAvatarGesture(gestureKey: string): void {
    this.avatar()?.testGesture(gestureKey);
  }

  testAvatarMood(mood: string): void {
    this.avatar()?.testMood(mood);
  }

  applyBoardAction(action: BoardAction | null | undefined): void {
    if (!action) return;
    switch (action.type) {
      case 'clear':
        this.boardLines.set([]);
        break;
      case 'write': {
        const latex = action.latex;
        if (latex) {
          this.boardLines.update((lines) => [
            ...lines,
            { latex, highlighted: false },
          ]);
        }
        break;
      }
      case 'highlight':
        this.boardLines.update((lines) => {
          if (!lines.length && !action.latex) return lines;
          const latex = action.latex?.trim();
          const lastIndex = lines.length - 1;
          const lastLine = lines[lastIndex];

          if (
            !latex ||
            (lastLine &&
              formatBoardMath(lastLine.latex) === formatBoardMath(latex))
          ) {
            return lines.map((line, index) =>
              index === lastIndex ? { ...line, highlighted: true } : line,
            );
          }

          return [...lines, { latex, highlighted: true }];
        });
        break;
    }
  }

  private async playSteps(steps: AvatarStep[], playbackId: number): Promise<void> {
    this.state.set('Le professeur parle');
    try {
      for (const step of steps) {
        if (!this.playing || playbackId !== this.playbackId) break;
        await this.avatar()?.play(step);
      }
      if (playbackId === this.playbackId) {
        this.state.set('Terminé');
        this.playing = false;
      }
    } catch {
      if (playbackId === this.playbackId) {
        this.state.set('La synthèse vocale a échoué.');
        this.playing = false;
      }
    }
  }

  private async runAuthAction(
    action: (email: string, password: string) => Promise<void>,
  ): Promise<void> {
    const email = this.authEmail().trim();
    const password = this.authPassword();
    if (!email || password.length < 6) {
      this.authActionError.set(
        'Saisis un e-mail et un mot de passe d’au moins 6 caractères.',
      );
      return;
    }
    if (this.authBusy()) return;

    this.authBusy.set(true);
    this.authActionError.set('');
    try {
      await action(email, password);
      this.authPassword.set('');
    } catch (error) {
      this.authActionError.set(
        error instanceof Error ? error.message : 'L’authentification a échoué.',
      );
    } finally {
      this.authBusy.set(false);
    }
  }
}

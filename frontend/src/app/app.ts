import { HttpClient } from '@angular/common/http';
import { Component, inject, isDevMode, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import type { AvatarStep, SpeechPhraseTiming } from './avatar/avatar.component';
import { AVATAR_CONFIG } from './avatar/avatar.config';
import { AvatarHostComponent } from './avatar/avatar-host.component';
import { BoardTextReveal } from './board/board-text-reveal';
import { BoardAction, BoardComponent, BoardLine, formatBoardMath } from './board/board.component';
import { FirebaseAuthService } from './core/services/auth';
import { RouterOutlet } from '@angular/router';
@Component({
  imports: [FormsModule, AvatarHostComponent, BoardComponent,RouterOutlet],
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
  private readonly boardTextReveal = new BoardTextReveal();
  private progressiveBoardLineIndex: number | null = null;
  private activeStepSpeechWordCount = 0;
  private activeWriteAction: BoardAction | null = null;
  private activeWriteActionApplied = false;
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
    this.finishCurrentBoardStep();
    this.playbackId += 1;
    this.avatar()?.stop();
    this.playing = false;
    this.state.set('Arrêté');
  }

  onSpeechPhraseTiming(timing: SpeechPhraseTiming): void {
    if (this.progressiveBoardLineIndex === null) return;
    this.boardTextReveal.revealPhrase(timing.durationMs, timing.wordCount);
  }

  testAvatarGesture(gestureKey: string): void {
    this.avatar()?.testGesture(gestureKey);
  }

  testAvatarMood(mood: string): void {
    this.avatar()?.testMood(mood);
  }

  applyBoardAction(action: BoardAction | null | undefined): void {
    if (!action) return;
    if (action.type !== 'write') this.finishProgressiveBoardWrite();
    switch (action.type) {
      case 'clear':
        this.boardLines.set([]);
        break;
      case 'write': {
        this.finishProgressiveBoardWrite();
        if (this.activeWriteAction) this.activeWriteActionApplied = true;
        const latex = action.latex;
        if (latex) {
          this.boardLines.update((lines) => [
            ...lines,
            { latex, highlighted: false },
          ]);
          const lineIndex = this.boardLines().length - 1;
          const isProgressive = this.boardTextReveal.start(
            latex,
            this.activeStepSpeechWordCount,
            (visibleText) => this.updateBoardLine(lineIndex, visibleText),
          );
          this.progressiveBoardLineIndex = isProgressive ? lineIndex : null;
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
        this.activeStepSpeechWordCount = countWords(step.speech);
        this.activeWriteAction =
          step.board_action?.type === 'write' ? step.board_action : null;
        this.activeWriteActionApplied = false;
        try {
          await this.avatar()?.play(step);
        } finally {
          this.finishCurrentBoardStep();
        }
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

  private finishCurrentBoardStep(): void {
    if (this.activeWriteAction && !this.activeWriteActionApplied) {
      this.applyBoardAction(this.activeWriteAction);
    }
    this.finishProgressiveBoardWrite();
    this.activeStepSpeechWordCount = 0;
    this.activeWriteAction = null;
    this.activeWriteActionApplied = false;
  }

  private finishProgressiveBoardWrite(): void {
    this.boardTextReveal.complete();
    this.progressiveBoardLineIndex = null;
  }

  private updateBoardLine(index: number, latex: string): void {
    this.boardLines.update((lines) =>
      lines.map((line, lineIndex) =>
        lineIndex === index ? { ...line, latex } : line,
      ),
    );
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

function countWords(text: string): number {
  return text.trim().split(/\s+/u).filter(Boolean).length;
}

import { Component, OnDestroy, inject, signal } from '@angular/core';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import katex from 'katex';

import { AvatarStep, BoardAction } from '../../core/models/chat';
import { Chat } from '../../core/services/chat';
import { Session } from '../../core/services/session';
import { Speech } from '../../core/services/speech';

interface ClassroomTurn {
  id: number;
  role: 'student' | 'teacher';
  message?: string;
  equation?: string;
  imageUrl?: string;
  steps?: AvatarStep[];
  warnings?: string[];
  recognizedLatex?: string | null;
}

interface BoardLine {
  id: number;
  latex: string;
  highlighted: boolean;
}

const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

@Component({
  imports: [MatButtonModule, MatIconModule],
  selector: 'app-classroom',
  styleUrl: './classroom.scss',
  templateUrl: './classroom.html',
})
export class Classroom implements OnDestroy {
  protected readonly session = inject(Session);

  private readonly chat = inject(Chat);
  private readonly speech = inject(Speech);
  private readonly sanitizer = inject(DomSanitizer);

  protected readonly turns = signal<ClassroomTurn[]>([]);
  protected readonly boardLines = signal<BoardLine[]>([]);
  protected readonly message = signal('');
  protected readonly equation = signal('');
  protected readonly selectedImage = signal<File | null>(null);
  protected readonly imagePreview = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly audioError = signal<string | null>(null);
  protected readonly activeTurnId = signal<number | null>(null);
  protected readonly activeStepIndex = signal(-1);

  private nextTurnId = 1;
  private nextBoardLineId = 1;
  private readonly objectUrls: string[] = [];

  async send(event: Event): Promise<void> {
    event.preventDefault();
    if (this.busy()) return;

    const message = this.message().trim();
    const equation = this.equation().trim();
    const image = this.selectedImage();
    if (!message && !equation && !image) return;

    const imageUrl = this.imagePreview() ?? undefined;
    this.turns.update((items) => [
      ...items,
      {
        id: this.nextTurnId++,
        role: 'student',
        message,
        equation,
        imageUrl,
      },
    ]);

    this.message.set('');
    this.equation.set('');
    this.selectedImage.set(null);
    this.imagePreview.set(null);
    this.error.set(null);
    this.audioError.set(null);
    this.busy.set(true);

    try {
      const response = image
        ? await this.chat.sendMultimodal({ message, equation, image })
        : await this.chat.send({ message, equation });

      const teacherTurnId = this.nextTurnId++;
      this.turns.update((items) => [
        ...items,
        {
          id: teacherTurnId,
          role: 'teacher',
          steps: response.steps,
          warnings: response.warnings,
          recognizedLatex: response.perception?.recognized_latex ?? null,
        },
      ]);

      await this.playSteps(teacherTurnId, response.steps);
    } catch (err: unknown) {
      this.error.set(err instanceof Error ? err.message : 'Une erreur est survenue. Réessaie.');
    } finally {
      this.busy.set(false);
    }
  }

  selectImage(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0] ?? null;
    input.value = '';
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      this.error.set('Choisis un fichier image.');
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      this.error.set('La photo ne doit pas dépasser 5 Mo.');
      return;
    }

    const url = URL.createObjectURL(file);
    this.objectUrls.push(url);
    this.selectedImage.set(file);
    this.imagePreview.set(url);
    this.error.set(null);
  }

  removeImage(): void {
    this.selectedImage.set(null);
    this.imagePreview.set(null);
  }

  async replay(turn: ClassroomTurn): Promise<void> {
    if (this.busy() || turn.role !== 'teacher' || !turn.steps?.length) return;
    this.busy.set(true);
    try {
      await this.playSteps(turn.id, turn.steps);
    } finally {
      this.busy.set(false);
    }
  }

  protected renderLatex(latex: string): SafeHtml {
    const html = katex.renderToString(latex, {
      displayMode: true,
      throwOnError: false,
      trust: false,
      strict: 'ignore',
    });

    // KaTeX generates the markup. User-provided text is never bound as HTML.
    return this.sanitizer.bypassSecurityTrustHtml(html);
  }

  protected isActiveStep(turnId: number, index: number): boolean {
    return this.activeTurnId() === turnId && this.activeStepIndex() === index;
  }

  protected trackTurn(_index: number, turn: ClassroomTurn): number {
    return turn.id;
  }

  private async playSteps(turnId: number, steps: AvatarStep[]): Promise<void> {
    this.speech.stop();
    this.audioError.set(null);
    this.activeTurnId.set(turnId);
    this.activeStepIndex.set(-1);

    if (steps.some((step) => Boolean(step.board_action))) {
      this.boardLines.set([]);
    }

    try {
      for (let index = 0; index < steps.length; index++) {
        const step = steps[index];
        this.activeStepIndex.set(index);
        this.applyBoardAction(step.board_action);

        const result = await this.speech.synthesize(step.speech);
        await this.speech.play(result.audio);
      }
    } catch (err: unknown) {
      const detail = err instanceof Error ? err.message : 'Lecture audio impossible.';
      this.audioError.set(`${detail} Le texte reste disponible. Tu peux relancer la lecture.`);
    } finally {
      this.activeTurnId.set(null);
      this.activeStepIndex.set(-1);
    }
  }

  private applyBoardAction(action: BoardAction | null): void {
    if (!action) return;

    switch (action.type) {
      case 'clear':
        this.boardLines.set([]);
        break;
      case 'write':
        if (action.latex) {
          this.boardLines.update((lines) => [
            ...lines,
            { id: this.nextBoardLineId++, latex: action.latex!, highlighted: false },
          ]);
        }
        break;
      case 'highlight':
        if (action.latex) {
          this.boardLines.update((lines) => [
            ...lines,
            { id: this.nextBoardLineId++, latex: action.latex!, highlighted: true },
          ]);
        } else {
          this.boardLines.update((lines) =>
            lines.map((line, index) => ({
              ...line,
              highlighted: index === lines.length - 1,
            })),
          );
        }
        break;
    }
  }

  ngOnDestroy(): void {
    this.speech.stop();
    for (const url of this.objectUrls) URL.revokeObjectURL(url);
  }
}

import { ElementRef, afterNextRender } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Api } from '../../core/services/api';
import { Progress } from '../../core/services/progress';
import type { SkillSummary } from '../../core/models/progress';
import type { QuizQuestionDto } from '../../core/models/quiz';
import { spokenMath } from './spoken-math';
import { classroom } from './room';
interface Paper {
  quiz_id: number;
  topic: string;
  difficulty: string;
  mark: number | null;
  answered: number;
  questions: (QuizQuestionDto & {
    options: string[];
    last_answer: string | null;
    last_score: number | null;
  })[];
}
import { Component, OnDestroy, inject, signal, viewChild } from '@angular/core';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import katex from 'katex';

import type { AvatarStep, BoardAction } from '../../core/models/chat';

import type { SpeechPhraseTiming } from '../../avatar/avatar.component';
import { AvatarHostComponent } from '../../avatar/avatar-host.component';

import { BoardTextReveal } from '../../board/board-text-reveal';
import { formatBoardMath } from '../../board/board.component';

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
  imports: [MatButtonModule, MatIconModule, AvatarHostComponent],
  selector: 'app-classroom',
  styleUrl: './classroom.scss',
  templateUrl: './classroom.html',
})
export class Classroom implements OnDestroy {
  readonly api = inject(Api);
  readonly router = inject(Router);
  readonly progress = inject(Progress);
  readonly tab = signal('learn');
  readonly papers = signal<Paper[]>([]);
  readonly skills = signal<SkillSummary[]>([]);
  readonly current = signal<Paper | null>(null);
  readonly seat = signal(localStorage.getItem('classSeat') || 'B2');
  readonly seats = ['A1', 'A2', 'A3', 'B1', 'B2', 'B3', 'C1', 'C2', 'C3'];
  readonly seating = signal(false);
  readonly zoom = signal(false);
  readonly fallback = signal(false);
  readonly status = signal('');
  readonly caption = signal('');
  readonly source = signal('');
  readonly writing = signal(false);
  readonly draft = signal<Record<number, string>>({});
  readonly done = new Set<number>();
  readonly stage = viewChild.required<ElementRef>('stage');
  readonly board = viewChild.required<ElementRef>('board');
  readonly teacher = viewChild.required<ElementRef>('teacher');
  private room?: ReturnType<typeof classroom>;
  private revision = 0;
  constructor() {
    inject(ActivatedRoute)
      .queryParams.pipe(takeUntilDestroyed())
      .subscribe((p) => {
        this.tab.set(p['tab'] || 'learn');
        this.closePaper();
        this.room?.discussion(this.tab() === 'chat');
        this.seating.set(false);
        this.zoom.set(false);
        if (this.tab() === 'quiz' || this.tab() === 'progress') void this.reload();
      });
    afterNextRender(() => {
      try {
        this.room = classroom(
          this.stage().nativeElement,
          this.board().nativeElement,
          this.teacher().nativeElement,
        );
        this.room.discussion(this.tab() === 'chat');
        this.choose(this.seats.includes(this.seat()) ? this.seat() : 'B2');
      } catch (e) {
        this.fallback.set(true);
        console.error(e);
      }
    });
  }
  choose(s: string) {
    this.seat.set(s);
    localStorage.setItem('classSeat', s);
    this.room?.setSeat(s.charCodeAt(0) - 65, +s[1] - 2);
    this.seating.set(false);
  }
  readonly level = signal<{ code: string; label: string; reason: string } | null>(null);
  readonly levels: Record<string, string> = {
    beginner: 'Débutant',
    intermediate: 'Intermédiaire',
    advanced: 'Avancé',
  };
  readonly count = signal(1);
  readonly notice = signal('');
  async reload() {
    const id = ++this.revision;
    try {
      const list = await this.api.get<Paper[]>(
        '/quiz/library/' + encodeURIComponent(this.session.studentRef()!),
      );
      if (id === this.revision) this.papers.set(list);
      const info = await this.api.get<{ code: string; label: string; reason: string }>(
        '/quiz/level/' + encodeURIComponent(this.session.studentRef()!),
      );
      if (id === this.revision) this.level.set(info);
      if (this.tab() === 'progress') this.skills.set(await this.progress.skills());
    } catch (e) {
      this.error.set(String(e));
    }
  }
  openPaper(p: Paper) {
    if (this.busy()) return;
    this.current.set(p);
    this.draft.set({});
    this.done.clear();
    this.room?.desk(true);
    this.error.set(null);
  }
  closePaper() {
    this.current.set(null);
    this.room?.desk(false);
  }
  answer(id: number, value: string) {
    this.draft.update((d) => ({ ...d, [id]: value }));
  }
  async generate() {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    this.avatar()?.resumeAudio();
    this.notice.set('');
    this.status.set('Préparation de l’épreuve…');
    try {
      const r = await this.chat.send({
        classroomAction: 'generate_exercise',
        message: `Génère ${this.count()} exercices adaptés à mon niveau sur les équations du premier degré.`,
      });
      this.source.set(r.source);
      await this.reload();
      if (!r.exercise) throw Error('Aucun exercice reçu. Vérifie P2.');
      const id = this.nextTurnId++;
      this.notice.set(r.steps[0]?.speech || '');
      this.turns.update((t) => [...t, { id, role: 'teacher', steps: r.steps }]);
      this.status.set('');
      await this.playSteps(id, r.steps);
    } catch (e) {
      this.error.set(String(e));
    } finally {
      this.status.set('');
      this.busy.set(false);
    }
  }
  async grade(p: Paper) {
    if (this.busy()) return;
    if (p.questions.some((q) => !this.draft()[q.question_id]?.trim())) {
      this.error.set('Complète toutes les réponses.');
      return;
    }
    this.avatar()?.resumeAudio();
    this.busy.set(true);
    this.error.set(null);
    const review: AvatarStep[] = [];
    try {
      for (const q of p.questions) {
        if (this.done.has(q.question_id)) continue;
        this.status.set('Correction · ' + q.position + ' / ' + p.questions.length);
        const answer = this.draft()[q.question_id].trim();
        const r = await this.chat.send({
          message: 'Corrige ma réponse et explique mes erreurs.',
          questionId: q.question_id,
          studentAnswer: answer,
        });
        if (!r.evaluation) throw Error('Correction indisponible.');
        this.done.add(q.question_id);
        this.source.set(r.source);
        const check = r.evaluation;
        const steps: AvatarStep[] = [
          {
            speech: 'Question ' + q.position + '. ' + check.feedback,
            gesture: 'point_board',
            emotion: check.correct ? 'happy' : 'encouraging',
            board_action: { type: 'write', latex: q.equation_latex },
          },
        ];
        if (!check.correct) {
          steps.push(...r.steps.filter((s) => s.speech.trim() !== check.feedback.trim()));
          const solution = r.math?.solutions_latex?.join(', ');
          if (solution)
            steps.push({
              speech: 'La réponse attendue est ' + check.expected_solutions.join(' ou ') + '.',
              emotion: 'friendly',
              gesture: 'point_board',
              board_action: { type: 'highlight', latex: 'S=\\{' + solution + '\\}' },
            });
        }
        this.turns.update((t) => [
          ...t,
          {
            id: this.nextTurnId++,
            role: 'student',
            equation: q.equation_latex,
            message: 'Ma réponse : ' + answer,
          },
          { id: this.nextTurnId++, role: 'teacher', steps },
        ]);
        review.push(...steps);
      }
      await this.reload();
      const mark = this.papers().find((x) => x.quiz_id === p.quiz_id)?.mark;
      review.unshift({
        speech:
          mark == null
            ? 'Reprenons les réponses ensemble.'
            : 'Ta note est de ' + mark + ' sur cent.',
        gesture: 'nod',
        emotion: 'friendly',
        board_action: { type: 'clear' },
      });
      this.closePaper();
      this.status.set('');
      await this.router.navigateByUrl('/learn');
      if (!this.destroyed) await this.playSteps(this.nextTurnId++, review);
    } catch (e) {
      this.error.set(String(e));
      await this.reload();
    } finally {
      this.busy.set(false);
      this.status.set('');
    }
  }

  // Services
  protected readonly session = inject(Session);

  private readonly chat = inject(Chat);
  private readonly sanitizer = inject(DomSanitizer);

  // Avatar
  private readonly avatar = viewChild(AvatarHostComponent);

  protected readonly avatarReady = signal<boolean | null>(null);

  // Classroom state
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

  // Board progressive reveal
  private readonly boardTextReveal = new BoardTextReveal();

  private progressiveBoardLineIndex: number | null = null;
  private activeStepSpeechWordCount = 0;
  private activeWriteAction: BoardAction | null = null;
  private activeWriteActionApplied = false;

  // Playback management
  private playbackId = 0;

  // IDs and image URLs
  private nextTurnId = 1;
  private nextBoardLineId = 1;
  private readonly objectUrls: string[] = [];

  // Speech to text
  private readonly speech = inject(Speech);

  protected readonly recording = signal(false);
  protected readonly transcribing = signal(false);
  protected readonly voiceStatus = signal<string | null>(null);

  private mediaRecorder: MediaRecorder | null = null;
  private mediaStream: MediaStream | null = null;
  private audioChunks: Blob[] = [];
  private destroyed = false;
  // ==========================================
  // record
  // ==========================================
  protected async toggleRecording(): Promise<void> {
    if (this.recording()) {
      this.mediaRecorder?.stop();
      return;
    }

    if (this.busy() || this.transcribing()) return;

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      this.voiceStatus.set('Enregistrement audio non disponible.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      const supportedTypes = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/mp4',
        'audio/ogg;codecs=opus',
      ];

      const mimeType = supportedTypes.find((type) => MediaRecorder.isTypeSupported(type));

      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      this.mediaStream = stream;
      this.audioChunks = [];
      this.mediaRecorder = recorder;

      recorder.ondataavailable = (event: BlobEvent) => {
        if (event.data.size > 0) {
          this.audioChunks.push(event.data);
        }
      };

      recorder.onerror = () => {
        this.voiceStatus.set('Erreur pendant l’enregistrement.');
        this.recording.set(false);
        this.stopMicrophoneTracks();
      };

      recorder.onstop = () => {
  console.log('[STT] onstop déclenché');
  console.log('[STT] Chunks:', this.audioChunks.length);

  const actualType =
    recorder.mimeType || this.audioChunks[0]?.type || 'audio/webm';

  const audio = new Blob(this.audioChunks, {
    type: actualType,
  });

  console.log('[STT] MIME:', actualType);
  console.log('[STT] Taille:', audio.size);

  this.audioChunks = [];
  this.mediaRecorder = null;
  this.stopMicrophoneTracks();
  this.recording.set(false);

  if (this.destroyed) return;

  if (!audio.size) {
    console.error('[STT] Blob audio vide');
    this.voiceStatus.set('Aucun son enregistré.');
    return;
  }

  const extension = this.getAudioExtension(actualType);

  console.log('[STT] Appel transcribeRecording');

  void this.transcribeRecording(audio, `recording.${extension}`);
};

      recorder.start();
      this.recording.set(true);
      this.voiceStatus.set('Enregistrement en cours… Clique sur Arrêter quand tu as terminé.');
      this.error.set(null);
    } catch (err: unknown) {
      this.voiceStatus.set(
        err instanceof Error ? err.message : 'Impossible d’accéder au microphone.',
      );
    }
  }

  private async transcribeRecording(audio: Blob, filename: string): Promise<void> {
  console.log('[STT] Audio reçu :', audio.size, audio.type, filename);

  this.transcribing.set(true);
  this.voiceStatus.set('Transcription en cours…');

  try {
    const response = await this.speech.transcribe(audio, filename);
    

    console.log('[STT] Réponse complète :', response);
console.log('[STT] Texte :', response.text);

    const recognizedText = response.text.trim();

    if (!recognizedText) {
      this.voiceStatus.set('Aucune parole reconnue.');
      return;
    }

    this.message.update((current) =>
      [current.trim(), recognizedText].filter(Boolean).join(' ')
    );

    console.log('[STT] Message actualisé :', this.message());

    this.voiceStatus.set('Texte reconnu. Tu peux le corriger puis envoyer.');
  } catch (err: unknown) {
    console.error('[STT] Erreur :', err);
    this.voiceStatus.set(err instanceof Error ? err.message : 'La transcription a échoué.');
  } finally {
    this.transcribing.set(false);
  }
}
  private getAudioExtension(mimeType: string): string {
    const type = mimeType.split(';')[0].toLowerCase();

    if (type === 'audio/mp4') return 'mp4';
    if (type === 'audio/ogg') return 'ogg';
    if (type === 'audio/wav') return 'wav';

    return 'webm';
  }

  private stopMicrophoneTracks(): void {
    this.mediaStream?.getTracks().forEach((track) => track.stop());
    this.mediaStream = null;
  }

  // ==========================================
  // CHAT
  // ==========================================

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
    this.avatar()?.resumeAudio();
    this.voiceStatus.set(null);
    this.message.set('');
    this.equation.set('');
    this.selectedImage.set(null);
    this.imagePreview.set(null);

    this.error.set(null);
    this.audioError.set(null);
    this.busy.set(true);

    try {
      const response = image
        ? await this.chat.sendMultimodal({
            message,
            equation,
            image,
          })
        : await this.chat.send({
            message,
            equation,
          });

      this.source.set(response.source);
      if (response.exercise) void this.reload();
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

  // ==========================================
  // IMAGE UPLOAD
  // ==========================================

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

  // ==========================================
  // PLAYBACK
  // ==========================================

  async replay(turn: ClassroomTurn): Promise<void> {
    if (this.busy() || turn.role !== 'teacher' || !turn.steps?.length) {
      return;
    }

    this.busy.set(true);
    this.avatar()?.resumeAudio();

    try {
      await this.playSteps(turn.id, turn.steps);
    } finally {
      this.busy.set(false);
    }
  }

  private async playSteps(turnId: number, steps: AvatarStep[]): Promise<void> {
    const playbackId = ++this.playbackId;

    this.audioError.set(null);
    this.activeTurnId.set(turnId);
    this.activeStepIndex.set(-1);

    if (steps.some((step) => Boolean(step.board_action))) {
      this.boardLines.set([]);
    }

    try {
      for (let index = 0; index < steps.length; index++) {
        if (playbackId !== this.playbackId) return;

        const step = { ...steps[index], speech: spokenMath(steps[index].speech) };
        this.caption.set(step.speech);

        this.activeStepIndex.set(index);
        this.activeStepSpeechWordCount = countWords(step.speech);

        this.activeWriteAction = step.board_action?.type === 'write' ? step.board_action : null;

        this.activeWriteActionApplied = false;

        try {
          if (this.avatarReady() === false) {
            this.applyBoardAction(step.board_action ?? null);
            await new Promise((r) => setTimeout(r, 1500));
          } else await this.avatar()?.play(step);
        } finally {
          if (playbackId === this.playbackId) {
            this.finishCurrentBoardStep();
          }
        }
      }
    } catch (err: unknown) {
      if (playbackId !== this.playbackId) return;

      const detail = err instanceof Error ? err.message : 'Lecture audio impossible.';

      for (const pending of steps.slice(this.activeStepIndex() + 1))
        this.applyBoardAction(pending.board_action ?? null);
      this.audioError.set(`${detail} Le texte reste disponible. Tu peux relancer la lecture.`);
    } finally {
      if (playbackId === this.playbackId) {
        this.finishCurrentBoardStep();
        this.activeTurnId.set(null);
        this.activeStepIndex.set(-1);
      }
    }
  }

  protected stopPlayback(): void {
    this.finishCurrentBoardStep();

    this.playbackId += 1;

    this.avatar()?.stop();

    this.activeTurnId.set(null);
    this.activeStepIndex.set(-1);
    this.busy.set(false);
  }

  // ==========================================
  // AVATAR EVENTS
  // ==========================================

  protected onSpeechPhraseTiming(timing: SpeechPhraseTiming): void {
    if (this.progressiveBoardLineIndex === null) return;

    this.boardTextReveal.revealPhrase(timing.durationMs, timing.wordCount);
  }

  // ==========================================
  // INTERACTIVE BOARD
  // ==========================================

  protected applyBoardAction(action: BoardAction | null | undefined): void {
    if (!action) return;

    if (action.type !== 'write') {
      this.finishProgressiveBoardWrite();
    }

    switch (action.type) {
      case 'clear':
        this.boardLines.set([]);
        break;

      case 'write': {
        this.finishProgressiveBoardWrite();

        if (this.activeWriteAction) {
          this.activeWriteActionApplied = true;
        }

        const latex = action.latex;

        if (latex) {
          this.boardLines.update((lines) => [
            ...lines,
            {
              id: this.nextBoardLineId++,
              latex,
              highlighted: false,
            },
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

          if (!latex || (lastLine && formatBoardMath(lastLine.latex) === formatBoardMath(latex))) {
            return lines.map((line, index) =>
              index === lastIndex ? { ...line, highlighted: true } : line,
            );
          }

          return [
            ...lines,
            {
              id: this.nextBoardLineId++,
              latex,
              highlighted: true,
            },
          ];
        });

        break;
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
      lines.map((line, lineIndex) => (lineIndex === index ? { ...line, latex } : line)),
    );
  }

  // ==========================================
  // LATEX RENDERING
  // ==========================================

  protected renderLatex(latex: string): SafeHtml {
    const html = katex.renderToString(latex, {
      displayMode: true,
      throwOnError: false,
      trust: false,
      strict: 'ignore',
    });

    return this.sanitizer.bypassSecurityTrustHtml(html);
  }

  // ==========================================
  // TEMPLATE HELPERS
  // ==========================================

  protected isActiveStep(turnId: number, index: number): boolean {
    return this.activeTurnId() === turnId && this.activeStepIndex() === index;
  }

  protected trackTurn(_index: number, turn: ClassroomTurn): number {
    return turn.id;
  }

  // ==========================================
  // CLEANUP
  // ==========================================

  ngOnDestroy(): void {
    this.destroyed = true;
    this.room?.dispose();

    if (this.mediaRecorder?.state === 'recording') {
      this.mediaRecorder.stop();
    }

    this.stopMicrophoneTracks();
    this.playbackId += 1;

    this.avatar()?.stop();
    this.boardTextReveal.complete();

    for (const url of this.objectUrls) {
      URL.revokeObjectURL(url);
    }
  }
}

// ==========================================
// HELPERS
// ==========================================

function countWords(text: string): number {
  return text.trim().split(/\s+/u).filter(Boolean).length;
}

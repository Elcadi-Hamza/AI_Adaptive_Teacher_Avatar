import {
  Component,
  ElementRef,
  NgZone,
  OnDestroy,
  afterNextRender,
  inject,
  output,
  viewChild,
} from '@angular/core';
import type { AvatarStep as SharedAvatarStep } from '../core/models/chat';
import { TalkingHead } from '@met4citizen/talkinghead';
import { LipsyncFr } from '@met4citizen/talkinghead/modules/lipsync-fr.mjs';
import { AVATAR_CONFIG as cfg } from './avatar.config';
import { loadAvatarWithFallback } from './avatar-model-loader';
import { SpeechPlayback, type SpeechAudio } from './speech-playback';
import { splitSpeechIntoPhrases } from './speech-phrases';
import { synthesizeSpeechPhrase } from './speech-tts';

// export interface AvatarStep {
//   speech: string;
//   emotion?: string;
//   gesture?: string;
//   board_action?: {
//     type: 'write' | 'highlight' | 'clear';
//     latex?: string | null;
//   } | null;
// }
export type AvatarStep = SharedAvatarStep;

export interface SpeechPhraseTiming {
  durationMs: number;
  wordCount: number;
}

@Component({
  selector: 'app-avatar',
  template: '<div #host class="avatar-host"></div>',
  styles: `
    :host { display: block; width: 100%; height: 100%; min-height: 320px; }
    .avatar-host { width: 100%; height: 100%; min-height: 320px; }
  `,
})
export class AvatarComponent implements OnDestroy {
  private readonly host = viewChild.required<ElementRef<HTMLElement>>('host');
  private readonly zone = inject(NgZone);
  private readonly speechPlayback = new SpeechPlayback();
  private head: any;
  private activePlayback?: AbortController;
  private destroyed = false;
  private markReady!: () => void;
  private readonly ready = new Promise<void>((resolve) => {
    this.markReady = resolve;
  });

  readonly boardAction = output<AvatarStep['board_action']>();
  readonly readyChange = output<boolean>();
  readonly speechPhraseTiming = output<SpeechPhraseTiming>();

  constructor() {
    afterNextRender(() => this.zone.runOutsideAngular(() => void this.init()));
  }

  private async init(): Promise<void> {
    try {
      this.head = new TalkingHead(this.host().nativeElement, {
        ttsEndpoint: cfg.ttsEndpoint,
        lipsyncModules: [],
        cameraView: cfg.view,
        modelMovementFactor: cfg.modelMovementFactor,
        avatarSpeakingHeadMove: cfg.avatarSpeakingHeadMove,
        avatarSpeakingEyeContact: cfg.avatarSpeakingEyeContact,
        avatarIdleEyeContact: cfg.avatarIdleEyeContact,
      });
      if (!cfg.speakWithHands) this.head.speakWithHands = () => {};
      this.head.lipsync['fr'] = new LipsyncFr();
      await loadAvatarWithFallback((model) =>
        this.head.showAvatar({
          ...model,
          avatarMood: cfg.defaultMood,
          lipsyncLang: 'fr',
          ttsLang: 'fr-FR',
          ttsVoice: cfg.voice,
          ttsRate: cfg.rate,
          ttsPitch: cfg.pitch,
        }),
      );
      if (this.destroyed) {
        this.head.dispose();
        return;
      }
      this.markReady();
      this.zone.run(() => this.readyChange.emit(true));
    } catch (error) {
      console.error('Avatar unavailable:', error);
      this.head?.dispose();
      this.head = null;
      this.markReady();
      if (!this.destroyed) this.zone.run(() => this.readyChange.emit(false));
    }
  }
  resumeAudio(): void {
    const audioContext = this.head?.audioCtx as AudioContext | undefined;
    if (audioContext?.state === 'suspended') {
      void audioContext.resume().catch((error: unknown) => {
        console.warn('Unable to resume avatar audio:', error);
      });
    }
  }

  async play(step: AvatarStep): Promise<void> {
    const controller = new AbortController();
    this.activePlayback = controller;

    try {
      await this.ready;
      if (this.destroyed || controller.signal.aborted || !this.head) return;

      const onFirstPhrase = (): void => {
        if (this.destroyed || controller.signal.aborted) return;
        const mood = cfg.emotions[step.emotion ?? ''] ?? cfg.defaultMood;
        this.head.setMood(mood);
        this.head.lookAtCamera(500);
        this.head.speakWithHands();
        this.playConfiguredGesture(step.gesture ?? '');
        if (step.board_action) {
          this.zone.run(() => this.boardAction.emit(step.board_action));
        }
      };

      if (cfg.muted) {
        onFirstPhrase();
        return;
      }

      await this.head.audioCtx.resume();
      if (controller.signal.aborted) return;

      await this.speechPlayback.play(
        splitSpeechIntoPhrases(step.speech),
        controller.signal,
        (phrase, signal) =>
          synthesizeSpeechPhrase(
            phrase,
            signal,
            this.head.audioCtx,
          ),
        (speech, signal) => {
          this.zone.run(() =>
            this.speechPhraseTiming.emit({
              durationMs: speech.audio.duration * 1000,
              wordCount: speech.words.length,
            }),
          );
          return this.playPreparedSpeech(speech, signal);
        },
        onFirstPhrase,
      );
    } catch (error) {
      if (controller.signal.aborted || this.destroyed) return;
      controller.abort();
      throw new Error('La synthèse vocale a échoué.', { cause: error });
    } finally {
      if (this.activePlayback === controller) {
        this.activePlayback = undefined;
      }
    }
  }

  testGesture(gestureKey: string): void {
    this.playConfiguredGesture(gestureKey);
  }

  testMood(mood: string): void {
    if (this.head) this.head.setMood(mood);
  }

  stop(): void {
    this.activePlayback?.abort();
    this.activePlayback = undefined;
    this.head?.stopSpeaking();
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    this.stop();
    this.head?.dispose();
  }

  private playConfiguredGesture(gestureKey: string): void {
    const gesture = cfg.gestures[gestureKey];
    if (!this.head || !gesture) return;
    this.head.playGesture(
      gesture.name,
      cfg.gestureDurationSeconds,
      gesture.mirror,
    );
  }

  private playPreparedSpeech(speech: SpeechAudio, signal: AbortSignal): Promise<void> {
    if (signal.aborted) return Promise.resolve();

    return new Promise<void>((resolve, reject) => {
      const finish = (): void => {
        signal.removeEventListener('abort', finish);
        resolve();
      };
      signal.addEventListener('abort', finish, { once: true });

      try {
        this.head.resetLips();
        this.head.speakAudio(
          {
            audio: speech.audio,
            words: speech.words,
            wtimes: speech.wtimes,
            wdurations: speech.wdurations,
          },
          { lipsyncLang: 'fr', isRaw: true },
        );
        this.head.speakMarker(finish);
      } catch (error) {
        signal.removeEventListener('abort', finish);
        reject(error);
      }
    });
  }
}

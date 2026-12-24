import { Component, ElementRef, OnDestroy, afterNextRender, inject, NgZone, output, viewChild } from '@angular/core';
import { TalkingHead } from '@met4citizen/talkinghead';
import { LipsyncFr } from '@met4citizen/talkinghead/modules/lipsync-fr.mjs';
import { AVATAR_CONFIG as cfg } from './avatar.config';

export interface AvatarStep {
  speech: string;
  emotion?: string;
  gesture?: string;
  board_action?: unknown;
}

@Component({
  selector: 'app-avatar',
  template: '<div #host style="width:100%;height:100%"></div>',
  styles: ':host { display:block; width:100%; height:500px }',
})
export class AvatarComponent implements OnDestroy {
  private host = viewChild.required<ElementRef<HTMLElement>>('host');
  private zone = inject(NgZone);
  private head: any;
  private pending?: () => void;
  private destroyed = false;
  private markReady!: () => void;
  private ready = new Promise<void>((r) => (this.markReady = r));

  readonly boardAction = output<unknown>();

  constructor() {
    afterNextRender(() => this.zone.runOutsideAngular(() => this.init()));
  }

  private async init() {
    this.head = new TalkingHead(this.host().nativeElement, {
      ttsEndpoint: cfg.ttsEndpoint,
      lipsyncModules: [],
      cameraView: cfg.view,
    });
    this.head.lipsync['fr'] = new LipsyncFr();
    await this.head.showAvatar({
      url: cfg.modelUrl, body: cfg.body, avatarMood: cfg.defaultMood,
      lipsyncLang: 'fr', ttsLang: 'fr-FR', ttsVoice: cfg.voice,
      ttsRate: cfg.rate, ttsPitch: cfg.pitch,
    });
    if (this.destroyed) return this.head.dispose();
    this.markReady();
  }

  /** Joue une étape ; la promesse se résout à la fin. À appeler après un clic (audio). */
  async play(step: AvatarStep): Promise<void> {
    await this.ready;
    await this.head.audioCtx.resume();
    return new Promise<void>((resolve) => {
      this.pending = resolve;
      this.head.speakMarker(() => {
        this.head.setMood(cfg.emotions[step.emotion ?? ''] ?? cfg.defaultMood);
        const gesture = cfg.gestures[step.gesture ?? ''];
        if (gesture) this.head.playGesture(gesture, 3);
        if (step.board_action) this.zone.run(() => this.boardAction.emit(step.board_action));
      });
      this.head.speakText(step.speech, { avatarMute: cfg.muted });
      this.head.speakMarker(() => this.zone.run(resolve));
    });
  }

  stop() {
    this.head?.stopSpeaking();
    this.pending?.();
  }

  ngOnDestroy() {
    this.destroyed = true;
    this.stop();
    this.head?.dispose();
  }
}

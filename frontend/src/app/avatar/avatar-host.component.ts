import {
  Component,
  EnvironmentInjector,
  NgZone,
  OnDestroy,
  ViewContainerRef,
  afterNextRender,
  inject,
  output,
  viewChild,
} from '@angular/core';
import type { AvatarStep, SpeechPhraseTiming } from './avatar.component';

@Component({
  selector: 'app-avatar-host',
  template: '<ng-template #container></ng-template>',
})
export class AvatarHostComponent implements OnDestroy {
  private readonly viewContainer = viewChild.required('container', { read: ViewContainerRef });
  private readonly environmentInjector = inject(EnvironmentInjector);
  private readonly zone = inject(NgZone);
  private instance: {
    play(step: AvatarStep): Promise<void>;
    resumeAudio(): void;
    testGesture(gestureKey: string): void;
    testMood(mood: string): void;
    stop(): void;
  } | null = null;
  private destroyed = false;
  private markReady!: () => void;
  private readonly ready = new Promise<void>((resolve) => {
    this.markReady = resolve;
  });

  readonly boardAction = output<AvatarStep['board_action']>();
  readonly readyChange = output<boolean>();
  readonly speechPhraseTiming = output<SpeechPhraseTiming>();

  constructor() {
    afterNextRender(() => this.loadAvatar());
  }

  private async loadAvatar(): Promise<void> {
    try {
      const { AvatarComponent } = await import('./avatar.component');
      if (this.destroyed) return;
      const ref = this.viewContainer().createComponent(AvatarComponent, {
        environmentInjector: this.environmentInjector,
      });
      this.instance = ref.instance;
      ref.instance.boardAction.subscribe((action) =>
        this.zone.run(() => this.boardAction.emit(action)),
      );
      ref.instance.readyChange.subscribe((ready) =>
        this.zone.run(() => this.readyChange.emit(ready)),
      );
      ref.instance.speechPhraseTiming.subscribe((timing) =>
        this.zone.run(() => this.speechPhraseTiming.emit(timing)),
      );
    } catch (error) {
      console.error('Avatar unavailable:', error);
      this.readyChange.emit(false);
    } finally {
      this.markReady();
    }
  }

  async play(step: AvatarStep): Promise<void> {
    await this.ready;
    if (!this.destroyed) await this.instance?.play(step);
  }
  resumeAudio(): void {
    this.instance?.resumeAudio();
  }

  testGesture(gestureKey: string): void {
    this.instance?.testGesture(gestureKey);
  }

  testMood(mood: string): void {
    this.instance?.testMood(mood);
  }

  stop(): void {
    this.instance?.stop();
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    this.stop();
  }
}

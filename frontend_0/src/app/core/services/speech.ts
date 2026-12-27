import { Service, inject } from '@angular/core';

import { SttResponse, TtsResult } from '../models/speech';
import { Api } from './api';

@Service()
export class Speech {
  private readonly api = inject(Api);
  private current: HTMLAudioElement | null = null;

  /** Voice -> French text (P1 Whisper). */
  transcribe(audio: Blob, filename = 'recording.wav'): Promise<SttResponse> {
    const form = new FormData();
    form.append('file', audio, filename);
    return this.api.postForm<SttResponse>('/speech/stt', form);
  }

  /** Text -> WAV audio (P1 Piper). */
  async synthesize(text: string): Promise<TtsResult> {
    const response = await this.api.postBlob('/speech/tts', { text });
    const num = (name: string): number | null => {
      const value = parseFloat(response.headers.get(name) ?? '');
      return Number.isFinite(value) ? value : null;
    };
    return {
      audio: response.body as Blob,
      sampleRate: num('X-Sample-Rate'),
      durationS: num('X-Audio-Duration'),
      synthesisTimeS: num('X-Synthesis-Time'),
    };
  }

  /** Plays a WAV blob; resolves when it ends (or is stopped). */
  play(audio: Blob): Promise<void> {
    this.stop();
    const url = URL.createObjectURL(audio);
    const element = new Audio(url);
    this.current = element;
    return new Promise<void>((resolve, reject) => {
      const done = () => {
        URL.revokeObjectURL(url);
        if (this.current === element) this.current = null;
      };
      element.onended = () => {
        done();
        resolve();
      };
      element.onerror = () => {
        done();
        reject(new Error('Lecture audio impossible.'));
      };
      element.play().catch((e) => {
        done();
        reject(e);
      });
    });
  }

  stop(): void {
    this.current?.pause();
    this.current = null;
  }
}

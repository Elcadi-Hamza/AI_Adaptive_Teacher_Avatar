export interface SpeechAudio {
  audio: AudioBuffer;
  words: string[];
  wtimes: number[];
  wdurations: number[];
}

export type SpeechSynthesizer = (phrase: string, signal: AbortSignal) => Promise<SpeechAudio>;

export type SpeechPlayer = (speech: SpeechAudio, signal: AbortSignal) => Promise<void>;

const MAX_CACHED_PHRASES = 50;
const MAX_PARALLEL_SYNTHESIS = 2;

export class SpeechPlayback {
  private readonly cache = new Map<string, SpeechAudio>();
  private readonly inFlight = new Map<string, Promise<SpeechAudio>>();

  async play(
    phrases: string[],
    signal: AbortSignal,
    synthesize: SpeechSynthesizer,
    playPhrase: SpeechPlayer,
    onFirstPhrase: () => void,
  ): Promise<void> {
    if (!phrases.length) {
      if (!signal.aborted) onFirstPhrase();
      return;
    }

    const pending = new Map<number, Promise<SpeechAudio>>();
    const schedule = (index: number): void => {
      if (index >= phrases.length || signal.aborted) return;
      const request = this.load(phrases[index], signal, synthesize);
      pending.set(index, request);
      void request.catch(() => undefined);
    };

    for (let index = 0; index < MAX_PARALLEL_SYNTHESIS; index += 1) {
      schedule(index);
    }

    for (let index = 0; index < phrases.length; index += 1) {
      if (signal.aborted) return;
      let speech: SpeechAudio;
      try {
        speech = await pending.get(index)!;
      } catch (error) {
        if (signal.aborted) return;
        throw error;
      }
      if (signal.aborted) return;

      if (index === 0) onFirstPhrase();
      await playPhrase(speech, signal);
      pending.delete(index);
      schedule(index + MAX_PARALLEL_SYNTHESIS);
    }
  }

  private load(
    phrase: string,
    signal: AbortSignal,
    synthesize: SpeechSynthesizer,
  ): Promise<SpeechAudio> {
    const cached = this.cache.get(phrase);
    if (cached) {
      this.cache.delete(phrase);
      this.cache.set(phrase, cached);
      return Promise.resolve(cached);
    }

    const existing = this.inFlight.get(phrase);
    if (existing) return existing;

    const request = synthesize(phrase, signal)
      .then((speech) => {
        this.cache.set(phrase, speech);
        while (this.cache.size > MAX_CACHED_PHRASES) {
          const oldest = this.cache.keys().next().value;
          if (oldest === undefined) break;
          this.cache.delete(oldest);
        }
        return speech;
      })
      .finally(() => {
        if (this.inFlight.get(phrase) === request) {
          this.inFlight.delete(phrase);
        }
      });

    this.inFlight.set(phrase, request);
    return request;
  }
}

import { SpeechPlayback, type SpeechAudio } from './speech-playback';

function speech(duration = 1): SpeechAudio {
  return {
    audio: { duration } as AudioBuffer,
    words: ['Bonjour'],
    wtimes: [0],
    wdurations: [duration * 1000],
  };
}

describe('SpeechPlayback', () => {
  it('preloads at most two phrases and starts the first before the second is ready', async () => {
    const playback = new SpeechPlayback();
    const requests: Array<(value: SpeechAudio) => void> = [];
    const played: SpeechAudio[] = [];
    const finishPlayback: Array<() => void> = [];
    const synthesize = vi.fn(() => new Promise<SpeechAudio>((resolve) => requests.push(resolve)));
    const playPhrase = vi.fn(
      (audio: SpeechAudio) =>
        new Promise<void>((resolve) => {
          played.push(audio);
          finishPlayback.push(resolve);
        }),
    );
    const onFirstPhrase = vi.fn();

    const run = playback.play(
      ['phrase un', 'phrase deux', 'phrase trois'],
      new AbortController().signal,
      synthesize,
      playPhrase,
      onFirstPhrase,
    );

    expect(synthesize).toHaveBeenCalledTimes(2);
    requests[0](speech());
    await vi.waitFor(() => expect(played).toHaveLength(1));
    expect(onFirstPhrase).toHaveBeenCalledOnce();
    expect(synthesize).toHaveBeenCalledTimes(2);

    finishPlayback[0]();
    await vi.waitFor(() => expect(synthesize).toHaveBeenCalledTimes(3));
    requests[1](speech());
    await vi.waitFor(() => expect(played).toHaveLength(2));
    finishPlayback[1]();
    requests[2](speech());
    await vi.waitFor(() => expect(played).toHaveLength(3));
    finishPlayback[2]();
    await run;

    expect(played).toHaveLength(3);
  });

  it('plays phrases in order even when the second synthesis finishes first', async () => {
    const playback = new SpeechPlayback();
    const requests: Array<(value: SpeechAudio) => void> = [];
    const played: SpeechAudio[] = [];
    const run = playback.play(
      ['première', 'deuxième'],
      new AbortController().signal,
      () => new Promise<SpeechAudio>((resolve) => requests.push(resolve)),
      async (audio) => {
        played.push(audio);
      },
      () => {},
    );

    requests[1](speech(2));
    await Promise.resolve();
    expect(played).toEqual([]);
    requests[0](speech(1));
    await run;
    expect(played.map(({ audio }) => audio.duration)).toEqual([1, 2]);
  });

  it('reuses synthesized audio for identical phrases', async () => {
    const playback = new SpeechPlayback();
    const synthesize = vi.fn(async () => speech());
    const run = async (): Promise<void> =>
      playback.play(
        ['même phrase'],
        new AbortController().signal,
        synthesize,
        async () => {},
        () => {},
      );

    await run();
    await run();

    expect(synthesize).toHaveBeenCalledOnce();
  });

  it('cancels pending syntheses without starting playback', async () => {
    const playback = new SpeechPlayback();
    const controller = new AbortController();
    const synthesize = vi.fn(
      (_phrase: string, signal: AbortSignal) =>
        new Promise<SpeechAudio>((_resolve, reject) => {
          signal.addEventListener(
            'abort',
            () => reject(new DOMException('Aborted', 'AbortError')),
            { once: true },
          );
        }),
    );
    const playPhrase = vi.fn();
    const run = playback.play(
      ['première', 'deuxième', 'troisième'],
      controller.signal,
      synthesize,
      playPhrase,
      () => {},
    );

    controller.abort();
    await expect(run).resolves.toBeUndefined();
    expect(playPhrase).not.toHaveBeenCalled();
  });

  it('propagates synthesis failures to the caller', async () => {
    const playback = new SpeechPlayback();
    await expect(
      playback.play(
        ['phrase'],
        new AbortController().signal,
        async () => {
          throw new Error('TTS failed');
        },
        async () => {},
        () => {},
      ),
    ).rejects.toThrow('TTS failed');
  });
});

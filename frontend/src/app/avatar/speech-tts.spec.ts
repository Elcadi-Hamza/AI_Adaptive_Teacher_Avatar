import { createSpeechTtsPayload, synthesizeSpeechPhrase } from './speech-tts';

function okResponse(): Response {
  return new Response(
    JSON.stringify({
      audioContent: 'YQ==',
      timepoints: [
        { markName: '0', timeSeconds: 0 },
        { markName: '1', timeSeconds: 0.4 },
      ],
    }),
    { status: 200 },
  );
}

function fakeAudioContext(duration = 1.2): AudioContext {
  return {
    decodeAudioData: vi.fn(async () => ({ duration }) as AudioBuffer),
  } as unknown as AudioContext;
}

describe('speech TTS client', () => {
  it('builds escaped SSML with one mark per word', () => {
    const { payload, words } = createSpeechTtsPayload(`L'été <est> beau & doux.`);

    expect(words).toEqual(["L'été", '<est>', 'beau', '&', 'doux.']);
    expect(payload.input.ssml).toBe(
      '<speak><mark name="0"/>L&apos;été <mark name="1"/>&lt;est&gt; ' +
        '<mark name="2"/>beau <mark name="3"/>&amp; ' +
        '<mark name="4"/>doux.</speak>',
    );
  });

  it('sends authenticated requests and converts timepoints for TalkingHead', async () => {
    const fetchImpl = vi.fn<typeof fetch>(async () => okResponse());
    const audioContext = fakeAudioContext();
    const log = vi.spyOn(console, 'info').mockImplementation(() => {});

    const result = await synthesizeSpeechPhrase(
      'Bonjour professeur.',
      new AbortController().signal,
      async () => 'test-id-token',
      audioContext,
      { fetchImpl },
    );

    expect(fetchImpl).toHaveBeenCalledOnce();
    const [, init] = fetchImpl.mock.calls[0];
    expect(init?.headers).toMatchObject({
      Authorization: 'Bearer test-id-token',
    });
    expect(JSON.parse(String(init?.body)).input.ssml).toBe(
      '<speak><mark name="0"/>Bonjour <mark name="1"/>professeur.</speak>',
    );
    expect(result.words).toEqual(['Bonjour', 'professeur.']);
    expect(result.wtimes).toEqual([0, 400]);
    expect(result.wdurations).toEqual([400, 800]);
    expect(log).toHaveBeenCalledWith(
      'Avatar TTS synthesis completed',
      expect.objectContaining({ durationMs: expect.any(Number) }),
    );
    expect(JSON.stringify(log.mock.calls)).not.toContain('Bonjour');
    log.mockRestore();
  });

  it('retries once after HTTP 502 and then succeeds', async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(new Response('', { status: 502 }))
      .mockResolvedValueOnce(okResponse());

    const result = await synthesizeSpeechPhrase(
      'Bonjour professeur.',
      new AbortController().signal,
      async () => 'token',
      fakeAudioContext(),
      { fetchImpl, retryDelayMs: 0 },
    );

    expect(fetchImpl).toHaveBeenCalledTimes(2);
    expect(result.words).toHaveLength(2);
  });

  it('fails after the single retry also returns 502', async () => {
    const fetchImpl = vi.fn(async () => new Response('', { status: 502 }));

    await expect(
      synthesizeSpeechPhrase(
        'Bonjour professeur.',
        new AbortController().signal,
        async () => 'token',
        fakeAudioContext(),
        { fetchImpl, retryDelayMs: 0 },
      ),
    ).rejects.toThrow('HTTP 502');
    expect(fetchImpl).toHaveBeenCalledTimes(2);
  });

  it('aborts a request at its configured timeout without retrying', async () => {
    const fetchImpl = vi.fn(
      (_input: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener(
            'abort',
            () => reject(new DOMException('Aborted', 'AbortError')),
            { once: true },
          );
        }),
    );

    await expect(
      synthesizeSpeechPhrase(
        'Bonjour professeur.',
        new AbortController().signal,
        async () => 'token',
        fakeAudioContext(),
        { fetchImpl, requestTimeoutMs: 5 },
      ),
    ).rejects.toThrow('délai maximal');
    expect(fetchImpl).toHaveBeenCalledOnce();
  });

  it('propagates cancellation to the active HTTP request', async () => {
    const controller = new AbortController();
    const fetchImpl = vi.fn(
      (_input: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener(
            'abort',
            () => reject(new DOMException('Aborted', 'AbortError')),
            { once: true },
          );
        }),
    );
    const request = synthesizeSpeechPhrase(
      'Bonjour professeur.',
      controller.signal,
      async () => 'token',
      fakeAudioContext(),
      { fetchImpl },
    );

    await vi.waitFor(() => expect(fetchImpl).toHaveBeenCalledOnce());
    controller.abort();
    await expect(request).rejects.toHaveProperty('name', 'AbortError');
    expect(fetchImpl).toHaveBeenCalledOnce();
  });
});

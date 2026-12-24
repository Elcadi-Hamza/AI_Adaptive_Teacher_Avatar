import { AVATAR_CONFIG as cfg } from './avatar.config';
import type { SpeechAudio } from './speech-playback';

const REQUEST_TIMEOUT_MS = 45_000;
const RETRY_DELAY_MS = 500;

interface TtsTimepoint {
  markName: string;
  timeSeconds: number;
}

interface TtsResponse {
  audioContent?: string;
  timepoints?: TtsTimepoint[];
}

interface TtsPayload {
  input: { ssml: string };
  voice: { languageCode: string; name: string };
  audioConfig: {
    audioEncoding: 'MP3';
    speakingRate: number;
    pitch: number;
    volumeGainDb: number;
  };
  enableTimePointing: [1];
}

export interface SpeechTtsOptions {
  fetchImpl?: typeof fetch;
  retryDelayMs?: number;
  requestTimeoutMs?: number;
}

function escapeXml(text: string): string {
  return text
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&apos;');
}

export function createSpeechTtsPayload(phrase: string): {
  payload: TtsPayload;
  words: string[];
} {
  const words = phrase.trim().split(/\s+/u).filter(Boolean);
  const markedWords = words
    .map((word, index) => `<mark name="${index}"/>${escapeXml(word)}`)
    .join(' ');

  return {
    words,
    payload: {
      input: { ssml: `<speak>${markedWords}</speak>` },
      voice: { languageCode: 'fr-FR', name: cfg.voice },
      audioConfig: {
        audioEncoding: 'MP3',
        speakingRate: cfg.rate,
        pitch: cfg.pitch,
        volumeGainDb: 0,
      },
      enableTimePointing: [1],
    },
  };
}

function abortError(): DOMException {
  return new DOMException('The operation was aborted.', 'AbortError');
}

function delay(milliseconds: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(abortError());
      return;
    }

    const timeout = setTimeout(() => {
      signal.removeEventListener('abort', onAbort);
      resolve();
    }, milliseconds);
    const onAbort = (): void => {
      clearTimeout(timeout);
      signal.removeEventListener('abort', onAbort);
      reject(abortError());
    };
    signal.addEventListener('abort', onAbort, { once: true });
  });
}

async function fetchWithTimeout(
  fetchImpl: typeof fetch,
  url: string,
  init: RequestInit,
  parentSignal: AbortSignal,
  timeoutMs: number,
): Promise<{ response: Response; result?: TtsResponse }> {
  const controller = new AbortController();
  const abortParent = (): void => controller.abort();
  if (parentSignal.aborted) throw abortError();
  parentSignal.addEventListener('abort', abortParent, { once: true });

  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetchImpl(url, {
      ...init,
      signal: controller.signal,
    });
    const result = response.ok ? ((await response.json()) as TtsResponse) : undefined;
    return { response, result };
  } catch (error) {
    if (timedOut) throw new Error('La synthèse vocale a dépassé le délai maximal.');
    throw error;
  } finally {
    clearTimeout(timeout);
    parentSignal.removeEventListener('abort', abortParent);
  }
}

export async function synthesizeSpeechPhrase(
  phrase: string,
  signal: AbortSignal,
  getIdToken: () => Promise<string>,
  audioContext: AudioContext,
  options: SpeechTtsOptions = {},
): Promise<SpeechAudio> {
  const startedAt = performance.now();
  const fetchImpl = options.fetchImpl ?? fetch;
  const retryDelayMs = options.retryDelayMs ?? RETRY_DELAY_MS;
  const requestTimeoutMs = options.requestTimeoutMs ?? REQUEST_TIMEOUT_MS;
  const { payload, words } = createSpeechTtsPayload(phrase);

  try {
    const token = await getIdToken();
    for (let attempt = 0; attempt < 2; attempt += 1) {
      if (signal.aborted) throw abortError();
      const { response, result } = await fetchWithTimeout(
        fetchImpl,
        cfg.ttsEndpoint,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json; charset=utf-8',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify(payload),
        },
        signal,
        requestTimeoutMs,
      );

      if (response.status === 502 && attempt === 0) {
        await delay(retryDelayMs, signal);
        continue;
      }
      if (!response.ok) {
        throw new Error(`La synthèse vocale a échoué (HTTP ${response.status}).`);
      }

      if (!result || typeof result.audioContent !== 'string' || !Array.isArray(result.timepoints)) {
        throw new Error('La réponse de synthèse vocale est invalide.');
      }

      const timepoints = new Map(
        result.timepoints.map((point) => [point.markName, point.timeSeconds]),
      );
      const wtimes = words.map((_, index) => {
        const time = timepoints.get(String(index));
        if (typeof time !== 'number' || !Number.isFinite(time) || time < 0) {
          throw new Error('Les repères temporels de la synthèse sont invalides.');
        }
        return time * 1000;
      });

      const binary = atob(result.audioContent);
      const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
      const audio = await audioContext.decodeAudioData(bytes.buffer);
      const wdurations = wtimes.map((time, index) => {
        const end = wtimes[index + 1] ?? audio.duration * 1000;
        return Math.max(0, end - time);
      });

      return { audio, words, wtimes, wdurations };
    }

    throw new Error('La synthèse vocale a échoué après une nouvelle tentative.');
  } finally {
    console.info('Avatar TTS synthesis completed', {
      durationMs: Math.round(performance.now() - startedAt),
    });
  }
}

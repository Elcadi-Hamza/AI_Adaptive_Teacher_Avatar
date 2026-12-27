export interface SttResponse {
  text: string;
  language: string | null;
  audio_duration_s: number | null;
  inference_time_s: number | null;
  real_time_factor: number | null;
}

export interface TtsResult {
  audio: Blob;
  sampleRate: number | null;
  durationS: number | null;
  synthesisTimeS: number | null;
}

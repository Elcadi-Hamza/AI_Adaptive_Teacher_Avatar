/** Single source of truth for the P4 avatar integration. */
export const AVATAR_CONFIG = {
  modelUrl: '/avatars/prof.glb',
  body: 'F' as 'F' | 'M',
  view: 'mid' as 'full' | 'mid' | 'upper' | 'head',
  ttsEndpoint: '/api/tts',
  voice: 'fr-FR-YvetteNeural',
  rate: 1.0,
  pitch: 0,
  muted: false,
  defaultMood: 'neutral',

  // P3 values are converted only through this mapping.
  emotions: {
    neutral: 'neutral',
    friendly: 'happy',
    happy: 'happy',
    encouraging: 'happy',
    concerned: 'sad',
  } as Record<string, string>,

  gestures: {
    point_board: 'index',
    explain: 'side',
    nod: 'yes',
  } as Record<string, string>,

  // Placeholder MPFB model: Avaturn-specific retarget/baseline intentionally omitted.
  retarget: null,
  baseline: null,
} as const;

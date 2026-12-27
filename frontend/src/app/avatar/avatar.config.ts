/** Single source of truth for the P4 avatar integration. */
const AVATURN_MODEL = {
  url: '/avatars/avaturn.glb',
  body: 'F' as const,
  retarget: {
    Hips: { y: 0.03 },
    Spine: { y: 0.02 },
    Spine1: { y: 0.02, z: 0.01 },
    Spine2: { y: 0.02, z: 0.01 },
    Neck: { z: 0.02, y: 0.01 },
    Head: { z: 0.02 },
    LeftShoulder: { rx: -0.5 },
    RightShoulder: { rx: -0.5 },
    scaleToHipsLevel: 1.0,
  },
  baseline: {
    headRotateX: -0.05,
    eyeBlinkLeft: 0.15,
    eyeBlinkRight: 0.15,
  },
} as const;

const MPFB_FALLBACK_MODEL = {
  url: '/avatars/prof.glb',
  body: 'F' as const,
  retarget: null,
  baseline: null,
} as const;

const AVATAR_GESTURES: Record<string, { name: string; mirror: boolean }> = {
  point_board: { name: 'index', mirror: false },
  explain: { name: 'side', mirror: false },
  nod: { name: 'yes', mirror: false },
};

export const AVATAR_CONFIG = {
  model: AVATURN_MODEL,
  fallbackModel: MPFB_FALLBACK_MODEL,
  view: 'full' as 'full' | 'mid' | 'upper' | 'head',
  ttsEndpoint: 'http://127.0.0.1:8000/api/tts',
  voice: 'fr-FR-YvetteNeural',
  rate: 1.0,
  pitch: 0,
  muted: false,
  speakWithHands: false,
  modelMovementFactor: 0.6,
  avatarSpeakingHeadMove: 0.3,
  avatarSpeakingEyeContact: 0.8,
  avatarIdleEyeContact: 0.5,
  gestureDurationSeconds: 2.5,
  defaultMood: 'neutral',

  // P3 values are converted only through this mapping.
  emotions: {
    neutral: 'neutral',
    friendly: 'happy',
    happy: 'happy',
    encouraging: 'happy',
    concerned: 'sad',
  } as Record<string, string>,

  gestures: AVATAR_GESTURES,
} as const;

/** Tous les réglages de l'avatar sont ici. */
export const AVATAR_CONFIG = {
  modelUrl: 'avatars/mpfb.glb',
  body: 'F' as 'F' | 'M',
  view: 'mid' as 'full' | 'mid' | 'upper' | 'head',
  ttsEndpoint: '/api/tts',
  voice: 'fr-FR-Standard-A',
  rate: 1.0,               // vitesse de la voix
  pitch: 0,                // hauteur de la voix
  muted: false,            // true = tester sans Google (ni son ni lèvres)
  defaultMood: 'neutral',
  // À gauche : vos valeurs backend (à adapter). À droite : celles de TalkingHead.
  emotions: { neutral: 'neutral', happy: 'happy', encouraging: 'happy', sad: 'sad' } as Record<string, string>,
  gestures: { bravo: 'thumbup', explain: 'index', ok: 'ok', doubt: 'shrug', hello: 'handup' } as Record<string, string>,
};

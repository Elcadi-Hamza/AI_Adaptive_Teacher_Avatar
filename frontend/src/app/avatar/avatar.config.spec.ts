import { AVATAR_CONFIG } from './avatar.config';

describe('AVATAR_CONFIG', () => {
  it('maps the existing P3 emotions and gestures to TalkingHead values', () => {
    expect(AVATAR_CONFIG.emotions).toEqual({
      neutral: 'neutral',
      friendly: 'happy',
      happy: 'happy',
      encouraging: 'happy',
      concerned: 'sad',
    });
    expect(AVATAR_CONFIG.gestures).toEqual({
      point_board: 'index',
      explain: 'side',
      nod: 'yes',
    });
  });

  it('uses the supplied MPFB model with voice enabled and no Avaturn adjustments', () => {
    expect(AVATAR_CONFIG.modelUrl).toBe('/avatars/prof.glb');
    expect(AVATAR_CONFIG.voice).toBe('fr-FR-YvetteNeural');
    expect(AVATAR_CONFIG.muted).toBe(false);
    expect(AVATAR_CONFIG.retarget).toBeNull();
    expect(AVATAR_CONFIG.baseline).toBeNull();
  });
});

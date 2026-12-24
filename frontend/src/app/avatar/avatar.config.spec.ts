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
      point_board: { name: 'index', mirror: false },
      explain: { name: 'side', mirror: false },
      nod: { name: 'yes', mirror: false },
    });
    expect(AVATAR_CONFIG.gestureDurationSeconds).toBe(2.5);
  });

  it('configures avatar movement and disables random speaking gestures', () => {
    expect(AVATAR_CONFIG.speakWithHands).toBe(false);
    expect(AVATAR_CONFIG.modelMovementFactor).toBe(0.6);
    expect(AVATAR_CONFIG.avatarSpeakingHeadMove).toBe(0.3);
    expect(AVATAR_CONFIG.avatarSpeakingEyeContact).toBe(0.8);
    expect(AVATAR_CONFIG.avatarIdleEyeContact).toBe(0.5);
  });

  it('configures the Avaturn T2 model with its retarget and baseline', () => {
    expect(AVATAR_CONFIG.model).toEqual({
      url: '/avatars/avaturn.glb',
      body: 'F',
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
    });
  });

  it('keeps the MPFB fallback model with its original settings', () => {
    expect(AVATAR_CONFIG.fallbackModel).toEqual({
      url: '/avatars/prof.glb',
      body: 'F',
      retarget: null,
      baseline: null,
    });
    expect(AVATAR_CONFIG.voice).toBe('fr-FR-YvetteNeural');
    expect(AVATAR_CONFIG.muted).toBe(false);
  });
});

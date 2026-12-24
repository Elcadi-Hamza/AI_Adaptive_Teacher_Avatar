import { AVATAR_CONFIG as cfg } from './avatar.config';

type AvatarModelProfile = typeof cfg.model | typeof cfg.fallbackModel;

export interface AvatarShowOptions {
  url: string;
  body: 'F' | 'M';
  retarget?: typeof cfg.model.retarget;
  baseline?: typeof cfg.model.baseline;
}

export interface AvatarModelLoaderDependencies {
  fetchImpl: (url: string) => Promise<Response>;
  createObjectURL: (blob: Blob) => string;
  revokeObjectURL: (url: string) => void;
}

const defaultDependencies: AvatarModelLoaderDependencies = {
  fetchImpl: (url) => fetch(url),
  createObjectURL: (blob) => URL.createObjectURL(blob),
  revokeObjectURL: (url) => URL.revokeObjectURL(url),
};

async function loadProfile(
  profile: AvatarModelProfile,
  showAvatar: (options: AvatarShowOptions) => Promise<void>,
  dependencies: AvatarModelLoaderDependencies,
): Promise<void> {
  const response = await dependencies.fetchImpl(profile.url);
  if (!response.ok) {
    throw new Error(`Avatar model request failed with HTTP ${response.status}.`);
  }

  const buffer = await response.arrayBuffer();
  const header = new Uint8Array(buffer, 0, Math.min(4, buffer.byteLength));
  if (
    header.length !== 4 ||
    header[0] !== 0x67 ||
    header[1] !== 0x6c ||
    header[2] !== 0x54 ||
    header[3] !== 0x46
  ) {
    throw new Error('Avatar model response is not a binary GLB.');
  }

  const objectUrl = dependencies.createObjectURL(new Blob([buffer], { type: 'model/gltf-binary' }));
  const options: AvatarShowOptions = {
    url: objectUrl,
    body: profile.body,
  };
  if (profile.retarget) options.retarget = profile.retarget;
  if (profile.baseline) options.baseline = profile.baseline;

  try {
    await showAvatar(options);
  } finally {
    dependencies.revokeObjectURL(objectUrl);
  }
}

export async function loadAvatarWithFallback(
  showAvatar: (options: AvatarShowOptions) => Promise<void>,
  dependencies: AvatarModelLoaderDependencies = defaultDependencies,
): Promise<'avaturn' | 'fallback'> {
  try {
    await loadProfile(cfg.model, showAvatar, dependencies);
    return 'avaturn';
  } catch {
    console.warn('Avaturn model unavailable; loading prof.glb fallback.');
    await loadProfile(cfg.fallbackModel, showAvatar, dependencies);
    return 'fallback';
  }
}

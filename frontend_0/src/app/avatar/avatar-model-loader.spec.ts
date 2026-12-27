import {
  loadAvatarWithFallback,
  type AvatarModelLoaderDependencies,
  type AvatarShowOptions,
} from './avatar-model-loader';
import { AVATAR_CONFIG } from './avatar.config';

const glbResponse = (): Response =>
  new Response(Uint8Array.from([0x67, 0x6c, 0x54, 0x46, 0x02, 0x00]).buffer, { status: 200 });

function fakeDependencies(
  fetchImpl: (url: string) => Promise<Response>,
): AvatarModelLoaderDependencies & {
  createObjectURL: ReturnType<typeof vi.fn<(blob: Blob) => string>>;
  revokeObjectURL: ReturnType<typeof vi.fn<(url: string) => void>>;
} {
  let nextUrl = 0;
  return {
    fetchImpl,
    createObjectURL: vi.fn<(blob: Blob) => string>(() => `blob:avatar-${nextUrl++}`),
    revokeObjectURL: vi.fn<(url: string) => void>(),
  };
}

describe('loadAvatarWithFallback', () => {
  it('loads a valid Avaturn GLB once and passes its settings to showAvatar', async () => {
    const fetchImpl = vi.fn<(url: string) => Promise<Response>>(async () => glbResponse());
    const dependencies = fakeDependencies(fetchImpl);
    const showAvatar = vi.fn<(options: AvatarShowOptions) => Promise<void>>(async () => {});

    await expect(loadAvatarWithFallback(showAvatar, dependencies)).resolves.toBe('avaturn');

    expect(fetchImpl).toHaveBeenCalledOnce();
    expect(fetchImpl).toHaveBeenCalledWith('/avatars/avaturn.glb');
    expect(showAvatar).toHaveBeenCalledWith({
      url: 'blob:avatar-0',
      body: 'F',
      retarget: AVATAR_CONFIG.model.retarget,
      baseline: AVATAR_CONFIG.model.baseline,
    });
    expect(dependencies.revokeObjectURL).toHaveBeenCalledWith('blob:avatar-0');
  });

  it('loads the MPFB fallback when the Avaturn file is absent', async () => {
    const fetchImpl = vi
      .fn<(url: string) => Promise<Response>>()
      .mockResolvedValueOnce(new Response('', { status: 404 }))
      .mockResolvedValueOnce(glbResponse());
    const dependencies = fakeDependencies(fetchImpl);
    const showAvatar = vi.fn<(options: AvatarShowOptions) => Promise<void>>(async () => {});

    await expect(loadAvatarWithFallback(showAvatar, dependencies)).resolves.toBe('fallback');

    expect(fetchImpl.mock.calls.map(([url]) => url)).toEqual([
      '/avatars/avaturn.glb',
      '/avatars/prof.glb',
    ]);
    expect(showAvatar).toHaveBeenCalledWith({
      url: 'blob:avatar-0',
      body: 'F',
    });
  });

  it('falls back when a successful response contains HTML instead of a GLB', async () => {
    const fetchImpl = vi
      .fn<(url: string) => Promise<Response>>()
      .mockResolvedValueOnce(new Response('<html>app shell</html>', { status: 200 }))
      .mockResolvedValueOnce(glbResponse());
    const dependencies = fakeDependencies(fetchImpl);
    const showAvatar = vi.fn<(options: AvatarShowOptions) => Promise<void>>(async () => {});

    await expect(loadAvatarWithFallback(showAvatar, dependencies)).resolves.toBe('fallback');

    expect(showAvatar).toHaveBeenCalledOnce();
    expect(showAvatar).toHaveBeenCalledWith({
      url: 'blob:avatar-0',
      body: 'F',
    });
  });

  it('loads the fallback when the Avaturn model fails inside showAvatar', async () => {
    const fetchImpl = vi.fn<(url: string) => Promise<Response>>(async () => glbResponse());
    const dependencies = fakeDependencies(fetchImpl);
    const showAvatar = vi
      .fn<(options: AvatarShowOptions) => Promise<void>>()
      .mockRejectedValueOnce(new Error('Avaturn load failed'))
      .mockResolvedValueOnce(undefined);

    await expect(loadAvatarWithFallback(showAvatar, dependencies)).resolves.toBe('fallback');

    expect(fetchImpl.mock.calls.map(([url]) => url)).toEqual([
      '/avatars/avaturn.glb',
      '/avatars/prof.glb',
    ]);
    expect(showAvatar).toHaveBeenNthCalledWith(2, {
      url: 'blob:avatar-1',
      body: 'F',
    });
    expect(dependencies.revokeObjectURL.mock.calls).toEqual([['blob:avatar-0'], ['blob:avatar-1']]);
  });
});

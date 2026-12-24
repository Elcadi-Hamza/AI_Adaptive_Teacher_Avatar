import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';

import { App } from './app';
import type { AvatarStep } from './avatar/avatar.component';
import { AVATAR_CONFIG } from './avatar/avatar.config';
import { FirebaseAuthService } from './core/services/auth';

describe('App', () => {
  let signInCall: [string, string] | null;
  let createAccountCall: [string, string] | null;
  let authService: {
    user: ReturnType<typeof signal<null>>;
    loading: ReturnType<typeof signal<boolean>>;
    initializationError: ReturnType<typeof signal<string | null>>;
    signIn: (email: string, password: string) => Promise<void>;
    createAccount: (email: string, password: string) => Promise<void>;
    signOut: () => Promise<void>;
  };

  beforeEach(async () => {
    signInCall = null;
    createAccountCall = null;
    authService = {
      user: signal(null),
      loading: signal(false),
      initializationError: signal(null),
      signIn: async (email, password) => {
        signInCall = [email, password];
      },
      createAccount: async (email, password) => {
        createAccountCall = [email, password];
      },
      signOut: async () => {},
    };
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [
        provideHttpClient(),
        { provide: FirebaseAuthService, useValue: authService },
      ],
    })
      .compileComponents();
      providers: [provideRouter([])],
    }).compileComponents();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(App);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('should render the lesson interface', async () => {
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('#student-id')).toBeTruthy();
    expect(compiled.querySelector('textarea')).toBeTruthy();
    expect(compiled.querySelector('app-board')).toBeTruthy();
  });

  it('renders development buttons for each configured gesture and mood', async () => {
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    const app = fixture.componentInstance;
    const compiled = fixture.nativeElement as HTMLElement;

    expect(app.devMode).toBe(true);
    expect(
      Array.from(compiled.querySelectorAll('.avatar-debug-group:first-of-type button'))
        .map((button) => button.textContent?.trim()),
    ).toEqual(Object.keys(AVATAR_CONFIG.gestures));
    expect(
      Array.from(compiled.querySelectorAll('.avatar-debug-group:last-of-type button'))
        .map((button) => button.textContent?.trim()),
    ).toEqual(app.debugMoods);
  });

  it('forwards avatar gesture and mood tests to the avatar host', () => {
    const app = TestBed.createComponent(App).componentInstance;
    const tested: string[] = [];
    Reflect.set(app, 'avatar', () => ({
      testGesture: (gesture: string) => tested.push(`gesture:${gesture}`),
      testMood: (mood: string) => tested.push(`mood:${mood}`),
    }));

    app.testAvatarGesture('point_board');
    app.testAvatarMood('happy');

    expect(tested).toEqual(['gesture:point_board', 'mood:happy']);
  });

  it('should render the Firebase email and password form', async () => {
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    const compiled = fixture.nativeElement as HTMLElement;

    expect(compiled.querySelector('#auth-email')).toBeTruthy();
    expect(compiled.querySelector('#auth-password')).toBeTruthy();
  });

  it('should submit trimmed email credentials to Firebase Auth', async () => {
    const app = TestBed.createComponent(App).componentInstance;
    app.authEmail.set('  teacher@example.com  ');
    app.authPassword.set('password123');

    await app.signIn();

    expect(signInCall).toEqual(['teacher@example.com', 'password123']);
    expect(app.authPassword()).toBe('');
  });

  it('should reject a short password before calling Firebase Auth', async () => {
    const app = TestBed.createComponent(App).componentInstance;
    app.authEmail.set('teacher@example.com');
    app.authPassword.set('123');

    await app.createAccount();

    expect(createAccountCall).toBeNull();
    expect(app.authActionError()).toContain('6 caractères');
  });

  it('requires a student id before sending a chat request', () => {
    const app = TestBed.createComponent(App).componentInstance;
    app.message.set('Bonjour');

    app.send();

    expect(app.state()).toBe("Saisis l'identifiant de l'élève.");
    expect(app.playing).toBe(false);
  });

  it('should apply P3 board write, highlight and clear actions', () => {
    const app = TestBed.createComponent(App).componentInstance;

    app.applyBoardAction({ type: 'write', latex: 'x + 2 = 4' });
    app.applyBoardAction({ type: 'write', latex: 'x = 2' });
    expect(app.boardLines()).toEqual([
      { latex: 'x + 2 = 4', highlighted: false },
      { latex: 'x = 2', highlighted: false },
    ]);

    app.applyBoardAction({ type: 'highlight', latex: 'x = 2' });
    expect(app.boardLines()).toEqual([
      { latex: 'x + 2 = 4', highlighted: false },
      { latex: 'x = 2', highlighted: true },
    ]);

    app.applyBoardAction({ type: 'clear' });
    expect(app.boardLines()).toEqual([]);
  });

  it('should append a new highlighted line when the final answer differs', () => {
    const app = TestBed.createComponent(App).componentInstance;
    app.applyBoardAction({ type: 'write', latex: '2x = 1' });

    app.applyBoardAction({ type: 'highlight', latex: 'x = \\frac{1}{2}' });

    expect(app.boardLines()).toEqual([
      { latex: '2x = 1', highlighted: false },
      { latex: 'x = \\frac{1}{2}', highlighted: true },
    ]);
  });

  it('shows the complete write when stopped during progressive reveal', () => {
    const app = TestBed.createComponent(App).componentInstance;
    const latex = 'alpha beta gamma delta';
    Reflect.set(app, 'activeStepSpeechWordCount', 4);

    app.applyBoardAction({ type: 'write', latex });
    app.onSpeechPhraseTiming({ durationMs: 10_000, wordCount: 2 });
    app.stop();

    expect(app.boardLines()).toEqual([{ latex, highlighted: false }]);
  });

  it('shows a formula write as one complete block', () => {
    const app = TestBed.createComponent(App).componentInstance;
    const latex = 'x = \\frac{1}{2}';
    Reflect.set(app, 'activeStepSpeechWordCount', 5);

    app.applyBoardAction({ type: 'write', latex });
    app.onSpeechPhraseTiming({ durationMs: 10_000, wordCount: 2 });

    expect(app.boardLines()).toEqual([{ latex, highlighted: false }]);
  });

  it('should show a voice error instead of completion when playback fails', async () => {
    const app = TestBed.createComponent(App).componentInstance;
    app.playing = true;
    const latex = 'alpha beta gamma delta';
    Reflect.set(app, 'avatar', () => ({
      play: async (step: AvatarStep) => {
        app.applyBoardAction(step.board_action);
        app.onSpeechPhraseTiming({ durationMs: 10_000, wordCount: 2 });
        throw new Error('TTS unavailable');
      },
    }));

    const playSteps = Reflect.get(app, 'playSteps') as (
      steps: AvatarStep[],
      playbackId: number,
    ) => Promise<void>;
    await playSteps.call(
      app,
      [
        {
          speech: 'un deux trois quatre',
          board_action: { type: 'write', latex },
        },
      ],
      0,
    );

    expect(app.state()).toBe('La synthèse vocale a échoué.');
    expect(app.playing).toBe(false);
    expect(app.boardLines()).toEqual([{ latex, highlighted: false }]);
    expect(fixture.componentInstance).toBeTruthy();
  });
});

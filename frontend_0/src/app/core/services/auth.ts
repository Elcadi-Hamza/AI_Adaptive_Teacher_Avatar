import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import {
  getApps,
  initializeApp,
} from 'firebase/app';
import {
  createUserWithEmailAndPassword,
  getAuth,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signOut,
  type Auth,
  type User,
} from 'firebase/auth';
import { firstValueFrom } from 'rxjs';

interface FirebaseWebConfig {
  apiKey: string;
  authDomain: string;
  projectId: string;
  appId: string;
}

@Injectable({ providedIn: 'root' })
export class FirebaseAuthService {
  private readonly http = inject(HttpClient);
  private readonly authReady = this.initializeAuth();

  readonly user = signal<User | null>(null);
  readonly loading = signal(true);
  readonly initializationError = signal<string | null>(null);

  async signIn(email: string, password: string): Promise<void> {
    const auth = await this.requireAuth();
    await signInWithEmailAndPassword(auth, email, password);
  }

  async createAccount(email: string, password: string): Promise<void> {
    const auth = await this.requireAuth();
    await createUserWithEmailAndPassword(auth, email, password);
  }

  async signOut(): Promise<void> {
    const auth = await this.requireAuth();
    await signOut(auth);
  }

  async getIdToken(): Promise<string> {
    const auth = await this.requireAuth();
    const user = auth.currentUser;
    if (!user) {
      throw new Error('Une session Firebase est nécessaire pour obtenir un jeton.');
    }
    return user.getIdToken();
  }

  private async requireAuth(): Promise<Auth> {
    const auth = await this.authReady;
    if (!auth) {
      throw new Error(
        this.initializationError() ?? 'Firebase Auth n’a pas pu être initialisé.',
      );
    }
    return auth;
  }

  private async initializeAuth(): Promise<Auth | null> {
    try {
      const config = await firstValueFrom(
        this.http.get<unknown>('/firebase-config.json'),
      );
      if (!this.isFirebaseWebConfig(config)) {
        throw new Error(
          'Configuration Firebase invalide dans public/firebase-config.json.',
        );
      }

      const app =
        getApps().find(({ name }) => name === 'adaptive-teacher') ??
        initializeApp(config, 'adaptive-teacher');
      const auth = getAuth(app);
      await auth.authStateReady();
      this.user.set(auth.currentUser);
      onAuthStateChanged(
        auth,
        (user) => this.user.set(user),
        (error) => this.initializationError.set(error.message),
      );
      return auth;
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 404) {
        this.initializationError.set(
          'Configuration Firebase absente : crée public/firebase-config.json à partir du fichier exemple.',
        );
      } else {
        this.initializationError.set(
          error instanceof Error
            ? error.message
            : 'Firebase Auth n’a pas pu être initialisé.',
        );
      }
      return null;
    } finally {
      this.loading.set(false);
    }
  }

  private isFirebaseWebConfig(value: unknown): value is FirebaseWebConfig {
    if (typeof value !== 'object' || value === null) return false;
    const config = value as Record<string, unknown>;
    return ['apiKey', 'authDomain', 'projectId', 'appId'].every(
      (key) => typeof config[key] === 'string' && config[key].trim().length > 0,
    );
  }
}

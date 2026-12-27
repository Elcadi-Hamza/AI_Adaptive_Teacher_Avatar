import { Service, computed, inject, signal } from '@angular/core';

import { ApiError } from '../models/api-error';
import { SessionDto } from '../models/session';
import { StudentDto } from '../models/student';
import { Api } from './api';

const STUDENT_KEY = 'ata.student';
const SESSION_KEY = 'ata.session';

/** Who is learning, and in which session. Kept in localStorage across page reloads. */
@Service()
export class Session {
  private readonly api = inject(Api);

  readonly student = signal<StudentDto | null>(null);
  readonly session = signal<SessionDto | null>(null);

  readonly active = computed(() => this.student() !== null && this.session()?.status === 'active');

  /** Identifier the backend accepts everywhere: external id ("student-123") or the numeric id. */
  readonly studentRef = computed(() => {
    const s = this.student();
    return s ? (s.external_id ?? String(s.id)) : null;
  });

  constructor() {
    this.restore();
  }

  async start(student: StudentDto): Promise<SessionDto> {
    const ref = student.external_id ?? String(student.id);
    const session = await this.api.post<SessionDto>('/sessions', { student_id: ref });
    this.student.set(student);
    this.session.set(session);
    this.persist();
    return session;
  }

  async end(): Promise<void> {
    const current = this.session();
    if (current) {
      try {
        await this.api.post<SessionDto>(`/sessions/${current.session_id}/end`);
      } catch {
        // The local state is cleared anyway.
      }
    }
    this.clear();
  }

  /** Is the stored session still open on the server? A server that is offline keeps the session. */
  async verify(): Promise<boolean> {
    const current = this.session();
    if (!current) return false;
    try {
      const fresh = await this.api.get<SessionDto>(`/sessions/${current.session_id}`);
      if (fresh.status !== 'active') {
        this.clear();
        return false;
      }
      this.session.set(fresh);
      return true;
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        this.clear();
        return false;
      }
      return true;
    }
  }

  clear(): void {
    this.student.set(null);
    this.session.set(null);
    try {
      localStorage.removeItem(STUDENT_KEY);
      localStorage.removeItem(SESSION_KEY);
    } catch {
      // storage unavailable
    }
  }

  private persist(): void {
    try {
      localStorage.setItem(STUDENT_KEY, JSON.stringify(this.student()));
      localStorage.setItem(SESSION_KEY, JSON.stringify(this.session()));
    } catch {
      // storage unavailable
    }
  }

  private restore(): void {
    try {
      const student = localStorage.getItem(STUDENT_KEY);
      const session = localStorage.getItem(SESSION_KEY);
      if (student && session) {
        this.student.set(JSON.parse(student) as StudentDto);
        this.session.set(JSON.parse(session) as SessionDto);
      }
    } catch {
      this.clear();
    }
  }
}

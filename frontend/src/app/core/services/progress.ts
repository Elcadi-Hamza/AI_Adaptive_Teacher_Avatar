import { Service, inject } from '@angular/core';

import { ApiError } from '../models/api-error';
import { ProgressRead, SkillSummary } from '../models/progress';
import { Api } from './api';
import { Session } from './session';

@Service()
export class Progress {
  private readonly api = inject(Api);
  private readonly session = inject(Session);

  /** Full history, newest first. */
  history(skill?: string, limit = 50): Promise<ProgressRead[]> {
    return this.api.get<ProgressRead[]>(`/students/${this.ref()}/progress`, { skill, limit });
  }

  /** Latest state of every skill (mastery, difficulty, attempts). */
  skills(): Promise<SkillSummary[]> {
    return this.api.get<SkillSummary[]>(`/students/${this.ref()}/progress/skills`);
  }

  private ref(): string {
    const ref = this.session.studentRef();
    if (!ref) throw new ApiError(-1, 'Aucune session active.');
    return encodeURIComponent(ref);
  }
}

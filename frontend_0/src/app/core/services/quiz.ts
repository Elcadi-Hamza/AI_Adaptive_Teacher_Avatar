import { Service, inject } from '@angular/core';

import { ApiError } from '../models/api-error';
import {
  QuizAnswer,
  QuizDto,
  QuizGenerateOptions,
  QuizSubmitResponse,
} from '../models/quiz';
import { Api } from './api';
import { Session } from './session';

@Service()
export class Quiz {
  private readonly api = inject(Api);
  private readonly session = inject(Session);

  /** New exercises. Without `difficulty` the backend uses the student's recommended level. */
  generate(options: QuizGenerateOptions = {}): Promise<QuizDto> {
    const studentId = this.session.studentRef();
    const session = this.session.session();
    if (!studentId || !session) throw new ApiError(-1, 'Aucune session active.');
    return this.api.post<QuizDto>('/quiz/generate', {
      student_id: studentId,
      session_id: session.session_id,
      ...(options.topic ? { topic: options.topic } : {}),
      ...(options.difficulty ? { difficulty: options.difficulty } : {}),
      num_questions: options.numQuestions ?? 3,
    });
  }

  get(quizId: number): Promise<QuizDto> {
    return this.api.get<QuizDto>(`/quiz/${quizId}`);
  }

  /** Corrects the answers. `recordProgress` also writes the progress records. */
  submit(quizId: number, answers: QuizAnswer[], recordProgress = true): Promise<QuizSubmitResponse> {
    return this.api.post<QuizSubmitResponse>('/quiz/submit', {
      quiz_id: quizId,
      answers,
      record_progress: recordProgress,
    });
  }
}

import { Service, inject } from '@angular/core';

import { ApiError } from '../models/api-error';
import { ChatInput, ChatResponse, MultimodalInput } from '../models/chat';
import { Api } from './api';
import { Session } from './session';

@Service()
export class Chat {
  private readonly api = inject(Api);
  private readonly session = inject(Session);

  /** Text / equation / answer. The student and session come from the Session service. */
  send(input: ChatInput): Promise<ChatResponse> {
    const { studentId, sessionId } = this.context();
    return this.api.post<ChatResponse>('/chat', {
      student_id: studentId,
      session_id: sessionId,
      message: input.message ?? '',
      equation: input.equation ?? null,
      student_answer: input.studentAnswer ?? null,
      question_id: input.questionId ?? null,
      classroom_action: input.classroomAction,
    });
  }

  /** Same as send() plus a photo of an equation and / or a voice recording. */
  sendMultimodal(input: MultimodalInput): Promise<ChatResponse> {
    const { studentId, sessionId } = this.context();
    const form = new FormData();
    form.append('student_id', studentId);
    form.append('session_id', String(sessionId));
    form.append('message', input.message ?? '');
    if (input.equation) form.append('equation', input.equation);
    if (input.studentAnswer !== undefined) form.append('student_answer', input.studentAnswer);
    if (input.questionId !== undefined) form.append('question_id', String(input.questionId));
    if (input.image) form.append('image', input.image, (input.image as File).name || 'equation.png');
    if (input.audio) form.append('audio', input.audio, (input.audio as File).name || 'recording.wav');
    return this.api.postForm<ChatResponse>('/chat/multimodal', form);
  }

  private context(): { studentId: string; sessionId: number } {
    const studentId = this.session.studentRef();
    const session = this.session.session();
    if (!studentId || !session) throw new ApiError(-1, 'Aucune session active.');
    return { studentId, sessionId: session.session_id };
  }
}

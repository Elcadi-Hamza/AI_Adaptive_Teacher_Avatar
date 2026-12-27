import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { environment } from '../config/environment';
import { Quiz } from './quiz';
import { Session } from './session';

describe('Quiz', () => {
  let service: Quiz;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: Session,
          useValue: { studentRef: signal('student-7'), session: signal({ session_id: 3 }) },
        },
      ],
    });
    service = TestBed.inject(Quiz);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('generates a quiz for the current student and session', async () => {
    const result = service.generate({ numQuestions: 2 });
    const req = http.expectOne(`${environment.apiUrl}/quiz/generate`);
    expect(req.request.body).toEqual({ student_id: 'student-7', session_id: 3, num_questions: 2 });
    req.flush({ quiz_id: 1, questions: [] });
    expect((await result).quiz_id).toBe(1);
  });

  it('submits answers and asks the backend to record progress', async () => {
    const result = service.submit(1, [{ question_id: 5, answer: '4' }]);
    const req = http.expectOne(`${environment.apiUrl}/quiz/submit`);
    expect(req.request.body).toEqual({
      quiz_id: 1,
      answers: [{ question_id: 5, answer: '4' }],
      record_progress: true,
    });
    req.flush({ quiz_id: 1, results: [] });
    await result;
  });
});

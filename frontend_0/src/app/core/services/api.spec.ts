import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { environment } from '../config/environment';
import { Api } from './api';

describe('Api', () => {
  let api: Api;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    api = TestBed.inject(Api);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('should be created', () => {
    expect(api).toBeTruthy();
  });

  it('prefixes the API url and only sends defined query params', async () => {
    const result = api.get<string[]>('/sessions', { student_id: 'student-1', limit: 5, skill: undefined });
    const req = http.expectOne((r) => r.url === `${environment.apiUrl}/sessions`);
    expect(req.request.params.get('student_id')).toBe('student-1');
    expect(req.request.params.get('limit')).toBe('5');
    expect(req.request.params.has('skill')).toBe(false);
    req.flush(['ok']);
    expect(await result).toEqual(['ok']);
  });

  it('turns a structured FastAPI error into an ApiError', async () => {
    const result = api.post('/math/solve', { equation: '2x+6' });
    http
      .expectOne(`${environment.apiUrl}/math/solve`)
      .flush({ detail: { error_type: 'invalid_equation', message: 'Une équation a un seul signe =' } }, { status: 422, statusText: 'Unprocessable' });
    await expect(result).rejects.toMatchObject({
      status: 422,
      errorType: 'invalid_equation',
      message: 'Une équation a un seul signe =',
    });
  });

  it('turns a validation error list into a readable message', async () => {
    const result = api.post('/students/', {});
    http
      .expectOne(`${environment.apiUrl}/students/`)
      .flush({ detail: [{ loc: ['body', 'email'], msg: 'field required' }] }, { status: 422, statusText: 'Unprocessable' });
    await expect(result).rejects.toMatchObject({ status: 422, message: 'email: field required' });
  });

  it('reports an unreachable server', async () => {
    const result = api.get('/students/');
    http.expectOne(`${environment.apiUrl}/students/`).error(new ProgressEvent('error'));
    await expect(result).rejects.toMatchObject({ status: 0, errorType: 'network' });
  });
});

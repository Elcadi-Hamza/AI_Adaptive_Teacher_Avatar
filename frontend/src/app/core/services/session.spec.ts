import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { environment } from '../config/environment';
import { SessionDto } from '../models/session';
import { StudentDto } from '../models/student';
import { Session } from './session';

const student: StudentDto = {
  id: 7,
  external_id: 'student-7',
  username: 'hamza',
  email: 'h@x.com',
  created_at: '2026-12-22T10:00:00',
};
const open: SessionDto = {
  session_id: 3,
  student_id: 'student-7',
  status: 'active',
  started_at: '2026-12-22T10:00:00',
  ended_at: null,
};

describe('Session', () => {
  let http: HttpTestingController;

  const create = () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    return TestBed.inject(Session);
  };

  beforeEach(() => localStorage.clear());
  afterEach(() => http.verify());

  it('starts a session with the external id and keeps it in localStorage', async () => {
    const service = create();
    expect(service.active()).toBe(false);

    const started = service.start(student);
    const req = http.expectOne(`${environment.apiUrl}/sessions`);
    expect(req.request.body).toEqual({ student_id: 'student-7' });
    req.flush(open);
    await started;

    expect(service.active()).toBe(true);
    expect(service.studentRef()).toBe('student-7');
    expect(JSON.parse(localStorage.getItem('ata.session')!).session_id).toBe(3);
  });

  it('uses the numeric id when the student has no external id', async () => {
    const service = create();
    const started = service.start({ ...student, external_id: null });
    const req = http.expectOne(`${environment.apiUrl}/sessions`);
    expect(req.request.body).toEqual({ student_id: '7' });
    req.flush(open);
    await started;
  });

  it('restores a stored session after a reload', () => {
    localStorage.setItem('ata.student', JSON.stringify(student));
    localStorage.setItem('ata.session', JSON.stringify(open));
    const service = create();
    expect(service.active()).toBe(true);
    expect(service.student()?.username).toBe('hamza');
  });

  it('end() closes the session on the server and clears everything', async () => {
    localStorage.setItem('ata.student', JSON.stringify(student));
    localStorage.setItem('ata.session', JSON.stringify(open));
    const service = create();

    const ended = service.end();
    http.expectOne(`${environment.apiUrl}/sessions/3/end`).flush({ ...open, status: 'ended' });
    await ended;

    expect(service.active()).toBe(false);
    expect(localStorage.getItem('ata.session')).toBeNull();
  });

  it('verify() drops a session the server no longer knows', async () => {
    localStorage.setItem('ata.student', JSON.stringify(student));
    localStorage.setItem('ata.session', JSON.stringify(open));
    const service = create();

    const result = service.verify();
    http
      .expectOne(`${environment.apiUrl}/sessions/3`)
      .flush({ detail: 'Session not found.' }, { status: 404, statusText: 'Not Found' });

    expect(await result).toBe(false);
    expect(service.active()).toBe(false);
  });

  it('verify() keeps the session when the server is offline', async () => {
    localStorage.setItem('ata.student', JSON.stringify(student));
    localStorage.setItem('ata.session', JSON.stringify(open));
    const service = create();

    const result = service.verify();
    http.expectOne(`${environment.apiUrl}/sessions/3`).error(new ProgressEvent('error'));

    expect(await result).toBe(true);
    expect(service.active()).toBe(true);
  });
});

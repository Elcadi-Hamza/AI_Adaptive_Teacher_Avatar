import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { environment } from '../config/environment';
import { Student } from './student';

describe('Student', () => {
  let service: Student;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(Student);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists students with the trailing slash the backend expects', async () => {
    const result = service.list();
    http.expectOne(`${environment.apiUrl}/students/`).flush([]);
    expect(await result).toEqual([]);
  });

  it('creates a student', async () => {
    const result = service.create({ username: 'hamza', email: 'h@x.com' });
    const req = http.expectOne(`${environment.apiUrl}/students/`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ username: 'hamza', email: 'h@x.com' });
    req.flush({ id: 1, external_id: null, username: 'hamza', email: 'h@x.com', created_at: '' });
    expect((await result).id).toBe(1);
  });
});

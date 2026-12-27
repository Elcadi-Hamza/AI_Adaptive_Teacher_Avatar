import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { vi } from 'vitest';

import { StudentDto } from '../../core/models/student';
import { Session } from '../../core/services/session';
import { Student } from '../../core/services/student';
import { Students } from './students';

const alice: StudentDto = { id: 1, external_id: null, username: 'alice', email: 'a@x.com', created_at: '' };
const bob: StudentDto = { id: 2, external_id: 'student-2', username: 'bob', email: 'b@x.com', created_at: '' };

describe('Students page', () => {
  const sessionMock = {
    active: signal(false),
    student: signal<StudentDto | null>(null),
    start: vi.fn().mockResolvedValue({}),
    end: vi.fn().mockResolvedValue(undefined),
  };
  const studentMock = { list: vi.fn(), create: vi.fn() };

  beforeEach(async () => {
    sessionMock.start.mockClear();
    studentMock.list.mockReset().mockResolvedValue([alice, bob]);
    studentMock.create.mockReset();
    await TestBed.configureTestingModule({
      imports: [Students],
      providers: [
        provideRouter([]),
        { provide: Session, useValue: sessionMock },
        { provide: Student, useValue: studentMock },
      ],
    }).compileComponents();
  });

  const render = async () => {
    const fixture = TestBed.createComponent(Students);
    await fixture.whenStable();
    return { fixture, el: fixture.nativeElement as HTMLElement };
  };

  it('lists the students returned by the backend', async () => {
    const { el } = await render();
    const names = Array.from(el.querySelectorAll('mat-card-title')).map((n) => n.textContent?.trim());
    expect(names).toContain('alice');
    expect(names).toContain('bob');
  });

  it('starts a session and goes to the classroom', async () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const { el } = await render();

    const button = el.querySelector<HTMLButtonElement>('.student button')!;
    button.click();
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith('/learn'));
    expect(sessionMock.start).toHaveBeenCalledWith(alice);
  });

  it('shows the error when the backend is down', async () => {
    studentMock.list.mockRejectedValue(new Error('Le serveur est inaccessible'));
    const { el } = await render();
    expect(el.querySelector('.error')?.textContent).toContain('Le serveur est inaccessible');
  });

  it('does not create a profile with an invalid form', async () => {
    const { fixture } = await render();
    (fixture.componentInstance as unknown as { createAndStart(): Promise<void> }).createAndStart();
    expect(studentMock.create).not.toHaveBeenCalled();
  });
});

import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { App } from './app';

describe('App', () => {
  let httpTestingController: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    })
      .compileComponents();
    httpTestingController = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpTestingController.verify();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(App);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('sends a chat question to P3 and renders its answer and RAG source', async () => {
    const fixture = TestBed.createComponent(App);
    const app = fixture.componentInstance;
    app.studentId = 'student-123';
    app.draft = 'What is a first-degree equation?';

    const sending = app.sendMessage();
    const request = httpTestingController.expectOne('http://127.0.0.1:8000/api/chat');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      student_id: 'student-123',
      message: 'What is a first-degree equation?',
    });
    request.flush({
      intent: 'search_knowledge',
      source: 'p2',
      steps: [
        {
          id: 1,
          speech: 'An equation with one unknown.',
          emotion: 'friendly',
          gesture: 'explain',
        },
      ],
      sources: [
        {
          document: 'equations_first_degree.pdf',
          page: 1,
          excerpt: 'A first-degree equation has one unknown.',
        },
      ],
      warnings: [],
    });
    await sending;
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.textContent).toContain('An equation with one unknown.');
    expect(compiled.textContent).toContain('equations_first_degree.pdf');
  });
});

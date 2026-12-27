import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { Router } from '@angular/router';

import { StudentDto } from '../../core/models/student';
import { Session } from '../../core/services/session';
import { Student } from '../../core/services/student';

@Component({
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatCardModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatProgressBarModule,
  ],
  selector: 'app-students',
  styleUrl: './students.scss',
  templateUrl: './students.html',
})
export class Students {
  private readonly studentApi = inject(Student);
  protected readonly session = inject(Session);
  private readonly router = inject(Router);
  private readonly fb = inject(FormBuilder);

  protected readonly students = signal<StudentDto[]>([]);
  protected readonly loading = signal(false);
  protected readonly busyId = signal<number | null>(null);
  protected readonly creating = signal(false);
  protected readonly error = signal<string | null>(null);

  /** The student who still has an open session (restored after a page reload). */
  protected readonly resumable = computed(() => (this.session.active() ? this.session.student() : null));

  protected readonly form = this.fb.nonNullable.group({
    username: ['', [Validators.required, Validators.minLength(3), Validators.maxLength(50)]],
    email: ['', [Validators.required, Validators.email, Validators.maxLength(255)]],
  });

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    try {
      this.students.set(await this.studentApi.list());
    } catch (err) {
      this.error.set(this.message(err));
    } finally {
      this.loading.set(false);
    }
  }

  protected async start(student: StudentDto): Promise<void> {
    this.busyId.set(student.id);
    this.error.set(null);
    try {
      await this.session.start(student);
      await this.router.navigateByUrl('/learn');
    } catch (err) {
      this.error.set(this.message(err));
    } finally {
      this.busyId.set(null);
    }
  }

  protected async createAndStart(): Promise<void> {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.creating.set(true);
    this.error.set(null);
    try {
      const { username, email } = this.form.getRawValue();
      const student = await this.studentApi.create({ username: username.trim(), email: email.trim() });
      this.students.update((list) => [...list, student]);
      this.form.reset();
      await this.session.start(student);
      await this.router.navigateByUrl('/learn');
    } catch (err) {
      this.error.set(this.message(err));
    } finally {
      this.creating.set(false);
    }
  }

  protected resume(): Promise<boolean> {
    return this.router.navigateByUrl('/learn');
  }

  protected async endCurrent(): Promise<void> {
    await this.session.end();
  }

  private message(err: unknown): string {
    return err instanceof Error ? err.message : 'Erreur inattendue.';
  }
}

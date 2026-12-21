import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

interface ChatStep {
  id: number;
  speech: string;
  emotion: string;
  gesture: string;
}

interface ChatSource {
  document: string;
  page: number | null;
  excerpt: string;
}

interface ChatResponse {
  intent: string;
  source: string;
  steps: ChatStep[];
  sources: ChatSource[] | null;
  warnings: string[];
}

interface ChatTurn {
  question: string;
  pending: boolean;
  response?: ChatResponse;
  error?: string;
}

@Component({
  imports: [FormsModule],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App {
  private readonly http = inject(HttpClient);
  private readonly apiUrl = 'http://127.0.0.1:8000/api/chat';

  studentId = 'demo_student';
  draft = '';
  readonly turns = signal<ChatTurn[]>([]);
  readonly loading = signal(false);

  async sendMessage(): Promise<void> {
    const studentId = this.studentId.trim();
    const question = this.draft.trim();
    if (!studentId || !question || this.loading()) {
      return;
    }

    this.draft = '';
    const turnIndex = this.turns().length;
    this.turns.update((turns) => [...turns, { question, pending: true }]);
    this.loading.set(true);

    try {
      const response = await firstValueFrom(
        this.http.post<ChatResponse>(this.apiUrl, {
          student_id: studentId,
          message: question,
        }),
      );
      this.turns.update((turns) =>
        turns.map((turn, index) =>
          index === turnIndex ? { ...turn, pending: false, response } : turn,
        ),
      );
    } catch (error: unknown) {
      this.turns.update((turns) =>
        turns.map((turn, index) =>
          index === turnIndex
            ? { ...turn, pending: false, error: this.errorMessage(error) }
            : turn,
        ),
      );
    } finally {
      this.loading.set(false);
    }
  }

  private errorMessage(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      const detail = error.error?.detail;
      if (typeof detail === 'string') {
        return detail;
      }
      if (typeof detail?.message === 'string') {
        return detail.message;
      }
      if (error.status === 0) {
        return 'Impossible de joindre P3. Vérifie que le backend tourne sur le port 8000.';
      }
      return `La requête a échoué (HTTP ${error.status}).`;
    }
    return 'Une erreur inattendue est survenue pendant la requête.';
  }
}

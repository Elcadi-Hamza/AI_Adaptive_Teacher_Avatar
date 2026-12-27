import { HttpClient, HttpErrorResponse, HttpParams, HttpResponse } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable, firstValueFrom } from 'rxjs';

import { environment } from '../config/environment';
import { ApiError } from '../models/api-error';

type QueryValue = string | number | boolean | null | undefined;

/** Turns any HTTP failure into an ApiError (FastAPI `detail` can be a string, an object or a list). */
export function toApiError(err: unknown): ApiError {
  if (err instanceof ApiError) return err;
  if (!(err instanceof HttpErrorResponse)) {
    return new ApiError(-1, err instanceof Error ? err.message : 'Erreur inattendue.');
  }
  if (err.status === 0) {
    return new ApiError(0, `Le serveur est inaccessible (${environment.apiUrl}).`, 'network');
  }

  const detail = (err.error as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string') return new ApiError(err.status, detail);

  if (Array.isArray(detail)) {
    const text = detail
      .map((d: { loc?: unknown[]; msg?: string }) =>
        `${(d.loc ?? []).slice(1).join('.')}: ${d.msg ?? ''}`.replace(/^: /, ''),
      )
      .join(' ; ');
    return new ApiError(err.status, text || `Erreur ${err.status}`, 'validation_error');
  }

  if (detail && typeof detail === 'object') {
    const d = detail as { message?: string; error_type?: string };
    return new ApiError(err.status, d.message ?? `Erreur ${err.status}`, d.error_type ?? null);
  }
  return new ApiError(err.status, `Erreur ${err.status}`);
}

@Service()
export class Api {
  private readonly http = inject(HttpClient);

  async get<T>(path: string, params?: Record<string, QueryValue>): Promise<T> {
    let httpParams = new HttpParams();
    for (const [key, value] of Object.entries(params ?? {})) {
      if (value !== undefined && value !== null && value !== '') {
        httpParams = httpParams.set(key, String(value));
      }
    }
    return this.run(this.http.get<T>(this.url(path), { params: httpParams }));
  }

  post<T>(path: string, body: unknown = {}): Promise<T> {
    return this.run(this.http.post<T>(this.url(path), body));
  }

  postForm<T>(path: string, form: FormData): Promise<T> {
    return this.run(this.http.post<T>(this.url(path), form));
  }

  /** For binary answers (WAV audio) - keeps the response headers. */
  postBlob(path: string, body: unknown): Promise<HttpResponse<Blob>> {
    return this.run(
      this.http.post(this.url(path), body, { observe: 'response', responseType: 'blob' }),
    );
  }

  private url(path: string): string {
    return `${environment.apiUrl}${path}`;
  }

  private async run<T>(request: Observable<T>): Promise<T> {
    try {
      return await firstValueFrom(request);
    } catch (err) {
      throw toApiError(err);
    }
  }
}

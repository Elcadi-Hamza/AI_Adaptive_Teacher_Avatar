/** Error raised by every backend call, with a message that is safe to show. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly errorType: string | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

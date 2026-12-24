const LATEX_OR_MATH_MARKER = /\\[a-z]+\b|[{}_^=<>]/iu;
const MATH_EXPRESSION = /(?:\b[a-z]\b|\d+)\s*[+\-*/]\s*(?:\b[a-z]\b|\d+)/iu;
const SINGLE_MATH_TOKEN = /^(?:[+-]?\d+(?:[.,]\d+)?|[a-z](?:_\d+)?)$/iu;

export function isBoardFormula(text: string): boolean {
  const trimmed = text.trim();
  return (
    LATEX_OR_MATH_MARKER.test(trimmed) ||
    MATH_EXPRESSION.test(trimmed) ||
    SINGLE_MATH_TOKEN.test(trimmed)
  );
}

export class BoardTextReveal {
  private tokens: string[] = [];
  private publish?: (text: string) => void;
  private totalSpeechWords = 0;
  private revealedSpeechWords = 0;
  private visibleWords = 0;
  private phraseTargetWords = 0;
  private readonly timers = new Set<ReturnType<typeof setTimeout>>();

  start(text: string, totalSpeechWords: number, publish: (text: string) => void): boolean {
    this.complete();

    const tokens = text.match(/\S+\s*/gu) ?? [];
    if (isBoardFormula(text) || !tokens.length || totalSpeechWords <= 0) {
      return false;
    }

    this.tokens = tokens;
    this.totalSpeechWords = totalSpeechWords;
    this.publish = publish;
    publish('');
    return true;
  }

  revealPhrase(durationMs: number, spokenWordCount: number): void {
    if (!this.publish || spokenWordCount <= 0) return;

    this.finishPhrase();
    this.revealedSpeechWords = Math.min(
      this.totalSpeechWords,
      this.revealedSpeechWords + spokenWordCount,
    );
    this.phraseTargetWords =
      this.revealedSpeechWords === this.totalSpeechWords
        ? this.tokens.length
        : Math.floor((this.tokens.length * this.revealedSpeechWords) / this.totalSpeechWords);

    const wordsToReveal = this.phraseTargetWords - this.visibleWords;
    const duration = Number.isFinite(durationMs) ? Math.max(0, durationMs) : 0;
    if (wordsToReveal <= 0) return;
    if (duration === 0) {
      this.publishVisibleWords(this.phraseTargetWords);
      return;
    }

    const initialVisibleWords = this.visibleWords;
    for (let index = 1; index <= wordsToReveal; index += 1) {
      let timer: ReturnType<typeof setTimeout>;
      timer = setTimeout(
        () => {
          this.timers.delete(timer);
          this.publishVisibleWords(initialVisibleWords + index);
        },
        (duration * index) / wordsToReveal,
      );
      this.timers.add(timer);
    }
  }

  complete(): void {
    this.finishPhrase();
    if (this.publish) this.publishVisibleWords(this.tokens.length);
    this.reset();
  }

  private finishPhrase(): void {
    for (const timer of this.timers) clearTimeout(timer);
    this.timers.clear();
    this.publishVisibleWords(this.phraseTargetWords);
  }

  private publishVisibleWords(count: number): void {
    if (!this.publish || count <= this.visibleWords) return;
    this.visibleWords = Math.min(count, this.tokens.length);
    this.publish(this.tokens.slice(0, this.visibleWords).join(''));
  }

  private reset(): void {
    this.tokens = [];
    this.publish = undefined;
    this.totalSpeechWords = 0;
    this.revealedSpeechWords = 0;
    this.visibleWords = 0;
    this.phraseTargetWords = 0;
  }
}

import { BoardTextReveal, isBoardFormula } from './board-text-reveal';

describe('isBoardFormula', () => {
  it('recognizes LaTeX and arithmetic as formulas', () => {
    expect(isBoardFormula('x + 2 = 4')).toBe(true);
    expect(isBoardFormula('\\frac{1}{2}')).toBe(true);
    expect(isBoardFormula('7')).toBe(true);
  });

  it('leaves ordinary prose eligible for progressive reveal', () => {
    expect(isBoardFormula('La réponse arrive ensuite.')).toBe(false);
  });
});

describe('BoardTextReveal', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('reveals words across the actual duration of successive speech phrases', () => {
    const reveal = new BoardTextReveal();
    const visible: string[] = [];

    expect(reveal.start('alpha beta gamma delta', 4, (text) => visible.push(text))).toBe(true);
    expect(visible).toEqual(['']);

    reveal.revealPhrase(1000, 2);
    vi.advanceTimersByTime(499);
    expect(visible.at(-1)).toBe('');
    vi.advanceTimersByTime(1);
    expect(visible.at(-1)).toBe('alpha ');
    vi.advanceTimersByTime(500);
    expect(visible.at(-1)).toBe('alpha beta ');

    reveal.revealPhrase(2000, 2);
    vi.advanceTimersByTime(1000);
    expect(visible.at(-1)).toBe('alpha beta gamma ');
    vi.advanceTimersByTime(1000);
    expect(visible.at(-1)).toBe('alpha beta gamma delta');
  });

  it('does not progressively reveal a formula', () => {
    const reveal = new BoardTextReveal();
    const visible: string[] = [];

    expect(reveal.start('x = \\frac{1}{2}', 5, (text) => visible.push(text))).toBe(false);
    reveal.revealPhrase(1000, 5);

    expect(visible).toEqual([]);
  });

  it('completes the full text and cancels pending reveal timers', () => {
    const reveal = new BoardTextReveal();
    const visible: string[] = [];

    reveal.start('alpha beta gamma delta', 4, (text) => visible.push(text));
    reveal.revealPhrase(10_000, 2);
    reveal.complete();
    vi.advanceTimersByTime(10_000);

    expect(visible.at(-1)).toBe('alpha beta gamma delta');
    expect(visible).not.toContain('alpha beta gamma delta ');
  });
});

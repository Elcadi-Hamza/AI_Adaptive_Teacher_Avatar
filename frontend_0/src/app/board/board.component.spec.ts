import { formatBoardMath } from './board.component';

describe('formatBoardMath', () => {
  it('converts a LaTeX fraction into plain text', () => {
    expect(formatBoardMath('x = \\frac{1}{2}')).toBe('x = 1/2');
  });

  it('keeps arithmetic grouping clear when formatting fractions', () => {
    expect(formatBoardMath('\\frac{2x+5}{2} = 11')).toBe('(2x + 5)/2 = 11');
  });
});

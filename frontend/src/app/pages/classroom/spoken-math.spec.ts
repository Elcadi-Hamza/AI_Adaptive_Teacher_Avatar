import { spokenMath } from './spoken-math';

describe('Lecture mathématique', () => {
  it('lit les fractions et les puissances', () => {
    expect(spokenMath(String.raw`x^{2}=\frac{1}{2}`)).toBe('x au carré égale un sur deux');
    expect(spokenMath('1/2')).toBe('un sur deux');
    expect(spokenMath('Comment vas-tu ?')).toBe('Comment vas-tu ?');
  });
  it('lit les deux racines du second degré', () => {
    expect(spokenMath(String.raw`\frac{-b\pm\sqrt{\Delta}}{2a}`)).toBe(
      'moins b plus ou moins racine carrée de delta, le tout sur 2 a',
    );
    expect(spokenMath('/qdrt{9}')).toContain('racine carrée de 9');
  });
});

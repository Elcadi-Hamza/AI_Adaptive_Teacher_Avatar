// Only the spoken track changes. Board actions retain their LaTeX.
export function spokenMath(input: string): string {
  let s = input
    .replace(/\\(?:left|right|displaystyle)\b|\\[()[\],;!]|\$/g, ' ')
    .replace(/[\\/]+(?:dfrac|tfrac|frac)\s*/gi, '§')
    .replace(/(?:[\\/]+|\b)(?:sqrt|qdrt)\s*|√/gi, '¤')
    .replace(/\^\s*(?:\{2\}|2\b)|²/g, ' au carré ')
    .replace(/\^\s*(?:\{3\}|3\b)|³/g, ' au cube ')
    .replace(/\\Delta|Δ/g, ' delta ')
    .replace(/\\pm|±/g, ' plus ou moins ')
    .replace(/\\times|\\cdot|×|\*/g, ' fois ');
  for (let i = 0; i < 20; i++) {
    const next = s
      .replace(/§\{([^{}]*)\}\s*\{([^{}]*)\}/g, (_, a, b) =>
        a.trim() === '1' && b.trim() === '2' ? ' un sur deux ' : ` ${a}, le tout sur ${b} `,
      )
      .replace(/¤\{([^{}]*)\}/g, ' racine carrée de $1, ')
      .replace(/¤\(([^()]*)\)/g, ' racine carrée de $1, ');
    if (next === s) break;
    s = next;
  }
  return s
    .replace(/¤/g, ' racine carrée de ')
    .replace(/§/g, ' fraction ')
    .replace(/\b1\s*(?:\/|sur)\s*2\b/g, 'un sur deux')
    .replace(/\//g, ' sur ')
    .replace(/[−–]|-(?=[\d(])|(?<![a-z])-(?=[a-z]\b)|(?<=[xyz])-(?=[abcxyz]\b)|(?<=[\d)])-|\s-\s/g, ' moins ')
    .replace(/\+/g, ' plus ')
    .replace(/=/g, ' égale ')
    .replace(/\^/g, ' puissance ')
    .replace(/(\d)([a-z])\b/gi, '$1 $2')
    .replace(/[{}\\]/g, ' ')
    .replace(/\s+/g, ' ')
    .replace(/ ,/g, ',')
    .replace(/,+/g, ',')
    .replace(/,([.?!]|$)/g, '$1')
    .trim();
}

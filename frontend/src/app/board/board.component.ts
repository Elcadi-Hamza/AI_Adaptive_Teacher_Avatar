import { Component, input } from '@angular/core';

export interface BoardAction {
  type: 'write' | 'highlight' | 'clear';
  latex?: string | null;
}

export interface BoardLine {
  latex: string;
  highlighted: boolean;
}

export function formatBoardMath(value: string | null): string {
  if (!value) return '';

  let text = value;
  const fraction = /\\(?:dfrac|tfrac|frac)\s*\{([^{}]*)\}\s*\{([^{}]*)\}/g;
  let previous: string;
  do {
    previous = text;
    text = text.replace(fraction, (_match, numerator: string, denominator: string) => {
      const group = (part: string) =>
        /^[A-Za-z0-9.]$/.test(part.trim()) ? part.trim() : `(${part.trim()})`;
      return `${group(numerator)}/${group(denominator)}`;
    });
  } while (text !== previous);

  const symbols: Record<string, string> = {
    cdot: '·',
    Delta: 'Δ',
    ge: '≥',
    geq: '≥',
    infty: '∞',
    le: '≤',
    leq: '≤',
    neq: '≠',
    pi: 'π',
    pm: '±',
    times: '×',
  };

  return text
    .replace(/\\(?:left|right)\b/g, '')
    .replace(/\\(?:,|;|:|!|quad|qquad)\s*/g, ' ')
    .replace(/\\(?:text|mathrm|mathbf|mathit|mathbb)\s*\{([^{}]*)\}/g, '$1')
    .replace(/\\([A-Za-z]+)/g, (command, name: string) => symbols[name] ?? '')
    .replace(/[${}]/g, '')
    .replace(/\s*([=+<>±])\s*/g, ' $1 ')
    .replace(/\s+/g, ' ')
    .trim();
}

@Component({
  selector: 'app-board',
  template: `
    <section class="board">
      @if (lines().length) {
        @for (line of lines(); track $index) {
          <div class="board-line" [class.highlighted]="line.highlighted">
            {{ formatLine(line.latex) }}
          </div>
        }
      } @else {
        <span class="placeholder">Tableau prêt</span>
      }
    </section>
  `,
  styles: `
    :host { display: block; }
    .board {
      min-height: 160px;
      display: flex;
      flex-direction: column;
      align-items: stretch;
      justify-content: flex-start;
      gap: .75rem;
      border: 2px solid #0f5132;
      border-radius: 10px;
      background: #163b29;
      color: #fff;
      font-size: 1.5rem;
      padding: 1rem 1.25rem;
      white-space: pre-wrap;
    }
    .board-line {
      padding: .2rem .5rem;
      font-family: 'Times New Roman', serif;
    }
    .board-line.highlighted {
      border-left: 4px solid #f6c945;
      background: rgb(246 201 69 / 14%);
      font-weight: 700;
    }
    .placeholder { opacity: .55; }
  `,
})
export class BoardComponent {
  readonly lines = input<BoardLine[]>([]);
  readonly formatLine = (latex: string) => formatBoardMath(latex);
}

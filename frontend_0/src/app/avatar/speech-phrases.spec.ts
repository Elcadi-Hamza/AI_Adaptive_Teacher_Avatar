import { splitSpeechIntoPhrases } from './speech-phrases';

describe('splitSpeechIntoPhrases', () => {
  it('splits sentences that meet the minimum word count', () => {
    expect(
      splitSpeechIntoPhrases(
        'Nous allons étudier les fractions. Ensuite, nous vérifierons le résultat.',
      ),
    ).toEqual([
      'Nous allons étudier les fractions.',
      'Ensuite, nous vérifierons le résultat.',
    ]);
  });

  it('groups short sentences with following sentences', () => {
    expect(
      splitSpeechIntoPhrases(
        'Oui. On calcule le résultat. Puis vérifions maintenant ensemble.',
      ),
    ).toEqual([
      'Oui. On calcule le résultat.',
      'Puis vérifions maintenant ensemble.',
    ]);
  });

  it('appends a trailing short sentence to the previous phrase', () => {
    expect(
      splitSpeechIntoPhrases('On calcule le résultat. À bientôt.'),
    ).toEqual(['On calcule le résultat. À bientôt.']);
  });

  it('returns no phrases for empty or whitespace-only speech', () => {
    expect(splitSpeechIntoPhrases('')).toEqual([]);
    expect(splitSpeechIntoPhrases(' \n  ')).toEqual([]);
  });
});

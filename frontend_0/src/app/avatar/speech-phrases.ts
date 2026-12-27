const MIN_WORDS_PER_PHRASE = 4;

const sentenceSegmenter = new Intl.Segmenter('fr', {
  granularity: 'sentence',
});

export function splitSpeechIntoPhrases(speech: string): string[] {
  const sentences = Array.from(sentenceSegmenter.segment(speech), ({ segment }) =>
    segment.trim(),
  ).filter(Boolean);
  const phrases: string[] = [];
  let pendingSentences: string[] = [];
  let pendingWordCount = 0;

  for (const sentence of sentences) {
    pendingSentences.push(sentence);
    pendingWordCount += sentence.split(/\s+/u).length;

    if (pendingWordCount >= MIN_WORDS_PER_PHRASE) {
      phrases.push(pendingSentences.join(' '));
      pendingSentences = [];
      pendingWordCount = 0;
    }
  }

  if (pendingSentences.length) {
    const trailingPhrase = pendingSentences.join(' ');
    if (phrases.length) {
      phrases[phrases.length - 1] += ` ${trailingPhrase}`;
    } else {
      phrases.push(trailingPhrase);
    }
  }

  return phrases;
}

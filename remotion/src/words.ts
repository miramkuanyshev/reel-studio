export type Word = {
  word: string;
  start: number;
  end: number;
};

export type PlateProps = {
  kicker: string;
  title: string;
  words: Word[];
};

export const sampleWords: Word[] = [
  {word: "Кожаный", start: 0.12, end: 0.62},
  {word: "поставил", start: 0.62, end: 1.12},
  {word: "задачу", start: 1.12, end: 1.72},
];

export const wordsEnd = (words: Word[]): number =>
  words.reduce((max, word) => Math.max(max, word.end), 0);

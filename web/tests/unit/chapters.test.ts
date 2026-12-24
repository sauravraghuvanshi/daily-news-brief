import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chapterAt, chaptersOf, layOut, secondsAt, xAt } from '../../src/player/chapters.ts';
import type { EditionAudio } from '../../src/types.ts';

/** Ten stories with half-second pauses between them, an opening and a close. */
const chapters = [
  { story: 'open', title: 'Is anything down?', start: 0, end: 20 },
  ...Array.from({ length: 10 }, (_, i) => ({
    story: `s${i + 1}`,
    title: `Story ${i + 1}`,
    start: 20.5 + i * 36,
    end: 56 + i * 36,
  })),
  { story: 'close', title: 'One thing to remember', start: 380.5, end: 396 },
];
const audio: EditionAudio = {
  seconds: 396,
  ready_at: '',
  voices: '',
  chapters,
  lines: [],
  bars: Array.from({ length: 360 }, (_, i) => (i * 37) % 101),
};
const NARROW = { bar: 4, space: 2, gap: 5 };
const WIDE = { bar: 5, space: 3, gap: 9 };
const sizes = [
  [288, NARROW],
  [350, NARROW],
  [680, WIDE],
] as const;

test('the pause after a story still belongs to it', () => {
  assert.equal(chapterAt(chapters, 0), 0);
  assert.equal(chapterAt(chapters, 20.2), 0);
  assert.equal(chapterAt(chapters, 20.5), 1);
  assert.equal(chapterAt(chapters, 9999), 11);
});

test('the wave fills its width exactly, in order, with no story lost', () => {
  for (const [width, shape] of sizes) {
    const segments = layOut(audio, width, shape);
    const last = segments.at(-1);
    assert.equal(segments.length, 12);
    assert.ok(last && Math.abs(last.x + last.width - width) < 0.01, `ends at the edge of ${width}`);
    segments.forEach((segment, i) => {
      const before = segments[i - 1];
      assert.ok(segment.bars.length >= 2);
      assert.ok(!before || segment.x > before.x + before.width, 'there is a gap before each story');
      assert.ok(segment.bars.every((bar) => bar.height >= 0.3 && bar.height <= 1));
    });
  }
});

test('a longer story gets a wider part of the wave', () => {
  const [opening, first] = layOut(audio, 680, WIDE);
  assert.ok(opening && first && first.width > opening.width);
});

test('a place on the wave and a second of the episode turn into each other', () => {
  for (const [width, shape] of sizes) {
    const segments = layOut(audio, width, shape);
    for (const seconds of [0, 12, 20.5, 40, 190.4, 380.5, 396]) {
      assert.ok(Math.abs(secondsAt(segments, xAt(segments, seconds)) - seconds) < 0.01, `${seconds}s at ${width}`);
    }
  }
});

test('a tap in a gap or past the edge goes to the nearest story', () => {
  const segments = layOut(audio, 680, WIDE);
  const [opening, first] = segments;
  assert.ok(opening && first);
  assert.equal(secondsAt(segments, first.x - 1), first.chapter.start);
  assert.equal(secondsAt(segments, opening.x + opening.width + 1), opening.chapter.end);
  assert.equal(secondsAt(segments, -50), 0);
  assert.equal(secondsAt(segments, 9999), 396);
});

test('an episode without chapters or loudness still draws', () => {
  const plain = { ...audio, chapters: [], bars: [] };
  assert.equal(chaptersOf(plain)[0]?.end, 396);
  assert.equal(layOut(plain, 350, NARROW).length, 1);
});

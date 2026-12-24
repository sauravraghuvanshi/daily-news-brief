/** The maths behind the wave: which story plays when, and where it sits on the screen. */

import type { Chapter, EditionAudio } from '../types.ts';

export interface Bar {
  x: number;
  /** From 0 to 1. */
  height: number;
  /** The second of the episode this bar stands for. */
  at: number;
}

export interface Segment {
  index: number;
  chapter: Chapter;
  x: number;
  width: number;
  bars: Bar[];
}

export interface Shape {
  bar: number;
  space: number;
  gap: number;
}

/** An episode always has at least one chapter, even if the server sent none. */
export function chaptersOf(audio: EditionAudio): Chapter[] {
  if (audio.chapters.length) return audio.chapters;
  return [{ story: 'open', title: 'The whole episode', start: 0, end: audio.seconds }];
}

/** The chapter playing at this second. The short pause after a story still belongs to it. */
export function chapterAt(chapters: Chapter[], seconds: number): number {
  let found = 0;
  for (const [index, chapter] of chapters.entries()) if (chapter.start <= seconds + 0.05) found = index;
  return found;
}

/** Shares out the bars by length, so every story gets at least two. */
function share(chapters: Chapter[], total: number): number[] {
  const lengths = chapters.map((c) => Math.max(0.1, c.end - c.start));
  const whole = lengths.reduce((a, b) => a + b, 0);
  const least = 2;
  const spare = Math.max(0, total - least * chapters.length);
  const exact = lengths.map((length) => (length / whole) * spare);
  const counts = exact.map((n) => least + Math.floor(n));
  const order = exact.map((n, i) => [n - Math.floor(n), i] as const).sort((a, b) => b[0] - a[0]);
  let left = least * chapters.length + spare - counts.reduce((a, b) => a + b, 0);
  for (const [, i] of order) {
    if (left <= 0) break;
    counts[i] = (counts[i] ?? least) + 1;
    left -= 1;
  }
  return counts;
}

/** The average loudness between two seconds, from the episode's own bars. */
function loudness(audio: EditionAudio, from: number, to: number): number {
  const { bars, seconds } = audio;
  if (!bars.length || !seconds) return 50;
  const first = Math.min(bars.length - 1, Math.floor((from / seconds) * bars.length));
  const last = Math.max(first + 1, Math.min(bars.length, Math.ceil((to / seconds) * bars.length)));
  const part = bars.slice(first, last);
  return part.reduce((a, b) => a + b, 0) / part.length;
}

/** Lays the wave out across a width, one segment for each story. */
export function layOut(audio: EditionAudio, width: number, shape: Shape): Segment[] {
  const chapters = chaptersOf(audio);
  const { bar, space } = shape;
  const gaps = chapters.length - 1;
  const total = Math.floor((width - shape.gap * gaps + space * chapters.length) / (bar + space));
  const counts = share(chapters, total);
  const used = counts.reduce((sum, count) => sum + count * bar + (count - 1) * space, 0);
  // Whatever is left over widens the gaps, so the wave always ends exactly at the edge.
  const gap = gaps ? Math.max(1, (width - used) / gaps) : 0;

  let x = 0;
  const segments = chapters.map((chapter, index): Segment => {
    const count = counts[index] ?? 2;
    const length = chapter.end - chapter.start;
    const bars = Array.from({ length: count }, (_, k): Bar => {
      const from = chapter.start + (k / count) * length;
      const to = chapter.start + ((k + 1) / count) * length;
      return { x: k * (bar + space), height: loudness(audio, from, to), at: (from + to) / 2 };
    });
    const segment = { index, chapter, x, width: count * bar + (count - 1) * space, bars };
    x += segment.width + gap;
    return segment;
  });

  // Averaging flattens speech, so stretch what's left to use the whole height.
  const all = segments.flatMap((s) => s.bars.map((b) => b.height));
  const low = Math.min(...all);
  const range = Math.max(...all) - low || 1;
  for (const segment of segments) {
    for (const one of segment.bars) one.height = 0.3 + 0.7 * ((one.height - low) / range);
  }
  return segments;
}

/** Where a second of the episode sits on the wave. */
export function xAt(segments: Segment[], seconds: number): number {
  const at = chapterAt(
    segments.map((s) => s.chapter),
    seconds,
  );
  const segment = segments[at];
  if (!segment) return 0;
  const { start, end } = segment.chapter;
  const part = Math.min(1, Math.max(0, (seconds - start) / Math.max(0.1, end - start)));
  return segment.x + part * segment.width;
}

/** The second of the episode under a point on the wave. A gap belongs to the nearer story. */
export function secondsAt(segments: Segment[], x: number): number {
  let best: Segment | undefined;
  let nearest = Infinity;
  for (const segment of segments) {
    const away = Math.max(segment.x - x, x - (segment.x + segment.width), 0);
    if (away < nearest) [best, nearest] = [segment, away];
  }
  if (!best) return 0;
  const { start, end } = best.chapter;
  const part = Math.min(1, Math.max(0, (x - best.x) / best.width));
  return start + part * (end - start);
}

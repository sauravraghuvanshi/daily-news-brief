/**
 * The wave: the episode as bars of sound standing on a horizon, split into numbered stories.
 *
 * Before the episode starts the bars take the shape of the app's icon, a sunrise. Once it's playing,
 * the story you hear stands up from the horizon and the rest sit lower. The sun marks your place.
 */

import {
  memo,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  type RefObject,
} from 'react';
import { counter, spoken } from '../lib/dates.ts';
import type { Edition, EditionAudio } from '../types.ts';
import { chapterAt, chaptersOf, layOut, secondsAt, xAt, type Segment, type Shape } from './chapters.ts';

const NARROW: Shape = { bar: 4, space: 2, gap: 5 };
const WIDE: Shape = { bar: 5, space: 3, gap: 9 };

function useWidth(box: RefObject<HTMLElement | null>): number {
  // A first guess close to the real width, so the wave doesn't jump when it's measured.
  const [width, setWidth] = useState(() => Math.min(680, document.documentElement.clientWidth - 40));
  useEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([entry]) => {
      if (entry) setWidth(Math.round(entry.contentRect.width));
    });
    watch.observe(box.current);
    return () => watch.disconnect();
  }, [box]);
  return width;
}

/** "Story 2: headline", or the name of the opening and the close. */
function nameOf(edition: Edition, audio: EditionAudio, index: number): string {
  const chapter = chaptersOf(audio)[index];
  const story = edition.stories.find((s) => s.id === chapter?.story);
  return story ? `Story ${story.position}: ${story.headline}` : (chapter?.title ?? '');
}

interface Props {
  edition: Edition;
  audio: EditionAudio;
  time: number;
  /** False until the reader presses play. */
  started: boolean;
  /** Called while the reader drags, and with null when they let go. */
  onDrag: (seconds: number | null) => void;
  /** `byKey` is true for the keyboard, which moves the place without starting the sound. */
  onSeek: (seconds: number, byKey?: boolean) => void;
  onChapter: (index: number) => void;
}

export function Wave({ edition, audio, time, started, onDrag, onSeek, onChapter }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const width = useWidth(box);
  const segments = useMemo(() => layOut(audio, width, width < 480 ? NARROW : WIDE), [audio, width]);
  const chapters = chaptersOf(audio);
  const now = chapterAt(chapters, time);

  return (
    <div className="wave-box">
      <Slider {...{ edition, audio, time, onDrag, onSeek, segments, box }}>
        <div className="wave-bars">
          {segments.map((segment) => (
            <Bars
              key={segment.index}
              segment={segment}
              width={width}
              mode={!started ? 'rest' : segment.index === now ? 'now' : 'low'}
              played={segment.bars.filter((bar) => bar.at <= time).length}
            />
          ))}
        </div>
        <span className="sun" style={{ transform: `translateX(${xAt(segments, time)}px)` }} />
      </Slider>
      <Numbers {...{ edition, segments, onChapter }} now={started ? now : -1} />
    </div>
  );
}

interface BarsProps {
  segment: Segment;
  width: number;
  mode: 'rest' | 'now' | 'low';
  played: number;
}

const Bars = memo(function Bars({ segment, width, mode, played }: BarsProps) {
  return (
    <div className={`wave-story ${mode}`} style={{ left: segment.x, width: segment.width }}>
      {segment.bars.map((bar, i) => {
        const arch = 0.25 + 0.75 * Math.sin((Math.PI * (segment.x + bar.x)) / width);
        const size =
          mode === 'rest' ? arch * (0.45 + 0.55 * bar.height) : mode === 'now' ? bar.height : bar.height * 0.5;
        return (
          <i
            key={i}
            className={i < played ? 'played' : ''}
            style={{ left: bar.x, transform: `translateY(${((1 - size) * 100).toFixed(1)}%)` }}
          />
        );
      })}
    </div>
  );
});

interface SliderProps {
  edition: Edition;
  audio: EditionAudio;
  time: number;
  onDrag: (seconds: number | null) => void;
  onSeek: (seconds: number, byKey?: boolean) => void;
  segments: Segment[];
  box: RefObject<HTMLDivElement | null>;
  children: ReactNode;
}

/** The bars as a slider: drag it, tap it, or use the arrow, page, home and end keys. */
function Slider({ edition, audio, time, onDrag, onSeek, segments, box, children }: SliderProps) {
  const dragging = useRef<{ x: number; moved: boolean } | null>(null);
  // While the slider has focus, its words only change when the reader moves it. Otherwise a screen
  // reader would talk over the podcast every second.
  const [held, setHeld] = useState<number | null>(null);
  const chapters = chaptersOf(audio);

  const secondsUnder = (event: PointerEvent) =>
    secondsAt(segments, event.clientX - (box.current?.getBoundingClientRect().left ?? 0));

  function press(event: PointerEvent<HTMLDivElement>) {
    if (event.button) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const mouse = event.pointerType === 'mouse';
    dragging.current = { x: event.clientX, moved: mouse };
    if (mouse) onDrag(secondsUnder(event));
  }

  function drag(event: PointerEvent<HTMLDivElement>) {
    const now = dragging.current;
    if (!now) return;
    // A finger that only wanted to scroll the page shouldn't move the sun.
    now.moved ||= Math.abs(event.clientX - now.x) > 4;
    if (now.moved) onDrag(secondsUnder(event));
  }

  function release(event: PointerEvent<HTMLDivElement>) {
    if (!dragging.current) return;
    const at = secondsUnder(event);
    dragging.current = null;
    onDrag(null);
    setHeld(at);
    onSeek(at);
  }

  function cancel() {
    dragging.current = null;
    onDrag(null);
  }

  function steer(event: KeyboardEvent<HTMLDivElement>) {
    const here = chapterAt(chapters, time);
    const keys: Record<string, number | undefined> = {
      ArrowLeft: time - 5,
      ArrowDown: time - 5,
      ArrowRight: time + 5,
      ArrowUp: time + 5,
      PageUp: chapters[here - 1]?.start ?? 0,
      PageDown: chapters[here + 1]?.start,
      Home: 0,
      End: audio.seconds - 1,
    };
    const wanted = keys[event.key];
    if (wanted === undefined) return;
    event.preventDefault();
    const at = Math.min(audio.seconds - 1, Math.max(0, wanted));
    setHeld(at);
    onSeek(at, true);
  }

  const told = Math.round(held ?? time);
  return (
    <div
      ref={box}
      className="wave"
      role="slider"
      tabIndex={0}
      aria-label="Place in the episode"
      aria-valuemin={0}
      aria-valuemax={Math.round(audio.seconds)}
      aria-valuenow={told}
      aria-valuetext={`${spoken(told)} of ${spoken(audio.seconds)}. ${nameOf(edition, audio, chapterAt(chapters, told))}`}
      onPointerDown={press}
      onPointerMove={drag}
      onPointerUp={release}
      onPointerCancel={cancel}
      onKeyDown={steer}
      onFocus={() => setHeld(time)}
      onBlur={() => setHeld(null)}
    >
      {children}
    </div>
  );
}
interface NumbersProps {
  edition: Edition;
  segments: Segment[];
  now: number;
  onChapter: (index: number) => void;
}

/** One number under each story. Arrow keys move between them, so they are one stop for the keyboard. */
function Numbers({ edition, segments, now, onChapter }: NumbersProps) {
  const stories = segments.flatMap((segment) => {
    const story = edition.stories.find((s) => s.id === segment.chapter.story);
    return story ? [{ segment, story }] : [];
  });
  const [stop, setStop] = useState(0);
  const row = useRef<HTMLDivElement>(null);

  function move(event: KeyboardEvent) {
    const next = { ArrowRight: stop + 1, ArrowLeft: stop - 1, Home: 0, End: stories.length - 1 }[event.key];
    if (next === undefined || !stories[next]) return;
    event.preventDefault();
    setStop(next);
    row.current?.querySelectorAll('button')[next]?.focus();
  }

  return (
    <div className="wave-numbers" role="toolbar" aria-label="Play a story by its number" ref={row} onKeyDown={move}>
      {stories.map(({ segment, story }, i) => (
        <button
          key={story.id}
          type="button"
          tabIndex={i === stop ? 0 : -1}
          style={{ left: segment.x + segment.width / 2 }}
          aria-current={segment.index === now || undefined}
          aria-label={`Story ${story.position}: ${story.headline}`}
          onClick={() => {
            setStop(i);
            onChapter(segment.index);
          }}
        >
          {story.position}
        </button>
      ))}
    </div>
  );
}

/** The time so far and the whole length, on either side of what's playing. */
export function Times({ time, seconds, children }: { time: number; seconds: number; children: ReactNode }) {
  return (
    <div className="times">
      <span aria-hidden="true">{counter(time)}</span>
      <span className="times-now">{children}</span>
      <span>
        <span className="unseen">Length: </span>
        {counter(seconds)}
      </span>
    </div>
  );
}

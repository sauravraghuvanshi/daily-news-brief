import { useEffect, useRef, useState } from 'react';
import { counter } from '../lib/dates.ts';
import type { Edition, EditionAudio } from '../types.ts';
import { chaptersOf } from './chapters.ts';

interface Props {
  id: string;
  edition: Edition;
  audio: EditionAudio;
  /** The second that's playing, or -1 before the episode has started. */
  time: number;
  onSeek: (seconds: number) => void;
}

/** What was said, line by line. It follows the sound until the reader scrolls it themselves. */
export function Transcript({ id, edition, audio, time, onSeek }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [following, setFollowing] = useState(true);
  const now = audio.lines.findLastIndex((line) => line.start <= time + 0.05);

  useEffect(() => {
    const line = box.current?.querySelector<HTMLElement>('[aria-current]');
    if (!following || !line || !box.current) return;
    const middle = line.offsetTop - box.current.clientHeight / 2 + line.offsetHeight / 2;
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    box.current.scrollTo({ top: middle, behavior: calm ? 'auto' : 'smooth' });
  }, [now, following]);

  const stop = () => setFollowing(false);
  return (
    <div className="transcript-box" id={id}>
      <div
        className="transcript"
        ref={box}
        role="region"
        aria-label="Transcript"
        tabIndex={0}
        onWheel={stop}
        onTouchMove={stop}
        onKeyDown={(event) => {
          if (/^(Arrow|Page|Home|End)/.test(event.key)) stop();
        }}
      >
        {chaptersOf(audio).map((chapter) => {
          const lines = audio.lines.map((line, i) => ({ line, i })).filter(({ line }) => line.story === chapter.story);
          const story = edition.stories.find((s) => s.id === chapter.story);
          return (
            <section key={chapter.story}>
              <h3>
                {story && <b>{story.position}</b>} {chapter.title}
              </h3>
              {lines.map(({ line, i }) => (
                <button
                  key={i}
                  type="button"
                  className={`line ${line.speaker}`}
                  aria-current={i === now || undefined}
                  onClick={() => {
                    setFollowing(true);
                    onSeek(line.start);
                  }}
                >
                  <span className="line-at">{counter(line.start)}</span>
                  <span>
                    <span className="unseen">{line.speaker === 'host' ? 'Host: ' : 'Guest: '}</span>
                    {line.text}
                  </span>
                </button>
              ))}
            </section>
          );
        })}
      </div>
      {!following && time >= 0 && (
        <button type="button" className="button follow" onClick={() => setFollowing(true)}>
          Back to the line that's playing
        </button>
      )}
    </div>
  );
}

/** The full player, near the top of an edition. */

import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { duration } from '../lib/dates.ts';
import { useStore } from '../lib/store.ts';
import type { Edition, EditionAudio } from '../types.ts';
import { Back15, Down, Forward15, Next, Pause, Play, Previous } from '../ui/icons.tsx';
import { chapterAt, chaptersOf } from './chapters.ts';
import * as control from './player.ts';
import { fullPlayerInView, player, RATES } from './player.ts';
import { Transcript } from './transcript.tsx';
import { Times, Wave } from './wave.tsx';

interface Props {
  edition: Edition;
  audio: EditionAudio;
  /** Where the reader stopped last time. */
  position: number;
}

export function FullPlayer({ edition, audio, position }: Props) {
  const now = useStore(player);
  const [drag, setDrag] = useState<number | null>(null);
  const [reading, setReading] = useState(false);
  const box = useRef<HTMLElement>(null);
  const transcript = useId();
  const mine = now.edition?.id === edition.id;
  const stopped = useMemo(() => control.placeIn(edition, position), [edition, position]);
  // Where the keyboard has moved to while another edition is playing.
  const [spot, setSpot] = useState<number | null>(null);
  const resting = spot ?? stopped;

  useEffect(() => control.offer(edition, stopped), [edition, stopped]);
  useEffect(() => () => control.withdraw(edition.id), [edition.id]);

  // The small bar at the bottom takes over once this one has scrolled away.
  useEffect(() => {
    if (!box.current) return;
    fullPlayerInView.set(edition.id);
    const watch = new IntersectionObserver(([entry]) => {
      const seen = entry?.isIntersecting ?? false;
      fullPlayerInView.set((old) => (seen ? edition.id : old === edition.id ? '' : old));
    });
    watch.observe(box.current);
    return () => {
      watch.disconnect();
      fullPlayerInView.set((old) => (old === edition.id ? '' : old));
    };
  }, [edition.id]);

  const started = mine && now.started;
  const time = drag ?? (mine ? now.time : resting);
  const chapters = chaptersOf(audio);
  const chapter = chapters[chapterAt(chapters, time)];
  const story = edition.stories.find((s) => s.id === chapter?.story);
  const sounding = mine && (now.playing || now.waiting);

  const start = () => (mine ? control.toggle() : control.play(edition, resting));
  const seek = (seconds: number, byKey = false) => {
    if (started || (byKey && mine)) control.seek(seconds);
    else if (byKey) setSpot(seconds);
    else control.play(edition, seconds);
  };

  return (
    <section className="player" aria-label="Podcast" ref={box}>
      <Wave
        {...{ edition, audio, time, started }}
        onDrag={setDrag}
        onSeek={seek}
        onChapter={(index) => {
          const target = chapters[index];
          if (target) control.playStory(edition, target.story);
        }}
      />
      <Times time={time} seconds={audio.seconds}>
        {started || time !== stopped ? (
          story ? (
            <>
              <b>{story.position}</b> {story.headline}
            </>
          ) : (
            chapter?.title
          )
        ) : stopped ? (
          `You stopped here. ${duration(audio.seconds - stopped)} left.`
        ) : (
          'Drag the wave or tap a number.'
        )}
      </Times>
      <div className="transport">
        <button
          type="button"
          className="round"
          aria-label="Previous story"
          disabled={!started}
          onClick={control.previousStory}
        >
          <Previous />
        </button>
        <button
          type="button"
          className="round"
          aria-label="Back 15 seconds"
          disabled={!started}
          onClick={() => control.jump(-15)}
        >
          <Back15 width="32" height="32" />
        </button>
        <button
          type="button"
          className={`round big ${mine && now.waiting ? 'waiting' : ''}`}
          aria-label={sounding ? 'Pause' : stopped && !started ? 'Carry on listening' : 'Play'}
          onClick={start}
        >
          {sounding ? <Pause width="34" height="34" /> : <Play width="34" height="34" />}
        </button>
        <button
          type="button"
          className="round"
          aria-label="Forward 15 seconds"
          disabled={!started}
          onClick={() => control.jump(15)}
        >
          <Forward15 width="32" height="32" />
        </button>
        <button type="button" className="round" aria-label="Next story" disabled={!started} onClick={control.nextStory}>
          <Next />
        </button>
      </div>
      <div className="player-more">
        <label className="speed">
          Speed
          <select value={now.rate} onChange={(event) => control.setRate(Number(event.target.value))}>
            {RATES.map((rate) => (
              <option key={rate} value={rate}>
                {rate}×
              </option>
            ))}
          </select>
          <Down width="18" height="18" />
        </label>
        {audio.lines.length > 0 && (
          <button
            type="button"
            className="reveal"
            aria-expanded={reading}
            aria-controls={reading ? transcript : undefined}
            onClick={() => setReading(!reading)}
          >
            Transcript
            <Down width="18" height="18" />
          </button>
        )}
      </div>
      {mine && now.problem && (
        <p className="told bad" role="alert">
          {now.problem}
        </p>
      )}
      {reading && (
        <Transcript id={transcript} edition={edition} audio={audio} time={started ? time : -1} onSeek={seek} />
      )}
    </section>
  );
}

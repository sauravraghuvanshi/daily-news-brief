/** Everything in one edition, in reading order. Today and every past day both use it. */

import { useEffect, useId, useState, type FormEvent, type ReactNode } from 'react';
import { atTime, dayMonth, duration, longDay } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import { markOpened } from '../lib/opened.ts';
import { keepForLater } from '../lib/pwa.ts';
import { go, jumpTo, Link, place } from '../lib/router.tsx';
import { FullPlayer } from '../player/full.tsx';
import type { Around, Edition, EditionRow, Progress } from '../types.ts';
import { Away, Bars } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import { Sunrise } from '../ui/sunrise.tsx';
import { takeMarks } from './marks.ts';
import { Markets } from './markets.tsx';
import { Story } from './story.tsx';
import { useTopicNames } from './topics.ts';

interface Props {
  edition: Edition;
  marks: Around;
  /** True only when this came out today. */
  fresh: boolean;
  /** Shown above the date when this isn't today's edition. */
  label?: string;
  /** The newest look at the services. Without it, the edition's own is shown. */
  status?: { text: string; checked: string };
  /** Goes under the player. */
  offer?: ReactNode;
  /** Called when the audio has finished recording. */
  onAudio?: () => void;
}

export function EditionView({ edition, marks, fresh, label, status, offer, onAudio }: Props) {
  const me = useMe();
  const topic = useTopicNames();
  const { stories, audio } = edition;
  const ready = `Ready ${atTime(edition.ready_at, me.timezone)}`;
  const length = audio ? `, ${duration(audio.seconds)}` : '';
  const kicker = [label, edition.kind === 'weekly' && 'Weekly review'].filter(Boolean).join('. ');

  useEffect(
    () =>
      takeMarks(
        marks,
        edition.stories.map((s) => s.id),
      ),
    [marks, edition],
  );
  useEffect(() => {
    if (!me.owner) return;
    const timer = setTimeout(() => markOpened(edition.id), 3000);
    return () => clearTimeout(timer);
  }, [me.owner, edition.id]);
  useEffect(() => (fresh ? keepForLater(edition) : undefined), [fresh, edition]);
  // Arriving from another screen starts at the story, without a long scroll down to it.
  useEffect(() => {
    const { hash, returning } = place.get();
    if (hash && !returning) jumpTo(hash);
  }, [edition.id]);

  return (
    <>
      <div className="day">
        <h2>
          {kicker && <span className="kicker">{kicker}</span>} {longDay(edition.date)}
        </h2>
        <p className="small">{`${ready}. ${stories.length} stories${length}.`}</p>
        {marks.also?.map((other) => (
          <Also key={other.id} other={other} fresh={fresh} />
        ))}
      </div>
      {audio ? (
        <FullPlayer edition={edition} audio={audio} position={marks.position} />
      ) : (
        <NoAudio edition={edition} onAudio={onAudio} />
      )}
      {offer}
      <IsAnythingDown edition={edition} status={status} />
      <section className="minute" aria-labelledby="minute">
        <h2 id="minute">In one minute</h2>
        <ol>
          {edition.one_minute.map((item) => (
            <li key={item.story}>
              <Link to={`#${item.story}`}>
                <b aria-hidden="true">{stories.find((s) => s.id === item.story)?.position}</b>
                <span>
                  <Prose>{item.text}</Prose>
                </span>
              </Link>
            </li>
          ))}
        </ol>
        {(edition.markets?.length || edition.calls?.length) && (
          <p className="to-markets">
            <Link to="#markets">
              The markets
              {edition.calls?.length ? ` and ${edition.calls.length} ${edition.calls.length === 1 ? 'stock' : 'stocks'} to watch` : ''}
            </Link>
          </p>
        )}
      </section>
      <section aria-labelledby="stories">
        <h2 id="stories" className="unseen">
          The stories
        </h2>
        {stories.map((story) => (
          <Story key={story.id} edition={edition} story={story} topic={topic(story.topic)} />
        ))}
      </section>
      <Markets edition={edition} />
      {edition.remember && (
        <section className="remember" aria-labelledby="remember">
          <h2 id="remember">If you remember one thing</h2>
          <p>
            <Prose>{edition.remember.text}</Prose>
          </p>
        </section>
      )}
      {edition.market && (
        <section className="market" aria-labelledby="market">
          <h2 id="market">The market close</h2>
          <p>{edition.market.text}</p>
          <p className="small">
            {edition.market.as_of}. <Away href={edition.market.url}>{edition.market.publisher}</Away>
          </p>
        </section>
      )}
      <section className="end" aria-labelledby="end">
        <Sunrise />
        <h2 id="end">{fresh ? "You're done for today." : "That's the whole edition."}</h2>
      </section>
      {fresh && me.owner && <AskMissed />}
      <Footnotes edition={edition} />
    </>
  );
}

/** The way to the other edition of a day that has two: the weekly review comes beside a brief. */
function Also({ other, fresh }: { other: EditionRow; fresh: boolean }) {
  const review = other.kind === 'weekly';
  const length = other.seconds ? duration(other.seconds) : `${other.stories} stories`;
  return (
    <p className="small">
      There's also{' '}
      <Link to={fresh && !review ? '/' : `/archive/${other.id}`}>{review ? 'the weekly review' : "that day's brief"}</Link>
      {`, ${length}.`}
    </p>
  );
}

function IsAnythingDown({ edition, status }: Pick<Props, 'edition' | 'status'>) {
  const { timezone } = useMe();
  const text = status?.text ?? edition.status.text;
  const checked = status ? status.checked : edition.status.checked_at;
  return (
    <section className="down" aria-labelledby="down">
      <h2 id="down">{status ? 'Is anything down?' : 'Was anything down?'}</h2>
      <p>
        <Prose>{text || "The first check hasn't finished yet."}</Prose>
      </p>
      <p className="small">
        {checked && `Checked ${atTime(checked, timezone)}. `}
        {status && <Link to="/status">See every service</Link>}
      </p>
    </section>
  );
}

/** The text comes first and the audio a few minutes later. This waits for it, or says it isn't coming. */
function NoAudio({ edition, onAudio }: Pick<Props, 'edition' | 'onAudio'>) {
  const waiting = onAudio !== undefined && !edition.audio_note;
  const { data } = useLoad<Progress>(waiting ? `/api/progress/${edition.id}` : null, 15_000);
  const recording = data?.status === 'running' || data?.status === 'text';
  const done = waiting && data?.status === 'done';
  useEffect(() => {
    if (done) onAudio?.();
  }, [done, onAudio]);
  if (waiting && (recording || !data)) {
    return (
      <p className="no-audio" role="status">
        <Bars /> The text is ready. The audio is still being recorded, which takes about five minutes.
      </p>
    );
  }
  return <p className="no-audio">{edition.audio_note || "There's no audio for this edition. The text is complete."}</p>;
}

function AskMissed() {
  const [text, setText] = useState('');
  const id = useId();
  function send(event: FormEvent) {
    event.preventDefault();
    go(`/ask?q=${encodeURIComponent(text.trim() || 'Did I miss anything big today?')}`);
  }
  return (
    <form className="ask-missed" onSubmit={send}>
      <label htmlFor={id}>Did I miss anything?</label>
      <p className="help" id={`${id}-help`}>
        Name something you expected to see here.
      </p>
      <div className="ask-row">
        <input
          id={id}
          type="text"
          value={text}
          maxLength={400}
          autoComplete="off"
          aria-describedby={`${id}-help`}
          onChange={(event) => setText(event.target.value)}
        />
        <button type="submit" className="button">
          Ask
        </button>
      </div>
    </form>
  );
}

/** What we couldn't check, what we got wrong, and what we missed. */
function Footnotes({ edition }: { edition: Edition }) {
  const { corrections, missed } = edition;
  const notes = [edition.audio && edition.audio_note, ...edition.notes].filter(Boolean);
  return (
    <div className="footnotes">
      {notes.length > 0 && (
        <section aria-labelledby="notes">
          <h2 id="notes">What we couldn't check</h2>
          <ul>
            {notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </section>
      )}
      {corrections.length > 0 && (
        <section aria-labelledby="corrections">
          <h2 id="corrections">Corrections</h2>
          <ul>
            {corrections.map((one) => (
              <li key={one.story + one.at}>
                {one.sentence}{' '}
                <Link to={`/archive/${one.edition}#${one.story}`}>
                  <Prose>{`${one.headline}, ${dayMonth(one.edition)}`}</Prose>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
      {missed && missed.items.length > 0 && (
        <section aria-labelledby="missed">
          <h2 id="missed">What we missed last week</h2>
          <ul>
            {missed.items.map((item) => (
              <li key={item.what}>
                <Away href={item.url}>{item.what}</Away> {item.reason} {item.fix}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

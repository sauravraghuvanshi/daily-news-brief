/** The talk on screen: whether the microphone is on, the time left, what's being said, and End. */

import { useEffect, useRef, useState } from 'react';
import { counter } from '../lib/dates.ts';
import { useStore } from '../lib/store.ts';
import { AnswerLinks } from '../ui/answer-links.tsx';
import { Microphone, Stop } from '../ui/icons.tsx';
import { Bars } from '../ui/parts.tsx';
import type { TalkSession } from './session.ts';
import './talk.css';

export default function Talk({ session, onClose }: { session: TalkSession; onClose: () => void }) {
  const { phase, turns, links, looking, until, note, failed } = useStore(session.state);
  const heading = useRef<HTMLHeadingElement>(null);
  const latest = useRef<HTMLDivElement>(null);
  const over = phase === 'over';

  // Leaving the screen ends the talk. The short wait lets React's own double check of effects pass.
  const leaving = useRef(0);
  useEffect(() => {
    clearTimeout(leaving.current);
    return () => {
      leaving.current = window.setTimeout(session.end);
    };
  }, [session]);
  useEffect(() => heading.current?.focus(), [over]);
  useEffect(() => {
    latest.current?.scrollIntoView({ block: 'nearest' });
  }, [turns, looking]);

  if (over) {
    return (
      <section className="talk-over" aria-labelledby="talk-over">
        <h2 id="talk-over" ref={heading} tabIndex={-1}>
          {failed ? "Talk isn't working" : 'The microphone is off'}
        </h2>
        <p>{note || 'The talk has ended, and nothing from it was kept.'}</p>
        <AnswerLinks links={links} />
        <button type="button" className="button" onClick={onClose}>
          {failed ? 'Type a question instead' : 'Back to questions'}
        </button>
      </section>
    );
  }

  return (
    <section className="talk" aria-labelledby="talk">
      <div className="talk-top">
        <h2 id="talk" ref={heading} tabIndex={-1}>
          <Microphone />
          {phase === 'live' ? 'The microphone is on' : 'Turning the microphone on'}
        </h2>
        <Voices session={session} />
        <div className="talk-row">
          {phase === 'live' ? <TimeLeft until={until} /> : <Bars />}
          <button type="button" className="button talk-end" onClick={session.end}>
            <Stop width="20" height="20" />
            End
          </button>
        </div>
      </div>
      <div className="captions" aria-live="polite" aria-label="What's being said">
        {turns.length === 0 && phase === 'live' && (
          <p className="small">Say what you'd like to know. You can also say “play story 3”, “save this” or “stop”.</p>
        )}
        {turns.map((turn, i) => (
          <p key={i} className={turn.who}>
            <b>{turn.who === 'reader' ? 'You' : 'Brief'}</b> {turn.text}
          </p>
        ))}
        {looking && (
          <p className="small">
            <Bars /> Looking that up
          </p>
        )}
        <div ref={latest} />
      </div>
      <AnswerLinks links={links} />
    </section>
  );
}

function TimeLeft({ until }: { until: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return <p>{counter((until - now) / 1000)} left</p>;
}

const SHAPE = [0.3, 0.55, 0.78, 0.94, 1, 0.94, 0.78, 0.55, 0.3];

/** The sun from the app's mark. It rises in orange with your voice, and in white with the reply. */
function Voices({ session }: { session: TalkSession }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let frame = 0;
    const draw = () => {
      const { reader, voice } = session.loudness();
      const loud = Math.max(reader, voice);
      box.current?.classList.toggle('reply', voice > reader);
      box.current?.querySelectorAll('i').forEach((bar, i) => {
        const size = (SHAPE[i] ?? 0) * (0.45 + 0.55 * loud);
        bar.style.transform = `translateY(${((1 - size) * 100).toFixed(1)}%)`;
      });
      frame = requestAnimationFrame(draw);
    };
    draw();
    return () => cancelAnimationFrame(frame);
  }, [session]);
  return (
    <div className="voices" ref={box} aria-hidden="true">
      {SHAPE.map((size, i) => (
        <i key={i} style={{ transform: `translateY(${(1 - size * 0.5) * 100}%)` }} />
      ))}
    </div>
  );
}

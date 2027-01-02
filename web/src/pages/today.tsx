/** The first view of the daily brief: today's, or an honest word about why it isn't here yet. */

import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { EditionView } from '../edition/edition.tsx';
import { call, savedCopy } from '../lib/api.ts';
import { clock, dayOf, longDay, shortDay } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { recall, remember } from '../lib/local.ts';
import { useMe } from '../lib/me.ts';
import { Link } from '../lib/router.tsx';
import { useStore } from '../lib/store.ts';
import type { CatchUp, Edition, Progress, Today } from '../types.ts';
import { Action, Bars, Problem } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import { Sunrise } from '../ui/sunrise.tsx';

/** Looks again often while something is about to change, and rarely once today's brief is here. */
function pace(today: Today | undefined): number {
  if (savedCopy.get()) return 20_000;
  if (today?.state === 'building') return 10_000;
  if (today?.state === 'late' || today?.state === 'waiting') return 30_000;
  return 300_000;
}

export function TodayView() {
  const me = useMe();
  const from = useLoad<Today>('/api/today', pace);
  const [today, newer, open] = useSteady(from.data);

  if (!today) return from.problem ? <Problem again={from.again}>{from.problem.message}</Problem> : <Opening />;
  const { edition } = today;
  if (!edition) return <NoEdition today={today} again={from.again} />;

  const fresh = edition.date === dayOf(new Date(), me.timezone);
  return (
    <>
      {newer && (
        <p className="newer" role="status">
          Today's brief is ready.{' '}
          <button type="button" className="button" onClick={open}>
            Open it
          </button>
        </p>
      )}
      {(!fresh || today.state !== 'ready') && !newer && (
        <Why today={today} edition={edition} fresh={fresh} again={from.again} />
      )}
      <EditionView
        key={edition.id}
        edition={edition}
        marks={today}
        fresh={fresh}
        label={fresh ? undefined : 'The last edition'}
        status={today.status}
        onAudio={from.again}
        offer={today.catch_up && <SinceLastTime catchUp={today.catch_up} />}
      />
    </>
  );
}

/** Keeps the page still while someone is part-way down it. A new edition waits for a tap. */
function useSteady(latest: Today | undefined): [Today | undefined, boolean, () => void] {
  const [held, setHeld] = useState<Today | undefined>(latest);
  const changed = held?.edition && latest?.edition && held.edition.id !== latest.edition.id;
  const newer = Boolean(changed && scrollY > 300);
  if (latest !== held && !newer) setHeld(latest);
  const open = useCallback(() => {
    scrollTo(0, 0);
    setHeld(latest);
  }, [latest]);
  return [newer ? held : latest, newer, open];
}

/** The shape of the page while the first answer is on its way. */
const Opening = () => (
  <div aria-busy="true">
    <p className="loading" role="status">
      <Bars />
      Getting your brief
    </p>
    <div className="horizon" aria-hidden="true" />
  </div>
);

/** Why the edition below isn't today's, and what happens next. */
function Why({ today, edition, fresh, again }: { today: Today; edition: Edition; fresh: boolean; again: () => void }) {
  const { timezone, owner } = useMe();
  const saved = useStore(savedCopy);
  const due = today.expected ? clock(today.expected, timezone) : '';
  // What isn't here yet: the weekly review, today's brief, or another day's that the owner asked for.
  const review = today.expects === 'weekly';
  const other = fresh && edition.kind === 'daily';
  const name = review ? "This week's review" : other ? 'Another edition' : "Today's brief";
  const below = fresh ? '' : `Below is the last one, from ${longDay(edition.date)}.`;

  // A saved copy can't know what has happened since, so it says only what it is.
  if (saved && !fresh) {
    return (
      <Notice heading="Today's brief needs a connection.">
        <Prose>{below}</Prose> This page changes by itself when you're back online.
      </Notice>
    );
  }
  if (saved) return null;
  if (today.state === 'building') {
    return (
      <Making
        progress={today.building}
        heading={`${name} is being made.`}
        note={`${due && `It should be ready by ${due}.`} ${below}`}
      />
    );
  }
  if (today.state === 'waiting') {
    return (
      <Notice heading={due ? `${name} is due at ${due}.` : `${name} isn't ready yet.`}>
        <Prose>{below}</Prose> This page changes by itself when it's ready.
      </Notice>
    );
  }
  if (today.state === 'late') {
    return (
      <Notice heading={`${name} is running late.`}>
        {due && `It was due at ${due}, and the app is still trying. `}
        <Prose>{below}</Prose>
      </Notice>
    );
  }
  if (today.state === 'failed') {
    return (
      <Notice heading={`${name} didn't finish.`}>
        <Prose>{below}</Prose>{' '}
        {owner ? 'You can make it again now. It takes about ten minutes.' : 'Its owner can make it again.'}
        {owner && <BuildNow kind={review ? 'weekly' : 'daily'} again={again} />}
      </Notice>
    );
  }
  return (
    <Notice heading="There's no brief today.">
      <Prose>{below}</Prose>
    </Notice>
  );
}

function Notice({ heading, children }: { heading: string; children: ReactNode }) {
  return (
    <div className="notice" role="status">
      <p className="notice-heading">{heading}</p>
      <div>{children}</div>
    </div>
  );
}

/** The sun comes up one bar at a time: a run has nine steps, and so does the mark. */
export function Making({ progress, heading, note }: { progress: Progress | null; heading: string; note?: string }) {
  const done = Math.min(8, progress?.done ?? 0);
  return (
    <div className="making" role="status">
      <Sunrise lit={done} busy />
      <p className="notice-heading">{heading}</p>
      <p>
        {progress?.now ? `Now: ${progress.now.charAt(0).toLowerCase()}${progress.now.slice(1)}.` : 'Getting ready.'}
      </p>
      {note?.trim() && (
        <p className="small">
          <Prose>{note}</Prose>
        </p>
      )}
    </div>
  );
}

function BuildNow({ kind = 'daily', again }: { kind?: Edition['kind']; again: () => void }) {
  const build = async () => {
    await call('POST', '/api/build', { body: { kind } });
    again();
  };
  return <Action act={build}>{kind === 'weekly' ? "Make this week's review now" : "Make today's brief now"}</Action>;
}

function NoEdition({ today, again }: { today: Today; again: () => void }) {
  const { timezone, owner } = useMe();
  const due = today.expected ? clock(today.expected, timezone) : '';
  if (today.state === 'building') {
    return (
      <section aria-labelledby="first">
        <h2 id="first">Your first brief</h2>
        <Making
          progress={today.building}
          heading="It's being made now."
          note="It takes about ten minutes. You can leave and come back."
        />
      </section>
    );
  }
  return (
    <section aria-labelledby="first">
      <h2 id="first">No brief yet</h2>
      <div className="empty">
        <Sunrise lit={0} />
        <p>{firstOne(today.state, due)}</p>
        {owner && (
          <>
            <p>
              {today.state === 'failed' ? 'You can' : "If you don't want to wait,"} make one now. It takes about ten
              minutes.
            </p>
            <BuildNow again={again} />
          </>
        )}
      </div>
    </section>
  );
}

function firstOne(state: Today['state'], due: string): string {
  if (state === 'late') return `Your first brief is running late. It was due at ${due}, and the app is still trying.`;
  if (state === 'failed') return "Your first brief didn't finish.";
  if (due) return `The first one is due at ${due}. It will show up here by itself.`;
  return 'The first one will show up here on your next edition day.';
}

/** After a few days away: the five stories that mattered, once, and then it's gone. */
function SinceLastTime({ catchUp }: { catchUp: CatchUp }) {
  const key = `${catchUp.from}/${catchUp.to}`;
  const [hidden, setHidden] = useState(() => recall('caught-up', '') === key);
  useEffect(() => {
    if (hidden) remember('caught-up', key);
  }, [hidden, key]);
  if (hidden) return null;
  return (
    <section className="since" aria-labelledby="since">
      <h2 id="since">Since you were last here</h2>
      <p className="small">
        <Prose>{`The stories that mattered most, ${shortDay(catchUp.from)} to ${shortDay(catchUp.to)}.`}</Prose>
      </p>
      <ul>
        {catchUp.stories.map((story) => (
          <li key={story.id}>
            <Link to={`/archive/${story.edition}#${story.id}`}>
              <Prose>{story.one_line}</Prose>
            </Link>
          </li>
        ))}
      </ul>
      <button type="button" className="button quiet" onClick={() => setHidden(true)}>
        Hide this
      </button>
    </section>
  );
}

/** Weekly reads: essays, letters and speeches worth keeping. A place of its own, apart from the brief. */

import { useEffect, useId, useRef, useState } from 'react';
import { call, words } from '../lib/api.ts';
import { dayOrMonth, duration, longDay } from '../lib/dates.ts';
import { change, load, useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import { jumpTo, Link, place } from '../lib/router.tsx';
import { say } from '../lib/say.ts';
import { useStore } from '../lib/store.ts';
import * as control from '../player/player.ts';
import { player } from '../player/player.ts';
import { Transcript } from '../player/transcript.tsx';
import type { Episode, Read, Reads } from '../types.ts';
import { Down, Microphone, Outside, Pause, Play, ThumbUp } from '../ui/icons.tsx';
import { Action, Bars, Loaded, Page, Pages, Reveal } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import { Weeks } from './weeks.tsx';
import '../styles/pages.css';

const SOON = 4000;
/** How many other weeks the end of a list points to. */
const NEAR = 4;
/** While something is being made, look again every few seconds. */
const pace = (data: Reads | undefined) =>
  data?.finding || data?.reads.some((read) => read.podcast?.state === 'making') ? SOON : 0;

export default function ReadsPage() {
  const search = useStore(place, (p) => p.search);
  const query = new URLSearchParams(search);
  const liked = query.has('liked');
  const past = query.has('past');
  const week = query.get('week') ?? '';
  const page = Number(query.get('page')) || 1;
  const path = liked ? `/api/reads?liked=true&page=${page}` : week ? `/api/reads?week=${week}` : '/api/reads';
  const from = useLoad<Reads>(path, pace);
  const older = week !== '' && (!from.data || from.data.week !== from.data.weeks[0]);
  return (
    <Page
      title="Weekly reads"
      lead={`What leaders in tech and banking write themselves, how good systems get built, and where markets, AI and chips may go next. A new list every ${from.data?.day ?? 'Saturday'}.`}
    >
      <nav className="views" aria-label="What to show">
        <Link to="/reads" aria-current={liked || past || older ? undefined : 'page'}>
          This week
        </Link>
        <Link to="/reads?past=1" aria-current={past ? 'page' : older ? 'true' : undefined}>
          Past weeks
        </Link>
        <Link to="/reads?liked=1" aria-current={liked ? 'page' : undefined}>
          Liked reads
        </Link>
      </nav>
      {past ? (
        <Weeks past page={page} address={(n) => `/reads?past=1&page=${n}`} />
      ) : (
        <Loaded from={from} wait="Getting the reads">
          {(found) => (liked ? <Liked found={found} path={path} /> : <List found={found} path={path} />)}
        </Loaded>
      )}
    </Page>
  );
}

interface ListProps {
  found: Reads;
  path: string;
}

function List({ found, path }: ListProps) {
  // Arriving from the player starts at the read that's playing.
  useEffect(() => {
    const { hash, returning } = place.get();
    if (hash && !returning) jumpTo(hash);
  }, [found.week]);

  if (!found.reads.length) return <NothingYet found={found} path={path} />;
  const others = found.weeks.filter((week) => week !== found.week).slice(0, NEAR);
  const groups = found.groups.filter(({ id }) => found.reads.some((read) => read.group === id));
  const here = found.week === found.weeks[0] ? '/reads' : `/reads?week=${found.week}`;
  return (
    <>
      <p className="small reads-when">
        {longDay(found.week)}. {found.reads.length === 1 ? 'One read' : `${found.reads.length} reads`}.
      </p>
      {groups.length > 1 && (
        <nav className="jumps" aria-label="Go to">
          {groups.map(({ id, name, short }) => (
            <Link key={id} to={`${here}#group-${id}`}>
              {short || name}
            </Link>
          ))}
        </nav>
      )}
      {groups.map(({ id, name, note }) => (
        <section key={id} className="reads" aria-labelledby={`group-${id}`}>
          <h2 id={`group-${id}`} tabIndex={-1}>
            {name}
          </h2>
          {note && <p className="small">{note}</p>}
          {found.reads
            .filter((read) => read.group === id)
            .map((read) => (
              <Card key={read.id} read={read} path={path} />
            ))}
        </section>
      ))}
      {others.length > 0 && (
        <nav className="older" aria-labelledby="older">
          <h2 id="older">Other weeks</h2>
          <ul>
            {others.map((week) => (
              <li key={week}>
                <Link to={`/reads?week=${week}`}>{longDay(week)}</Link>
              </li>
            ))}
            {found.weeks.length > NEAR + 1 && (
              <li>
                <Link to="/reads?past=1">All past weeks</Link>
              </li>
            )}
          </ul>
        </nav>
      )}
    </>
  );
}

function Liked({ found, path }: ListProps) {
  if (!found.reads.length)
    return <p className="empty">Nothing yet. Tap Like under a read, and it stays here for good.</p>;
  return (
    <>
      <p className="small reads-when">
        {found.total === 1 ? 'One read' : `${found.total} reads`}, kept for good with any podcast you made.
      </p>
      <section className="reads" aria-label="Liked reads">
        {found.reads.map((read) => (
          <Card key={read.id} read={read} path={path} />
        ))}
      </section>
      <Pages page={found.page} pages={found.pages} address={(n) => `/reads?liked=1&page=${n}`} />
    </>
  );
}

function NothingYet({ found, path }: ListProps) {
  const { owner } = useMe();
  if (found.finding)
    return (
      <div className="empty">
        <p className="loading" role="status">
          <Bars />
          {found.finding}
        </p>
        <p>This takes a few minutes. You can leave this page.</p>
      </div>
    );
  return (
    <div className="empty">
      <p>The first list comes on {found.day}.</p>
      {owner && (
        <Action
          act={async () => {
            await call('POST', '/api/reads/find', { body: {} });
            await load(path);
          }}
        >
          Get the first list now
        </Action>
      )}
    </div>
  );
}

// --- One read ------------------------------------------------------------------------------------

interface CardProps {
  read: Read;
  path: string;
}

/** What the player needs to play a read's podcast. */
function episodeOf(read: Read): Episode | null {
  if (read.podcast?.state !== 'ready') return null;
  const page = `/reads?week=${read.id.slice(0, 10)}#${read.id}`;
  return {
    id: read.id,
    stories: [],
    audio: read.podcast,
    read: { title: read.title, sound: `/api/reads/${read.id}/audio.mp3`, page },
  };
}

function Card({ read, path }: CardProps) {
  const { owner } = useMe();
  const title = useId();
  const [problem, setProblem] = useState('');
  const episode = episodeOf(read);
  const { podcast } = read;
  const failed = podcast?.state === 'failed' ? podcast.problem : '';

  const making = podcast?.state === 'making';
  const wasMaking = useRef(making);
  useEffect(() => {
    if (wasMaking.current && !making) say(episode ? `The podcast of ${read.title} is ready` : 'The podcast failed');
    wasMaking.current = making;
  }, [making, episode, read.title]);

  /** Runs a change, then shows the list as it is now. If it fails, the reason shows under the buttons. */
  async function run(work: () => Promise<unknown>) {
    setProblem('');
    try {
      await work();
    } catch (trouble) {
      setProblem(words(trouble));
    }
  }
  const like = () =>
    run(async () => {
      const liked = !read.liked;
      await call(liked ? 'POST' : 'DELETE', `/api/reads/${read.id}/like`, liked ? { body: {} } : {});
      change<Reads>(path, (old) => ({
        ...old,
        reads: old.reads.map((one) => (one.id === read.id ? { ...one, liked } : one)),
      }));
      say(liked ? 'Liked. It stays for good.' : 'Like removed');
    });
  const make = () =>
    run(async () => {
      await call('POST', `/api/reads/${read.id}/podcast`, { body: {} });
      say('Making the podcast');
      await load(path);
    });

  return (
    <article id={read.id} className="read" aria-labelledby={title}>
      <Rule episode={episode} />
      {read.by && <p className="read-by">{read.by}</p>}
      <h3 id={title} tabIndex={-1}>
        <Prose>{read.title}</Prose>
      </h3>
      <p className="read-from">
        {read.publisher}, {dayOrMonth(read.published)}. {read.minutes} min read.
      </p>
      <div className="read-body">
        <p>
          <Prose>{read.summary}</Prose>
        </p>
        <p>
          <b>Why read it</b> <Prose>{read.why}</Prose>
        </p>
      </div>
      <div className="read-acts">
        <a
          className="act"
          href={read.url}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`Read it, ${read.title} (opens in a new tab)`}
        >
          <Outside width="22" height="22" />
          Read it
        </a>
        {owner && (
          <button
            type="button"
            className="act"
            aria-pressed={read.liked}
            aria-label={`${read.liked ? 'Liked' : 'Like'}, ${read.title}`}
            onClick={() => void like()}
          >
            <ThumbUp width="22" height="22" filled={read.liked} />
            {read.liked ? 'Liked' : 'Like'}
          </button>
        )}
        {episode ? (
          <Listen episode={episode} />
        ) : (
          owner && (
            <button
              type="button"
              className="act listen"
              disabled={making}
              aria-label={`${making ? 'Making it' : 'Make a podcast'}, ${read.title}`}
              onClick={() => void make()}
            >
              {making ? <Bars /> : <Microphone width="22" height="22" />}
              {making ? 'Making it' : 'Make a podcast'}
            </button>
          )
        )}
      </div>
      {podcast?.state === 'making' && (
        <p className="told" role="status">
          {podcast.now}. It takes about four minutes, and you can leave this page.
        </p>
      )}
      {(problem || failed) && (
        <p className="told bad" role="alert">
          {problem || failed}
        </p>
      )}
      <div className="read-more">
        <Reveal label={<Opens>Key points</Opens>}>
          <ul className="points">
            {read.points.map((point) => (
              <li key={point}>
                <Prose>{point}</Prose>
              </li>
            ))}
          </ul>
        </Reveal>
        {episode && (
          <Reveal label={<Opens>Transcript</Opens>}>
            <Words episode={episode} />
          </Reveal>
        )}
      </div>
    </article>
  );
}

const Opens = ({ children }: { children: string }) => (
  <>
    {children}
    <Down width="18" height="18" />
  </>
);

/** The line above a read. While its podcast plays, it fills like a progress bar. */
function Rule({ episode }: { episode: Episode | null }) {
  const part = useStore(player, (p) =>
    episode?.audio && p.started && p.edition?.id === episode.id ? Math.min(1, p.time / episode.audio.seconds) : 0,
  );
  return (
    <div className="story-rule" aria-hidden="true">
      <i style={{ transform: `scaleX(${part})` }} />
    </div>
  );
}

function Listen({ episode }: { episode: Episode }) {
  const state = useStore(player, (p) => {
    if (p.edition?.id !== episode.id || !p.started) return 'off';
    return p.playing || p.waiting ? 'on' : 'paused';
  });
  const word = { on: 'Pause', paused: 'Carry on', off: 'Listen' }[state];
  const length = state === 'off' && episode.audio ? duration(episode.audio.seconds) : '';
  const press = () => (state === 'off' ? control.play(episode, control.placeIn(episode, 0)) : control.toggle());
  return (
    <button
      type="button"
      className="act listen"
      aria-label={`${[word, length].filter(Boolean).join(' ')}, ${episode.read?.title ?? ''}`}
      onClick={press}
    >
      {state === 'on' ? <Pause width="22" height="22" /> : <Play width="22" height="22" />}
      <span>
        {word} {length && <span className="act-note">{length}</span>}
      </span>
    </button>
  );
}

function Words({ episode }: { episode: Episode }) {
  const id = useId();
  const time = useStore(player, (p) => (p.started && p.edition?.id === episode.id ? p.time : -1));
  if (!episode.audio) return null;
  const seek = (seconds: number) => (time < 0 ? control.play(episode, seconds) : control.seek(seconds));
  return <Transcript id={id} edition={episode} audio={episode.audio} time={time} onSeek={seek} />;
}

/** First-time setup: four plain questions, one optional step, a plan to check, and the first brief. */

import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { call } from '../lib/api.ts';
import { dayWord } from '../lib/dates.ts';
import { load, useLoad } from '../lib/load.ts';
import { recall, remember } from '../lib/local.ts';
import { useMe } from '../lib/me.ts';
import { go, Link, place } from '../lib/router.tsx';
import { useStore } from '../lib/store.ts';
import { deviceZone } from '../lib/zones.ts';
import { AddSource } from '../profile/add-source.tsx';
import { DayPicker } from '../profile/days.tsx';
import { NumberField } from '../profile/number.tsx';
import { Services } from '../profile/services.tsx';
import { Topics, withIds } from '../profile/topics.tsx';
import { VoiceChoice } from '../profile/voice-choice.tsx';
import type { Day, Draft, Person, Progress, Settings, TestedSource } from '../types.ts';
import { Action, Away, Field, Page, Problem } from '../ui/parts.tsx';
import { Sunrise } from '../ui/sunrise.tsx';
import { ImportProfile } from './settings-more.tsx';
import { Making } from './today.tsx';
import '../styles/pages.css';
import '../styles/forms.css';

interface Answers {
  first_name: string;
  work: string;
  follow: string;
  leave_at: string;
  days: Day[];
  drive_minutes: number;
  language: string;
  voices: string;
  people: string;
}

const LANGUAGES = [
  ['en-IN', 'English, as in India'],
  ['en-GB', 'English, as in the UK'],
  ['en-US', 'English, as in the US'],
] as const;

const blank = (name: string): Answers => ({
  first_name: name,
  work: '',
  follow: '',
  leave_at: '08:00',
  days: ['mon', 'tue', 'wed', 'thu', 'fri'],
  drive_minutes: 20,
  language: LANGUAGES.find(([id]) => id === navigator.language)?.[0] ?? 'en-GB',
  voices: '',
  people: '',
});

const to = (step: string) => () => go(`/setup?step=${step}`);

export default function SetupPage() {
  const me = useMe();
  const step = useStore(place, (p) => new URLSearchParams(p.search).get('step') ?? '1');
  const [already] = useState(me.set_up);
  // Kept on this device, so a phone call in the middle doesn't lose anything.
  const [answers, setAnswers] = useState<Answers>(() => recall('setup', blank(me.name)));
  const [draft, setDraft] = useState<Draft | null>(() => recall('setup-draft', null));
  const [build, setBuild] = useState('');

  useEffect(() => remember('setup', answers), [answers]);
  useEffect(() => remember('setup-draft', draft ?? undefined), [draft]);
  useEffect(() => {
    if (already) go('/', true);
  }, [already]);
  if (already) return null;

  const answer = (part: Partial<Answers>) => setAnswers((old) => ({ ...old, ...part }));
  const started = (id: string) => {
    setBuild(id);
    remember('setup', undefined);
    remember('setup-draft', undefined);
    to('making')();
  };
  const screens: Record<string, ReactNode> = {
    '1': <Work key="1" {...{ answers, answer }} />,
    '2': <Follow key="2" {...{ answers, answer }} />,
    '3': <Leave key="3" {...{ answers, answer }} />,
    '4': <Sound key="4" {...{ answers, answer }} />,
    '5': <People key="5" {...{ answers, answer }} />,
    file: <FromFile key="file" onStart={started} />,
    planning: <Planning key="planning" answers={answers} onDraft={setDraft} />,
    review: draft && <Review key="review" draft={draft} onChange={setDraft} onStart={started} />,
    making: build && <FirstBrief key="making" id={build} onAgain={setBuild} />,
  };
  return screens[step] || <Work {...{ answers, answer }} />;
}

// --- The questions -------------------------------------------------------------------------------

interface QuestionProps {
  answers: Answers;
  answer: (part: Partial<Answers>) => void;
}

function Question({
  number,
  heading,
  next,
  children,
}: {
  number: number;
  heading: string;
  next: string;
  children: ReactNode;
}) {
  function carryOn(event: FormEvent) {
    event.preventDefault();
    to(next)();
  }
  return (
    <Page
      title="Set up your brief"
      heading={heading}
      className="setup"
      before={<p className="kicker">Question {number} of 4</p>}
    >
      <form onSubmit={carryOn}>
        {children}
        <div className="buttons">
          <button type="submit" className="button">
            Next
          </button>
          {number > 1 && <Back to={String(number - 1)} />}
        </div>
      </form>
    </Page>
  );
}

const Back = ({ to: step }: { to: string }) => (
  <Link className="button quiet" to={`/setup?step=${step}`}>
    Back
  </Link>
);

function Work({ answers, answer }: QuestionProps) {
  return (
    <Question number={1} heading="What do you do, and who do you help?" next="2">
      <Field label="Your first name" help="The podcast greets you by this name.">
        {(ids) => (
          <input
            {...ids}
            required
            maxLength={40}
            autoComplete="given-name"
            value={answers.first_name}
            onChange={(e) => answer({ first_name: e.target.value })}
          />
        )}
      </Field>
      <Field
        label="Your work"
        help="A sentence or two is enough. “Why it matters” under each story is written for this."
      >
        {(ids) => (
          <textarea
            {...ids}
            required
            minLength={3}
            maxLength={1500}
            rows={4}
            value={answers.work}
            onChange={(e) => answer({ work: e.target.value })}
          />
        )}
      </Field>
      <p className="small">
        Set one up before? <Link to="/setup?step=file">I have a profile file</Link>
      </p>
    </Question>
  );
}

function Follow({ answers, answer }: QuestionProps) {
  return (
    <Question number={2} heading="What do you want to follow?" next="3">
      <Field
        label="In your own words"
        help="Subjects, companies, places. For example: AI models, cloud prices, startups in India."
      >
        {(ids) => (
          <textarea
            {...ids}
            required
            minLength={3}
            maxLength={2000}
            rows={5}
            value={answers.follow}
            onChange={(e) => answer({ follow: e.target.value })}
          />
        )}
      </Field>
    </Question>
  );
}

function Leave({ answers, answer }: QuestionProps) {
  return (
    <Question number={3} heading="When do you leave home?" next="4">
      <Field label="Time" help="The brief will be ready by then.">
        {(ids) => (
          <input
            {...ids}
            type="time"
            required
            value={answers.leave_at}
            onChange={(e) => answer({ leave_at: e.target.value })}
          />
        )}
      </Field>
      <DayPicker legend="On which days?" days={answers.days} onChange={(days) => days.length && answer({ days })} />
      <NumberField
        label="How long is the drive?"
        help="The podcast is made to fit it, up to ten minutes."
        unit="minutes"
        value={answers.drive_minutes}
        min={0}
        max={180}
        onChange={(drive_minutes) => answer({ drive_minutes })}
      />
    </Question>
  );
}

function Sound({ answers, answer }: QuestionProps) {
  const { data } = useLoad<Settings>('/api/settings');
  return (
    <Question number={4} heading="Which language and voices do you want?" next="5">
      <fieldset>
        <legend>Language</legend>
        {LANGUAGES.map(([id, name]) => (
          <div className="tick" key={id}>
            <input
              type="radio"
              name="language"
              id={id}
              checked={answers.language === id}
              onChange={() => answer({ language: id })}
            />
            <label htmlFor={id}>{name}</label>
          </div>
        ))}
      </fieldset>
      {data && <VoiceChoice settings={data} pair={answers.voices} onChange={(voices) => answer({ voices })} />}
      <p className="small">You can compare the voices later, in Settings.</p>
    </Question>
  );
}

function People({ answers, answer }: QuestionProps) {
  return (
    <Page
      title="Set up your brief"
      heading="Bring over who you follow"
      className="setup"
      before={<p className="kicker">One more thing, if you like</p>}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          to('planning')();
        }}
      >
        <p>
          Paste the names of people you follow, one on each line. The app looks for each person's own blog, newsletter
          or podcast. It never opens or copies anything from social networks.
        </p>
        <Field label="Names">
          {(ids) => (
            <textarea
              {...ids}
              rows={6}
              maxLength={4000}
              value={answers.people}
              onChange={(e) => answer({ people: e.target.value })}
            />
          )}
        </Field>
        <div className="buttons">
          <button type="submit" className="button">
            {answers.people.trim() ? 'Build my plan' : 'Skip this and build my plan'}
          </button>
          <Back to="4" />
        </div>
      </form>
    </Page>
  );
}

function FromFile({ onStart }: { onStart: (id: string) => void }) {
  return (
    <Page title="Set up your brief" heading="Use a profile file" className="setup">
      <p>A file from another copy of this app brings your topics, sources and settings with it.</p>
      <ImportProfile onDone={async () => onStart(await firstBuild())} />
      <p>
        <Link to="/setup?step=1">Answer the questions instead</Link>
      </p>
    </Page>
  );
}

// --- The plan ------------------------------------------------------------------------------------

function Planning({ answers, onDraft }: { answers: Answers; onDraft: (draft: Draft) => void }) {
  const [seconds, setSeconds] = useState(0);
  const [tries, setTries] = useState(1);
  const [problem, setProblem] = useState('');

  useEffect(() => {
    const stop = new AbortController();
    const timer = setInterval(() => setSeconds((old) => old + 1), 1000);
    const body = { ...answers, timezone: deviceZone() };
    call<Draft>('POST', '/api/setup/draft', { body, signal: stop.signal })
      .then((draft) => {
        onDraft(draft);
        go('/setup?step=review', true);
      })
      .catch((reason: unknown) => {
        if (!stop.signal.aborted) setProblem(reason instanceof Error ? reason.message : 'Something went wrong.');
      })
      .finally(() => clearInterval(timer));
    return () => {
      stop.abort();
      clearInterval(timer);
    };
    // One request for each try. The answers can't change while this is on screen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tries]);

  if (problem) {
    return (
      <Page title="Set up your brief" heading="The plan didn't come through" className="setup">
        <Problem
          again={() => {
            setProblem('');
            setSeconds(0);
            setTries(tries + 1);
          }}
        >
          {problem} Your answers are safe.
        </Problem>
        <p>
          <Back to="5" />
        </p>
      </Page>
    );
  }
  return (
    <Page title="Set up your brief" heading="Building your plan" className="setup">
      <div className="empty" role="status">
        <Sunrise lit={Math.min(8, Math.floor(seconds / 7))} busy />
        <p>
          It's choosing topics from your answers, then opening every source it suggests to check that it works. This
          takes 20 to 60 seconds.
        </p>
      </div>
      <p className="small">{seconds} seconds so far</p>
    </Page>
  );
}

interface ReviewProps {
  draft: Draft;
  onChange: (draft: Draft) => void;
  onStart: (id: string) => void;
}

function Review({ draft, onChange, onStart }: ReviewProps) {
  const { data: settings } = useLoad<Settings>('/api/settings');
  const [extra, setExtra] = useState<{ url: string; topics: string[]; name: string }[]>([]);
  const { profile, tested, people } = draft;
  const edit = (part: Partial<Draft['profile']>) => onChange({ ...draft, profile: { ...profile, ...part } });
  const add = ({ url, name }: { url: string; name: string }, topics: string[]) =>
    setExtra((old) => [...old.filter((s) => s.url !== url), { url, name, topics }]);

  function drop(source: TestedSource) {
    const added = profile.sources.added.filter((s) => s.name !== source.name);
    onChange({
      ...draft,
      profile: { ...profile, sources: { ...profile.sources, added } },
      tested: tested.filter((s) => s !== source),
    });
  }

  async function start() {
    await call('PUT', '/api/profile', { body: { ...profile, topics: withIds(profile.topics) } });
    for (const { url, topics } of extra) await call('POST', '/api/sources', { body: { url, topics } });
    onStart(await firstBuild());
  }

  return (
    <Page
      title="Set up your brief"
      heading="Here's your plan"
      lead="Change anything that isn't right. You can change all of it later too."
      className="setup review"
    >
      <section aria-labelledby="plan-topics">
        <h2 id="plan-topics">Topics</h2>
        <Topics topics={profile.topics} onChange={(topics) => edit({ topics })} />
      </section>
      <section aria-labelledby="plan-sources">
        <h2 id="plan-sources">Sources it found for you</h2>
        <p>These come on top of the app's own list. Each one was opened just now.</p>
        <ul className="rows">
          {tested.map((source) => (
            <Tested key={source.url} source={source} onRemove={() => drop(source)} />
          ))}
          {extra.map((source) => (
            <li key={source.url} className="row">
              <div>
                <Away href={source.url}>{source.name}</Away>
                <p className="small">Added by you</p>
              </div>
              <button
                type="button"
                className="plain"
                aria-label={`Remove ${source.name}`}
                onClick={() => setExtra((old) => old.filter((s) => s !== source))}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
        <AddSource topics={profile.topics.filter((t) => t.id)} onAdd={async (source, topics) => add(source, topics)} />
      </section>
      <section aria-labelledby="plan-services">
        <h2 id="plan-services">Services to watch</h2>
        <Services
          services={profile.services}
          known={settings?.services ?? []}
          onChange={(services) => edit({ services })}
        />
      </section>
      {people.length > 0 && (
        <Followed
          people={people}
          has={(url) => [...tested, ...extra].some((s) => s.url === url)}
          onAdd={(person) => add(person, profile.topics.slice(0, 1).map((t) => t.id))}
        />
      )}
      <section aria-labelledby="plan-start">
        <h2 id="plan-start">Ready?</h2>
        <p>Making the first brief takes about ten minutes.</p>
        <div className="buttons">
          <Action act={start}>Make my first brief</Action>
          <Back to="5" />
        </div>
      </section>
    </Page>
  );
}

function Tested({ source, onRemove }: { source: TestedSource; onRemove: () => void }) {
  const { timezone } = useMe();
  const newest = source.items[0];
  return (
    <li className="row">
      <div>
        <Away href={source.url}>{source.name}</Away>
        {source.ok ? (
          <p className="small">
            Works.{' '}
            {newest && `Newest: ${newest.title}${newest.published ? `, ${dayWord(newest.published, timezone)}` : ''}`}
          </p>
        ) : (
          <p className="small">
            <b>Left out.</b> {source.problem}
          </p>
        )}
      </div>
      <button type="button" className="plain" aria-label={`Remove ${source.name}`} onClick={onRemove}>
        Remove
      </button>
    </li>
  );
}

interface FollowedProps {
  people: Person[];
  has: (url: string) => boolean;
  onAdd: (person: Person) => void;
}

/** The people a reader followed, in three groups: found, covered already, or out of reach. */
function Followed({ people, has, onAdd }: FollowedProps) {
  const of = (result: Person['result']) => people.filter((p) => p.result === result);
  const [found, covered, social] = [of('found'), of('covered'), of('social_only')];
  return (
    <section aria-labelledby="plan-people">
      <h2 id="plan-people">People you follow</h2>
      {found.length > 0 && (
        <>
          <h3>Found</h3>
          <ul className="rows">
            {found.map((person) => (
              <li key={person.name} className="row">
                <Away href={person.url}>{person.name}</Away>
                {has(person.url) ? (
                  <span className="small">Added</span>
                ) : (
                  <button
                    type="button"
                    className="plain"
                    aria-label={`Add ${person.name}`}
                    onClick={() => onAdd(person)}
                  >
                    Add
                  </button>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {covered.length > 0 && (
        <>
          <h3>Covered by another source</h3>
          <ul className="rows">
            {covered.map((person) => (
              <li key={person.name}>
                {person.name}
                {person.by && <span className="small">{person.by} carries what they say</span>}
              </li>
            ))}
          </ul>
        </>
      )}
      {social.length > 0 && (
        <>
          <h3>Only on social media</h3>
          <p>
            {social.map((p) => p.name).join(', ')}. The app can't follow {social.length === 1 ? 'this one' : 'these'},
            because it never reads social networks.
          </p>
        </>
      )}
    </section>
  );
}

// --- The first brief -----------------------------------------------------------------------------

const firstBuild = async () => (await call<{ id: string }>('POST', '/api/build', { body: { kind: 'daily' } })).id;

function FirstBrief({ id, onAgain }: { id: string; onAgain: (id: string) => void }) {
  const { data } = useLoad<Progress>(`/api/progress/${id}`, 3000);
  const open = async () => {
    await load('/api/me');
    go('/');
  };
  const status = data?.status ?? 'waiting';
  const ready = status === 'done' || status === 'text';
  return (
    <Page
      title="Your first brief"
      heading={ready ? 'Your first brief is ready' : 'Making your first brief'}
      className="setup"
    >
      {status === 'failed' ? (
        <div className="empty" role="alert">
          <Sunrise lit={data?.done ?? 0} />
          <p>It didn't finish. Your answers and your plan are saved, so nothing needs doing again.</p>
          <Action act={async () => onAgain(await firstBuild())}>Try again</Action>
        </div>
      ) : ready ? (
        <div className="empty" role="status">
          <Sunrise />
          <p>
            {status === 'text'
              ? 'You can read it now. The audio is still being recorded, and will show up by itself.'
              : 'You can read it or listen to it.'}
          </p>
          <Action act={open}>Open it</Action>
        </div>
      ) : (
        <>
          <Making
            progress={data ?? null}
            heading="It takes about ten minutes."
            note="You can leave and come back. It carries on by itself."
          />
          <Action className="button quiet" act={open}>
            Look around while it works
          </Action>
        </>
      )}
    </Page>
  );
}

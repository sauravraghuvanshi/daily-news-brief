/** The shell around every screen: who is reading, where they can go, and the one audio element. */

import { Component, lazy, Suspense, useEffect, useMemo, type ComponentType, type ReactNode } from 'react';
import { offline, savedCopy, signedOut, signInAddress } from './lib/api.ts';
import { atTime, dayOf, longDay } from './lib/dates.ts';
import { useKept, useLoad } from './lib/load.ts';
import { MeContext, nobody, useMe } from './lib/me.ts';
import { outbox } from './lib/outbox.ts';
import { go, Link, place } from './lib/router.tsx';
import { spokenMessage } from './lib/say.ts';
import { useStore } from './lib/store.ts';
import { DailyPage } from './pages/daily.tsx';
import { Dock } from './player/dock.tsx';
import { attach, listener } from './player/player.ts';
import type { Me, Today } from './types.ts';
import { Navigation } from './ui/navigation.tsx';
import { Loading, Page, Problem } from './ui/parts.tsx';
import { Sunrise } from './ui/sunrise.tsx';

const PastPage = lazy(() => import('./pages/past.tsx'));
const screens: Record<string, ComponentType> = {
  '/': DailyPage,
  '/status': lazy(() => import('./pages/status.tsx')),
  '/ask': lazy(() => import('./pages/ask.tsx')),
  '/archive': Moved,
  '/reads': lazy(() => import('./pages/reads.tsx')),
  '/more': lazy(() => import('./pages/more.tsx')),
  '/taste': lazy(() => import('./pages/taste.tsx')),
  '/saved': lazy(() => import('./pages/saved.tsx')),
  '/settings': lazy(() => import('./pages/settings.tsx')),
  '/voices': lazy(() => import('./pages/voices.tsx')),
  '/about': lazy(() => import('./pages/about.tsx')),
  '/setup': lazy(() => import('./pages/setup.tsx')),
};

export function App() {
  const from = useLoad<Me>('/api/me');
  const out = useStore(signedOut);
  const path = useStore(place, (p) => p.path);
  const visit = useStore(place, (p) => p.visit);
  const newcomer = from.data?.set_up === false && from.data.owner && path !== '/setup';
  const me = useMemo(() => from.data && { ...from.data, timezone: from.data.timezone || nobody.timezone }, [from.data]);

  useEffect(() => {
    if (me) listener(me.owner, me.learn_from_skips);
  }, [me]);
  useEffect(() => {
    if (newcomer) go('/setup', true);
  }, [newcomer]);

  if (out) return <SignedOut />;
  if (!me && from.problem)
    return <CannotOpen problem={from.problem.message} mine={from.problem.status !== 403} again={from.again} />;
  if (me && !me.set_up && !me.owner) return <NotReady />;

  const past = /^\/archive\/([\w-]+)$/.exec(path)?.[1];
  const Screen = screens[path];
  return (
    <MeContext value={me ?? nobody}>
      <a
        className="skip"
        href="#main"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById('main')?.focus();
        }}
      >
        Skip to the page
      </a>
      <div className={me && !me.set_up ? 'shell alone' : 'shell'}>
        <Navigation path={path} />
        <div>
          <OfflineNote />
          <Mishap key={path} visit={visit}>
            <Suspense fallback={<Opening />}>
              {!me || newcomer ? <Opening /> : past ? <PastPage id={past} /> : Screen ? <Screen /> : <Nowhere />}
            </Suspense>
          </Mishap>
        </div>
      </div>
      <Player />
      <Spoken />
    </MeContext>
  );
}

/** Archive was a section of its own until January 2027. Old links to it still lead to what they showed. */
function Moved() {
  useEffect(() => {
    const { path, search } = place.get();
    if (path !== '/archive') return;
    const asked = new URLSearchParams(search);
    if (!asked.has('q') && !asked.has('liked')) asked.set('past', '1');
    go(asked.has('reads') ? '/reads?past=1' : `/?${asked}`, true);
  }, []);
  return <Opening />;
}

const Opening = () => (
  <main id="main" tabIndex={-1} className="page" aria-busy="true">
    <Loading>Opening</Loading>
  </main>
);

/** The audio element is always here, so sound carries on from screen to screen. */
function Player() {
  const today = useKept<Today>('/api/today');
  return (
    <>
      <audio ref={attach} preload="none" />
      <Dock home={today?.edition?.id ?? ''} />
    </>
  );
}

// --- Messages that can appear on any screen ------------------------------------------------------

function OfflineNote() {
  const off = useStore(offline);
  const saved = useStore(savedCopy);
  const waiting = useStore(outbox, (all) => all.filter((p) => /^(vote|save):/.test(p.key)).length);
  const today = useKept<Today>('/api/today');
  const { timezone } = useMe();
  if (!off) return null;
  const date = today?.edition?.date;
  return (
    <p className="offline" role="status">
      <b>Offline.</b>{' '}
      {date
        ? `${date === dayOf(new Date(), timezone) ? "Today's brief" : `The brief from ${longDay(date)}`} still works${saved && `, as it was ${atTime(saved, timezone)}`}.`
        : "Some screens won't open until you're connected."}
      {waiting > 0 && ` ${waiting === 1 ? 'One change' : `${waiting} changes`} will be sent when you're back.`}
    </p>
  );
}

function Spoken() {
  const { text, count } = useStore(spokenMessage);
  return (
    <div className="unseen" aria-live="polite">
      <p key={count}>{text}</p>
    </div>
  );
}

function SignedOut() {
  return (
    <Page title="Signed out" heading="You've been signed out." className="alone" before={<Sunrise />}>
      <p>This happens after a while, to keep your brief private. Sign in to carry on where you were.</p>
      <p>
        <a className="button" href={signInAddress()}>
          Sign in
        </a>
      </p>
    </Page>
  );
}

function CannotOpen({ problem, mine, again }: { problem: string; mine: boolean; again: () => void }) {
  return (
    <Page title="Daily News Brief" className="alone" before={<Sunrise />}>
      {mine ? (
        <Problem again={again}>{problem}</Problem>
      ) : (
        <>
          <p>{problem}</p>
          <p>
            <a className="button quiet" href="/.auth/logout?post_logout_redirect_uri=/">
              Sign in as someone else
            </a>
          </p>
        </>
      )}
    </Page>
  );
}

const NotReady = () => (
  <Page title="Daily News Brief" heading="This brief isn't set up yet" className="alone" before={<Sunrise />}>
    <p>Its owner needs to answer a few questions first. Come back once they have.</p>
  </Page>
);

const Nowhere = () => (
  <Page title="Page not found" heading="There's no page here">
    <p>The address may be old or mistyped.</p>
    <p>
      <Link className="button" to="/">
        Go to today's brief
      </Link>
    </p>
  </Page>
);

/** If one screen breaks, the player and the way out still work. */
class Mishap extends Component<{ visit: number; children: ReactNode }, { broken: boolean; visit: number }> {
  override state = { broken: false, visit: this.props.visit };
  static getDerivedStateFromError() {
    return { broken: true };
  }
  /** Every move is a fresh start, also between views that share an address. */
  static getDerivedStateFromProps({ visit }: { visit: number }, state: { visit: number }) {
    return visit === state.visit ? null : { broken: false, visit };
  }
  override render() {
    if (!this.state.broken) return this.props.children;
    return (
      <Page title="Daily News Brief" heading="This screen didn't open">
        <Problem again={() => location.reload()}>
          Something went wrong here. Your brief and your votes are safe.
        </Problem>
      </Page>
    );
  }
}

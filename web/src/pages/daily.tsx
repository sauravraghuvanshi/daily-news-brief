/** The daily brief: today's, the past days that are kept, and the stories the reader likes. */

import { lazy, Suspense, type ReactNode } from 'react';
import { useMe } from '../lib/me.ts';
import { place } from '../lib/router.tsx';
import { useStore } from '../lib/store.ts';
import { Loading, Page, Views } from '../ui/parts.tsx';
import { TodayView } from './today.tsx';

const Days = lazy(() => import('./days.tsx'));
const Liked = lazy(() => import('./liked.tsx'));

type View = 'today' | 'past' | 'liked';

export function DailyPage() {
  const search = useStore(place, (p) => p.search);
  const query = new URLSearchParams(search);
  const words = query.get('q')?.trim() ?? '';
  const page = Number(query.get('page')) || 1;
  const view = query.has('liked') ? 'liked' : words || query.has('past') ? 'past' : 'today';
  return (
    <Daily view={view} inside={words !== ''}>
      <Suspense fallback={<Loading>Opening</Loading>}>
        {view === 'today' && <TodayView />}
        {view === 'past' && <Days words={words} page={page} />}
        {view === 'liked' && <Liked page={page} />}
      </Suspense>
    </Daily>
  );
}

interface DailyProps {
  view: View;
  /** True on a page under that view, such as one past day. */
  inside?: boolean;
  /** For the browser tab, when it isn't the name of the section. */
  title?: string;
  children: ReactNode;
}

/** The top of every page of the brief: its name, what it is, and the ways around it. */
export function Daily({ view, inside = false, title = 'Daily brief', children }: DailyProps) {
  const { comes = '' } = useMe();
  const at = (one: View) => view === one && (inside ? 'true' : 'page');
  return (
    <Page
      title={title}
      heading="Daily brief"
      lead={`The news that matters, checked against its sources.${comes && ` ${comes.charAt(0).toUpperCase()}${comes.slice(1)}.`}`}
    >
      <Views
        views={[
          ['Today', '/', at('today')],
          ['Past days', '/?past=1', at('past')],
          ['Liked stories', '/?liked=1', at('liked')],
        ]}
      />
      {children}
    </Page>
  );
}

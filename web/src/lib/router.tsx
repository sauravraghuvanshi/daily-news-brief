import type { AnchorHTMLAttributes, MouseEvent } from 'react';
import { store } from './store.ts';

export interface Place {
  path: string;
  search: string;
  /** Without the #. */
  hash: string;
  /** Counts the moves since the app opened, so 0 is the first page. */
  visit: number;
  /** True after the back or forward button, which bring their own place on the page. */
  returning: boolean;
}

const read = (visit: number, returning = false): Place => ({
  path: location.pathname.replace(/(.)\/+$/, '$1'),
  search: location.search,
  hash: location.hash.slice(1),
  visit,
  returning,
});

export const place = store<Place>(read(0));

/** Runs before a move to another screen. If it returns true, it has taken over the move. */
let before: ((to: string) => boolean) | null = null;
export function beforeMove(check: (to: string) => boolean): void {
  before = check;
}

export function go(to: string, replace = false): void {
  const next = new URL(to, location.href);
  const old = place.get();
  const here = next.pathname === old.path;
  if (!here && before?.(to)) return;
  if (!replace) keepScroll();
  history[replace ? 'replaceState' : 'pushState'](null, '', next);
  place.set(read(old.visit + 1));
  if (here && next.hash) jumpTo(next.hash.slice(1), true);
  // Tapping the screen you're already on goes back to its top. So does another view of it, from far down.
  else if (!next.hash && (!here || next.search === old.search || scrollY > innerHeight / 2)) scrollTo(0, 0);
}

export function Link({ to, onClick, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement> & { to: string }) {
  function follow(event: MouseEvent<HTMLAnchorElement>) {
    onClick?.(event);
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return; // Let the browser open a new tab or window.
    }
    event.preventDefault();
    go(to);
  }
  return <a href={to} onClick={follow} {...rest} />;
}

/** Brings a part of the page into view and puts the keyboard there. `glide` shows the way, within a page. */
export function jumpTo(id: string, glide = false): void {
  const target = document.getElementById(id);
  if (!target) return;
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  target.scrollIntoView({ behavior: glide && !calm ? 'smooth' : 'auto', block: 'start' });
  const heading = target.matches('[tabindex]') ? target : target.querySelector<HTMLElement>('[tabindex="-1"]');
  heading?.focus({ preventScroll: true });
}

// --- Scroll position. Going back returns to the same spot, even when the page has to load again.

function keepScroll(): void {
  history.replaceState({ y: Math.round(scrollY) }, '');
}

function returnTo(y: number): void {
  const until = performance.now() + 1500;
  const look = () => {
    const ready = document.documentElement.scrollHeight >= y + innerHeight;
    if (ready) scrollTo(0, y);
    else if (performance.now() < until) requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
}

export function startRouter(): void {
  history.scrollRestoration = 'manual';
  let timer = 0;
  addEventListener(
    'scroll',
    () => {
      clearTimeout(timer);
      timer = window.setTimeout(keepScroll, 250);
    },
    { passive: true },
  );
  addEventListener('popstate', (event) => {
    clearTimeout(timer);
    place.set(read(place.get().visit + 1, true));
    const y = (event.state as { y?: number } | null)?.y;
    if (y !== undefined) returnTo(y);
  });
}

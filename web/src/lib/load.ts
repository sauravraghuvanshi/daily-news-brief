import { useEffect, useMemo } from 'react';
import { ApiError, call, words } from './api.ts';
import { store, useStore, type Store } from './store.ts';

interface Loaded<T> {
  data: T | undefined;
  problem: ApiError | null;
  loading: boolean;
  at: number;
}

const empty: Loaded<unknown> = { data: undefined, problem: null, loading: false, at: 0 };
const kept = new Map<string, Store<Loaded<unknown>>>();
const nothing = store(empty);
const FRESH = 5_000;

function slot<T>(path: string): Store<Loaded<T>> {
  let found = kept.get(path);
  if (!found) kept.set(path, (found = store(empty)));
  return found as unknown as Store<Loaded<T>>;
}

/** Fetches a path and shares the answer with every screen that shows it. */
export async function load(path: string): Promise<void> {
  const at = slot<unknown>(path);
  if (at.get().loading) return;
  at.set((old) => ({ ...old, loading: true }));
  try {
    const data = await call('GET', path);
    at.set({ data, problem: null, loading: false, at: Date.now() });
  } catch (problem) {
    const plain = problem instanceof ApiError ? problem : new ApiError(0, words(problem));
    at.set((old) => ({ ...old, problem: plain, loading: false }));
  }
}

/** Changes what's on screen at once, after a write that the server has accepted. */
export function change<T>(path: string, how: (old: T) => T): void {
  slot<T>(path).set((old) => (old.data === undefined ? old : { ...old, data: how(old.data) }));
}

export function set(path: string, data: unknown): void {
  slot<unknown>(path).set({ data, problem: null, loading: false, at: Date.now() });
}

/** The last answer for a path, without asking for it. */
export const useKept = <T>(path: string): T | undefined => useStore(slot<T>(path), (s) => s.data);

export interface Result<T> extends Loaded<T> {
  again: () => void;
}

/** How often to look again, in milliseconds. It can depend on what came back last time. */
type Pace<T> = number | ((data: T | undefined) => number);

/**
 * Shows the last answer at once and refreshes it behind the scenes. With a pace, it also
 * refreshes while the page is in view.
 */
export function useLoad<T>(path: string | null, pace: Pace<T> = 0): Result<T> {
  const state = useStore(path ? slot<T>(path) : (nothing as unknown as Store<Loaded<T>>));
  const every = typeof pace === 'function' ? pace(state.data) : pace;

  useEffect(() => {
    if (!path) return;
    const refresh = (age: number) => {
      if (document.visibilityState === 'visible' && Date.now() - slot(path).get().at >= age) void load(path);
    };
    refresh(FRESH);
    if (!every) return;
    const timer = setInterval(() => refresh(0), every);
    const seen = () => refresh(every);
    const back = () => refresh(0);
    document.addEventListener('visibilitychange', seen);
    addEventListener('online', back);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', seen);
      removeEventListener('online', back);
    };
  }, [path, every]);

  return useMemo(() => ({ ...state, again: () => void (path && load(path)) }), [state, path]);
}

import { useSyncExternalStore } from 'react';

export interface Store<T> {
  get(): T;
  set(next: T | ((old: T) => T)): void;
  subscribe(listener: () => void): () => void;
}

/** One value that lives outside React, so the player and the pages can share it. */
export function store<T>(initial: T): Store<T> {
  let value = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => value,
    set(next) {
      const fresh = typeof next === 'function' ? (next as (old: T) => T)(value) : next;
      if (Object.is(fresh, value)) return;
      value = fresh;
      for (const listener of listeners) listener();
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}

/** Reads a store. `pick` must return a plain value or part of the state, never a new object. */
export function useStore<T>(from: Store<T>): T;
export function useStore<T, S>(from: Store<T>, pick: (value: T) => S): S;
export function useStore<T, S>(from: Store<T>, pick?: (value: T) => S): T | S {
  return useSyncExternalStore(from.subscribe, () => (pick ? pick(from.get()) : from.get()));
}

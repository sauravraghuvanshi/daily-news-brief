/** Votes, saves and the listening place wait here when there's no connection, and go later. */

import { call, NoConnection } from './api.ts';
import { recall, remember } from './local.ts';
import { store } from './store.ts';

export interface Parcel {
  /** A newer parcel with the same key replaces the older one. */
  key: string;
  method: 'POST' | 'DELETE';
  path: string;
  body?: unknown;
}

export const outbox = store<Parcel[]>(recall('outbox', []));
outbox.subscribe(() => remember('outbox', outbox.get().length ? outbox.get() : undefined));

const drop = (key: string) =>
  outbox.set((old) => (old.some((p) => p.key === key) ? old.filter((p) => p.key !== key) : old));

/** Resolves to false when it's waiting for a connection. Throws when the server says no. */
export async function send(parcel: Parcel, keepalive = false): Promise<boolean> {
  try {
    await call(parcel.method, parcel.path, { body: parcel.body, keepalive });
    drop(parcel.key);
    return true;
  } catch (problem) {
    if (!(problem instanceof NoConnection)) throw problem;
    outbox.set((old) => [...old.filter((p) => p.key !== parcel.key), parcel]);
    return false;
  }
}

let sending = false;

/** Sends what's waiting, oldest first. */
export async function flush(): Promise<void> {
  if (sending || !navigator.onLine) return;
  sending = true;
  try {
    for (const parcel of outbox.get()) {
      try {
        if (!(await send(parcel))) break;
      } catch {
        drop(parcel.key); // The server refused it, so trying again won't help.
      }
    }
  } finally {
    sending = false;
  }
}

export function startOutbox(): void {
  addEventListener('online', () => void flush());
  void flush();
}

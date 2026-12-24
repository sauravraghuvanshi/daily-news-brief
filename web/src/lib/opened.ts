import { recall, remember } from './local.ts';
import { send } from './outbox.ts';

/** Tells the server, once, that an edition was read or played. Catching up depends on it. */
export function markOpened(id: string): void {
  const opened = recall<string[]>('opened', []);
  if (opened.includes(id)) return;
  remember('opened', [...opened.slice(-19), id]);
  send({ key: `opened:${id}`, method: 'POST', path: `/api/editions/${id}/opened`, body: {} }).catch(() => undefined);
}

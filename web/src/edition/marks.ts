/** Votes and saved stories. They change on screen at once, and go back if the server says no. */

import { words } from '../lib/api.ts';
import { outbox, send, type Parcel } from '../lib/outbox.ts';
import { store } from '../lib/store.ts';
import type { Marks, Reason, VoteValue } from '../types.ts';

export interface Mark {
  vote: VoteValue | '';
  reason: Reason;
  saved: boolean;
  /** Set when a change didn't save. */
  problem: string;
}

const none: Mark = { vote: '', reason: '', saved: false, problem: '' };
export const marks = store<Record<string, Mark>>({});
/** Until when the server's word on a story may be older than the reader's last change to it. */
const newer = new Map<string, number>();
const A_MOMENT = 3000;
/** Answers that have been used. Coming back to a screen mustn't bring an old one back. */
const used = new WeakSet<Marks>();

export const markOf = (all: Record<string, Mark>, story: string): Mark => all[story] ?? none;

/** Shows a change at once. Talk uses this too, for changes it has already made. */
export function mark(story: string, change: Partial<Mark>): void {
  newer.set(story, Date.now() + A_MOMENT);
  marks.set((old) => ({ ...old, [story]: { ...markOf(old, story), ...change } }));
}

/** What the server knows about a story, with anything still waiting for a connection on top. */
function known(from: Marks, story: string): Mark {
  const vote = from.votes[story];
  const found: Mark = {
    ...none,
    vote: vote?.vote ?? '',
    reason: vote?.reason ?? '',
    saved: from.saved.includes(story),
  };
  for (const parcel of outbox.get()) {
    if (parcel.key === `vote:${story}`) {
      const body = parcel.body as { vote: VoteValue; reason: Reason } | undefined;
      found.vote = body?.vote ?? '';
      found.reason = body?.reason ?? '';
    }
    if (parcel.key === `save:${story}`) found.saved = parcel.method === 'POST';
  }
  return found;
}

export function takeMarks(from: Marks, stories: string[]): void {
  if (used.has(from)) return;
  used.add(from);
  const settled = stories.filter((story) => Date.now() > (newer.get(story) ?? 0));
  marks.set((old) => ({ ...old, ...Object.fromEntries(settled.map((story) => [story, known(from, story)])) }));
}

async function write(story: string, change: Partial<Mark>, parcel: Parcel): Promise<void> {
  const before = markOf(marks.get(), story);
  mark(story, { ...change, problem: '' });
  newer.set(story, Infinity);
  try {
    await send(parcel);
    newer.set(story, Date.now() + A_MOMENT);
  } catch (problem) {
    mark(story, { ...before, problem: `That didn't save. ${words(problem)}` });
  }
}

export function cast(story: string, vote: VoteValue, reason: Reason = ''): Promise<void> {
  const body = { story, vote, reason, source: 'app' };
  return write(story, { vote, reason }, { key: `vote:${story}`, method: 'POST', path: '/api/votes', body });
}

export function undo(story: string): Promise<void> {
  const parcel: Parcel = { key: `vote:${story}`, method: 'DELETE', path: `/api/votes/${story}` };
  return write(story, { vote: '', reason: '' }, parcel);
}

export function keep(story: string, saved: boolean): Promise<void> {
  const key = `save:${story}`;
  const parcel: Parcel = saved
    ? { key, method: 'POST', path: '/api/saved', body: { story } }
    : { key, method: 'DELETE', path: `/api/saved/${story}` };
  return write(story, { saved }, parcel);
}

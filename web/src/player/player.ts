/**
 * The player. One audio element plays everything, and this file is the only place that touches it.
 * It lives outside the screens, so sound carries on when the reader moves around.
 */

import { offline } from '../lib/api.ts';
import { recall, remember } from '../lib/local.ts';
import { markOpened } from '../lib/opened.ts';
import { outbox, send } from '../lib/outbox.ts';
import { store } from '../lib/store.ts';
import type { Edition, Episode, Story } from '../types.ts';
import { chapterAt, chaptersOf } from './chapters.ts';

export interface PlayerState {
  /** An edition, or the podcast of a weekly read. */
  edition: Episode | null;
  /** The reader has pressed play on it. */
  started: boolean;
  playing: boolean;
  /** Sound was asked for and hasn't arrived yet. */
  waiting: boolean;
  time: number;
  /** Which chapter is playing. */
  chapter: number;
  rate: number;
  problem: string;
}

export const RATES = [0.8, 1, 1.2, 1.5, 1.75, 2];
const SAVE_EVERY = 15;

export const player = store<PlayerState>({
  edition: null,
  started: false,
  playing: false,
  waiting: false,
  time: 0,
  chapter: 0,
  rate: recall('rate', 1),
  problem: '',
});

/** The edition whose full player is on screen. The small bar hides while it is. */
export const fullPlayerInView = store('');

const who = { owner: false, learns: false };
export function listener(owner: boolean, learns: boolean): void {
  who.owner = owner;
  who.learns = owner && learns;
}

let audio: HTMLAudioElement | null = null;
/** Where to start once the file has opened. Phones ignore a jump made before that. */
let startAt: number | null = null;
let savedAt = 0;
const heard = new Map<string, number>();
const taught = new Set<string>();
const skipping = new Set<string>();

const patch = (change: Partial<PlayerState>) => player.set((old) => ({ ...old, ...change }));
const chaptersNow = () => {
  const { edition } = player.get();
  return edition?.audio ? chaptersOf(edition.audio) : [];
};

/** The edition in the player, unless a weekly read is there. */
export function editionNow(): Edition | null {
  const isEdition = (episode: Episode): episode is Edition => !episode.read;
  const { edition } = player.get();
  return edition && isEdition(edition) ? edition : null;
}

/** The story that's playing, or null during the opening and the close. */
export function storyNow(state: PlayerState): Story | null {
  const id = state.edition?.audio ? chaptersOf(state.edition.audio)[state.chapter]?.story : undefined;
  return state.edition?.stories.find((s) => s.id === id) ?? null;
}

/** True while this story is the one in the player, playing or paused. */
export const isCurrent = (state: PlayerState, story: string): boolean => state.started && storyNow(state)?.id === story;

// --- Loading an edition --------------------------------------------------------------------------

/** Where to start: the last place on this device if it hasn't been sent yet, else the saved one. */
export function placeIn(edition: Episode, saved: number): number {
  const waiting = outbox.get().find((p) => p.key === `position:${edition.id}`)?.body as { seconds: number } | undefined;
  const here = recall<Record<string, number>>('position', {})[edition.id] ?? 0;
  // Only an edition's place is kept on the server. A read's stays on this device.
  const at = waiting?.seconds ?? (who.owner && !edition.read ? saved : here);
  const end = edition.audio?.seconds ?? 0;
  // Close to either end means start again from the top.
  return at < 3 || at > end - 5 ? 0 : at;
}

/** Puts an edition in the player without starting it. Never interrupts one that has started. */
export function offer(edition: Episode, at: number): void {
  const now = player.get();
  if (now.edition?.id === edition.id) {
    if (now.edition !== edition) patch({ edition });
  } else if (!now.started) {
    patch({ edition, time: at, chapter: edition.audio ? chapterAt(chaptersOf(edition.audio), at) : 0, problem: '' });
  }
}

/** Takes an edition out again if it was never played. */
export function withdraw(id: string): void {
  const now = player.get();
  if (now.edition?.id === id && !now.started) patch({ edition: null, time: 0, chapter: 0 });
}

function change(edition: Episode, at: number): void {
  const now = player.get();
  if (now.edition?.id === edition.id) return;
  if (now.playing) savePlace();
  audio?.pause();
  heard.clear();
  skipping.clear();
  startAt = null;
  patch({ edition, started: false, time: at, chapter: chapterAt(chaptersNow(), at), problem: '' });
}

// --- Controls ------------------------------------------------------------------------------------

/** Plays an edition from a second. Without a second, it carries on from where it is. */
export function play(edition?: Episode, at?: number): void {
  if (edition) change(edition, at ?? 0);
  const { edition: loaded, time, rate } = player.get();
  if (!audio || !loaded?.audio) return;
  const source = loaded.read?.sound ?? `/api/editions/${loaded.id}/audio.mp3`;
  const start = at ?? time;
  savedAt = start;
  if (!audio.src.endsWith(source) || audio.error) {
    startAt = start;
    audio.src = source;
    audio.defaultPlaybackRate = rate;
    audio.playbackRate = rate;
  } else if (at !== undefined || audio.ended) {
    seek(audio.ended && at === undefined ? 0 : start);
  }
  patch({ started: true, waiting: true, time: start, chapter: chapterAt(chaptersNow(), start), problem: '' });
  describe();
  if (who.owner && !loaded.read) markOpened(loaded.id);
  audio.play().catch((problem: unknown) => {
    if (problem instanceof DOMException && problem.name === 'NotAllowedError') {
      patch({ waiting: false, problem: 'Your browser stopped the sound. Press play again.' });
    }
  });
}

export function pause(): void {
  audio?.pause();
  patch({ waiting: false });
}

export function toggle(): void {
  const { playing, waiting } = player.get();
  if (playing || waiting) pause();
  else play();
}

export function seek(seconds: number): void {
  const end = player.get().edition?.audio?.seconds ?? 0;
  const at = Math.min(Math.max(0, seconds), end);
  if (startAt !== null) startAt = at;
  else if (audio?.src) audio.currentTime = at;
  move(at);
  tellPosition();
}

export const jump = (by: number): void => seek(player.get().time + by);

export function nextStory(): void {
  const { chapter, time } = player.get();
  const chapters = chaptersNow();
  const now = chapters[chapter];
  if (now && time - now.start < 5) teach(now.story, 'skip');
  const next = chapters[chapter + 1];
  seek(next ? next.start : (now?.end ?? 0));
}

/** Goes to the start of this story, or to the one before if it only just started. */
export function previousStory(): void {
  const { chapter, time } = player.get();
  const now = chaptersNow()[chapter];
  goToChapter(now && time - now.start > 3 ? chapter : chapter - 1);
}

export function goToChapter(index: number): void {
  const target = chaptersNow()[Math.max(0, index)];
  if (!target) return;
  if ((heard.get(target.story) ?? 0) > (target.end - target.start) / 2) teach(target.story, 'replay');
  seek(target.start);
}

export function playStory(edition: Episode, story: string): void {
  const index = edition.audio ? chaptersOf(edition.audio).findIndex((c) => c.story === story) : -1;
  const start = edition.audio ? chaptersOf(edition.audio)[index]?.start : undefined;
  if (start === undefined) return;
  change(edition, start);
  goToChapter(index);
  play(edition, start);
}

export function setRate(rate: number): void {
  if (audio) audio.playbackRate = audio.defaultPlaybackRate = rate;
  patch({ rate });
  remember('rate', rate);
  tellPosition();
}

/** Leaves out the rest of a topic in this episode. */
export function skipTopic(topic: string): void {
  skipping.add(topic);
  if (storyNow(player.get())?.topic === topic) nextWanted();
}

function nextWanted(): void {
  const { chapter, edition } = player.get();
  const next = chaptersNow().find((c, i) => {
    const story = edition?.stories.find((s) => s.id === c.story);
    return i > chapter && !(story && skipping.has(story.topic));
  });
  if (next) seek(next.start);
}

// --- Learning from listening ---------------------------------------------------------------------

/** Once per story in a session. A quick skip or a replay says as much as a tap. */
function teach(story: string, vote: 'skip' | 'replay'): void {
  if (!who.learns || taught.has(story) || !player.get().edition?.stories.some((s) => s.id === story)) return;
  taught.add(story);
  const body = { story, vote, reason: '', source: 'app' };
  send({ key: `${vote}:${story}`, method: 'POST', path: '/api/votes', body }).catch(() => undefined);
}

// --- Remembering the place -----------------------------------------------------------------------

function savePlace(leaving = false): void {
  const { edition, time, started } = player.get();
  if (!edition || !started) return;
  savedAt = time;
  const seconds = Math.round(time * 10) / 10;
  const old = Object.entries(recall<Record<string, number>>('position', {})).filter(([id]) => id !== edition.id);
  remember('position', Object.fromEntries([...old.slice(-9), [edition.id, seconds]]));
  if (!who.owner || edition.read) return;
  const path = `/api/editions/${edition.id}/position`;
  send({ key: `position:${edition.id}`, method: 'POST', path, body: { seconds } }, leaving).catch(() => undefined);
}

// --- Following the audio element -----------------------------------------------------------------

function move(time: number): void {
  const chapter = chapterAt(chaptersNow(), time);
  const changed = chapter !== player.get().chapter;
  patch({ time, chapter });
  if (!changed) return;
  describe();
  const topic = storyNow(player.get())?.topic;
  if (topic && skipping.has(topic)) nextWanted();
}

function tick(): void {
  if (!audio || startAt !== null) return;
  const { time, playing } = player.get();
  const step = audio.currentTime - time;
  const story = chaptersNow()[player.get().chapter]?.story;
  if (playing && story && step > 0 && step < 3) heard.set(story, (heard.get(story) ?? 0) + step);
  move(audio.currentTime);
  if (playing && Math.abs(audio.currentTime - savedAt) >= SAVE_EVERY) savePlace();
}

function opened(): void {
  if (!audio || startAt === null) return;
  audio.currentTime = startAt;
  startAt = null;
  tellPosition();
}

function stopped(): void {
  patch({ playing: false, waiting: false });
  savePlace();
}

function failed(): void {
  if (!audio?.src || !player.get().started) return;
  const problem = offline.get()
    ? "This episode isn't saved on this device, so it needs a connection."
    : "The audio didn't load. Try again in a minute. The text is all here.";
  patch({ playing: false, waiting: false, problem });
}

/** Connects the one audio element. Returns the way to disconnect it. */
export function attach(element: HTMLAudioElement): () => void {
  audio = element;
  const on: [keyof HTMLMediaElementEventMap, () => void][] = [
    ['loadedmetadata', opened],
    ['timeupdate', tick],
    ['play', () => patch({ playing: true })],
    ['playing', () => patch({ waiting: false, problem: '' })],
    ['waiting', () => patch({ waiting: true })],
    ['pause', stopped],
    ['ended', stopped],
    ['error', failed],
    ['ratechange', tellPosition],
  ];
  for (const [name, act] of on) element.addEventListener(name, act);
  const leave = () => savePlace(true);
  addEventListener('pagehide', leave);
  handleKeys();
  return () => {
    for (const [name, act] of on) element.removeEventListener(name, act);
    removeEventListener('pagehide', leave);
    audio = null;
  };
}

// --- The lock screen, headphones and car controls ------------------------------------------------

function handleKeys(): void {
  if (!('mediaSession' in navigator)) return;
  const handlers: [MediaSessionAction, MediaSessionActionHandler][] = [
    ['play', () => play()],
    ['pause', () => pause()],
    ['seekbackward', (d) => jump(-(d.seekOffset ?? 15))],
    ['seekforward', (d) => jump(d.seekOffset ?? 15)],
    ['previoustrack', () => previousStory()],
    ['nexttrack', () => nextStory()],
    ['seekto', (d) => seek(d.seekTime ?? 0)],
  ];
  for (const [action, act] of handlers) {
    try {
      navigator.mediaSession.setActionHandler(action, act);
    } catch {
      // This browser doesn't know that control.
    }
  }
}

function describe(): void {
  if (!('mediaSession' in navigator)) return;
  const now = player.get();
  const playing = now.edition?.read?.title ?? storyNow(now)?.headline;
  const title = playing ?? chaptersNow()[now.chapter]?.title ?? 'Daily News Brief';
  const artwork = ['192', '512'].map((n) => ({ src: `/icons/icon-${n}.png`, sizes: `${n}x${n}`, type: 'image/png' }));
  navigator.mediaSession.metadata = new MediaMetadata({ title, artist: 'Daily News Brief', artwork });
}

function tellPosition(): void {
  if (!('mediaSession' in navigator) || !('setPositionState' in navigator.mediaSession)) return;
  const { edition, time, rate } = player.get();
  const length = edition?.audio?.seconds ?? 0;
  if (length)
    navigator.mediaSession.setPositionState({ duration: length, playbackRate: rate, position: Math.min(time, length) });
}

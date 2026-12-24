/**
 * One talk with the brief. Sound goes straight between this browser and the voice. When the voice
 * needs a fact or an action, this file asks the app and hands the answer back.
 *
 * Nothing is recorded. The captions live in memory while the talk is on, and go when it ends.
 */

import { mark } from '../edition/marks.ts';
import { call, words } from '../lib/api.ts';
import { talking } from '../lib/pwa.ts';
import { store, type Store } from '../lib/store.ts';
import * as podcast from '../player/player.ts';
import { player, storyNow } from '../player/player.ts';
import type { AnswerLink, Edition, Today, VoteValue } from '../types.ts';

export interface Turn {
  who: 'reader' | 'voice';
  text: string;
}

export interface TalkState {
  phase: 'starting' | 'live' | 'over';
  turns: Turn[];
  links: AnswerLink[];
  /** The app is finding something out for the voice. */
  looking: boolean;
  /** When the time runs out, in milliseconds. */
  until: number;
  /** Why it ended, or what went wrong. */
  note: string;
  failed: boolean;
}

export interface TalkSession {
  state: Store<TalkState>;
  end: () => void;
  /** How loud each side is now, from 0 to 1. Only used to move the bars on screen. */
  loudness: () => { reader: number; voice: number };
}

type Action =
  | { type: 'play'; story: string }
  | { type: 'next' | 'previous' | 'pause' | 'resume' | 'stop' }
  | { type: 'voted'; story: string; vote: VoteValue }
  | { type: 'saved'; story: string }
  | { type: 'skip_topic'; topic: string };

interface Work {
  say: string;
  links: AnswerLink[];
  action: Action | null;
}

interface Event {
  type: string;
  delta?: string;
  delegation?: { id: string };
}

const LATE_WORDS = 400;
const GOODBYE = 3000;
const LONGEST = 1800;
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

/** Asks for the microphone and connects. Call it only from a tap. */
export function startTalk(given: Edition | null): TalkSession {
  let edition = given;
  const state = store<TalkState>({
    phase: 'starting',
    turns: [],
    links: [],
    looking: false,
    until: 0,
    note: '',
    failed: false,
  });
  const patch = (change: Partial<TalkState>) => state.set((old) => ({ ...old, ...change }));
  const connection = new RTCPeerConnection();
  const channel = connection.createDataChannel('oai-events');
  const speaker = new Audio();
  const ears: { reader?: () => number; voice?: () => number } = {};
  let sound: AudioContext | null = null;
  let microphone: MediaStream | null = null;
  let id = '';
  /** What the reader has said since the app last did something for the voice. */
  let said = '';
  let silence = 60;
  let timer = 0;

  podcast.pause();
  talking.set(true);

  function finish(note: string, failed = false) {
    if (state.get().phase === 'over') return;
    // The captions go with the talk. The links stay, so the reader can still open them.
    patch({ phase: 'over', turns: [], looking: false, note, failed });
    clearTimeout(timer);
    removeEventListener('pagehide', end);
    microphone?.getTracks().forEach((track) => track.stop());
    channel.close();
    connection.close();
    speaker.srcObject = null;
    void sound?.close();
    talking.set(false);
    if (id) void hangUp();
  }
  const end = () => finish('');
  const hangUp = () => call('POST', `/api/live/${id}/end`, { body: {}, keepalive: true }).catch(() => undefined);

  function listenTo(stream: MediaStream): (() => number) | undefined {
    try {
      sound ??= new AudioContext();
      const meter = sound.createAnalyser();
      meter.fftSize = 256;
      sound.createMediaStreamSource(stream).connect(meter);
      const levels = new Uint8Array(meter.frequencyBinCount);
      return () => {
        meter.getByteFrequencyData(levels);
        return Math.min(1, levels.reduce((a, b) => a + b, 0) / levels.length / 90);
      };
    } catch {
      return undefined; // The bars stay still. The words on screen still say it's on.
    }
  }

  async function connect() {
    try {
      microphone = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      });
    } catch {
      finish(
        "The microphone is off or blocked. Allow it for this site in your browser's settings, or type your question.",
        true,
      );
      return;
    }
    if (state.get().phase === 'over') {
      microphone.getTracks().forEach((track) => track.stop());
      return;
    }
    // Someone can open this screen first, before today's edition has been fetched for the player.
    edition ??= (await call<Today>('GET', '/api/today').catch(() => null))?.edition ?? null;
    ears.reader = listenTo(microphone);
    for (const track of microphone.getAudioTracks()) connection.addTrack(track, microphone);
    try {
      await connection.setLocalDescription(await connection.createOffer());
      await gathered(connection);
      const sdp = connection.localDescription?.sdp ?? '';
      const started = await call<{ id: string; sdp: string; minutes: number; silence_seconds: number }>(
        'POST',
        '/api/live/session',
        { body: { sdp, edition: edition?.id ?? '' } },
      );
      ({ id, silence_seconds: silence } = started);
      if (state.get().phase === 'over') {
        void hangUp(); // The reader pressed End while it was still connecting.
        return;
      }
      await connection.setRemoteDescription({ type: 'answer', sdp: started.sdp });
      const length = started.minutes * 60_000;
      timer = window.setTimeout(() => finish("That's all the time for this talk."), length);
      patch({ phase: 'live', until: Date.now() + length });
    } catch (problem) {
      finish(words(problem), true);
    }
  }

  connection.ontrack = ({ streams: [stream], track }) => {
    const voice = stream ?? new MediaStream([track]);
    speaker.srcObject = voice;
    void speaker.play().catch(() => undefined);
    ears.voice = listenTo(voice);
  };
  connection.onconnectionstatechange = () => {
    if (connection.connectionState === 'failed')
      finish('The connection dropped. You can type your question instead.', true);
  };
  channel.onclose = () => finish(`The talk has ended. It stops by itself after ${silence} seconds of silence.`);
  channel.onmessage = ({ data }) => {
    const told = JSON.parse(String(data)) as Event;
    if (told.type === 'session.input_transcript.delta') {
      said += told.delta ?? '';
      hear('reader', told.delta);
    } else if (told.type === 'session.output_transcript.delta') hear('voice', told.delta);
    else if (told.type === 'session.delegation.created' && told.delegation) void work(told.delegation.id);
    else if (told.type === 'error')
      finish('Something went wrong with the talk. You can type your question instead.', true);
  };

  /** Words arrive in pieces. Pieces from the same side join up into one turn. */
  function hear(from: Turn['who'], piece = '') {
    if (!piece) return;
    state.set((old) => {
      const last = old.turns.at(-1);
      const turns =
        last?.who === from
          ? [...old.turns.slice(0, -1), { who: from, text: last.text + piece }]
          : [...old.turns, { who: from, text: piece.trimStart() }];
      return { ...old, turns };
    });
  }

  async function work(delegation: string) {
    patch({ looking: true });
    await wait(LATE_WORDS);
    const wanted = said.trim().slice(-1000);
    said = '';
    const before = state
      .get()
      .turns.slice(-10)
      .map((turn) => `${turn.who}: ${turn.text}`);
    const playing = player.get().started ? (storyNow(player.get())?.id ?? '') : '';
    let done: Work;
    try {
      done = await call<Work>('POST', `/api/live/${id}/work`, { body: { said: wanted, before, playing } });
    } catch (problem) {
      done = { say: `I couldn't do that. ${words(problem)}`, links: [], action: null };
    }
    if (state.get().phase !== 'live') return;
    const content = done.say.slice(0, LONGEST);
    if (channel.readyState === 'open') {
      channel.send(JSON.stringify({ type: 'session.commentary.append', delegation_id: delegation, content }));
    }
    state.set((old) => ({ ...old, looking: false, links: [...done.links, ...old.links] }));
    if (done.action) await act(done.action);
  }

  /** The podcast and the talk never sound at once, so anything that plays also ends the talk. */
  async function act(action: Action) {
    if (action.type === 'voted') mark(action.story, { vote: action.vote, reason: '', problem: '' });
    else if (action.type === 'saved') mark(action.story, { saved: true, problem: '' });
    else if (action.type === 'skip_topic') podcast.skipTopic(action.topic);
    else if (action.type === 'pause') podcast.pause();
    else if (action.type === 'stop') {
      await wait(GOODBYE);
      end();
    } else {
      await wait(GOODBYE / 2);
      if (state.get().phase !== 'live') return;
      end();
      if (action.type === 'play') {
        if (edition) podcast.playStory(edition, action.story);
        return;
      }
      if (action.type === 'next') podcast.nextStory();
      if (action.type === 'previous') podcast.previousStory();
      podcast.play();
    }
  }

  addEventListener('pagehide', end);
  void connect();
  return {
    state,
    end,
    loudness: () => ({ reader: ears.reader?.() ?? 0, voice: ears.voice?.() ?? 0 }),
  };
}

/** Waits until the browser has listed the ways it can be reached, or three seconds. */
function gathered(connection: RTCPeerConnection): Promise<unknown> {
  if (connection.iceGatheringState === 'complete') return Promise.resolve();
  const complete = new Promise<void>((done) => {
    connection.addEventListener('icegatheringstatechange', () => {
      if (connection.iceGatheringState === 'complete') done();
    });
  });
  return Promise.race([complete, wait(3000)]);
}

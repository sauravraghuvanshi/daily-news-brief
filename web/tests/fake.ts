/** A stand-in for the API. It answers with made-up data, remembers changes and notes every request. */

import type { BrowserContext, Page, Request, Route } from '@playwright/test';
import type { Today } from '../src/types.ts';
import * as made from './fixtures.ts';

export interface Call {
  method: string;
  path: string;
  body: unknown;
  header: string | undefined;
}

type Reply = { status?: number; json?: unknown; body?: string | Buffer; headers?: Record<string, string> } | undefined;
type Answer = (call: Call, request: Request) => Reply | Promise<Reply>;

export interface World {
  today: Today;
  me: ReturnType<typeof made.me>;
  /** Answers that replace the usual ones, such as `{ 'GET /api/today': () => ({ status: 500 }) }`. */
  answers: Record<string, Answer>;
  /** True to let every request fail, as it does without a connection. */
  offline: boolean;
  calls: Call[];
}

/** A silent WAV, 8-bit and 4,000 samples a second, so it's small and every browser plays it. */
export function silence(seconds: number): Buffer {
  const rate = 4000;
  const size = Math.round(seconds * rate);
  const head = Buffer.alloc(44);
  head.write('RIFF', 0);
  head.writeUInt32LE(36 + size, 4);
  head.write('WAVEfmt ', 8);
  head.writeUInt32LE(16, 16);
  head.writeUInt16LE(1, 20); // Plain samples.
  head.writeUInt16LE(1, 22); // One channel.
  head.writeUInt32LE(rate, 24);
  head.writeUInt32LE(rate, 28);
  head.writeUInt16LE(1, 32);
  head.writeUInt16LE(8, 34);
  head.write('data', 36);
  head.writeUInt32LE(size, 40);
  return Buffer.concat([head, Buffer.alloc(size, 128)]);
}

const episode = silence(made.SECONDS);
const sample = silence(3);

function sound(file: Buffer, request: Request): Reply {
  const headers = { 'Content-Type': 'audio/wav', 'Accept-Ranges': 'bytes' };
  const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers().range ?? '');
  if (!range) return { body: file, headers };
  const start = Number(range[1]);
  const end = range[2] ? Math.min(Number(range[2]), file.length - 1) : file.length - 1;
  return {
    status: 206,
    body: file.subarray(start, end + 1),
    headers: { ...headers, 'Content-Range': `bytes ${start}-${end}/${file.length}` },
  };
}

/** Starts the stand-in for one page. Change `world` at any time, and the next request sees it. */
export async function fake(target: Page | BrowserContext, change: Partial<World> = {}): Promise<World> {
  const world: World = { today: made.today(), me: made.me(), answers: {}, offline: false, calls: [], ...change };
  let profile = made.profile();
  let taste = made.taste();
  let settings = made.settings();
  let samples = made.samples();
  let reads = made.reads();
  const setRead = (id: string, how: Partial<(typeof reads)['reads'][number]>) => {
    reads = { ...reads, reads: reads.reads.map((r) => (r.id === id ? { ...r, ...how } : r)) };
  };
  const saved = made
    .today()
    .edition?.stories.slice(0, 2)
    .map((s) => ({
      story: s.id,
      edition: made.TODAY,
      title: s.headline,
      url: s.sources[0]?.url ?? '',
      publisher: s.sources[0]?.publisher ?? '',
      at: '2027-01-06T02:00:00Z',
    }));
  let kept = saved ?? [];

  const usual: [RegExp, Answer][] = [
    [/^GET \/api\/me$/, () => ({ json: world.me })],
    [/^GET \/api\/today$/, () => ({ json: world.today })],
    [/^(GET|HEAD) \/api\/editions\/[\w-]+\/audio\.mp3$/, (_, request) => sound(episode, request)],
    [/^GET \/api\/editions\?/, ({ path }) => ({ json: list(new URL(path, 'http://x').searchParams, world) })],
    [
      /^GET \/api\/editions\/[\w-]+$/,
      ({ path }) => {
        const id = path.split('/').pop() ?? '';
        return {
          json: id.endsWith('weekly')
            ? made.weekly()
            : id === made.TODAY
              ? { ...made.past(id), edition: made.edition() }
              : made.past(id),
        };
      },
    ],
    [
      /^GET \/api\/progress\//,
      () => ({ json: { id: made.TODAY, status: 'running', now: 'Writing and checking 10 stories', done: 3 } }),
    ],
    [/^POST \/api\/build$/, () => ({ json: { id: made.TODAY } })],
    [
      /^POST \/api\/votes$/,
      ({ body }) => {
        const { story, vote, reason } = body as { story: string; vote: 'like' | 'dislike'; reason: '' };
        world.today = { ...world.today, votes: { ...world.today.votes, [story]: { vote, reason } } };
        return { json: { ok: true } };
      },
    ],
    [
      /^GET \/api\/saved$/,
      () => ({ json: { items: kept, text: kept.map((k) => `${k.title}\n${k.url}`).join('\n\n') } }),
    ],
    [
      /^DELETE \/api\/saved\//,
      ({ path }) => {
        kept = kept.filter((k) => !path.endsWith(k.story));
        return { json: { ok: true } };
      },
    ],
    [
      /^GET \/api\/reads(\?|$)/,
      ({ path }) => {
        const query = new URL(path, 'http://x').searchParams;
        if (query.has('liked')) {
          const liked = reads.reads.filter((r) => r.liked);
          return { json: { ...reads, week: '', reads: liked, total: liked.length } };
        }
        const week = query.get('week') ?? reads.week;
        return { json: { ...reads, week, reads: week === reads.week ? reads.reads : reads.reads.slice(0, 1) } };
      },
    ],
    [/^GET \/api\/reads\/weeks(\?|$)/, () => ({ json: made.weeks() })],
    [/^(GET|HEAD) \/api\/reads\/[\w-]+\/audio\.mp3$/, (_, request) => sound(episode, request)],
    [
      /^(POST|DELETE) \/api\/reads\/[\w-]+\/like$/,
      ({ method, path }) => {
        setRead(path.split('/')[3] ?? '', { liked: method === 'POST' });
        return { json: { ok: true } };
      },
    ],
    [
      /^POST \/api\/reads\/[\w-]+\/podcast$/,
      ({ path }) => {
        const id = path.split('/')[3] ?? '';
        setRead(id, { podcast: { state: 'making', now: 'Writing the script' } });
        setTimeout(() => setRead(id, { podcast: made.readPodcast() }), 300);
        return { json: { ok: true } };
      },
    ],
    [/^GET \/api\/taste$/, () => ({ json: taste })],
    [
      /^PATCH \/api\/taste$/,
      ({ body }) => {
        const { key, action } = body as { key: string; action: string };
        const learned =
          action === 'delete'
            ? taste.learned.filter((l) => l.key !== key)
            : taste.learned.map((l) =>
                l.key === key ? { ...l, paused: action === 'pause', active: action === 'resume' } : l,
              );
        taste = { ...taste, learned };
        return { json: { ok: true } };
      },
    ],
    [
      /^POST \/api\/suggestions\//,
      () => {
        taste = { ...taste, suggestions: [] };
        return { json: { ok: true } };
      },
    ],
    [/^GET \/api\/profile$/, () => ({ json: profile })],
    [
      /^PUT \/api\/profile$/,
      ({ body }) => {
        profile = body as typeof profile;
        taste = { ...taste, topics: profile.topics };
        return { json: profile };
      },
    ],
    [/^POST \/api\/profile\/file$/, () => ({ json: profile })],
    [/^GET \/api\/profile\/file$/, () => ({ body: 'version: 1\n', headers: { 'Content-Type': 'application/yaml' } })],
    [/^POST \/api\/sources\/test$/, ({ body }) => ({ json: tested((body as { url: string }).url) })],
    [
      /^POST \/api\/sources$/,
      ({ body }) => {
        const { url, topics } = body as { url: string; topics: string[] };
        const found = tested(url);
        const extra = {
          id: 'new-source',
          name: found.name,
          topics,
          layer: 'reporting',
          url,
          own: true,
          ok: true,
          newest: found.newest,
          failed_days: 0,
          problem: '',
        };
        taste = { ...taste, sources: [...taste.sources, extra] };
        return { json: found };
      },
    ],
    [
      /^DELETE \/api\/sources\//,
      ({ path }) => {
        const gone = taste.sources.find((s) => path.endsWith(`/${s.id}`));
        taste = {
          ...taste,
          sources: taste.sources.filter((s) => s !== gone),
          removed: gone && !gone.own ? [...taste.removed, { id: gone.id, name: gone.name }] : taste.removed,
        };
        return { json: { ok: true } };
      },
    ],
    [/^GET \/api\/settings$/, () => ({ json: settings })],
    [
      /^POST \/api\/podcast\/new-link$/,
      () => {
        settings = { ...settings, podcast_url: settings.podcast_url.replace('made-up', 'second-made-up') };
        return { json: { podcast_url: settings.podcast_url } };
      },
    ],
    [
      /^PUT \/api\/readers$/,
      ({ body }) => {
        settings = { ...settings, readers: (body as { emails: string[] }).emails };
        return { json: { readers: settings.readers } };
      },
    ],
    [
      /^DELETE \/api\/devices\//,
      () => {
        settings = { ...settings, devices: [] };
        return { json: { ok: true } };
      },
    ],
    [/^POST \/api\/devices\/test$/, () => ({ json: { sent: 1 } })],
    [/^GET \/api\/status$/, () => ({ json: made.status() })],
    [/^GET \/api\/about$/, () => ({ json: made.about() })],
    [/^POST \/api\/ask$/, () => ({ json: made.answer })],
    [/^GET \/api\/voices\/samples$/, () => ({ json: samples })],
    [/^POST \/api\/voices\/samples$/, () => ({ json: samples })],
    [
      /^PUT \/api\/voices\/samples\/mine$/,
      () => {
        samples = { ...samples, mine: '/api/voices/samples/mine.mp3' };
        return { json: samples };
      },
    ],
    [/^(GET|HEAD) \/api\/voices\/samples\/[\w-]+\.mp3$/, (_, request) => sound(sample, request)],
    [/^POST \/api\/setup\/draft$/, () => ({ json: made.draft() })],
    [
      /^POST \/api\/live\/session$/,
      () => ({ json: { id: 'talk1', sdp: 'v=0 a made-up answer', minutes: 10, silence_seconds: 60 } }),
    ],
    [
      /^POST \/api\/live\/talk1\/work$/,
      () => ({ json: { say: made.answer.answer, links: made.answer.links, action: null } }),
    ],
    [/^(POST|PUT|DELETE) \/api\//, () => ({ json: { ok: true } })],
  ];

  const route = async (at: Route, request: Request) => {
    if (world.offline) return at.abort('internetdisconnected');
    const url = new URL(request.url());
    const path = url.pathname + url.search;
    // Azure's sign-in layer refuses a POST that doesn't say which page sent it. The app never sees it.
    if (request.method() === 'POST' && !request.headers().referer)
      return at.fulfill({ status: 403, contentType: 'text/html', body: '' });
    const call: Call = { method: request.method(), path, body: null, header: request.headers()['x-requested-with'] };
    if (request.headers()['content-type']?.includes('json')) call.body = request.postDataJSON();
    world.calls.push(call);
    const name = `${call.method} ${url.pathname}`;
    const answer = world.answers[name] ?? usual.find(([like]) => like.test(`${call.method} ${path}`))?.[1];
    const reply = await answer?.(call, request);
    if (!reply) return at.fulfill({ status: 404, json: { message: 'Not found' } });
    const { status = 200, json, body, headers } = reply;
    return at.fulfill({ status, headers, ...(json === undefined ? { body } : { json }) });
  };
  await target.route('**/api/**', route);
  return world;
}

function list(query: URLSearchParams, world: World) {
  const words = query.get('q')?.toLowerCase();
  if (query.has('liked')) {
    const { votes, saved } = world.today;
    // The last one is so old that its day has gone.
    const items = made
      .edition()
      .stories.filter((s) => votes[s.id]?.vote === 'like')
      .map((s, i, all) => ({ ...s, edition: made.TODAY, here: i < all.length - 1 || i === 0 }));
    return { items, votes, saved, page: 1, pages: 1, total: items.length };
  }
  if (words) {
    const items = made
      .edition()
      .stories.filter((s) => `${s.headline} ${s.summary}`.toLowerCase().includes(words))
      .map((s) => ({
        id: s.id.slice(0, 10),
        story: s.id,
        date: s.id.slice(0, 10),
        headline: s.headline,
        one_line: s.one_line,
      }));
    return { items, page: 1, pages: 1, total: items.length };
  }
  const kept = made.editions.filter((e) => !query.has('past') || e.date < made.TODAY);
  const page = Number(query.get('page') ?? 1);
  const pages = Math.ceil(kept.length / 10);
  return { items: kept.slice((page - 1) * 10, page * 10), page, pages, total: kept.length };
}

function tested(url: string) {
  const ok = !url.includes('nothing');
  return {
    ok,
    name: new URL(url).hostname,
    url,
    newest: ok ? '2027-01-05T08:00:00Z' : '',
    items: ok ? [{ title: 'Outbound data, explained with one invoice', published: '2027-01-05T08:00:00Z' }] : [],
    problem: ok ? '' : 'The page opened, but no articles were found on it. Try its news page or feed.',
  };
}

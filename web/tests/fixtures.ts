/** Made-up data in the exact shapes the API sends. Every company, person and event here is invented. */

import type {
  About,
  Chapter,
  Edition,
  Line,
  Me,
  Page as PageOf,
  PastEdition,
  Profile,
  Read,
  Reads,
  ReadsWeek,
  Release,
  Settings,
  Status,
  Story,
  Taste,
  Today,
  VoiceSamples,
} from '../src/types.ts';

/** Wednesday 6 January 2027, 8:05 am in Kolkata. */
export const NOW = '2027-01-06T02:35:00Z';
export const TODAY = '2027-01-06';

export const me = (change: Partial<Me> = {}): Me => ({
  name: 'Asha',
  owner: true,
  set_up: true,
  timezone: 'Asia/Kolkata',
  learn_from_skips: true,
  comes: 'every day by 7:30 am',
  ...change,
});

const source = (role: 'original' | 'independent', publisher: string, title: string, day = '05') => ({
  id: `${publisher}-${title}`.toLowerCase().replace(/[^a-z0-9]+/g, '-'),
  role,
  publisher,
  title,
  url: `https://${publisher.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.example/${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`,
  published_at: `2027-01-${day}T09:30:00Z`,
});

const release: Release = {
  maker: 'ExampleLab',
  model: 'Example-1',
  released_on: '2027-01-05',
  weights: 'closed',
  licence: 'not stated',
  context_tokens: 1_000_000,
  usd_per_million_in: 2,
  usd_per_million_out: 8,
  runs_on: {
    maker_api: 'yes',
    microsoft_foundry: 'yes',
    amazon_bedrock: 'not checked',
    google_cloud: 'no',
    hugging_face: 'not checked',
  },
  benchmarks: [
    { name: 'Example Reasoning Test', result: '71 out of 100', tested_by: "company's own" },
    { name: 'Open Code Check', result: '64 out of 100, two points above the last model', tested_by: 'independent' },
  ],
};

type Written = Pick<
  Story,
  'headline' | 'summary' | 'one_line' | 'why_it_matters' | 'topic' | 'kind' | 'reason' | 'sources'
> &
  Partial<Story>;

const written: Written[] = [
  {
    headline: 'ExampleLab releases Example-1 with lower prices and a million-token context',
    summary:
      'ExampleLab released Example-1 on 5 January. The company says it costs US$2 per million input tokens (units of text) and US$8 per million output tokens, a third less than the model it replaces. The older model stops on 30 June.',
    one_line: 'ExampleLab released Example-1 on 5 January and cut its prices by a third.',
    why_it_matters:
      'If you run the older model, test your prompts on Example-1 this month: you have until 30 June, and the bill should fall by about a third.',
    topic: 'ai-labs',
    kind: 'release',
    reason: 'A new flagship model, or a widely used one retiring, always gets in. Three outlets covered it.',
    sources: [
      source('original', 'ExampleLab', 'Introducing Example-1'),
      source('independent', 'Example News', 'ExampleLab cuts prices with its first million-token model'),
      source('independent', 'Example Wire', 'Example-1 tested: faster, cheaper and still weak at maths'),
    ],
    release,
  },
  {
    headline: 'Example Cloud ends free outbound data for small accounts from 1 March',
    summary:
      'Example Cloud said on 5 January that accounts sending under 100 GB a month will pay for outbound data from 1 March. The new rate is US$0.05 per gigabyte. Existing contracts keep their price until they renew.',
    one_line: 'Example Cloud will charge small accounts US$0.05 per gigabyte for outbound data from 1 March.',
    why_it_matters: 'Check what your app sends out each month before you renew: at 90 GB, the new charge is US$4.50.',
    topic: 'cloud',
    kind: 'price',
    reason: 'A change to prices, quotas or terms always gets in. Two outlets covered it.',
    sources: [
      source('original', 'Example Cloud', 'Changes to outbound data pricing'),
      source('independent', 'Example News', 'Example Cloud drops its free data allowance'),
    ],
  },
  {
    headline: "Example Git couldn't run builds for three hours on Tuesday",
    summary:
      'Builds on Example Git stopped starting on 5 January at 2:10 pm and began again at 5:20 pm. The company says a certificate expired. Code and pull requests kept working, and no data was lost.',
    one_line: 'Example Git builds stopped for three hours on 5 January because a certificate expired.',
    why_it_matters:
      'If a release was due on Tuesday afternoon, check that its build ran: queued builds had to be started again by hand.',
    topic: 'agents',
    kind: 'outage',
    reason: 'A major outage at a service you follow always gets in. Two outlets covered it.',
    sources: [
      source('original', 'Example Git', 'Incident report: delayed builds'),
      source('independent', 'Example Wire', 'Expired certificate stops Example Git builds'),
    ],
    outage: {
      affected: 'Builds and deployments. Code hosting kept working.',
      where: 'Everywhere',
      since: '2027-01-05T08:40:00Z',
      latest_words: 'Fixed. Builds are starting normally, and we are adding an alert for expiring certificates.',
      workaround: 'Start any build that was queued on Tuesday afternoon again.',
    },
  },
  {
    headline: 'Example Packages removes 40 fake libraries that copied login details',
    summary:
      'Example Packages removed 40 libraries on 5 January after a researcher found that they copied saved passwords. The names were one letter away from popular ones. The company says 1,200 people downloaded them in two weeks.',
    one_line: 'Example Packages removed 40 fake libraries that copied saved passwords.',
    why_it_matters:
      'Ask your team to compare their lock files with the published list, and change any password that was on an affected laptop.',
    topic: 'security',
    kind: 'security',
    status: 'reported',
    reason: 'A security problem that affects AI apps or cloud accounts always gets in. One outlet covered it.',
    sources: [source('independent', 'Example Wire', 'Forty lookalike packages stole passwords')],
  },
  {
    headline: 'Example Foods raises ₹120 crore to open 60 shared kitchens',
    summary:
      'Example Foods raised ₹120 crore on 4 January in a round led by Example Capital. The company says it will open 60 shared kitchens in nine cities by December. It lost ₹38 crore last year on sales of ₹210 crore.',
    one_line: 'Example Foods raised ₹120 crore and plans 60 shared kitchens by December.',
    why_it_matters:
      'Its published cost for each order, ₹41, is a useful number to put beside your own when you plan delivery.',
    topic: 'india-startups',
    kind: 'funding',
    status: 'reported',
    happened_at: '2027-01-04',
    reason: 'It fits Startups in India. One outlet covered it.',
    sources: [source('independent', 'Example Times', 'Example Foods raises 120 crore', '04')],
    corrected: {
      sentence: 'The round was ₹120 crore. We first said ₹102 crore.',
      at: '2027-01-06T02:10:00Z',
      story: `${TODAY}-05`,
      edition: TODAY,
      headline: 'Example Foods raises ₹120 crore to open 60 shared kitchens',
      source: { publisher: 'Example Times', url: 'https://example-times.example/example-foods' },
    },
  },
  {
    headline: 'The Example Council will require labels on adverts made with AI from July',
    summary:
      'The Example Council passed a rule on 5 January that adverts made with AI must say so from 1 July. It covers pictures, sound and video. Fines start at US$5,000 for each advert, and small shops have an extra six months.',
    one_line: 'From 1 July, adverts made with AI must carry a label under a new Example Council rule.',
    why_it_matters:
      'If your product makes adverts, add a label option before July: your customers will need it to stay within the rule.',
    topic: 'different',
    kind: 'law',
    reason: 'A new law or rule on AI, data, chips or cloud always gets in. Two outlets covered it.',
    sources: [
      source('original', 'Example Council', 'Rule on labels for generated adverts'),
      source('independent', 'Example News', 'AI adverts must carry a label from July'),
    ],
  },
  {
    headline: 'Developers disagree about letting coding agents merge their own changes',
    summary:
      'A post on 4 January asked whether coding agents should merge their own changes when tests pass. Most replies said a person should still approve. Three teams said they already allow it for small fixes, and one had to undo a bad change.',
    one_line: 'Developers are split on whether coding agents should merge their own changes.',
    why_it_matters:
      'Decide your own rule before you need it: one team limits agents to changes under 50 lines that touch no settings.',
    topic: 'discussion',
    kind: 'discussion',
    status: 'unconfirmed',
    happened_at: '2027-01-04',
    began_on: 'a post on Example Forum',
    reason: 'It fits What people are talking about. One outlet covered it.',
    sources: [source('independent', 'Example Forum', 'Should agents merge their own pull requests', '04')],
  },
  {
    headline: "A 400-year-old star map turns up in a library's repair room",
    summary:
      'Staff at the Example Library found a star map from about 1620 on 3 January, folded inside a repaired atlas. It shows 1,022 stars, 40 of them wrongly placed. The library will show it from 12 February.',
    one_line: 'A star map from about 1620 was found folded inside an atlas at the Example Library.',
    why_it_matters: 'It opens on 12 February and entry is free, which makes it an easy place to take a visiting team.',
    topic: 'different',
    kind: 'discussion',
    status: 'reported',
    happened_at: '2027-01-03',
    reason: 'Something from outside your usual topics. One outlet covered it.',
    sources: [source('independent', 'Example Times', 'Library finds a 1620 star map in its repair room', '04')],
  },
];

const complete = (story: Written, edition: string, position: number): Story => ({
  status: 'confirmed',
  happened_at: '2027-01-05',
  began_on: '',
  release: null,
  outage: null,
  what_changed: '',
  what_to_watch: '',
  ...structuredClone(story),
  id: `${edition}-${String(position).padStart(2, '0')}`,
  position,
});

// --- Audio ---------------------------------------------------------------------------------------

export const SECONDS = 307;
/** Story 4 has no audio, so the numbers under the wave skip from 3 to 5. */
const TEXT_ONLY = 4;

function chapters(stories: Story[]): Chapter[] {
  const told = stories.filter((s) => s.position !== TEXT_ONLY);
  const each = (SECONDS - 22 - 33) / told.length;
  return [
    { story: 'open', title: 'Is anything down?', start: 0, end: 21.5 },
    ...told.map((s, i) => ({ story: s.id, title: s.headline, start: 22 + i * each, end: 21.5 + (i + 1) * each })),
    { story: 'close', title: 'One thing to remember', start: 22 + told.length * each, end: SECONDS },
  ];
}

function lines(stories: Story[], parts: Chapter[]): Line[] {
  return parts.flatMap((part): Line[] => {
    const story = stories.find((s) => s.id === part.story);
    const said = story
      ? [story.one_line, story.summary.split('. ')[1] ?? '', `So what does it mean for you? ${story.why_it_matters}`]
      : part.story === 'open'
        ? [
            'Good morning, Asha. This is your daily brief for Wednesday, the sixth of January.',
            'Is anything down?',
            'Nothing major. Example Cloud has a smaller problem.',
          ]
        : ["That's all of them. If you remember only one, make it the new Example-1 price.", 'Drive safely, Asha.'];
    const step = (part.end - part.start) / said.length;
    return said.map((text, i) => ({
      story: part.story,
      speaker: i % 2 ? 'guest' : 'host',
      text,
      start: part.start + i * step,
      end: part.start + (i + 1) * step,
    }));
  });
}

/** Looks like speech, and is the same every time. */
const bars = Array.from({ length: 360 }, (_, i) =>
  Math.round(
    22 + 78 * Math.abs(Math.sin(i * 0.61) * Math.cos(i * 0.23 + 1) + 0.35 * Math.sin(i * 2.3)) ** 0.8,
  ).valueOf(),
).map((height) => Math.min(100, height));

// --- Editions ------------------------------------------------------------------------------------

export function edition(change: Partial<Edition> = {}): Edition {
  const id = change.id ?? TODAY;
  const stories = change.stories ?? written.map((story, i) => complete(story, id, i + 1));
  const parts = chapters(stories);
  const first = stories[0] as Story;
  return {
    id,
    date: id.slice(0, 10),
    kind: 'daily',
    ready_at: `${id.slice(0, 10)}T01:42:00Z`,
    status: {
      text: 'Nothing major is down. Example Cloud has a smaller problem.',
      checked_at: `${id.slice(0, 10)}T01:41:00Z`,
    },
    one_minute: stories.slice(0, 3).map((s) => ({ story: s.id, text: s.one_line })),
    stories,
    remember: { story: first.id, text: first.one_line },
    markets: [
      {
        place: 'India',
        as_of: 'Close on Tuesday, 5 January',
        indices: [
          { name: 'Example 50', level: '24,610.35', change: 'up 122.10 points, or 0.50%' },
          { name: 'Example IT', level: '38,204.10', change: 'down 95.25 points, or 0.25%' },
        ],
        why: 'Example Bank rose 3% after it reported higher profit for the December quarter.',
        sources: [{ publisher: 'Example Times', url: 'https://example-times.example/market-close' }],
      },
      {
        place: 'US',
        as_of: 'Close on Monday, 4 January',
        indices: [{ name: 'Example 500', level: '6,921.46', change: 'up 0.4%' }],
        why: '',
        sources: [{ publisher: 'Example Wire', url: 'https://example-wire.example/us-close' }],
      },
    ],
    calls: [
      {
        stock: 'Example Motors',
        place: 'India',
        side: 'buy',
        by: 'Example Securities',
        said: 'Example Securities rates Example Motors a buy, with a target of ₹2,050 against a price of ₹1,640.',
        why: 'It expects the new electric model to lift sales next year.',
        said_on: '2027-01-05',
        publisher: 'Example Times',
        url: 'https://example-times.example/example-motors',
      },
      {
        stock: 'Example Chips',
        place: 'US',
        side: 'hold',
        by: 'Asha Rao of Example Bank',
        said: 'Asha Rao of Example Bank keeps a hold rating on Example Chips, with a target of $140.',
        why: 'She says the share price already reflects the orders the company has won.',
        said_on: '2027-01-04',
        publisher: 'Example Wire',
        url: 'https://example-wire.example/example-chips',
      },
    ],
    notes: ["2 sources didn't answer: Example Review and Example Gazette.", "We left out 1 story we couldn't confirm."],
    corrections: [
      {
        sentence: 'Example Bank opens 12 new branches, not 21.',
        at: '2027-01-06T01:30:00Z',
        story: '2027-01-04-06',
        edition: '2027-01-04',
        headline: 'Example Bank to open 12 branches this year',
        source: { publisher: 'Example Times', url: 'https://example-times.example/example-bank' },
      },
    ],
    missed: {
      text: 'Example Chips delays its next processor to June.',
      items: [
        {
          what: 'Example Chips delays its next processor to June',
          reason: 'None of our sources had it.',
          fix: 'Add a source that covers it. example-review.example did.',
          url: 'https://example-review.example/example-chips',
        },
      ],
    },
    audio: {
      seconds: SECONDS,
      ready_at: `${id.slice(0, 10)}T01:48:00Z`,
      voices: 'American, Azure HD',
      chapters: parts,
      lines: lines(stories, parts),
      bars,
    },
    audio_note: "Story 4 is in the text only, because its recording didn't pass.",
    ...change,
  };
}

const marks = { votes: {}, saved: [], position: 0, also: [] };

/** Votes that like some of today's stories, by number. */
export const liked = (...numbers: number[]): Today['votes'] =>
  Object.fromEntries(numbers.map((n) => [`${TODAY}-0${n}`, { vote: 'like', reason: '' }]));

export const today = (change: Partial<Today> = {}): Today => ({
  state: 'ready',
  edition: edition(),
  status: {
    text: 'Nothing major is down. Example Cloud has a smaller problem.',
    checked: '2027-01-06T02:31:00Z',
    level: 'minor',
  },
  expected: null,
  expects: '',
  building: null,
  notice: '',
  catch_up: null,
  ...marks,
  ...change,
});

export const catchUp = {
  from: '2026-12-30',
  to: '2027-01-05',
  stories: written.slice(1, 6).map((story, i) => ({
    id: `2027-01-05-0${i + 1}`,
    edition: '2027-01-05',
    headline: story.headline,
    one_line: story.one_line,
  })),
};

export const past = (id = '2027-01-05'): PastEdition => ({
  state: 'ready',
  edition: edition({ id, corrections: [], missed: null }),
  ...marks,
});

export function weekly(): PastEdition {
  const id = '2027-01-02-weekly';
  const stories = written.slice(0, 5).map((story, i) => ({
    ...complete(story, id, i + 1),
    what_changed: 'Two more outlets have confirmed it since the story first ran on Tuesday.',
    what_to_watch: 'The company says it will answer questions at its open meeting on 14 January.',
  }));
  const full = edition({ id, kind: 'weekly', stories, markets: [], calls: [], corrections: [], missed: null });
  return { state: 'ready', edition: full, ...marks };
}

/** A weekly review, as the other edition of a day. */
export const review = {
  id: '2027-01-06-weekly',
  date: TODAY,
  kind: 'weekly' as const,
  headlines: [],
  stories: 5,
  seconds: 312,
};

export const editions = Array.from({ length: 23 }, (_, i) => {
  const day = new Date(Date.UTC(2027, 0, 6 - i)).toISOString().slice(0, 10);
  const kind = i % 6 === 4 ? ('weekly' as const) : ('daily' as const);
  const from = i % 5;
  return {
    id: kind === 'weekly' ? `${day}-weekly` : day,
    date: day,
    kind,
    ready_at: `${day}T01:42:00Z`,
    headlines: written.slice(from, from + 3).map((s) => s.headline),
    stories: kind === 'weekly' ? 5 : 8,
    seconds: i === 3 ? 0 : 290 + i * 7,
  };
});

// --- Everything else -----------------------------------------------------------------------------

export const LISTS = ['2027-01-02', '2026-12-26'];

/** The podcast of a read: two parts, as long as the made-up sound. */
export const readPodcast = (): NonNullable<Read['podcast']> => {
  const half = SECONDS / 2;
  const parts = [
    { story: 'part-1', title: 'What a launch teaches', start: 0, end: half },
    { story: 'part-2', title: 'What to take from it', start: half + 0.5, end: SECONDS },
  ];
  return {
    state: 'ready',
    seconds: SECONDS,
    ready_at: '2027-01-05T10:00:00Z',
    voices: 'American, Azure HD',
    chapters: parts,
    lines: [
      { story: 'part-1', speaker: 'host', text: 'What did the launch teach her?', start: 0, end: 40 },
      { story: 'part-1', speaker: 'guest', text: 'That the queue mattered more than the model.', start: 40, end: half },
      { story: 'part-2', speaker: 'host', text: 'So what should a founder do first?', start: half + 0.5, end: SECONDS },
    ],
    bars,
  };
};

const read = (
  id: string,
  group: string,
  title: string,
  by: string,
  publisher: string,
  change: Partial<Read> = {},
): Read => ({
  id,
  group,
  title,
  by,
  publisher,
  url: `https://${publisher.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.example/${id}`,
  published: '2026-12-29',
  minutes: 6,
  summary:
    'Rao argues that a launch fails in its queues long before it fails in its model. She walks through one bad week, when 400 customers arrived at once and every retry made the wait longer. Her answer is to slow the work down on purpose.',
  points: [
    'Each layer that retried on its own multiplied the load by three.',
    'A second deployment in another region cost less than one lost customer.',
    'The team now practises a full queue once a month.',
  ],
  why: 'Use her checklist before you open a feature to everyone at once.',
  liked: false,
  podcast: null,
  ...change,
});

export const reads = (change: Partial<Reads> = {}): Reads => {
  const listed = [
    read(
      '2027-01-02-00000001',
      'leaders',
      'What our worst launch taught us',
      'Meera Rao, CTO of Example Cloud',
      'Example Cloud',
    ),
    read('2027-01-02-00000002', 'leaders', 'The case for smaller models', 'Tom Ek, CEO of ExampleLab', 'ExampleLab', {
      podcast: readPodcast(),
      liked: true,
    }),
    read('2027-01-02-00000003', 'banks', 'Credit after the rate rises', '', 'Example Bank', { published: '2026-12' }),
    read(
      '2027-01-02-00000004',
      'builders',
      'How we cut a nine-hour job to one',
      'Lena Fox and others',
      'Example Films',
      {
        podcast: {
          state: 'failed',
          problem: "The script or the voices didn't come out right this time. Try again in a few minutes.",
        },
      },
    ),
    read('2027-01-02-00000005', 'outlook', 'Where memory prices may go in 2027', 'Ana Silva', 'Example Research'),
  ];
  return {
    week: LISTS[0] ?? '',
    weeks: LISTS,
    day: 'Saturday',
    groups: [
      { id: 'leaders', name: 'People running tech and AI', short: 'People', note: '' },
      { id: 'builders', name: 'Engineering and startups', short: 'Engineering', note: '' },
      { id: 'outlook', name: 'Outlooks and predictions', short: 'Outlooks', note: 'Forecasts are often wrong.' },
      { id: 'banks', name: 'Banks and markets', short: 'Banks', note: '' },
    ],
    reads: listed,
    page: 1,
    pages: 1,
    total: listed.length,
    finding: '',
    ...change,
  };
};

export const status = (): Status => ({
  text: "Yes. Example Git: Builds are not starting, since 7:20 am. We couldn't check Example Models.",
  services: [
    {
      service: 'Example Git',
      level: 'major',
      incidents: [
        {
          id: 'git-1',
          title: 'Builds are not starting',
          level: 'major',
          started: '2027-01-06T01:50:00Z',
          words: 'We have found the cause and are restarting the build machines. Code and pull requests are working.',
          where: 'Europe and India',
          url: 'https://status.example-git.example/incidents/1',
        },
      ],
      parts_down: ['Builds', 'Deployments'],
      checked: '2027-01-06T02:31:00Z',
      stale: false,
      page: 'https://status.example-git.example/',
      note: '',
      people_report: '',
    },
    {
      service: 'Example Cloud',
      level: 'minor',
      incidents: [
        {
          id: 'cloud-1',
          title: 'Slow sign-in for some accounts',
          level: 'minor',
          started: '2027-01-05T18:05:00Z',
          words: 'A fix is going out. Most sign-ins now take under two seconds.',
          where: '',
          url: 'https://status.example-cloud.example/incidents/9',
        },
      ],
      parts_down: [],
      checked: '2027-01-06T02:31:00Z',
      stale: false,
      page: 'https://status.example-cloud.example/',
      note: "Example Cloud's public page covers widespread incidents only.",
      people_report: '',
    },
    {
      service: 'Example Models',
      level: 'none',
      incidents: [],
      parts_down: [],
      checked: '2027-01-05T21:10:00Z',
      stale: true,
      page: 'https://status.example-models.example/',
      note: '',
      people_report: '',
    },
    {
      service: 'Example Mail',
      level: 'none',
      incidents: [],
      parts_down: [],
      checked: '2027-01-06T02:31:00Z',
      stale: false,
      page: 'https://status.example-mail.example/',
      note: '',
      people_report: '2027-01-06T02:20:00Z',
    },
    ...['ExampleLab', 'Example Packages', 'Example Storage'].map((service) => ({
      service,
      level: 'none' as const,
      incidents: [],
      parts_down: [],
      checked: '2027-01-06T02:31:00Z',
      stale: false,
      page: `https://status.${service.toLowerCase().replace(' ', '-')}.example/`,
      note: '',
      people_report: '',
    })),
  ],
  past: [
    {
      service: 'Example Git',
      title: 'Delayed builds',
      level: 'major',
      started: '2027-01-05T08:40:00Z',
      ended: '2027-01-05T11:50:00Z',
      url: 'https://status.example-git.example/incidents/0',
    },
    {
      service: 'ExampleLab',
      title: 'Errors from the chat API',
      level: 'minor',
      started: '2027-01-02T10:00:00Z',
      ended: '2027-01-02T10:45:00Z',
      url: 'https://status.examplelab.example/incidents/4',
    },
  ],
});

const topics: Profile['topics'] = [
  { id: 'ai-labs', name: 'AI models and labs', stories: [2, 3], follow: ['ExampleLab', 'Example Models'] },
  {
    id: 'cloud',
    name: 'Cloud services',
    stories: [1, 2],
    follow: ['Example Cloud', 'Example Storage'],
    note: 'Prices, outages and retirements matter more than new features.',
  },
  { id: 'agents', name: 'Developer tools', stories: [1, 2], follow: ['Example Git', 'coding agents'] },
  { id: 'security', name: 'Security', stories: [0, 1], follow: ['cloud accounts'] },
  { id: 'india-startups', name: 'Startups in India', stories: [1, 1], follow: ['funding'] },
  { id: 'discussion', name: 'What people are talking about', stories: [1, 1] },
  { id: 'different', name: 'Something different', stories: [1, 1] },
];

export const profile = (): Profile => ({
  version: 1,
  reader: {
    first_name: 'Asha',
    language: 'en-IN',
    timezone: 'Asia/Kolkata',
    role: 'Product manager at a small software company. I decide what we build next.',
    useful_when: 'It changes what I should build, buy or plan for this month.',
  },
  schedule: {
    edition_days: ['mon', 'tue', 'wed', 'thu', 'fri'],
    ready_by: '07:30',
    weekly_review: { day: 'sat', ready_by: '07:30' },
    weekly_check: { day: 'sun', at: '18:00' },
  },
  edition: {
    max_stories: 10,
    max_per_topic: 3,
    audio_minutes: { target_low: 6, target_high: 8, most: 10, weekly_most: 12 },
  },
  topics: structuredClone(topics),
  services: [
    { name: 'Example Git', alert: true, parts: ['Builds'] },
    { name: 'Example Cloud', alert: true },
    { name: 'ExampleLab', alert: true },
    { name: 'Example Models', alert: false },
    { name: 'Example Mail', alert: false },
  ],
  alerts: { quiet_hours: ['22:30', '07:00'], most_per_day: 3, brief_ready: false },
  learning: { learn_from_skips: true, half_life_days: 30, votes_needed: 3 },
  talk: { minutes_per_session: 10, minutes_per_day: 20, silence_seconds: 60 },
  limits: { usd_per_day: 3, usd_per_month: 75 },
  voices: { pair: '' },
  sources: { added: [], removed: [] },
});

export const settings = (): Settings => ({
  podcast_url: 'https://brief.example/podcast/made-up-secret-for-tests/feed.xml',
  alert_key: 'B'.padEnd(87, 'A'),
  voices: [
    { id: 'hd-us', label: 'American, Azure HD' },
    { id: 'mai-us', label: 'American, MAI-Voice' },
    { id: 'mai-in', label: 'Indian, MAI-Voice' },
  ],
  default_voices: 'hd-us',
  readers: ['ravi@example.com'],
  devices: [{ id: 'd1', label: 'Chrome on Android', at: '2027-01-02T05:00:00Z' }],
  services: [
    'Example Git',
    'Example Cloud',
    'ExampleLab',
    'Example Models',
    'Example Mail',
    'Example Packages',
    'Example Storage',
  ],
});

const feed = (id: string, name: string, topic: string, change: Partial<Taste['sources'][number]> = {}) => ({
  id,
  name,
  topics: [topic],
  layer: 'reporting',
  url: `https://${id}.example/feed.xml`,
  own: false,
  ok: true,
  newest: '2027-01-06T01:10:00Z',
  failed_days: 0,
  problem: '',
  ...change,
});

/** The lists that are kept, each as Past weeks shows it. */
export const weeks = (): PageOf<ReadsWeek> => ({
  items: [
    {
      week: '2027-01-02',
      titles: [
        'What our worst launch taught us',
        'How we cut a nine-hour job to one',
        'Where memory prices may go in 2027',
        'Credit after the rate rises',
      ],
      reads: 5,
      podcasts: 1,
      liked: 1,
    },
    {
      week: '2026-12-26',
      titles: ['A letter to our founders', 'Moving a busy service to Rust'],
      reads: 12,
      podcasts: 3,
      liked: 0,
    },
  ],
  page: 1,
  pages: 1,
  total: 2,
});

export const taste = (): Taste => ({
  learned: [
    {
      key: 'topic|cloud',
      text: 'You like Cloud services (5 likes).',
      active: true,
      paused: false,
      strength: 0.31,
      needs: 0,
    },
    {
      key: 'kind|funding',
      text: 'You want less of funding stories (4 dislikes).',
      active: true,
      paused: false,
      strength: 0.24,
      needs: 0,
    },
    {
      key: 'company|Example Bank',
      text: 'You like news about Example Bank (3 likes).',
      active: false,
      paused: true,
      strength: 0.2,
      needs: 0,
    },
    {
      key: 'company|ExampleLab',
      text: 'You like news about ExampleLab (2 likes).',
      active: false,
      paused: false,
      strength: 0.12,
      needs: 1,
    },
    {
      key: 'source|Example Gazette',
      text: "You don't trust Example Gazette (1 dislike).",
      active: false,
      paused: false,
      strength: 0.08,
      needs: 2,
    },
  ],
  suggestions: [
    {
      id: 's1',
      change: 'more',
      target: 'cloud',
      words: 'Bring one more cloud story on busy days?',
      why: 'You liked five of the last six, and two good ones were left out last week.',
    },
  ],
  topics: structuredClone(topics),
  sources: [
    feed('examplelab', 'ExampleLab', 'ai-labs', { layer: 'official' }),
    feed('example-wire', 'Example Wire', 'ai-labs'),
    feed('example-review', 'Example Review', 'ai-labs', {
      ok: false,
      newest: '2027-01-02T04:00:00Z',
      failed_days: 4,
      problem: 'the site answered 429',
    }),
    feed('example-cloud', 'Example Cloud', 'cloud', { layer: 'official', newest: '2027-01-05T09:00:00Z' }),
    feed('asha-pick', 'Cloud Notes by Meera', 'cloud', { own: true, newest: '2027-01-03T06:00:00Z' }),
    feed('example-git', 'Example Git', 'agents', { layer: 'official' }),
    feed('example-times', 'Example Times', 'india-startups'),
    feed('example-forum', 'Example Forum', 'discussion', { layer: 'discussion' }),
  ],
  removed: [{ id: 'example-gazette', name: 'Example Gazette' }],
  votes_needed: 3,
});

export const about = (): About => ({
  commit: 'a1b2c3d',
  built_at: '2027-01-04T10:15:00+00:00',
  last_run: {
    id: TODAY,
    status: 'done',
    started: '2027-01-06T00:30:00Z',
    finished: '2027-01-06T01:48:20Z',
    problem: '',
    steps: {
      collect: 37.2,
      events: 56.1,
      choose: 14.2,
      stories: 105.4,
      corrections: 3.1,
      markets: 3.5,
      text: 0.1,
      script: 59.5,
      audio: 1,
    },
    dropped: [{ title: 'Example Motors plans a smaller battery', why: 'already carried' }],
  },
  sources: 106,
  failing: [
    {
      name: 'Example Review',
      id: 'example-review',
      problem: 'the site answered 429',
      days: 4,
      last_ok: '2027-01-02T04:00:00Z',
      instead: 'Example Wire',
    },
    {
      name: 'Example Gazette',
      id: 'example-gazette',
      problem: "the site didn't answer",
      days: 1,
      last_ok: '2027-01-05T01:00:00Z',
      instead: '',
    },
  ],
  cost: {
    ai_month: 3.48,
    fixed_so_far: 7.81,
    fixed_month: 39.04,
    defender_so_far: 6.08,
    defender_month: 30.38,
    today: 0.61,
    day_limit: 3,
    month_limit: 75,
    left_to_talk: 7.2,
    prices_checked: '2026-12-23',
  },
  check: {
    date: '2027-01-03',
    big: 40,
    carried: 38,
    text: '40 big stories this week. We carried 38.',
    missed: [
      {
        what: 'Example Chips delays its next processor to June',
        reason: 'None of our sources had it.',
        fix: 'Add a source that covers it. example-review.example did.',
        url: 'https://example-review.example/example-chips',
      },
      {
        what: 'Example Bank opens its lending API to outside developers',
        reason: 'We saw it, but other stories scored higher.',
        fix: 'Follow the company or topic in Interests, if you want more like it.',
        url: 'https://example-times.example/example-bank-api',
      },
    ],
  },
  retiring: [{ model: 'example-writer-2', on: '2027-02-20' }],
});

export const samples = (): VoiceSamples => ({
  script: "Good morning, Asha. This is your daily brief.\nEight stories, and then you're done.\nIs anything down?",
  items: [
    {
      id: 'hd-us',
      label: 'American, Azure HD',
      url: '/api/voices/samples/hd-us.mp3',
      seconds: 61.2,
      words_per_minute: 187,
      chosen: true,
    },
    {
      id: 'mai-us',
      label: 'American, MAI-Voice',
      url: '/api/voices/samples/mai-us.mp3',
      seconds: 66.8,
      words_per_minute: 171,
      chosen: false,
    },
    {
      id: 'mai-in',
      label: 'Indian, MAI-Voice',
      url: '/api/voices/samples/mai-in.mp3',
      seconds: 64.1,
      words_per_minute: 178,
      chosen: false,
    },
  ],
  missing: 0,
  mine: null,
});

export const answer = {
  answer:
    'Example-1 costs US$2 per million input tokens and US$8 per million output tokens. ExampleLab published those prices on 5 January.\n\nThe older model costs a third more and stops on 30 June.',
  links: [
    { title: 'Introducing Example-1', url: 'https://examplelab.example/introducing-example-1', reported: '2027-01-05' },
    {
      title: 'ExampleLab cuts prices with its first million-token model',
      url: 'https://example-news.example/examplelab-cuts-prices',
      reported: '2027-01-05',
    },
  ],
  found: true,
};

export const draft = () => ({
  profile: profile(),
  tested: [
    {
      name: 'ExampleLab',
      url: 'https://examplelab.example/news',
      ok: true,
      newest: '2027-01-05T09:30:00Z',
      items: [{ title: 'Introducing Example-1', published: '2027-01-05T09:30:00Z' }],
      problem: '',
      topic: 'ai-labs',
    },
    {
      name: 'Cloud Notes by Meera',
      url: 'https://cloud-notes.example/feed.xml',
      ok: true,
      newest: '2027-01-03T06:00:00Z',
      items: [{ title: 'What outbound data really costs', published: '2027-01-03T06:00:00Z' }],
      problem: '',
      topic: 'cloud',
    },
    {
      name: 'Example Review',
      url: 'https://example-review.example/',
      ok: false,
      newest: '',
      items: [],
      problem: 'The page opened, but no articles were found on it. Try its news page or feed.',
      topic: 'ai-labs',
    },
  ],
  people: [
    { name: 'Meera Example', result: 'found' as const, url: 'https://cloud-notes.example/', by: '' },
    { name: 'Dev Example', result: 'covered' as const, url: '', by: 'Example Wire' },
    { name: 'Kiran Example', result: 'social_only' as const, url: '', by: '' },
  ],
});

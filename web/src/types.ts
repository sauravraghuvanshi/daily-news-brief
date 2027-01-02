/** The shapes the API sends. Dates are ISO text. An empty string means "not known". */

export type VoteValue = 'like' | 'dislike';
export type Reason = '' | 'not_for_me' | 'already_knew' | 'too_basic' | 'distrust_source';
export type Certainty = 'confirmed' | 'reported' | 'unconfirmed';
export type YesNo = 'yes' | 'no' | 'not checked';
export type Level = 'none' | 'minor' | 'major' | 'critical';
export type Day = 'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun';

export interface Me {
  name: string;
  owner: boolean;
  set_up: boolean;
  timezone: string;
  learn_from_skips: boolean;
  /** When the brief is ready, in words: "every day by 8:30 am". Missing in a copy saved by an older version. */
  comes?: string;
}

export interface Source {
  id: string;
  role: 'original' | 'independent';
  publisher: string;
  title: string;
  url: string;
  published_at: string;
}

export interface Release {
  maker: string;
  model: string;
  released_on: string;
  weights: string;
  licence: string;
  context_tokens: number | null;
  usd_per_million_in: number | null;
  usd_per_million_out: number | null;
  runs_on: Record<string, YesNo>;
  benchmarks: { name: string; result: string; tested_by: string }[];
}

export interface Outage {
  affected: string;
  where: string;
  since: string;
  latest_words: string;
  workaround: string;
}

export interface Correction {
  sentence: string;
  at: string;
  story: string;
  edition: string;
  headline: string;
  source?: { publisher: string; url: string };
}

export interface Story {
  id: string;
  position: number;
  headline: string;
  summary: string;
  one_line: string;
  why_it_matters: string;
  topic: string;
  kind: string;
  status: Certainty;
  happened_at: string;
  began_on: string;
  reason: string;
  sources: Source[];
  release: Release | null;
  outage: Outage | null;
  what_changed: string;
  what_to_watch: string;
  corrected?: Correction | null;
}

export interface Chapter {
  story: string;
  title: string;
  start: number;
  end: number;
}

export interface Line {
  story: string;
  speaker: 'host' | 'guest';
  text: string;
  start: number;
  end: number;
}

export interface EditionAudio {
  seconds: number;
  ready_at: string;
  voices: string;
  chapters: Chapter[];
  lines: Line[];
  bars: number[];
}

export interface MissedStory {
  what: string;
  reason: string;
  fix: string;
  url: string;
}

export interface MarketClose {
  place: string;
  as_of: string;
  indices: { name: string; level: string; change: string }[];
  why: string;
  sources: { publisher: string; url: string }[];
}

/** What a named analyst, broker or outlet said about a share. */
export interface Call {
  stock: string;
  place: string;
  side: 'buy' | 'sell' | 'hold' | 'watch';
  by: string;
  said: string;
  why: string;
  said_on: string;
  publisher: string;
  url: string;
}

export interface Edition {
  id: string;
  date: string;
  kind: 'daily' | 'weekly';
  ready_at: string;
  status: { text: string; checked_at: string };
  one_minute: { story: string; text: string }[];
  stories: Story[];
  remember: { story: string; text: string } | null;
  markets?: MarketClose[];
  calls?: Call[];
  /** Editions from before 25 December 2026 have one line instead. */
  market?: { text: string; as_of: string; publisher: string; url: string } | null;
  notes: string[];
  corrections: Correction[];
  missed: { text: string; items: MissedStory[] } | null;
  audio: EditionAudio | null;
  audio_note: string;
}

/** What the player needs. An edition is one, and so is the podcast of a weekly read. */
export interface Episode {
  id: string;
  stories: Story[];
  audio: EditionAudio | null;
  /** Only for a read: its title, its sound and the page it's on. */
  read?: { title: string; sound: string; page: string };
}

export type ReadPodcast =
  { state: 'making'; now: string } | { state: 'failed'; problem: string } | ({ state: 'ready' } & EditionAudio);

export interface Read {
  id: string;
  group: string;
  title: string;
  by: string;
  publisher: string;
  url: string;
  /** A day, or only a month such as 2026-12. */
  published: string;
  minutes: number;
  summary: string;
  points: string[];
  why: string;
  liked: boolean;
  podcast: ReadPodcast | null;
}

export interface Reads {
  week: string;
  /** Every day that has a list, newest first. */
  weeks: string[];
  /** The weekday that brings a new list. */
  day: string;
  groups: { id: string; name: string; short: string; note: string }[];
  reads: Read[];
  page: number;
  pages: number;
  total: number;
  /** What the search for a new list is doing now, or nothing. */
  finding: string;
}

/** A weekly list, as Past weeks shows it. */
export interface ReadsWeek {
  week: string;
  /** The first title of each group. */
  titles: string[];
  reads: number;
  podcasts: number;
  liked: number;
}

/** What the reader did with some stories. */
export interface Marks {
  votes: Record<string, { vote: VoteValue; reason: Reason }>;
  saved: string[];
}

/** What comes with an edition. */
export interface Around extends Marks {
  /** Where the reader stopped listening. */
  position: number;
  /** What else came out that day, such as the weekly review. Missing in a copy saved by an older version. */
  also?: EditionRow[];
}

export interface Progress {
  id?: string;
  status?: 'waiting' | 'running' | 'text' | 'done' | 'failed';
  now: string;
  started?: string;
  saved?: string;
  done: number;
}

export interface CatchUp {
  from: string;
  to: string;
  stories: { id: string; edition: string; headline: string; one_line: string }[];
}

export type TodayState = 'setup' | 'ready' | 'waiting' | 'building' | 'late' | 'failed' | 'none';

export interface Today extends Around {
  state: TodayState;
  edition: Edition | null;
  status: { text: string; checked: string; level: Level };
  /** When the one that isn't here yet is due, and which one it is. */
  expected: string | null;
  expects?: Edition['kind'] | '';
  building: Progress | null;
  notice: string;
  catch_up: CatchUp | null;
}

export interface PastEdition extends Around {
  state: 'ready';
  edition: Edition;
}

export interface EditionRow {
  id: string;
  date: string;
  kind: 'daily' | 'weekly';
  headlines: string[];
  stories: number;
  seconds: number;
}

/** A liked story, whole, because it outlives its edition. */
export interface LikedStory extends Story {
  edition: string;
  /** False once its edition has gone. */
  here: boolean;
}

export interface FoundStory {
  id: string;
  story: string;
  date: string;
  headline: string;
  one_line: string;
}

export interface Page<T> {
  items: T[];
  page: number;
  pages: number;
  total: number;
}

export interface Incident {
  id: string;
  title: string;
  level: Level;
  started: string;
  words: string;
  where: string;
  url: string;
}

export interface Service {
  service: string;
  level: Level;
  incidents: Incident[];
  parts_down: string[];
  checked: string;
  stale: boolean;
  page: string;
  note: string;
  people_report: string;
}

export interface Status {
  text: string;
  services: Service[];
  past: { service: string; title: string; level: Level; started: string; ended: string; url: string }[];
}

export interface AnswerLink {
  title: string;
  url: string;
  reported: string;
}

export interface Answer {
  answer: string;
  links: AnswerLink[];
  found: boolean;
}

export interface Saved {
  items: { story: string; edition: string; title: string; url: string; publisher: string; at: string }[];
  text: string;
}

export interface Learned {
  key: string;
  text: string;
  active: boolean;
  paused: boolean;
  strength: number;
  needs: number;
}

export interface Suggestion {
  id: string;
  change: string;
  target: string;
  words: string;
  why: string;
}

export interface Topic {
  id: string;
  name: string;
  stories: [number, number];
  follow?: string[];
  note?: string;
}

export interface SourceHealth {
  id: string;
  name: string;
  topics: string[];
  layer: string;
  url: string;
  own: boolean;
  ok: boolean;
  newest: string;
  failed_days: number;
  problem: string;
}

export interface Taste {
  learned: Learned[];
  suggestions: Suggestion[];
  topics: Topic[];
  sources: SourceHealth[];
  removed: { id: string; name: string }[];
  votes_needed: number;
}

export interface TestedSource {
  name: string;
  url: string;
  ok: boolean;
  newest: string;
  items: { title: string; published: string }[];
  problem: string;
  topic?: string;
}

export interface WatchedService {
  name: string;
  alert: boolean;
  parts?: string[];
}

export interface Profile {
  version: number;
  reader: { first_name: string; language: string; timezone: string; role: string; useful_when: string };
  schedule: {
    edition_days: Day[];
    ready_by: string;
    weekly_review: { day: Day; ready_by: string };
    weekly_check: { day: Day; at: string };
  };
  edition: Record<string, unknown>;
  topics: Topic[];
  services: WatchedService[];
  alerts: { quiet_hours: [string, string]; most_per_day: number; brief_ready: boolean };
  learning: { learn_from_skips: boolean; half_life_days: number; votes_needed: number };
  talk: { minutes_per_session: number; minutes_per_day: number; silence_seconds: number };
  limits: { usd_per_day: number; usd_per_month: number };
  voices: { pair: string };
  sources: { added: { id: string; name: string; url: string; topic: string; topics?: string[] }[]; removed: string[] };
}

export interface Settings {
  podcast_url: string;
  alert_key: string;
  voices: { id: string; label: string }[];
  default_voices: string;
  readers: string[];
  devices: { id: string; label: string; at: string }[];
  services: string[];
}

export interface Person {
  name: string;
  result: 'found' | 'covered' | 'social_only';
  url: string;
  by: string;
}

export interface Draft {
  profile: Profile;
  tested: TestedSource[];
  people: Person[];
}

export interface VoiceSamples {
  script: string;
  items: { id: string; label: string; url: string; seconds: number; words_per_minute: number; chosen: boolean }[];
  /** How many pairs have no sample yet. */
  missing: number;
  mine: string | null;
}

export interface About {
  commit: string;
  built_at: string;
  last_run: {
    id: string;
    status: string;
    started: string;
    finished: string;
    problem: string;
    steps: Record<string, number>;
    dropped: { title: string; why: string }[] | '';
  } | null;
  sources: number;
  failing: { name: string; id: string; problem: string; days: number; last_ok: string; instead: string }[];
  cost: {
    ai_month: number;
    fixed_so_far: number;
    fixed_month: number;
    /** Microsoft Defender for Cloud, where the subscription has it on. Zero otherwise. */
    defender_so_far: number;
    defender_month: number;
    today: number;
    day_limit: number;
    month_limit: number;
    /** What talk mode and questions may still use this month. */
    left_to_talk: number;
    prices_checked: string;
  };
  check: { date: string; big: number; carried: number; text: string; missed: MissedStory[] } | null;
  retiring: { model: string; on: string }[];
}

/** One story: what happened, why it matters, how sure it is, where it came from, and what to do with it. */

import { useEffect, useEffectEvent, useId, useRef, useState } from 'react';
import { chaptersOf } from '../player/chapters.ts';
import * as control from '../player/player.ts';
import { isCurrent, player } from '../player/player.ts';
import { dayMonth, duration } from '../lib/dates.ts';
import { useMe } from '../lib/me.ts';
import { say } from '../lib/say.ts';
import { useStore } from '../lib/store.ts';
import type { Certainty, Edition, Reason, Story as StoryData } from '../types.ts';
import { Bookmark, Down, Pause, Play, Sureness, ThumbDown, ThumbUp } from '../ui/icons.tsx';
import { Away, Reveal } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import { OutageFacts, ReleaseTable } from './facts.tsx';
import { cast, keep, markOf, marks, undo } from './marks.ts';

const SURE: Record<Certainty, { word: string; means: string }> = {
  confirmed: {
    word: 'Confirmed',
    means: 'Whoever is behind it says so and an independent outlet does too, or two independent outlets do.',
  },
  reported: {
    word: 'Reported',
    means: 'Only one side says so far: the company itself, or a single outlet.',
  },
  unconfirmed: {
    word: 'Unconfirmed',
    means: "The sources themselves say this isn't confirmed. Treat it as a rumour for now.",
  },
};

const REASONS: [Reason, string][] = [
  ['not_for_me', 'Not for me'],
  ['already_knew', 'Already knew it'],
  ['too_basic', 'Too basic'],
  ['distrust_source', "Don't trust the source"],
];

interface Props {
  edition: Edition;
  story: StoryData;
  topic: string;
}

export function Story({ edition, story, topic }: Props) {
  const { owner } = useMe();
  const current = useStore(player, (p) => p.edition?.id === edition.id && isCurrent(p, story.id));
  const title = useId();
  // Whoever made the news comes first.
  const sources = [...story.sources].sort((a, b) => Number(b.role === 'original') - Number(a.role === 'original'));

  return (
    <article id={story.id} className={`story ${current ? 'current' : ''}`} aria-labelledby={title}>
      <StoryRule edition={edition} story={story.id} current={current} />
      <p className="story-number" aria-hidden="true">
        {story.position}
      </p>
      <h3 id={title} tabIndex={-1}>
        <span className="unseen">Story {story.position}: </span>
        <Prose>{story.headline}</Prose>
      </h3>
      <p className="story-topic">{topic}</p>
      <div className="story-body">
        <p>
          <Prose>{story.summary}</Prose>
        </p>
        {story.corrected && (
          <p className="corrected">
            <b>Corrected on {dayMonth(story.corrected.at)}:</b> {story.corrected.sentence}
          </p>
        )}
        <p>
          <b>Why it matters</b> <Prose>{story.why_it_matters}</Prose>
        </p>
        {story.what_changed && (
          <p>
            <b>What changed</b> <Prose>{story.what_changed}</Prose>
          </p>
        )}
        {story.what_to_watch && (
          <p>
            <b>What to watch</b> <Prose>{story.what_to_watch}</Prose>
          </p>
        )}
        {story.release && <ReleaseTable release={story.release} />}
        {story.outage && <OutageFacts outage={story.outage} />}
      </div>
      <div className="story-facts">
        <Reveal
          label={
            <>
              <Sureness status={story.status} />
              {SURE[story.status].word}
              <span className="unseen">. What does that mean?</span>
            </>
          }
        >
          <p>{SURE[story.status].means}</p>
        </Reveal>
        {story.happened_at && <span>Happened on {dayMonth(story.happened_at)}</span>}
        {story.began_on && <span>Started as {story.began_on}</span>}
      </div>
      <ul className="sources" aria-label="Sources">
        {sources.map((source) => (
          <li key={source.url}>
            <Away href={source.url}>
              <b>{source.publisher}</b>{' '}
              <span className="source-role">{source.role === 'original' ? 'Original' : 'Independent'}</span>
              <span className="source-title">{source.title}</span>
            </Away>
          </li>
        ))}
      </ul>
      <div className="story-acts">
        <Listen edition={edition} story={story} />
        {owner && <Votes story={story} />}
      </div>
      <Reveal
        className="why"
        label={
          <>
            Why am I seeing this?
            <Down width="18" height="18" />
          </>
        }
      >
        <p>{story.reason}</p>
      </Reveal>
    </article>
  );
}

/** The line above a story. While the story plays, it fills like a progress bar. */
function StoryRule({ edition, story, current }: { edition: Edition; story: string; current: boolean }) {
  const chapter = edition.audio && chaptersOf(edition.audio).find((c) => c.story === story);
  const part = useStore(player, (p) =>
    current && chapter ? Math.min(1, Math.max(0, (p.time - chapter.start) / (chapter.end - chapter.start))) : 0,
  );
  return (
    <div className="story-rule" aria-hidden="true">
      <i style={{ transform: `scaleX(${part})` }} />
    </div>
  );
}

function Listen({ edition, story }: { edition: Edition; story: StoryData }) {
  const state = useStore(player, (p) => {
    if (p.edition?.id !== edition.id || !isCurrent(p, story.id)) return 'off';
    return p.playing || p.waiting ? 'on' : 'paused';
  });
  const chapter = edition.audio && chaptersOf(edition.audio).find((c) => c.story === story.id);
  if (!chapter) return edition.audio ? <span className="text-only">Text only</span> : null;
  const word = { on: 'Pause', paused: 'Carry on', off: 'Listen' }[state];
  const length = state === 'off' ? duration(chapter.end - chapter.start) : '';
  const press = () => {
    if (state === 'off') control.playStory(edition, story.id);
    else control.toggle();
  };
  return (
    <button
      type="button"
      className="act listen"
      aria-label={`${[word, length].filter(Boolean).join(' ')}, story ${story.position}`}
      onClick={press}
    >
      {state === 'on' ? <Pause width="22" height="22" /> : <Play width="22" height="22" />}
      {word} {length && <span className="act-note">{length}</span>}
    </button>
  );
}

function Votes({ story }: { story: StoryData }) {
  const mark = useStore(marks, (all) => markOf(all, story.id));
  const [asking, setAsking] = useState(false);

  function vote(value: 'like' | 'dislike') {
    const off = mark.vote === value;
    setAsking(!off && value === 'dislike');
    say(off ? 'Vote removed' : value === 'like' ? 'Liked' : 'Disliked. You can say why.');
    void (off ? undo(story.id) : cast(story.id, value));
  }

  function save() {
    say(mark.saved ? 'Removed from saved links' : 'Saved');
    void keep(story.id, !mark.saved);
  }

  const liked = mark.vote === 'like';
  const disliked = mark.vote === 'dislike';
  return (
    <>
      <Act Icon={ThumbUp} on={liked} word={liked ? 'Liked' : 'Like'} story={story} onClick={() => vote('like')} />
      <Act
        Icon={ThumbDown}
        on={disliked}
        word={disliked ? 'Disliked' : 'Dislike'}
        story={story}
        onClick={() => vote('dislike')}
      />
      <Act Icon={Bookmark} on={mark.saved} word={mark.saved ? 'Saved' : 'Save'} story={story} onClick={save} />
      {asking && disliked && (
        <WhyNot
          onPick={(reason) => {
            setAsking(false);
            say('Thanks. Noted.');
            void cast(story.id, 'dislike', reason);
          }}
          onLeave={() => setAsking(false)}
        />
      )}
      {mark.problem && (
        <p className="told bad" role="alert">
          {mark.problem}
        </p>
      )}
    </>
  );
}

interface ActProps {
  Icon: typeof ThumbUp;
  on: boolean;
  word: string;
  story: StoryData;
  onClick: () => void;
}

const Act = ({ Icon, on, word, story, onClick }: ActProps) => (
  <button
    type="button"
    className="act"
    aria-pressed={on}
    aria-label={`${word}, story ${story.position}`}
    onClick={onClick}
  >
    <Icon width="22" height="22" filled={on} />
    {word}
  </button>
);

const PATIENCE = 8000;

/** One optional question after a dislike. It leaves by itself, but not while it's being used. */
function WhyNot({ onPick, onLeave }: { onPick: (reason: Reason) => void; onLeave: () => void }) {
  const [held, setHeld] = useState(false);
  const left = useRef(PATIENCE);
  const leave = useEffectEvent(onLeave);

  useEffect(() => {
    if (held) return;
    const from = Date.now();
    const timer = setTimeout(leave, left.current);
    return () => {
      clearTimeout(timer);
      left.current = Math.max(1500, left.current - (Date.now() - from));
    };
  }, [held]);

  return (
    <fieldset
      className={`why-not ${held ? 'held' : ''}`}
      onPointerEnter={() => setHeld(true)}
      onPointerLeave={(event) => setHeld(event.currentTarget.contains(document.activeElement))}
      onFocus={() => setHeld(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setHeld(false);
      }}
    >
      <legend>Want to say why?</legend>
      {REASONS.map(([reason, words]) => (
        <button key={reason} type="button" className="chip" onClick={() => onPick(reason)}>
          {words}
        </button>
      ))}
      <span className="why-not-time" aria-hidden="true" />
    </fieldset>
  );
}

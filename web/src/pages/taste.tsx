/** What the app has learned, and everything the reader can change about it. */

import { call } from '../lib/api.ts';
import { dayWord, onDay } from '../lib/dates.ts';
import { change, load, useLoad } from '../lib/load.ts';
import { inPlainWords } from '../lib/plain.ts';
import { useMe } from '../lib/me.ts';
import { AddSource } from '../profile/add-source.tsx';
import { useProfileDraft } from '../profile/draft.ts';
import { SaveBar } from '../profile/save-bar.tsx';
import { Topics } from '../profile/topics.tsx';
import type { Learned, SourceHealth, Taste } from '../types.ts';
import { Down } from '../ui/icons.tsx';
import { Action, Away, Loaded, Page, Reveal } from '../ui/parts.tsx';
import '../styles/pages.css';
import '../styles/forms.css';

const refresh = () => load('/api/taste');

export default function TastePage() {
  const from = useLoad<Taste>('/api/taste');
  return (
    <Page title="Interests" lead="What your brief follows, where it reads, and what your votes have taught it.">
      <Loaded from={from} wait="Getting what we've learned">
        {(taste) => (
          <>
            <Lessons learned={taste.learned} />
            <Suggestions taste={taste} />
            <TopicList taste={taste} />
            <Sources taste={taste} />
          </>
        )}
      </Loaded>
    </Page>
  );
}

// --- What we've learned --------------------------------------------------------------------------

function Lessons({ learned }: Pick<Taste, 'learned'>) {
  const known = learned.filter((l) => l.active || l.paused);
  const learning = learned.filter((l) => !l.active && !l.paused);
  return (
    <>
      <section aria-labelledby="learned">
        <h2 id="learned">What we've learned</h2>
        {known.length ? (
          <ul className="rows">
            {known.map((lesson) => (
              <Lesson key={lesson.key} lesson={lesson} />
            ))}
          </ul>
        ) : (
          <p>Nothing yet. Like or dislike a few stories, and what they have in common will show up here.</p>
        )}
      </section>
      {learning.length > 0 && (
        <section aria-labelledby="learning">
          <h2 id="learning">Still learning</h2>
          <p className="small">These don't change anything until there are enough votes.</p>
          <ul className="rows">
            {learning.map((lesson) => (
              <Lesson key={lesson.key} lesson={lesson} />
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function Lesson({ lesson }: { lesson: Learned }) {
  const { owner } = useMe();
  const act = (action: 'pause' | 'resume' | 'delete') => async () => {
    await call('PATCH', '/api/taste', { body: { key: lesson.key, action } });
    await refresh();
  };
  const waiting = !lesson.active && !lesson.paused;
  const turn = lesson.paused ? 'Resume' : 'Pause';
  return (
    <li className="row">
      <div>
        <p>{lesson.text}</p>
        {lesson.paused && <p className="small">Paused. It changes nothing for now.</p>}
        {waiting && lesson.needs > 0 && (
          <p className="small">
            Needs {lesson.needs} more {lesson.needs === 1 ? 'vote' : 'votes'}.
          </p>
        )}
      </div>
      {owner && (
        <div className="row-acts">
          {!waiting && (
            <Action
              className="plain"
              act={act(lesson.paused ? 'resume' : 'pause')}
              aria-label={`${turn}: ${lesson.text}`}
            >
              {turn}
            </Action>
          )}
          <Action className="plain" act={act('delete')} aria-label={`Delete: ${lesson.text}`}>
            Delete
          </Action>
        </div>
      )}
    </li>
  );
}

// --- Suggestions and topics ----------------------------------------------------------------------

function Suggestions({ taste }: { taste: Taste }) {
  const { owner } = useMe();
  if (!owner || !taste.suggestions.length) return null;
  const answer = (id: string, accept: boolean) => async () => {
    await call('POST', `/api/suggestions/${id}`, { body: { accept } });
    change<Taste>('/api/taste', (old) => ({ ...old, suggestions: old.suggestions.filter((s) => s.id !== id) }));
    if (accept) await Promise.all([refresh(), load('/api/profile')]);
  };
  return (
    <section aria-labelledby="suggestions">
      <h2 id="suggestions">{taste.suggestions.length === 1 ? 'A suggestion' : 'Suggestions'}</h2>
      <ul className="rows">
        {taste.suggestions.map((one) => (
          <li key={one.id}>
            <b>{one.words}</b>
            <p className="small">{one.why}</p>
            <div className="buttons">
              <Action act={answer(one.id, true)} done="Changed">
                Yes
              </Action>
              <Action className="button quiet" act={answer(one.id, false)}>
                No thanks
              </Action>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function TopicList({ taste }: { taste: Taste }) {
  const { owner } = useMe();
  const profile = useProfileDraft();
  return (
    <section aria-labelledby="topics">
      <h2 id="topics">Topics</h2>
      {owner && profile.draft ? (
        <Topics topics={profile.draft.topics} onChange={(topics) => profile.edit({ topics })} />
      ) : (
        <Topics topics={taste.topics} />
      )}
      {owner && <SaveBar profile={profile} />}
    </section>
  );
}

// --- Sources -------------------------------------------------------------------------------------

function Sources({ taste }: { taste: Taste }) {
  const { owner } = useMe();
  const topics = taste.topics.filter((t) => taste.sources.some((s) => s.topics.includes(t.id)));
  const known = new Set(topics.map((t) => t.id));
  const others = taste.sources.filter((s) => !s.topics.some((t) => known.has(t)));
  return (
    <section aria-labelledby="sources">
      <h2 id="sources">Sources</h2>
      <ul className="rows source-groups">
        {topics.map((topic) => (
          <li key={topic.id}>
            <SourceGroup name={topic.name} sources={taste.sources.filter((s) => s.topics.includes(topic.id))} />
          </li>
        ))}
        {others.length > 0 && (
          <li>
            <SourceGroup name="Everything else" sources={others} />
          </li>
        )}
      </ul>
      {taste.removed.length > 0 && (
        <>
          <h3>Removed</h3>
          <ul className="rows">
            {taste.removed.map((source) => (
              <li key={source.id} className="row">
                <span>{source.name}</span>
                {owner && (
                  <Action
                    className="plain"
                    aria-label={`Bring back ${source.name}`}
                    act={async () => {
                      await call('POST', `/api/sources/${source.id}/restore`, { body: {} });
                      await refresh();
                    }}
                  >
                    Bring back
                  </Action>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {owner && (
        <AddSource
          topics={taste.topics}
          onAdd={async (source, topics) => {
            await call('POST', '/api/sources', { body: { url: source.url, topics } });
            await refresh();
          }}
        />
      )}
    </section>
  );
}

function SourceGroup({ name, sources }: { name: string; sources: SourceHealth[] }) {
  const bad = sources.filter((s) => !s.ok).length;
  const count = `${sources.length} ${sources.length === 1 ? 'source' : 'sources'}`;
  // The ones that need a look come first.
  const sorted = [...sources].sort((a, b) => Number(a.ok) - Number(b.ok) || a.name.localeCompare(b.name));
  return (
    <Reveal
      label={
        <>
          <span>
            <b>{name}</b>
            <span className="small">
              {count}
              {bad > 0 && `, ${bad} not answering`}
            </span>
          </span>
          <Down width="20" height="20" />
        </>
      }
    >
      <ul>
        {sorted.map((source) => (
          <SourceRow key={source.id} source={source} />
        ))}
      </ul>
    </Reveal>
  );
}

function SourceRow({ source }: { source: SourceHealth }) {
  const { owner, timezone } = useMe();
  return (
    <li className="row">
      <div>
        <Away href={source.url}>{source.name}</Away>
        {source.ok ? (
          <p className="small">
            {source.newest ? `Newest story: ${dayWord(source.newest, timezone)}` : 'Working, with nothing dated yet'}
          </p>
        ) : (
          <p className="small">
            <b>Not answering</b>
            {source.failed_days > 1 && ` for ${source.failed_days} days`}: {inPlainWords(source.problem)}.
            {source.newest && ` Its last story was ${onDay(source.newest, timezone)}.`}
          </p>
        )}
        {source.topics.length > 1 && <p className="small">Listed under {source.topics.length} topics</p>}
      </div>
      {owner && (
        <Action
          className="plain"
          aria-label={`Remove ${source.name}`}
          act={async () => {
            await call('DELETE', `/api/sources/${source.id}`);
            await refresh();
          }}
        >
          Remove
        </Action>
      )}
    </li>
  );
}

/** The past days that are kept, ten to a page, and a search through every story. */

import { useState, type FormEvent } from 'react';
import { duration, longDay } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { go, Link } from '../lib/router.tsx';
import type { EditionRow, FoundStory, Page as PageOf } from '../types.ts';
import { Loaded, Pages } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import '../styles/pages.css';

export default function Days({ words, page }: { words: string; page: number }) {
  return (
    <>
      <SearchBox key={words} words={words} />
      {words ? <Found words={words} page={page} /> : <Past page={page} />}
    </>
  );
}

function SearchBox({ words }: { words: string }) {
  const [text, setText] = useState(words);
  function search(event: FormEvent) {
    event.preventDefault();
    go(text.trim() ? `/?q=${encodeURIComponent(text.trim())}` : '/?past=1');
  }
  return (
    <form className="ask-row search" role="search" onSubmit={search}>
      <input
        type="search"
        aria-label="Search every story"
        placeholder="Search every story"
        value={text}
        maxLength={200}
        onChange={(event) => setText(event.target.value)}
      />
      <button type="submit" className="button">
        Search
      </button>
    </form>
  );
}

/** Every day but the newest, which Today shows. */
function Past({ page }: { page: number }) {
  const from = useLoad<PageOf<EditionRow>>(`/api/editions?past=true&page=${page}`);
  return (
    <Loaded from={from} wait="Getting the past days">
      {(found) =>
        found.items.length ? (
          <>
            <ul className="editions">
              {found.items.map((edition) => (
                <li key={edition.id}>
                  <Link to={`/archive/${edition.id}`}>
                    <h2>
                      {longDay(edition.date)}
                      {edition.kind === 'weekly' && <span className="kicker">Weekly review</span>}
                    </h2>
                    <ul>
                      {edition.headlines.map((headline) => (
                        <li key={headline}>
                          <Prose>{headline}</Prose>
                        </li>
                      ))}
                    </ul>
                    <p className="small">
                      {edition.stories} stories, {edition.seconds ? duration(edition.seconds) : 'text only'}
                    </p>
                  </Link>
                </li>
              ))}
            </ul>
            <Pages page={found.page} pages={found.pages} address={(n) => `/?past=1&page=${n}`} />
          </>
        ) : (
          <p className="empty">Nothing here yet. Each day's brief stays here for a year.</p>
        )
      }
    </Loaded>
  );
}

function Found({ words, page }: { words: string; page: number }) {
  const from = useLoad<PageOf<FoundStory>>(`/api/editions?q=${encodeURIComponent(words)}&page=${page}`);
  return (
    <Loaded from={from} wait="Searching">
      {(found) => (
        <>
          <p className="lead" role="status">
            {found.total === 0
              ? `No story mentions “${words}”.`
              : `${found.total === 1 ? 'One story' : `${found.total} stories`} for “${words}”.`}{' '}
            <Link to="/?past=1">Show all past days</Link>
          </p>
          <Stories stories={found.items} />
          <Pages
            page={found.page}
            pages={found.pages}
            address={(n) => `/?q=${encodeURIComponent(words)}&page=${n}`}
          />
        </>
      )}
    </Loaded>
  );
}

const Stories = ({ stories }: { stories: FoundStory[] }) => (
  <ul className="editions">
    {stories.map((story) => (
      <li key={story.story}>
        <Link to={`/archive/${story.id}#${story.story}`}>
          <h2>
            <Prose>{story.headline}</Prose>
          </h2>
          <p>
            <Prose>{story.one_line}</Prose>
          </p>
          <p className="small">{longDay(story.date)}</p>
        </Link>
      </li>
    ))}
  </ul>
);

/** Past editions, ten to a page, the stories the reader liked, and a search through every story. */

import { useState, type FormEvent } from 'react';
import { duration, longDay } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { go, Link, place } from '../lib/router.tsx';
import { useStore } from '../lib/store.ts';
import type { EditionRow, FoundStory, Page as PageOf } from '../types.ts';
import { Loaded, Page } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import '../styles/pages.css';

export default function ArchivePage() {
  const search = useStore(place, (p) => p.search);
  const query = new URLSearchParams(search);
  const words = query.get('q')?.trim() ?? '';
  const page = Number(query.get('page')) || 1;
  const liked = query.has('liked');
  return (
    <Page title="Archive" lead="Every edition, its podcast and the stories you like stay here for a year.">
      <SearchBox key={words} words={words} />
      {!words && (
        <nav className="views" aria-label="What to show">
          <Link to="/archive" aria-current={liked ? undefined : 'page'}>
            Editions
          </Link>
          <Link to="/archive?liked=1" aria-current={liked ? 'page' : undefined}>
            Stories you liked
          </Link>
        </nav>
      )}
      {words ? <Found words={words} page={page} /> : liked ? <Liked page={page} /> : <Editions page={page} />}
    </Page>
  );
}

function SearchBox({ words }: { words: string }) {
  const [text, setText] = useState(words);
  function search(event: FormEvent) {
    event.preventDefault();
    go(text.trim() ? `/archive?q=${encodeURIComponent(text.trim())}` : '/archive');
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

function Editions({ page }: { page: number }) {
  const from = useLoad<PageOf<EditionRow>>(`/api/editions?page=${page}`);
  return (
    <Loaded from={from} wait="Getting past editions">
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
            <Pages page={found.page} pages={found.pages} address={(n) => `/archive?page=${n}`} />
          </>
        ) : (
          <p className="empty">There are no editions yet. Each one will be kept here.</p>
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
            <Link to="/archive">Show all editions</Link>
          </p>
          <Stories stories={found.items} />
          <Pages
            page={found.page}
            pages={found.pages}
            address={(n) => `/archive?q=${encodeURIComponent(words)}&page=${n}`}
          />
        </>
      )}
    </Loaded>
  );
}

function Liked({ page }: { page: number }) {
  const from = useLoad<PageOf<FoundStory>>(`/api/editions?liked=true&page=${page}`);
  return (
    <Loaded from={from} wait="Getting the stories you liked">
      {(found) =>
        found.items.length ? (
          <>
            <Stories stories={found.items} />
            <Pages page={found.page} pages={found.pages} address={(n) => `/archive?liked=1&page=${n}`} />
          </>
        ) : (
          <p className="empty">Nothing yet. Tap Like under a story, and you'll find it here.</p>
        )
      }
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

function Pages({ page, pages, address }: { page: number; pages: number; address: (page: number) => string }) {
  if (pages < 2) return null;
  return (
    <nav className="pages" aria-label="Pages">
      {page > 1 ? (
        <Link className="button quiet" to={address(page - 1)}>
          Previous page
        </Link>
      ) : (
        <span />
      )}
      <span className="small">
        Page {page} of {pages}
      </span>
      {page < pages ? (
        <Link className="button quiet" to={address(page + 1)}>
          Next page
        </Link>
      ) : (
        <span />
      )}
    </nav>
  );
}

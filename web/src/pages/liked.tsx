/** The stories the reader likes, each in full. They stay for good, even after their day has gone. */

import { useEffect } from 'react';
import { takeMarks } from '../edition/marks.ts';
import { Story } from '../edition/story.tsx';
import { useTopicNames } from '../edition/topics.ts';
import { load, useLoad } from '../lib/load.ts';
import type { LikedStory, Marks, Page as PageOf } from '../types.ts';
import { Loaded, Pages } from '../ui/parts.tsx';
import '../styles/pages.css';

export default function Liked({ page }: { page: number }) {
  const topic = useTopicNames();
  const path = `/api/editions?liked=true&page=${page}`;
  const from = useLoad<PageOf<LikedStory> & Marks>(path);
  const { data } = from;
  // A story liked on another view a moment ago has to be here, so always ask again.
  useEffect(() => void load(path), [path]);
  useEffect(() => {
    if (data) {
      takeMarks(
        data,
        data.items.map((story) => story.id),
      );
    }
  }, [data]);
  return (
    <Loaded from={from} wait="Getting the stories you liked">
      {(found) =>
        found.items.length ? (
          <>
            <p className="small reads-when">
              {found.total === 1 ? 'One story' : `${found.total} stories`}, kept for good.
            </p>
            <section className="liked-stories" aria-label="Liked stories">
              {found.items.map((story) => (
                <Story
                  key={story.id}
                  edition={{ id: story.edition, stories: [], audio: null }}
                  story={story}
                  topic={topic(story.topic)}
                  alone={{
                    day: story.edition.slice(0, 10),
                    to: story.here ? `/archive/${story.edition}#${story.id}` : '',
                  }}
                />
              ))}
            </section>
            <Pages page={found.page} pages={found.pages} address={(n) => `/?liked=1&page=${n}`} />
          </>
        ) : (
          <p className="empty">Nothing yet. Tap Like under a story, and it stays here for good.</p>
        )
      }
    </Loaded>
  );
}

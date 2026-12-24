/** Links kept to share with a team, ready to paste into a message. */

import { call } from '../lib/api.ts';
import { dayMonth } from '../lib/dates.ts';
import { change, useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import { Link } from '../lib/router.tsx';
import { mark } from '../edition/marks.ts';
import type { Saved } from '../types.ts';
import { Action, Away, Copy, Loaded, Page } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import '../styles/pages.css';

const asText = (items: Saved['items']): string => items.map((i) => `${i.title}\n${i.url}`).join('\n\n');

export default function SavedPage() {
  const { owner } = useMe();
  const from = useLoad<Saved>('/api/saved');

  async function remove(story: string) {
    await call('DELETE', `/api/saved/${story}`);
    mark(story, { saved: false });
    change<Saved>('/api/saved', (old) => {
      const items = old.items.filter((i) => i.story !== story);
      return { items, text: asText(items) };
    });
  }

  return (
    <Page title="Saved links" lead="Copy these into an email or a chat when you want to share them.">
      <Loaded from={from} wait="Getting your links">
        {(saved) =>
          saved.items.length ? (
            <>
              <div className="buttons">
                <Copy text={saved.text} className="button">
                  Copy all as text
                </Copy>
              </div>
              <ul className="rows saved">
                {saved.items.map((item) => (
                  <li key={item.story}>
                    <h2>
                      <Away href={item.url}>
                        <Prose>{item.title}</Prose>
                      </Away>
                    </h2>
                    <p className="small address">{item.url}</p>
                    <p className="small">
                      {item.publisher}. From{' '}
                      <Link to={`/archive/${item.edition}#${item.story}`}>{dayMonth(item.edition)}</Link>
                    </p>
                    <div className="buttons">
                      <Copy text={`${item.title}\n${item.url}`} className="plain">
                        Copy
                      </Copy>
                      {owner && (
                        <Action className="plain" act={() => remove(item.story)} aria-label={`Remove ${item.title}`}>
                          Remove
                        </Action>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="empty">Nothing saved yet. Press Save under a story and its link will be here.</p>
          )
        }
      </Loaded>
    </Page>
  );
}

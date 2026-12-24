/** Adds a source by its address. It's opened first, so the reader sees what it would bring. */

import { useState, type FormEvent } from 'react';
import { call, words } from '../lib/api.ts';
import { dayWord } from '../lib/dates.ts';
import { useMe } from '../lib/me.ts';
import type { TestedSource, Topic } from '../types.ts';
import { Action, Bars, Field } from '../ui/parts.tsx';

interface Props {
  topics: Topic[];
  onAdd: (source: TestedSource, topic: string) => Promise<unknown>;
}

export function AddSource({ topics, onAdd }: Props) {
  const { timezone } = useMe();
  const [url, setUrl] = useState('');
  const [topic, setTopic] = useState(topics[0]?.id ?? '');
  const [state, setState] = useState<{ busy: boolean; found?: TestedSource; problem?: string }>({ busy: false });

  async function test(event: FormEvent) {
    event.preventDefault();
    const address = /^https?:\/\//i.test(url.trim()) ? url.trim() : `https://${url.trim()}`;
    setState({ busy: true });
    try {
      const found = await call<TestedSource>('POST', '/api/sources/test', { body: { url: address, topic } });
      setState({ busy: false, found, problem: found.ok ? '' : found.problem });
    } catch (problem) {
      setState({ busy: false, problem: words(problem) });
    }
  }

  const { busy, found, problem } = state;
  return (
    <form className="add-source" onSubmit={(event) => void test(event)}>
      <Field
        label="Add a source by its address"
        help="A site's news page, blog or feed. Social networks can't be added."
      >
        {(ids) => (
          <input
            {...ids}
            type="text"
            inputMode="url"
            autoCapitalize="none"
            autoComplete="off"
            spellCheck={false}
            required
            value={url}
            onChange={(event) => {
              setUrl(event.target.value);
              setState({ busy: false });
            }}
          />
        )}
      </Field>
      <Field label="Topic">
        {(ids) => (
          <select {...ids} value={topic} onChange={(event) => setTopic(event.target.value)}>
            {topics.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        )}
      </Field>
      <button type="submit" className="button quiet" disabled={busy}>
        Test it {busy && <Bars />}
      </button>
      {problem && (
        <p className="told bad" role="alert">
          {problem}
        </p>
      )}
      {found?.ok && (
        <div className="found" role="status">
          <p>
            <b>{found.name} works.</b> Its newest:
          </p>
          <ul>
            {found.items.map((item) => (
              <li key={item.title}>
                {item.title}
                {item.published && <span className="small">, {dayWord(item.published, timezone)}</span>}
              </li>
            ))}
          </ul>
          <Action
            act={async () => {
              await onAdd(found, topic);
              setUrl('');
              setState({ busy: false });
            }}
          >
            Add this source
          </Action>
        </div>
      )}
    </form>
  );
}

/** The topics a reader follows: their order, how many stories each gets, and the names to look for. */

import { useState } from 'react';
import type { Topic } from '../types.ts';
import { DownArrow, Up } from '../ui/icons.tsx';
import { Field } from '../ui/parts.tsx';

const MOST = 5;

/** "2 to 3 stories", or what a zero means in practice. */
function amount([fewest, most]: Topic['stories']): string {
  if (most === 0) return 'No stories for now';
  const count = `${most} ${most === 1 ? 'story' : 'stories'}`;
  if (fewest === 0) return `Up to ${count}, when something happened`;
  return fewest === most ? count : `${fewest} to ${count}`;
}

/** Gives new topics a short ID made from their name. IDs that exist never change. */
export function withIds(topics: Topic[]): Topic[] {
  const taken = new Set(topics.map((t) => t.id).filter(Boolean));
  return topics.map((topic) => {
    if (topic.id) return topic;
    const base = `${topic.name
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 34)}`;
    const start = base.length < 2 ? 'topic' : base;
    let id = start;
    for (let n = 2; taken.has(id); n += 1) id = `${start}-${n}`;
    taken.add(id);
    return { ...topic, id };
  });
}

interface Props {
  topics: Topic[];
  /** Without it, the list can only be read. */
  onChange?: (topics: Topic[]) => void;
}

export function Topics({ topics, onChange }: Props) {
  const [open, setOpen] = useState(-1);

  function change(index: number, part: Partial<Topic>) {
    onChange?.(topics.map((topic, i) => (i === index ? { ...topic, ...part } : topic)));
  }
  function move(index: number, by: number) {
    const next = [...topics];
    const [topic] = next.splice(index, 1);
    if (topic) next.splice(index + by, 0, topic);
    setOpen(index + by);
    onChange?.(next);
  }

  return (
    <>
      <ol className="rows topics">
        {topics.map((topic, i) => (
          <li key={topic.id || `new-${i}`}>
            {onChange && open === i ? (
              <Editor
                topic={topic}
                first={i === 0}
                last={i === topics.length - 1}
                onChange={(part) => change(i, part)}
                onMove={(by) => move(i, by)}
                onRemove={() => {
                  setOpen(-1);
                  onChange(topics.filter((_, n) => n !== i));
                }}
                onClose={() => {
                  setOpen(-1);
                  onChange(withIds(topics));
                }}
              />
            ) : (
              <div className="row">
                <div>
                  <b>{topic.name || 'A new topic'}</b>
                  <p className="small">
                    {amount(topic.stories)}
                    {topic.follow?.length ? `. Follows ${topic.follow.join(', ')}` : ''}.
                  </p>
                  {topic.note && <p className="small">{topic.note}</p>}
                </div>
                {onChange && (
                  <button type="button" className="plain" aria-label={`Edit ${topic.name}`} onClick={() => setOpen(i)}>
                    Edit
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ol>
      {onChange && topics.length < 14 && (
        <button
          type="button"
          className="button quiet add"
          onClick={() => {
            onChange([...withIds(topics), { id: '', name: '', stories: [0, 1], follow: [] }]);
            setOpen(topics.length);
          }}
        >
          Add a topic
        </button>
      )}
    </>
  );
}

interface EditorProps {
  topic: Topic;
  first: boolean;
  last: boolean;
  onChange: (part: Partial<Topic>) => void;
  onMove: (by: number) => void;
  onRemove: () => void;
  onClose: () => void;
}

function Editor({ topic, first, last, onChange, onMove, onRemove, onClose }: EditorProps) {
  const [names, setNames] = useState((topic.follow ?? []).join(', '));
  const [fewest, most] = topic.stories;
  const counts = Array.from({ length: MOST + 1 }, (_, n) => n);
  return (
    <div className="editor">
      <Field label="Name">
        {(ids) => (
          <input
            {...ids}
            autoFocus
            value={topic.name}
            maxLength={120}
            onChange={(e) => onChange({ name: e.target.value })}
          />
        )}
      </Field>
      <fieldset>
        <legend>Stories on a normal day</legend>
        <div className="range">
          <select
            aria-label="Fewest"
            value={fewest}
            onChange={(e) => onChange({ stories: [Number(e.target.value), Math.max(most, Number(e.target.value))] })}
          >
            {counts.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
          to
          <select
            aria-label="Most"
            value={most}
            onChange={(e) => onChange({ stories: [Math.min(fewest, Number(e.target.value)), Number(e.target.value)] })}
          >
            {counts.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </div>
      </fieldset>
      <Field label="Names to follow" help="Companies, people or subjects, with commas between them.">
        {(ids) => (
          <textarea
            {...ids}
            rows={3}
            value={names}
            onChange={(e) => {
              setNames(e.target.value);
              const follow = e.target.value.split(/[,\n]/).map((name) => name.trim().slice(0, 120));
              onChange({ follow: [...new Set(follow.filter(Boolean))].slice(0, 40) });
            }}
          />
        )}
      </Field>
      <Field label="A note for the editor" help="Optional. Say what you want more or less of.">
        {(ids) => (
          <textarea
            {...ids}
            rows={2}
            maxLength={400}
            value={topic.note ?? ''}
            onChange={(e) => onChange({ note: e.target.value })}
          />
        )}
      </Field>
      <div className="buttons">
        <button type="button" className="button" onClick={onClose}>
          Done
        </button>
        <button type="button" className="plain" disabled={first} onClick={() => onMove(-1)}>
          <Up width="18" height="18" /> Move up
        </button>
        <button type="button" className="plain" disabled={last} onClick={() => onMove(1)}>
          <DownArrow width="18" height="18" /> Move down
        </button>
        <button type="button" className="plain" onClick={onRemove}>
          Remove
        </button>
      </div>
    </div>
  );
}

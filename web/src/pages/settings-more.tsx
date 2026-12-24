/** The settings that act at once: the podcast link, who can read, and the reader's own data. */

import { useState, type FormEvent } from 'react';
import { call, download, words } from '../lib/api.ts';
import { change, load, set } from '../lib/load.ts';
import { forgetEverything } from '../lib/local.ts';
import { forgetCopies } from '../lib/pwa.ts';
import type { Profile, Settings } from '../types.ts';
import { Action, Copy, Field } from '../ui/parts.tsx';

export function Podcast({ settings }: { settings: Settings }) {
  const [shown, setShown] = useState(false);
  return (
    <>
      <p>
        Your own podcast link works in most podcast apps: choose “Add a show by address” and paste it. Anyone with this
        link can listen.
      </p>
      {!shown ? (
        <button type="button" className="button quiet" onClick={() => setShown(true)}>
          Show the link
        </button>
      ) : (
        <>
          <p className="address link-shown">{settings.podcast_url}</p>
          <div className="buttons">
            <Copy text={settings.podcast_url} className="button">
              Copy the link
            </Copy>
            <button type="button" className="button quiet" onClick={() => setShown(false)}>
              Hide it
            </button>
          </div>
          <NewLink />
        </>
      )}
    </>
  );
}

function NewLink() {
  const [sure, setSure] = useState(false);
  if (!sure) {
    return (
      <button type="button" className="plain" onClick={() => setSure(true)}>
        Create a new link
      </button>
    );
  }
  const create = async () => {
    const { podcast_url } = await call<{ podcast_url: string }>('POST', '/api/podcast/new-link', { body: {} });
    change<Settings>('/api/settings', (old) => ({ ...old, podcast_url }));
    setSure(false);
  };
  return (
    <div className="sure" role="group" aria-label="Create a new link">
      <p>
        <b>The old link stops working at once.</b> You'll need to add the new one to your podcast app, and so will
        anyone you gave it to.
      </p>
      <div className="buttons">
        <Action act={create} done="New link ready">
          Create it
        </Action>
        <button type="button" className="button quiet" onClick={() => setSure(false)}>
          Keep the old one
        </button>
      </div>
    </div>
  );
}

export function Readers({ readers }: Pick<Settings, 'readers'>) {
  const [email, setEmail] = useState('');
  const [problem, setProblem] = useState('');

  async function save(emails: string[]): Promise<string[]> {
    const saved = await call<{ readers: string[] }>('PUT', '/api/readers', { body: { emails } });
    change<Settings>('/api/settings', (old) => ({ ...old, readers: saved.readers }));
    return saved.readers;
  }

  async function add(event: FormEvent) {
    event.preventDefault();
    const wanted = email.trim().toLowerCase();
    setProblem('');
    try {
      const saved = await save([...readers, wanted]);
      if (saved.includes(wanted)) setEmail('');
      else setProblem("That doesn't look like an email address.");
    } catch (reason) {
      setProblem(words(reason));
    }
  }

  return (
    <>
      <p>They can read and listen, but can't vote, save or change anything. They sign in with this email address.</p>
      {readers.length > 0 && (
        <ul className="rows">
          {readers.map((reader) => (
            <li key={reader} className="row">
              <span className="address">{reader}</span>
              <Action
                className="plain"
                aria-label={`Remove ${reader}`}
                act={() => save(readers.filter((r) => r !== reader))}
              >
                Remove
              </Action>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={(event) => void add(event)}>
        <Field label="Add someone">
          {(ids) => (
            <span className="ask-row">
              <input
                {...ids}
                type="email"
                value={email}
                required
                autoComplete="off"
                onChange={(event) => setEmail(event.target.value)}
              />
              <button type="submit" className="button quiet">
                Add
              </button>
            </span>
          )}
        </Field>
        {problem && (
          <p className="told bad" role="alert">
            {problem}
          </p>
        )}
      </form>
    </>
  );
}

/** Takes the data out as files, or brings a profile in. */
export function ProfileFile() {
  return (
    <>
      <div className="buttons">
        <Action className="button quiet" act={() => download('/api/data', 'my-daily-news-brief.zip')}>
          Download all my data
        </Action>
        <Action className="button quiet" act={() => download('/api/profile/file', 'profile.yaml')}>
          Download my profile
        </Action>
      </div>
      <h3>Bring in a profile</h3>
      <p>This replaces your topics, sources and settings. Your votes and past editions stay.</p>
      <ImportProfile onDone={() => Promise.all([load('/api/me'), load('/api/taste')])} />
    </>
  );
}

/** Setup uses this too, for a reader who already has a profile file. */
export function ImportProfile({ onDone }: { onDone: () => Promise<unknown> }) {
  const [text, setText] = useState('');
  const use = async () => {
    set('/api/profile', await call<Profile>('POST', '/api/profile/file', { body: { text } }));
    setText('');
    await onDone();
  };
  return (
    <>
      <Field label="Choose a file">
        {(ids) => (
          <input
            {...ids}
            type="file"
            accept=".yaml,.yml,.json,.txt"
            onChange={(event) => void event.target.files?.[0]?.text().then(setText)}
          />
        )}
      </Field>
      <Field label="Or paste its text">
        {(ids) => (
          <textarea
            {...ids}
            rows={5}
            className="code"
            spellCheck={false}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        )}
      </Field>
      <Action disabled={!text.trim()} act={use} done="Your profile is in place">
        Use this profile
      </Action>
    </>
  );
}

const PHRASE = 'delete everything';

export function DeleteData() {
  const [typed, setTyped] = useState('');
  const remove = async () => {
    await call('DELETE', `/api/data?confirm=${encodeURIComponent(PHRASE)}`);
    forgetEverything();
    await forgetCopies();
    location.assign('/');
  };
  return (
    <>
      <h3>Delete everything</h3>
      <p>
        This removes your profile, votes, saved links, editions and audio, and you can't undo it. Azure deletes its own
        backup copies within 30 days.
      </p>
      <Field label={`Type “${PHRASE}” to confirm`}>
        {(ids) => (
          <input
            {...ids}
            value={typed}
            autoComplete="off"
            autoCapitalize="none"
            onChange={(event) => setTyped(event.target.value)}
          />
        )}
      </Field>
      <Action className="button danger" disabled={typed.trim().toLowerCase() !== PHRASE} act={remove}>
        Delete everything
      </Action>
    </>
  );
}

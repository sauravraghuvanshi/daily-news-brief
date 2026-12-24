/** Ask a question, or talk. Answers stay on this screen for the session and are kept nowhere else. */

import { lazy, Suspense, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { call, words } from '../lib/api.ts';
import { useKept, useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import { place } from '../lib/router.tsx';
import { store, useStore } from '../lib/store.ts';
import { player } from '../player/player.ts';
import type { TalkSession } from '../talk/session.ts';
import type { Answer, Profile, Today } from '../types.ts';
import { AnswerLinks } from '../ui/answer-links.tsx';
import { Microphone } from '../ui/icons.tsx';
import { Bars, Loading, Page } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import '../styles/pages.css';
import '../styles/forms.css';

const Talk = lazy(() => import('../talk/talk.tsx'));

interface Asked extends Answer {
  id: number;
  question: string;
}

/** In memory only, so a reload clears them. */
const answers = store<Asked[]>([]);

export default function AskPage() {
  const { owner } = useMe();
  const today = useKept<Today>('/api/today');
  const [session, setSession] = useState<TalkSession | null>(null);

  /** Only ever runs from a tap on "Talk instead". */
  async function talk() {
    const { startTalk } = await import('../talk/session.ts');
    setSession(startTalk(player.get().edition ?? today?.edition ?? null));
  }

  if (!owner) {
    return (
      <Page title="Ask">
        <p className="empty">Only the owner of this brief can ask it questions.</p>
      </Page>
    );
  }
  return (
    <Page
      title="Ask"
      lead={!session && 'About a story, or anything in the news. It looks in your editions first, then on the web.'}
    >
      {session ? (
        <Suspense fallback={<Loading>Getting ready to talk</Loading>}>
          <Talk session={session} onClose={() => setSession(null)} />
        </Suspense>
      ) : (
        <Questions onTalk={talk} />
      )}
    </Page>
  );
}

function Questions({ onTalk }: { onTalk: () => Promise<void> }) {
  const list = useStore(answers);
  const [text, setText] = useState(() => new URLSearchParams(place.get().search).get('q') ?? '');
  const [asking, setAsking] = useState('');
  const [problem, setProblem] = useState('');
  const box = useRef<HTMLTextAreaElement>(null);
  const stop = useRef<AbortController | null>(null);

  useEffect(() => {
    // Someone who came here with a question can send it straight away.
    if (place.get().search.includes('q=')) box.current?.focus();
    return () => stop.current?.abort();
  }, []);

  async function ask(question: string) {
    if (asking) return;
    stop.current = new AbortController();
    setAsking(question);
    setProblem('');
    try {
      const answer = await call<Answer>('POST', '/api/ask', { body: { question }, signal: stop.current.signal });
      answers.set((old) => [{ ...answer, id: Date.now(), question }, ...old]);
      setText('');
    } catch (reason) {
      if (!stop.current.signal.aborted) setProblem(words(reason));
    }
    setAsking('');
  }

  function send(event: FormEvent) {
    event.preventDefault();
    if (text.trim().length < 3) box.current?.focus();
    else void ask(text.trim());
  }
  function enter(event: KeyboardEvent) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) send(event);
  }

  return (
    <>
      <form className="question" onSubmit={send}>
        <textarea
          ref={box}
          rows={3}
          maxLength={500}
          aria-label="Your question"
          placeholder="Your question"
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={enter}
        />
        <div className="buttons">
          <button type="submit" className="button" disabled={asking !== ''}>
            Ask
          </button>
          <button type="button" className="button quiet" onClick={() => void onTalk()}>
            <Microphone width="20" height="20" />
            Talk instead
          </button>
        </div>
      </form>
      {problem && (
        <p className="told bad" role="alert">
          {problem}
        </p>
      )}
      {asking && (
        <div className="asking" role="status">
          <h2>{asking}</h2>
          <p>
            <Bars /> Looking in your editions, then on the web. This takes 5 to 15 seconds.
          </p>
          <button type="button" className="plain" onClick={() => stop.current?.abort()}>
            Stop
          </button>
        </div>
      )}
      {!asking && list.length === 0 && <Examples onPick={(question) => void ask(question)} />}
      <div aria-live="polite">
        {list.map((one) => (
          <article key={one.id} className="reply">
            <h2>
              <Prose>{one.question}</Prose>
            </h2>
            <p>
              <Prose>{one.answer}</Prose>
            </p>
            <AnswerLinks links={one.links} />
          </article>
        ))}
      </div>
    </>
  );
}

/** Questions made from what this reader follows. */
function Examples({ onPick }: { onPick: (question: string) => void }) {
  const { data } = useLoad<Profile>('/api/profile');
  if (!data) return null;
  const [first, second] = data.topics;
  const name = data.topics.flatMap((t) => t.follow ?? [])[0];
  const questions = [
    first ? `What's new in ${first.name} this week?` : '',
    name ? `What are people saying about ${name}?` : '',
    second ? `What changed in ${second.name} this month?` : '',
  ].filter(Boolean);
  return (
    <section aria-labelledby="examples">
      <h2 id="examples">For example</h2>
      <ul className="rows examples">
        {questions.map((question) => (
          <li key={question}>
            <button type="button" onClick={() => onPick(question)}>
              {question}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

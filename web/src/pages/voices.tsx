/** Compare voices: the same words from each pair, one after another, next to a sample of your own. */

import { useEffect, useRef, useState } from 'react';
import { call } from '../lib/api.ts';
import { counter, spoken } from '../lib/dates.ts';
import { set, useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import * as podcast from '../player/player.ts';
import { saveNow } from '../profile/draft.ts';
import type { VoiceSamples } from '../types.ts';
import { Pause, Play } from '../ui/icons.tsx';
import { Action, Back, Field, Loaded, Page, Reveal } from '../ui/parts.tsx';
import '../styles/pages.css';
import '../styles/forms.css';

const PATH = '/api/voices/samples';

export default function VoicesPage() {
  const { owner } = useMe();
  const from = useLoad<VoiceSamples>(owner ? PATH : null);
  if (!owner) {
    return (
      <Page title="Voices">
        <p className="empty">Only the owner of this brief can choose its voices.</p>
      </Page>
    );
  }
  return (
    <Page
      title="Voices"
      heading="Compare voices"
      lead="Each pair reads the same words. The next brief uses the pair you choose."
      before={<Back to="/settings">Settings</Back>}
    >
      <Loaded from={from} wait="Getting the samples">
        {(samples) => <Samples samples={samples} />}
      </Loaded>
    </Page>
  );
}

function Samples({ samples }: { samples: VoiceSamples }) {
  const [playing, setPlaying] = useState('');

  const record = async () => set(PATH, await call('POST', PATH, { body: {} }));
  const pick = async (id: string) => {
    await saveNow({ voices: { pair: id } });
    set(PATH, { ...samples, items: samples.items.map((item) => ({ ...item, chosen: item.id === id })) });
  };
  const row = { playing, onPlay: setPlaying };

  return (
    <>
      {samples.items.length === 0 ? (
        <div className="empty">
          <p>There are no samples yet. Recording them takes about a minute and costs a few cents.</p>
          <Action act={record}>Record the samples</Action>
        </div>
      ) : (
        <ul className="rows samples">
          {samples.items.map((item) => (
            <li key={item.id}>
              <Sample
                {...row}
                id={item.id}
                name={item.label}
                url={item.url}
                note={`${item.words_per_minute} words a minute`}
              />
              {item.chosen ? (
                <p className="chosen">In use now</p>
              ) : (
                <Action
                  className="button quiet"
                  act={() => pick(item.id)}
                  aria-label={`Use these voices: ${item.label}`}
                >
                  Use these voices
                </Action>
              )}
            </li>
          ))}
          {samples.mine && (
            <li>
              <Sample {...row} id="mine" name="Your own sample" url={samples.mine} note="Only for comparing" />
            </li>
          )}
        </ul>
      )}
      {samples.items.length > 0 && samples.missing > 0 && (
        <div className="empty">
          <p>
            {samples.missing === 1 ? 'One more pair has' : `${samples.missing} more pairs have`} no sample yet. Recording
            takes about a minute and costs about 2 cents a pair.
          </p>
          <Action act={record}>Record the missing samples</Action>
        </div>
      )}
      {samples.script && (
        <Reveal label="Read the words">
          <p className="script">{samples.script}</p>
        </Reveal>
      )}
      <Mine has={samples.mine !== null} />
    </>
  );
}

interface SampleProps {
  id: string;
  name: string;
  url: string;
  note: string;
  /** Which sample is playing, so only one ever is. */
  playing: string;
  onPlay: (id: string) => void;
}

function Sample({ id, name, url, note, playing, onPlay }: SampleProps) {
  const audio = useRef<HTMLAudioElement>(null);
  const [time, setTime] = useState(0);
  const [length, setLength] = useState(0);
  const [failed, setFailed] = useState(false);
  const mine = playing === id;

  useEffect(() => {
    if (!mine) audio.current?.pause();
  }, [mine]);

  function press() {
    if (mine) {
      onPlay('');
      return;
    }
    podcast.pause();
    setFailed(false);
    onPlay(id);
    audio.current?.play().catch(() => {
      setFailed(true);
      onPlay('');
    });
  }

  return (
    <div className="sample">
      <audio
        ref={audio}
        src={url}
        preload="metadata"
        onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
        onLoadedMetadata={(event) => setLength(event.currentTarget.duration)}
        onEnded={() => {
          setTime(0);
          onPlay('');
        }}
      />
      <button type="button" className="round sunny" aria-label={`${mine ? 'Pause' : 'Play'} ${name}`} onClick={press}>
        {mine ? <Pause /> : <Play />}
      </button>
      <div>
        <h2>{name}</h2>
        <p className="small">
          {note}
          {length > 0 && `, ${counter(length)}`}
        </p>
      </div>
      <input
        type="range"
        min={0}
        max={length || 1}
        step={0.1}
        value={time}
        aria-label={`Place in ${name}`}
        aria-valuetext={spoken(time)}
        onChange={(event) => {
          const at = Number(event.target.value);
          setTime(at);
          if (audio.current) audio.current.currentTime = at;
        }}
      />
      {failed && (
        <p className="told bad" role="alert">
          This sample didn't play. Check your connection and try again.
        </p>
      )}
    </div>
  );
}

function Mine({ has }: { has: boolean }) {
  const [file, setFile] = useState<File | null>(null);
  const add = async () => {
    if (!file) return;
    set(PATH, await call('PUT', `${PATH}/mine`, { file: new Blob([file], { type: 'audio/mpeg' }) }));
    setFile(null);
  };
  return (
    <section aria-labelledby="mine">
      <h2 id="mine">{has ? 'Change your own sample' : 'Add my own sample'}</h2>
      <p>If you like a voice from somewhere else, add an MP3 of it to hear next to these.</p>
      <Field label="An MP3 file, up to 25 MB">
        {(ids) => (
          <input
            {...ids}
            type="file"
            accept="audio/mpeg,.mp3"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        )}
      </Field>
      <Action className="button quiet" disabled={!file} act={add} done="Added">
        Add it
      </Action>
    </section>
  );
}

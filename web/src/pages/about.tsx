/** What the app did, what it cost and what it got wrong. Nothing here is rounded up to look better. */

import type { ReactNode } from 'react';
import { atTime, dayMonth, dayWord } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { inPlainWords } from '../lib/plain.ts';
import { useMe } from '../lib/me.ts';
import type { About } from '../types.ts';
import { Away, Loaded, Page } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import '../styles/pages.css';

/** The steps of a run, in the order they happen. */
const STEPS: [string, string][] = [
  ['collect', 'Reading the sources'],
  ['events', 'Sorting items into stories'],
  ['choose', 'Choosing the stories'],
  ['stories', 'Writing and checking'],
  ['corrections', 'Checking earlier stories'],
  ['markets', 'Checking the markets'],
  ['text', 'Publishing the text'],
  ['script', 'Writing the podcast script'],
  ['audio', 'Recording the podcast'],
];
const ENDED: Record<string, string> = {
  done: 'Finished',
  text: 'Text finished, audio still being made',
  running: 'Still running',
  failed: 'Stopped before it finished',
};

const dollars = (amount: number): string => `US$${amount.toFixed(2)}`;

function took(seconds: number): string {
  const whole = Math.round(seconds);
  if (whole < 1) return 'Under a second';
  const minutes = Math.floor(whole / 60);
  return [minutes && `${minutes} min`, whole % 60 && `${whole % 60} sec`].filter(Boolean).join(' ');
}

export default function AboutPage() {
  const from = useLoad<About>('/api/about');
  return (
    <Page title="About this brief" className="about">
      <Loaded from={from} wait="Getting the facts">
        {(about) => (
          <>
            <Check check={about.check} />
            <Failing about={about} />
            <LastRun run={about.last_run} />
            <LeftOut dropped={about.last_run?.dropped || []} />
            <Cost cost={about.cost} />
            {about.retiring.length > 0 && (
              <Part title="Models retiring soon">
                <ul className="rows">
                  {about.retiring.map((model) => (
                    <li key={model.model}>
                      <span>
                        <b>{model.model}</b> stops on {dayMonth(model.on)}.
                      </span>
                    </li>
                  ))}
                </ul>
              </Part>
            )}
            <Part title="What happens to your data">
              <p>
                Your profile, votes, saved links and editions stay in this copy of the app, and Settings can export or
                delete all of them. What you ask or say isn't kept: no audio, transcript or question is stored.
              </p>
            </Part>
            <Part title="This version">
              <p>
                {about.commit === 'local' ? 'A copy running on a laptop' : `Commit ${about.commit}`}
                {about.built_at && `, built on ${dayMonth(about.built_at)}`}.
              </p>
            </Part>
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  const id = title.toLowerCase().replace(/[^a-z]+/g, '-');
  return (
    <section aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      {children}
    </section>
  );
}

function Check({ check }: Pick<About, 'check'>) {
  if (!check) {
    return (
      <Part title="Did it miss anything?">
        <p>Once a week the app compares itself with sources it never uses. The first check hasn't run yet.</p>
      </Part>
    );
  }
  return (
    <Part title="Did it miss anything?">
      <p className="figure">{check.text}</p>
      <p className="small">Checked on {dayMonth(check.date)}, against sources the brief never uses.</p>
      {check.missed.length > 0 && (
        <ul className="rows">
          {check.missed.map((story) => (
            <li key={story.what}>
              <b>
                <Away href={story.url}>{story.what}</Away>
              </b>
              <span>{story.reason}</span>
              {story.fix && <span className="small">{story.fix}</span>}
            </li>
          ))}
        </ul>
      )}
    </Part>
  );
}

function Failing({ about }: { about: About }) {
  const { timezone } = useMe();
  const { failing, sources } = about;
  return (
    <Part title="Sources that failed">
      {failing.length === 0 ? (
        <p>All {sources} sources answered last time.</p>
      ) : (
        <>
          <p>
            {failing.length} of {sources} didn't answer last time.
          </p>
          <ul className="rows">
            {failing.map((source) => (
              <li key={source.id}>
                <b>{source.name}</b>
                <span>
                  {source.last_ok
                    ? `Failing since ${dayWord(source.last_ok, timezone)}`
                    : `Failing for ${source.days === 1 ? 'a day' : `${source.days} days`}`}
                  : {inPlainWords(source.problem)}.
                </span>
                {source.instead && (
                  <span className="small">{source.instead} covers the same topic and is working.</span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </Part>
  );
}

function LastRun({ run }: { run: About['last_run'] }) {
  const { timezone } = useMe();
  if (!run) return null;
  const steps = STEPS.filter(([id]) => run.steps[id] !== undefined);
  return (
    <Part title="The last run">
      <p>
        {ENDED[run.status] ?? run.status}. Started {atTime(run.started, timezone)}
        {run.finished && `, finished ${atTime(run.finished, timezone)}`}.
      </p>
      {run.problem && (
        <p className="small">
          {run.status === 'done' ? 'It got past a problem on the way: ' : 'The problem: '}
          {run.problem}
        </p>
      )}
      <table className="figures">
        <caption className="unseen">How long each step took</caption>
        <tbody>
          {steps.map(([id, name]) => (
            <tr key={id}>
              <th scope="row">{name}</th>
              {/* The recording isn't timed on its own. The app only notes that it was made. */}
              <td>{id === 'audio' ? 'Done' : took(run.steps[id] ?? 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Part>
  );
}

/** Stories the last run considered and didn't publish. An honest brief shows these too. */
function LeftOut({ dropped }: { dropped: { title: string; why: string }[] }) {
  if (dropped.length === 0) return null;
  return (
    <Part title="What it left out">
      <p>Stories the last run looked at and didn't publish.</p>
      <ul className="rows">
        {dropped.map((story) => (
          <li key={story.title}>
            <b>{story.title.replace(/\.$/, '')}</b>
            <span className="small">
              {story.why.charAt(0).toUpperCase()}
              {story.why.slice(1).replace(/\.$/, '')}.
            </span>
          </li>
        ))}
      </ul>
    </Part>
  );
}

function Cost({ cost }: Pick<About, 'cost'>) {
  return (
    <Part title="What it costs">
      <p className="figure">{dollars(cost.ai_month + cost.fixed_so_far + cost.defender_so_far)} so far this month.</p>
      <table className="figures">
        <caption className="unseen">This month's cost</caption>
        <tbody>
          <tr>
            <th scope="row">AI</th>
            <td>{dollars(cost.ai_month)}</td>
          </tr>
          <tr>
            <th scope="row">Fixed costs, {dollars(cost.fixed_month)} a month</th>
            <td>{dollars(cost.fixed_so_far)}</td>
          </tr>
          {cost.defender_month > 0 && (
            <tr>
              <th scope="row">Microsoft Defender for Cloud, about {dollars(cost.defender_month)} a month</th>
              <td>{dollars(cost.defender_so_far)}</td>
            </tr>
          )}
          <tr>
            <th scope="row">Your limit for a month</th>
            <td>{dollars(cost.month_limit)}</td>
          </tr>
          <tr>
            <th scope="row">Left for talk, questions and podcasts of reads this month</th>
            <td>{dollars(cost.left_to_talk)}</td>
          </tr>
          <tr>
            <th scope="row">AI today, with a limit of {dollars(cost.day_limit)}</th>
            <td>{dollars(cost.today)}</td>
          </tr>
        </tbody>
      </table>
      {cost.defender_month > 0 && (
        <p className="small">
          <Prose>
            {"Defender is switched on for your whole Azure subscription. The app can't turn it off, so your limit doesn't count it."}
          </Prose>
        </p>
      )}
      <p className="small">
        <Prose>{`Worked out from prices checked on ${dayMonth(cost.prices_checked)}. The Azure bill is always the truth.`}</Prose>
      </p>
    </Part>
  );
}

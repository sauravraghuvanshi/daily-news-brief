/** The small tables inside a story: what a new model is, and what an outage affects. */

import { useId } from 'react';
import { dayMonth, when } from '../lib/dates.ts';
import { useMe } from '../lib/me.ts';
import type { Outage, Release, YesNo } from '../types.ts';

const PLACES: [string, string][] = [
  ['maker_api', "Maker's own API"],
  ['microsoft_foundry', 'Microsoft Foundry'],
  ['amazon_bedrock', 'Amazon Bedrock'],
  ['google_cloud', 'Google Cloud'],
  ['hugging_face', 'Hugging Face'],
];
const ANSWERS: Record<YesNo, string> = { yes: 'Yes', no: 'No', 'not checked': 'Not checked' };

const known = (value: string | null | undefined): string => (!value || value === 'not stated' ? '' : value);
const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

/** "US$2 in, US$0.30 out", or the side that's known. */
function price(release: Release): string {
  const dollars = (amount: number) => `US$${Number.isInteger(amount) ? amount : amount.toFixed(2)}`;
  const { usd_per_million_in: into, usd_per_million_out: out } = release;
  return [into !== null && `${dollars(into)} in`, out !== null && `${dollars(out)} out`].filter(Boolean).join(', ');
}

/** A context size people can compare: "1 million tokens", "200,000 tokens". */
function tokens(count: number | null): string {
  if (!count) return '';
  const millions = count / 1_000_000;
  if (millions >= 1) return `${Number(millions.toFixed(1))} million tokens`;
  return `${count.toLocaleString('en-GB')} tokens`;
}

export function ReleaseTable({ release }: { release: Release }) {
  const rows: [string, string][] = [
    ['Maker', known(release.maker)],
    ['Model', known(release.model)],
    ['Released', dayMonth(known(release.released_on))],
    ['Weights', capital(known(release.weights))],
    ['Licence', known(release.licence)],
    ['Context size', tokens(release.context_tokens)],
    ['Price per million tokens', price(release)],
  ];
  return (
    <div className="facts">
      <table>
        <caption>The model at a glance</caption>
        <tbody>
          {rows
            .filter(([, value]) => value)
            .map(([name, value]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{value}</td>
              </tr>
            ))}
        </tbody>
        <tbody>
          <tr>
            <th scope="rowgroup" colSpan={2} className="facts-group">
              Where it runs
            </th>
          </tr>
          {PLACES.map(([id, name]) => {
            const answer = release.runs_on[id] ?? 'not checked';
            return (
              <tr key={id} className={answer === 'yes' ? '' : 'quiet'}>
                <th scope="row">{name}</th>
                <td>{ANSWERS[answer]}</td>
              </tr>
            );
          })}
        </tbody>
        {release.benchmarks.length > 0 && (
          <tbody>
            <tr>
              <th scope="rowgroup" colSpan={2} className="facts-group">
                Benchmarks
              </th>
            </tr>
            {release.benchmarks.map((test) => (
              <tr key={test.name + test.result}>
                <th scope="row">{test.name}</th>
                <td>
                  {test.result}
                  <span className="facts-note">
                    {test.tested_by === 'independent' ? 'Independent test' : "The company's own test"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        )}
      </table>
    </div>
  );
}

export function OutageFacts({ outage }: { outage: Outage }) {
  const { timezone } = useMe();
  const id = useId();
  const rows: [string, string][] = [
    ["What's affected", outage.affected],
    ['Where', outage.where],
    ['Since', capital(when(outage.since, timezone))],
    ['Latest words', outage.latest_words],
    ['Workaround', outage.workaround],
  ];
  return (
    <section className="facts" aria-labelledby={id}>
      <h4 id={id}>The outage at a glance</h4>
      <dl>
        {rows
          .filter(([, value]) => known(value))
          .map(([name, value]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value}</dd>
            </div>
          ))}
      </dl>
    </section>
  );
}

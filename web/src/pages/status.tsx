/** Every service the reader watches, worst first, in words and a shape. */

import { atTime, stretch, when } from '../lib/dates.ts';
import { useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import type { Incident, Level, Service, Status } from '../types.ts';
import { LevelShape } from '../ui/icons.tsx';
import { Away, Loaded, Page } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';
import '../styles/pages.css';

const WORDS: Record<Level, string> = {
  none: 'Working',
  minor: 'Smaller problem',
  major: 'Major problem',
  critical: 'Critical',
};

const WORST: Record<Level, number> = { critical: 0, major: 1, minor: 2, none: 4 };
/** A service we couldn't check comes after the ones in trouble and before the ones that work. */
const order = (s: Service): number => (s.stale && s.level === 'none' ? 3 : WORST[s.level]);

/** Long updates arrive cut short. End them at the last full sentence, or show that they go on. */
function tidy(words: string): string {
  const text = words.trim();
  if (text.length < 280 || /[.!?]$/.test(text)) return text;
  const end = Math.max(text.lastIndexOf('. '), text.lastIndexOf('? '));
  return end > 80 ? text.slice(0, end + 1) : `${text}…`;
}

export default function StatusPage() {
  const from = useLoad<Status>('/api/status', 60_000);
  return (
    <Page title="Outages" heading="Is anything down?">
      <Loaded from={from} wait="Checking your services">
        {(status) => (
          <>
            <p className="answer-line">
              <Prose>{status.text}</Prose>
            </p>
            <CheckedAt services={status.services} />
            <ul className="services">
              {[...status.services]
                .sort((a, b) => order(a) - order(b))
                .map((service) => (
                  <Row key={service.service} service={service} />
                ))}
            </ul>
            <Past past={status.past} />
          </>
        )}
      </Loaded>
    </Page>
  );
}

/** Services are checked together, so the oldest time is true for all of them. */
function CheckedAt({ services }: Pick<Status, 'services'>) {
  const { timezone } = useMe();
  const [oldest] = services
    .filter((s) => !s.stale && s.checked)
    .map((s) => s.checked)
    .sort();
  if (!oldest) return null;
  return <p className="small">Checked {atTime(oldest, timezone)}. This page looks again every minute.</p>;
}

function Row({ service }: { service: Service }) {
  const { timezone } = useMe();
  const { stale, level, checked } = service;
  return (
    <li className="service">
      <LevelShape level={stale ? 'stale' : level} />
      <div className="service-head">
        <h2>
          <Away href={service.page}>
            {service.service}
            <span className="unseen"> status page</span>
          </Away>
        </h2>
        <p>{!stale ? WORDS[level] : checked ? `Not checked since ${when(checked, timezone)}` : 'Not checked yet'}</p>
      </div>
      <div className="service-more">
        {stale && level !== 'none' && <p>When we last looked: {WORDS[level].toLowerCase()}.</p>}
        {service.incidents.map((incident) => (
          <Happening key={incident.id} incident={incident} />
        ))}
        {service.parts_down.length > 0 && <p>Not working: {service.parts_down.join(', ')}.</p>}
        {service.people_report && (
          <p>
            <b>People are reporting problems.</b> Its own status page doesn't show one yet.
          </p>
        )}
        {service.note && <p className="small">{service.note}</p>}
      </div>
    </li>
  );
}

function Happening({ incident }: { incident: Incident }) {
  const { timezone } = useMe();
  const since = incident.started ? `Since ${when(incident.started, timezone)}` : '';
  const where = incident.where ? `in ${incident.where}` : '';
  return (
    <div className="incident">
      <p>
        <b>
          <Away href={incident.url}>{incident.title}</Away>
        </b>
      </p>
      {(since || where) && <p className="small">{[since, where].filter(Boolean).join(', ')}</p>}
      {incident.words && <p>{tidy(incident.words)}</p>}
    </div>
  );
}

function Past({ past }: Pick<Status, 'past'>) {
  const { timezone } = useMe();
  if (!past.length) return null;
  return (
    <section aria-labelledby="past">
      <h2 id="past">Fixed in the last two weeks</h2>
      <ul className="rows">
        {past.map((one) => (
          <li key={one.service + one.started}>
            <b>
              {one.service}: {one.title}
            </b>
            <span className="small">{stretch(one.started, one.ended, timezone)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

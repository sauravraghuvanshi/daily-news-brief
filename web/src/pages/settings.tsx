/** Every setting, on one page. The profile is saved as a whole. The rest acts at once. */

import type { ReactNode } from 'react';
import { useLoad } from '../lib/load.ts';
import { useMe } from '../lib/me.ts';
import { Link } from '../lib/router.tsx';
import { allZones } from '../lib/zones.ts';
import { DayPicker, DaySelect } from '../profile/days.tsx';
import { useProfileDraft, type ProfileDraft } from '../profile/draft.ts';
import { NumberField } from '../profile/number.tsx';
import { SaveBar } from '../profile/save-bar.tsx';
import { Services } from '../profile/services.tsx';
import { VoiceChoice } from '../profile/voice-choice.tsx';
import type { Profile, Settings } from '../types.ts';
import { Field, Loaded, Page, Tick } from '../ui/parts.tsx';
import { AlertsHere } from './settings-alerts.tsx';
import { DeleteData, Podcast, ProfileFile, Readers } from './settings-more.tsx';
import '../styles/pages.css';
import '../styles/forms.css';

export default function SettingsPage() {
  const { owner } = useMe();
  const settings = useLoad<Settings>(owner ? '/api/settings' : null);
  const profile = useProfileDraft();
  if (!owner) {
    return (
      <Page title="Settings">
        <p className="empty">Only the owner of this brief can change its settings.</p>
      </Page>
    );
  }
  return (
    <Page title="Settings" className="settings">
      <Loaded from={profile.from} wait="Getting your settings">
        {(saved) => (
          <Loaded from={settings} wait="Getting your settings">
            {(known) => <Form profile={profile} draft={profile.draft ?? saved} settings={known} />}
          </Loaded>
        )}
      </Loaded>
    </Page>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = title.toLowerCase().replace(/[^a-z]+/g, '-');
  return (
    <section aria-labelledby={id} className="setting">
      <h2 id={id}>{title}</h2>
      {children}
    </section>
  );
}

const ZONES = allZones();

function Form({ profile, draft, settings }: { profile: ProfileDraft; draft: Profile; settings: Settings }) {
  const { edit } = profile;
  const { reader, schedule, alerts, learning, talk, limits } = draft;
  const { weekly_review: review, weekly_check: check } = schedule;
  const { quiet_hours: quiet } = alerts;
  const plan = (part: Partial<Profile['schedule']>) => edit({ schedule: { ...schedule, ...part } });
  const about = (part: Partial<Profile['reader']>) => edit({ reader: { ...reader, ...part } });
  const alert = (part: Partial<Profile['alerts']>) => edit({ alerts: { ...alerts, ...part } });
  const learn = (part: Partial<Profile['learning']>) => edit({ learning: { ...learning, ...part } });
  const speak = (part: Partial<Profile['talk']>) => edit({ talk: { ...talk, ...part } });
  const spend = (part: Partial<Profile['limits']>) => edit({ limits: { ...limits, ...part } });

  return (
    <>
      <Section title="When it arrives">
        <DayPicker
          legend="Days with a brief"
          days={schedule.edition_days}
          onChange={(edition_days) => plan({ edition_days })}
        />
        <Field label="Ready by">
          {(ids) => (
            <input
              {...ids}
              type="time"
              value={schedule.ready_by}
              onChange={(e) => plan({ ready_by: e.target.value })}
            />
          )}
        </Field>
        <fieldset>
          <legend>Weekly review, the week's five biggest stories</legend>
          <div className="range">
            <DaySelect
              label="Day of the weekly review"
              value={review.day}
              onChange={(day) => plan({ weekly_review: { ...review, day } })}
            />
            by
            <input
              type="time"
              aria-label="Time of the weekly review"
              value={review.ready_by}
              onChange={(e) => plan({ weekly_review: { ...review, ready_by: e.target.value } })}
            />
          </div>
        </fieldset>
        <fieldset>
          <legend>Weekly check, to find what the brief missed</legend>
          <div className="range">
            <DaySelect
              label="Day of the weekly check"
              value={check.day}
              onChange={(day) => plan({ weekly_check: { ...check, day } })}
            />
            at
            <input
              type="time"
              aria-label="Time of the weekly check"
              value={check.at}
              onChange={(e) => plan({ weekly_check: { ...check, at: e.target.value } })}
            />
          </div>
        </fieldset>
      </Section>

      <Section title="Voices">
        <VoiceChoice settings={settings} pair={draft.voices.pair} onChange={(pair) => edit({ voices: { pair } })} />
        <p>
          <Link to="/voices">Hear them read the same words</Link>
        </p>
      </Section>

      <Section title="Alerts">
        <AlertsHere settings={settings} />
        <h3>Services to watch</h3>
        <Services services={draft.services} known={settings.services} onChange={(services) => edit({ services })} />
        <fieldset>
          <legend>Quiet hours</legend>
          <div className="range">
            <input
              type="time"
              aria-label="Quiet from"
              value={quiet[0]}
              onChange={(e) => alert({ quiet_hours: [e.target.value, quiet[1]] })}
            />
            to
            <input
              type="time"
              aria-label="Quiet until"
              value={quiet[1]}
              onChange={(e) => alert({ quiet_hours: [quiet[0], e.target.value] })}
            />
          </div>
        </fieldset>
        <NumberField
          label="Most alerts in a day"
          help="After this many, the rest arrive together as one."
          value={alerts.most_per_day}
          min={1}
          max={10}
          onChange={(most_per_day) => alert({ most_per_day })}
        />
        <Tick checked={alerts.brief_ready} onChange={(brief_ready) => alert({ brief_ready })}>
          Tell me when the brief is ready
        </Tick>
      </Section>

      <Section title="Podcast">
        <Podcast settings={settings} />
      </Section>

      <Section title="Learning">
        <Tick
          checked={learning.learn_from_skips}
          onChange={(learn_from_skips) => learn({ learn_from_skips })}
          help="A quick skip counts as a small dislike, and playing a story again as a small like."
        >
          Learn from how I listen
        </Tick>
        <NumberField
          label="Votes before anything changes"
          help="How many votes on the same thing it takes."
          value={learning.votes_needed}
          min={1}
          max={10}
          onChange={(votes_needed) => learn({ votes_needed })}
        />
        <NumberField
          label="How fast old votes fade"
          unit="days until one counts half"
          value={learning.half_life_days}
          min={3}
          max={365}
          onChange={(half_life_days) => learn({ half_life_days })}
        />
      </Section>

      <Section title="Talk">
        <NumberField
          label="Longest talk"
          unit="minutes"
          value={talk.minutes_per_session}
          min={1}
          max={30}
          onChange={(minutes_per_session) => speak({ minutes_per_session })}
        />
        <NumberField
          label="Most in a day"
          unit="minutes"
          value={talk.minutes_per_day}
          min={0}
          max={120}
          onChange={(minutes_per_day) => speak({ minutes_per_day })}
        />
        <NumberField
          label="End it after silence"
          unit="seconds"
          value={talk.silence_seconds}
          min={15}
          max={300}
          onChange={(silence_seconds) => speak({ silence_seconds })}
        />
      </Section>

      <Section title="Spending limits">
        <NumberField
          label="For a day"
          help="Close to this, talk stops first and then audio. The text goes last."
          unit="US dollars"
          value={limits.usd_per_day}
          min={0.2}
          max={50}
          step={0.1}
          onChange={(usd_per_day) => spend({ usd_per_day })}
        />
        <NumberField
          label="For a month"
          unit="US dollars"
          value={limits.usd_per_month}
          min={5}
          max={1000}
          onChange={(usd_per_month) => spend({ usd_per_month })}
        />
        <p>
          <Link to="/about">See what it has cost so far</Link>
        </p>
      </Section>

      <Section title="People who can read it">
        <Readers readers={settings.readers} />
      </Section>

      <Section title="About you">
        <Field label="First name" help="The podcast greets you by this name.">
          {(ids) => (
            <input
              {...ids}
              value={reader.first_name}
              maxLength={40}
              autoComplete="given-name"
              onChange={(e) => about({ first_name: e.target.value })}
            />
          )}
        </Field>
        <Field label="What you do and who you help" help="“Why it matters” is written for this.">
          {(ids) => (
            <textarea
              {...ids}
              rows={3}
              maxLength={600}
              value={reader.role}
              onChange={(e) => about({ role: e.target.value })}
            />
          )}
        </Field>
        <Field label="What makes a story useful to you">
          {(ids) => (
            <textarea
              {...ids}
              rows={3}
              maxLength={600}
              value={reader.useful_when}
              onChange={(e) => about({ useful_when: e.target.value })}
            />
          )}
        </Field>
        <Field label="Time zone" help="Every time in the app is in this zone.">
          {(ids) => (
            <select {...ids} value={reader.timezone} onChange={(e) => about({ timezone: e.target.value })}>
              {!ZONES.includes(reader.timezone) && <option>{reader.timezone}</option>}
              {ZONES.map((zone) => (
                <option key={zone} value={zone}>
                  {zone.replaceAll('_', ' ')}
                </option>
              ))}
            </select>
          )}
        </Field>
      </Section>

      <Section title="Your data">
        <ProfileFile />
        <DeleteData />
      </Section>
      <SaveBar profile={profile} />
    </>
  );
}

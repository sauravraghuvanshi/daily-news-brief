import { useEffect, useState } from 'react';
import { alertState, turnOff, turnOn, type AlertState } from '../lib/alerts.ts';
import { call } from '../lib/api.ts';
import { dayMonth } from '../lib/dates.ts';
import { change, load } from '../lib/load.ts';
import type { Settings } from '../types.ts';
import { Action } from '../ui/parts.tsx';

/** Alerts for the device in the reader's hand, then the list of every device. */
export function AlertsHere({ settings }: { settings: Settings }) {
  const { devices, alert_key } = settings;
  const [state, setState] = useState<AlertState | null>(null);
  useEffect(() => {
    void alertState(devices).then(setState);
  }, [devices]);

  const forget = async (id: string) => {
    await turnOff(id);
    change<Settings>('/api/settings', (old) => ({ ...old, devices: old.devices.filter((d) => d.id !== id) }));
  };

  return (
    <>
      <p>
        You get an alert when a service you watch has a major outage, and another when it's fixed. Nothing else is sent
        unless you ask for it.
      </p>
      {state === 'install' && <HomeScreen />}
      {state === 'none' && <p>This browser can't show alerts. Try Chrome, Edge or Firefox, or your phone.</p>}
      {state === 'blocked' && (
        <p>
          This browser is set to block alerts from here. Allow notifications for this site in its settings, then come
          back.
        </p>
      )}
      {state === 'off' && (
        <Action
          act={async () => {
            await turnOn(alert_key);
            await load('/api/settings');
          }}
          done="Alerts are on"
        >
          Turn on alerts on this device
        </Action>
      )}
      {devices.length > 0 && (
        <>
          <ul className="rows">
            {devices.map((device) => (
              <li key={device.id} className="row">
                <div>
                  <b>{device.label}</b>
                  <p className="small">Since {dayMonth(device.at)}</p>
                </div>
                <Action
                  className="plain"
                  aria-label={`Turn off alerts on ${device.label}`}
                  act={() => forget(device.id)}
                >
                  Turn off
                </Action>
              </li>
            ))}
          </ul>
          <Action className="button quiet" act={test} done="Sent. It should arrive in a few seconds.">
            Send a test alert
          </Action>
        </>
      )}
    </>
  );
}

async function test(): Promise<void> {
  const { sent } = await call<{ sent: number }>('POST', '/api/devices/test', { body: {} });
  if (!sent) throw new Error("No device accepted it. Turn alerts off and on again on the one you're using.");
}

/** On an iPhone or iPad, alerts only work once the app is on the Home Screen. */
function HomeScreen() {
  return (
    <div className="steps">
      <p>
        <b>On an iPhone or iPad, alerts work only from the Home Screen.</b> To put the brief there:
      </p>
      <ol>
        <li>
          In Safari, tap Share
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
            <path d="M12 14.5V3.6M8.4 7 12 3.4 15.6 7M8 10.4H5.6v10h12.8v-10H16" />
          </svg>
        </li>
        <li>
          Choose Add to Home Screen
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
            <path d="M4.4 4.4h15.2v15.2H4.4zM12 8.4v7.2M8.4 12h7.2" />
          </svg>
        </li>
        <li>Open News Brief from the Home Screen, come back to this page, and turn alerts on.</li>
      </ol>
    </div>
  );
}

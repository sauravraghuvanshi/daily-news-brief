import type { WatchedService } from '../types.ts';
import { Tick } from '../ui/parts.tsx';

interface Props {
  services: WatchedService[];
  /** Every service that has a status page the app can read. */
  known: string[];
  onChange: (services: WatchedService[]) => void;
}

/** The services to watch, and which of them may send an alert. */
export function Services({ services, known, onChange }: Props) {
  const others = known.filter((name) => !services.some((s) => s.name === name));
  return (
    <>
      <ul className="rows watched">
        {services.map((service) => (
          <li key={service.name} className="row">
            <div>
              <b>{service.name}</b>
              {service.parts?.length ? <p className="small">Only {service.parts.join(', ')}</p> : null}
            </div>
            <Tick
              checked={service.alert}
              onChange={(alert) => onChange(services.map((s) => (s === service ? { ...s, alert } : s)))}
            >
              Alert me<span className="unseen"> about {service.name}</span>
            </Tick>
            <button
              type="button"
              className="plain"
              aria-label={`Remove ${service.name}`}
              onClick={() => onChange(services.filter((s) => s !== service))}
            >
              Remove
            </button>
          </li>
        ))}
      </ul>
      {others.length > 0 && (
        <select
          className="add"
          aria-label="Watch another service"
          value=""
          onChange={(event) => onChange([...services, { name: event.target.value, alert: true }])}
        >
          <option value="">Watch another service</option>
          {others.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      )}
    </>
  );
}
